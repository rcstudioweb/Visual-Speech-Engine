"""One-user loopback HTTP service. No telemetry, history database or external calls."""

import asyncio
import contextlib
import gc
import logging
import os
import secrets
import shutil
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

import psutil
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from engine.assets import ROOT, installed
from engine.decode import THREADS, Reader, policy
from engine.media import FPS, normalize
from engine.pipeline import analyze
from engine.vision import Detector, locate

PORT = int(os.environ.get("VSE_PORT", "8765"))
WEB = ROOT / "web"
pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="vision")
reader = Reader()
jobs = {}

base = None
log = logging.getLogger("uvicorn.error")


class Stop(Exception):
    pass


class Job:
    def __init__(self):
        self.id = secrets.token_hex(16)
        self.dir = base / self.id
        self.dir.mkdir()
        self.clip = self.dir / "silent.mp4"
        self.info = None
        self.faces = []
        self.results = []
        self.cancel = threading.Event()
        self.begin("upload", "Recebendo arquivo")

    def begin(self, state, label):
        self.cancel.clear()
        self.started = time.monotonic()
        self.state = state
        self.stage = label
        self.fraction = 0
        self.error = None

    def tick(self, label, fraction):
        if self.cancel.is_set():
            raise Stop()
        self.stage = label
        self.fraction = fraction

    def ready(self):
        self.elapsed = time.monotonic() - self.started
        self.stage = "Concluído"
        self.fraction = 1.0
        self.state = "ready"

    def failed(self, message):
        self.error = message
        self.elapsed = time.monotonic() - self.started
        self.state = "ready" if self.info else "error"

    def snapshot(self, offset):
        active = self.state not in ("ready", "error")
        elapsed = (time.monotonic() - self.started) if active else self.elapsed
        frac = self.fraction
        eta = (
            elapsed * (1 - frac) / frac
            if active and frac and 0.04 < frac < 0.985 and elapsed > 1
            else None
        )
        return dict(
            id=self.id,
            state=self.state,
            stage=self.stage,
            info=self.info,
            faces=self.faces,
            error=self.error,
            progress=frac,
            elapsed=round(elapsed, 1),
            eta=round(eta) if eta else None,
            results=self.results[offset : offset + 20],
            count=len(self.results),
        )


def get(key):
    job = jobs.get(key)
    if job is None:
        raise HTTPException(404, "Sessão encerrada.")
    return job


def work(job, fn):
    try:
        fn()
        job.tick("Finalizando", 1)
        job.ready()
    except Stop:
        job.failed("Processamento cancelado.")
    except Exception as e:
        log.exception("Erro no processamento local")
        job.failed(str(e)[:400] or type(e).__name__)
    finally:
        if not job.info:
            shutil.rmtree(job.dir, ignore_errors=True)


def prepare(job):
    source = job.dir / "input.bin"
    try:
        meta = normalize(source, job.clip, job.tick)
    finally:
        source.unlink(missing_ok=True)
    job.tick("Localizando rostos", 0.998)
    d = Detector()
    try:
        job.faces = locate(job.clip, 0, d)
        job.info = meta
    finally:
        d.close()


class Options(BaseModel):
    language: Literal["pt", "en"]
    profile: Literal["auto", "fast", "balanced", "max"]
    lm: bool = False
    target: list[float] = Field(min_length=4, max_length=4)
    start: float = Field(ge=0)
    end: float = Field(gt=0)


def infer(job, options, first, last):
    reader.auto_profile = None
    d = Detector()
    try:
        for part in analyze(
            job.clip,
            d,
            reader,
            options.language,
            options.profile,
            options.lm,
            options.target,
            first,
            last,
            job.tick,
        ):
            job.results.append(part)
    finally:
        d.close()
        gc.collect()


@contextlib.asynccontextmanager
async def life(app):
    global base
    with tempfile.TemporaryDirectory(
        prefix="visualspeech-", ignore_cleanup_errors=True
    ) as t:
        base = Path(t)
        yield
        for j in jobs.values():
            j.cancel.set()
        pool.shutdown(wait=True, cancel_futures=True)
        reader.close()


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=life)


@app.middleware("http")
async def local(request: Request, call_next):
    host = request.headers.get("host", "")
    if host not in (f"127.0.0.1:{PORT}", f"localhost:{PORT}"):
        return JSONResponse({"detail": "Host inválido"}, status_code=403)
    if request.headers.get("origin") not in (None, "http://" + host):
        return JSONResponse({"detail": "Origem inválida"}, status_code=403)
    if request.url.path.startswith("/api/") and request.headers.get("X-VSE") != "local":
        return JSONResponse({"detail": "Abra a interface local."}, status_code=403)
    res = await call_next(request)
    res.headers.update(
        {
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "Cross-Origin-Resource-Policy": "same-origin",
            "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'; connect-src 'self'",
        }
    )
    return res


@app.get("/")
async def home():
    return FileResponse(WEB / "index.html")


@app.get("/ui/{name}")
async def ui(name: str):
    if name not in ("app.js", "style.css", "mark.svg"):
        raise HTTPException(404)
    return FileResponse(WEB / name)


@app.get("/api/setup")
async def setup():
    return dict(
        models=installed(),
        threads=THREADS,
        ram=round(psutil.virtual_memory().total / 2**30, 1),
        available=round(psutil.virtual_memory().available / 2**30, 1),
    )


@app.post("/api/import")
async def upload(request: Request):
    if len(jobs) >= 3:
        raise HTTPException(
            409, "Já há três sessões. Apague uma delas ou reinicie o servidor."
        )
    free = shutil.disk_usage(base).free
    limit = max(0, free - 300 * 1024**2)
    if int(request.headers.get("content-length", 0)) > limit:
        raise HTTPException(413, "Espaço insuficiente para importar o vídeo.")
    job = Job()
    jobs[job.id] = job
    try:
        with (job.dir / "input.bin").open("wb") as out:
            async for chunk in request.stream():
                if out.tell() + len(chunk) > limit:
                    raise HTTPException(413, "Vídeo maior que o espaço disponível.")
                out.write(chunk)
        job.begin("preparing", "Removendo áudio e legendas")
        pool.submit(work, job, lambda: prepare(job))
        return dict(id=job.id)
    except BaseException:
        jobs.pop(job.id, None)
        shutil.rmtree(job.dir, ignore_errors=True)
        raise


@app.get("/api/job/{key}")
async def status(key: str, offset: int = 0):
    return get(key).snapshot(max(0, offset))


@app.api_route("/silent/{key}", methods=["GET", "HEAD"])
async def silent(key: str):
    j = get(key)
    if not j.info:
        raise HTTPException(409)
    return FileResponse(j.clip, media_type="video/mp4")


@app.get("/api/job/{key}/faces")
async def find(key: str, timepoint: float):
    job = get(key)
    if job.state != "ready":
        raise HTTPException(409, "Aguarde o processamento.")
    idx = min(max(0, round(timepoint * FPS)), job.info["frames"] - 1)

    def scan():
        d = Detector()
        try:
            return locate(job.clip, idx, d)
        finally:
            d.close()

    return await asyncio.get_running_loop().run_in_executor(pool, scan)


@app.post("/api/job/{key}")
async def start(key: str, opts: Options):
    job = get(key)
    if job.state != "ready":
        raise HTTPException(409, "O motor está ocupado.")
    first, last = (
        round(opts.start * FPS),
        min(job.info["frames"], round(opts.end * FPS)),
    )
    if last - first < 10:
        raise HTTPException(422, "Selecione pelo menos 0,4 s.")
    if not all(0 <= x <= 1 for x in opts.target):
        raise HTTPException(422, "Seleção inválida.")
    if opts.lm and (opts.language != "pt" or not installed()["lm"]):
        raise HTTPException(422, "O modelo linguístico PT não está instalado.")
    model, _ = policy(opts.language, opts.profile)
    if not installed()[{"int8": "en", "pt": "pt", "full": "full"}[model]]:
        raise HTTPException(422, "Modelo ausente. Execute o instalador.")
    job.results = []
    job.begin("running", "Aguardando o motor local")
    pool.submit(work, job, lambda: infer(job, opts, first, last))
    return dict(id=job.id)


@app.post("/api/job/{key}/cancel")
async def cancel(key: str):
    get(key).cancel.set()
    return {"ok": True}


@app.delete("/api/job/{key}")
async def remove(key: str):
    j = get(key)
    j.cancel.set()

    def erase():
        if j.dir.exists():
            shutil.rmtree(j.dir)
        j.results.clear()
        reader.close()

    await asyncio.get_running_loop().run_in_executor(pool, erase)
    jobs.pop(key, None)
    return {"ok": True}


if __name__ == "__main__":
    if not os.getenv("VSE_NO_BROWSER"):
        import webbrowser

        threading.Timer(
            1.5, lambda: webbrowser.open(f"http://127.0.0.1:{PORT}")
        ).start()
    uvicorn.run(app, host="127.0.0.1", port=PORT, access_log=False, proxy_headers=False)
