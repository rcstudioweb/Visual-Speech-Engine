"""Prepare the two development-only excerpts used by this project. Requires FFmpeg in PATH."""

import argparse
import json
import subprocess
from pathlib import Path

from engine.assets import digest

CLIPS = [
    (
        "pt",
        "vsr_2.gif",
        168,
        328,
        "a3cd7ce7bf532fd96ccc0a2141532779db98bf07d3cebcc9010df0c6959cc5a2",
        "então o que eu posso deixar talvez seja vocês pensarem qual é o amanhã que vocês querem construir",
    ),
    (
        "en",
        "vsr_1.gif",
        0,
        213,
        "3f75558caa6351db655e923a938edf54a540948028998843eaeb2f9c0287064c",
        "in any case once this technology really becomes mature and we can truly do face and facial expression analysis in the wild",
    ),
]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("source_dir", type=Path)
    p.add_argument("out_dir", type=Path)
    args = p.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for lang, name, start, end, sha, reference in CLIPS:
        src = args.source_dir / name
        if digest(src) != sha:
            raise ValueError("GIF de versão diferente")
        dst = args.out_dir / (lang + ".mp4")
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-i",
                str(src),
                "-vf",
                f"trim=start_frame={start}:end_frame={end},setpts=PTS-STARTPTS,crop=320:248:124:0",
                "-an",
                "-sn",
                "-c:v",
                "libx264",
                "-crf",
                "12",
                "-pix_fmt",
                "yuv420p",
                str(dst),
            ],
            check=True,
        )
        row = dict(path=dst.name, language=lang, split="dev", reference=reference)
        (args.out_dir / (lang + ".json")).write_text(json.dumps([row]), encoding="utf8")


if __name__ == "__main__":
    main()
