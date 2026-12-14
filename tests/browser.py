import json
import os
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

video = Path(sys.argv[1]).resolve()
proc = subprocess.Popen(
    [sys.executable, "server.py"],
    env={**os.environ, "VSE_NO_BROWSER": "1", "VSE_PORT": "8767"},
)
try:
    import socket

    for _ in range(120):
        try:
            with socket.create_connection(("127.0.0.1", 8767), timeout=0.5):
                break
        except OSError:
            if proc.poll() is not None:
                raise RuntimeError("Falha ao iniciar o servidor de teste")
            time.sleep(0.25)
    with sync_playwright() as w:
        b = w.chromium.launch(
            executable_path=os.environ.get("CHROMIUM"), args=["--no-proxy-server"]
        )
        p = b.new_page(viewport={"width": 1360, "height": 864})
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.on(
            "console",
            lambda e: print("LOG", e.text, flush=True) if e.type == "error" else None,
        )
        p.set_default_timeout(45000)
        p.goto("http://127.0.0.1:8767")
        p.wait_for_timeout(450)
        p.set_viewport_size({"width": 390, "height": 844})
        assert p.evaluate("document.body.scrollWidth <= innerWidth")
        p.set_viewport_size({"width": 1360, "height": 864})
        p.set_input_files("#file", str(video))
        p.wait_for_selector("#run:enabled")
        p.wait_for_timeout(700)
        print(
            "video",
            p.locator("#video").evaluate("e=>[e.videoWidth,e.readyState,e.muted]"),
            flush=True,
        )
        p.click("#run")
        p.wait_for_selector("#rows article", timeout=100000)
        p.locator("summary").first.click()
        p.locator(".stamp").first.click()
        p.get_by_text("Editar", exact=True).first.click()
        p.fill("textarea", "Revisão manual de teste")
        p.click("text=Salvar edição")
        for ext in ["TXT", "JSON", "SRT", "VTT"]:
            p.click("#save")
            with p.expect_download() as dl:
                p.get_by_text(ext, exact=True).click()
            txt = Path(dl.value.path()).read_text(encoding="utf-8")
            assert "Revisão manual de teste" in txt, txt
            if ext == "JSON":
                assert json.loads(txt)["segments"][0]["visual"]
            print("export", ext, len(txt), flush=True)
        p.on("dialog", lambda d: d.accept())
        p.select_option("#profile", "fast")
        p.get_by_text("Reprocessar", exact=True).first.click()
        p.wait_for_selector("#run:enabled", timeout=90000)
        assert "manual de teste" not in p.locator(".words").first.inner_text()
        print("rerun ok", flush=True)
        p.click("#clear")
        p.wait_for_selector("#pick:visible")
        assert p.locator("article").count() == 0
        print("clear ok", flush=True)
        assert not errors, errors
        b.close()
finally:
    proc.terminate()
    proc.wait()
