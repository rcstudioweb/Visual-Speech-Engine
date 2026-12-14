"""Evaluation only. References are compared after inference, never passed to the reader."""

import argparse
import json
import re
import threading
import time
import unicodedata
from pathlib import Path

import numpy as np
import psutil

from engine.decode import Reader


def norm(s):
    return " ".join(
        re.findall(
            r"[^\W_]+(?:'[^\W_]+)*",
            unicodedata.normalize("NFC", s.lower().replace("’", "'")),
        )
    )


def distance(a, b):
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            row.append(min(prev[j] + 1, row[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = row
    return prev[-1]


def metrics(rows, field):
    we = ce = words = chars = abstain = 0
    for r in rows:
        ref, hyp = norm(r["reference"]), norm(r[field])
        we += distance(ref.split(), hyp.split())
        ce += distance(ref, hyp)
        words += len(ref.split())
        chars += len(ref)
        abstain += not hyp
    return dict(
        word_errors=we,
        words=words,
        WER=round(we / words, 5) if words else None,
        char_errors=ce,
        chars=chars,
        CER=round(ce / chars, 5) if chars else None,
        abstain=abstain,
    )


def run(manifest, profile, lm, output):
    records = json.loads(manifest.read_text(encoding="utf-8"))
    if (
        len({r["language"] for r in records}) != 1
        or len({r["split"] for r in records}) != 1
    ):
        raise ValueError("Use somente um idioma e uma divisão por avaliação.")
    reader = Reader()
    rows = []
    stop = threading.Event()
    memory = [0]

    def sample():
        p = psutil.Process()
        while not stop.is_set():
            memory[0] = max(memory[0], p.memory_info().rss)
            stop.wait(0.05)

    threading.Thread(target=sample, daemon=True).start()
    for i, r in enumerate(records):
        p = manifest.parent / r["path"]
        start = time.perf_counter()
        if p.suffix == ".npy":
            a = np.load(p, allow_pickle=False)
            if a.shape[1:] == (96, 96):
                a = a[:, 4:-4, 4:-4]
            result = reader.read(a, r["language"], profile, lm)
            seconds = len(a) / 25
            pieces = [result]
        else:
            from engine.pipeline import analyze_file

            pieces, seconds = analyze_file(
                p, reader, r["language"], profile, lm, r.get("target")
            )
        rows.append(
            dict(
                idx=r.get("idx", i),
                reference=r["reference"],
                seconds=seconds,
                wall=round(time.perf_counter() - start, 4),
                device=next((x["device"] for x in pieces if "device" in x), None),
                model=next((x["model"] for x in pieces if "model" in x), None),
                segments=len(pieces),
                missing=sum(not x["text"] for x in pieces),
                **{
                    k: " ".join(x.get(k, "") for x in pieces)
                    for k in ["ctc", "visual", "text"]
                },
            )
        )
        if (i + 1) % 10 == 0:
            print(profile, i + 1, len(records), flush=True)
    stop.set()
    summary = dict(
        profile=profile,
        language=records[0]["language"],
        split=records[0]["split"],
        clips=len(rows),
        models=sorted({x["model"] for x in rows if x["model"]}),
        lm_requested=lm,
        segments=sum(x["segments"] for x in rows),
        unreadable=sum(x["missing"] for x in rows),
        peak_rss_MiB=round(memory[0] / 2**20),
        seconds=round(sum(x["seconds"] for x in rows), 3),
        wall_s=round(sum(x["wall"] for x in rows), 3),
        vram_MiB=None,
        **{field: metrics(rows, field) for field in ("ctc", "visual", "text")},
    )
    if any(x["device"] == "cuda" for x in rows):
        import torch

        summary["vram_MiB"] = round(torch.cuda.max_memory_allocated() / 2**20)
    output.write_text(
        json.dumps(dict(summary=summary, rows=rows), ensure_ascii=False, indent=2),
        encoding="utf8",
    )
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--profile", default="balanced")
    parser.add_argument("--lm", action="store_true")
    parser.add_argument("--out", type=Path, default=Path("results.json"))
    a = parser.parse_args()
    run(a.manifest, a.profile, a.lm, a.out)
