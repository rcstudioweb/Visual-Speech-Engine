"""Paired robustness study. The viewpoint proxy is an image warp, not true head rotation."""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from imageio_ffmpeg import get_ffmpeg_exe

from .evaluate import run

VARIANTS = {
    "original": None,
    "low_res": "scale=iw/2:ih/2",
    "low_light": "eq=brightness=-0.32:contrast=0.7",
    "compressed": "null",
    "faster": "setpts=0.80*PTS",
    "slower": "setpts=1.25*PTS",
    "occlusion": "drawbox=x=0:y=ih*0.61:w=iw:h=ih*0.22:color=black:t=fill",
    "perspective": "perspective=x0=0:y0=0:x1=W:y1=H*0.15:x2=0:y2=H:x3=W:y3=H*0.85:sense=destination",
    "frozen": "select=eq(n\\,0),loop=loop=74:size=1:start=0,setpts=N/(25*TB)",
}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("manifest", type=Path)
    p.add_argument("--profile", default="balanced")
    p.add_argument("--lm", action="store_true")
    p.add_argument("--out", type=Path, default=Path("stress.json"))
    a = p.parse_args()
    src = json.loads(a.manifest.read_text(encoding="utf8"))
    scores = {}
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        for tag, vf in VARIANTS.items():
            records = []
            for n, row in enumerate(src):
                video = (a.manifest.parent / row["path"]).resolve()
                if vf:
                    dest = root / f"v{n}.mp4"
                    subprocess.run(
                        [
                            get_ffmpeg_exe(),
                            "-loglevel",
                            "error",
                            "-y",
                            "-an",
                            "-sn",
                            "-i",
                            str(video),
                            "-map",
                            "0:V:0",
                            "-an",
                            "-sn",
                            "-vf",
                            vf,
                            "-crf",
                            "45" if tag == "compressed" else "12",
                            "-pix_fmt",
                            "yuv420p",
                            str(dest),
                        ],
                        check=True,
                    )
                    video = dest
                records.append({**row, "path": str(video)})
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps(records))
            result = root / "result.json"
            print(tag, flush=True)
            run(manifest, a.profile, a.lm, result)
            scores[tag] = json.loads(result.read_text(encoding="utf8"))["summary"]
            a.out.write_text(json.dumps(scores, indent=2))


if __name__ == "__main__":
    main()
