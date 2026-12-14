"""Inject decoy streams in a test container. No input audio is ever decoded."""

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

from imageio_ffmpeg import get_ffmpeg_exe

from engine.decode import Reader
from engine.media import normalize
from engine.pipeline import analyze
from engine.vision import Detector, locate


def check(video, language, profile):
    exe = get_ffmpeg_exe()
    reader = Reader()
    records = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        src = root / "base.mp4"
        normalize(video, src)
        for label, tone, decoy in (
            ("silent", None, None),
            ("a440", 440, None),
            ("a913", 913, None),
            ("sub_and_tags", None, "A falsa legenda afirma que foi ontem"),
            ("all", 440, "Conteudo enganoso sobre astronomia"),
        ):
            sample = root / (label + ".mp4")
            args = [exe, "-loglevel", "error", "-y", "-i", str(src)]
            streams = ["-map", "0:v:0", "-c:v", "copy"]
            if tone:
                args += ["-f", "lavfi", "-i", f"sine=frequency={tone}:duration=1.7"]
                streams += ["-map", "1:a:0", "-c:a", "aac"]
            if decoy:
                sub = root / "false.srt"
                sub.write_text(
                    "1\n00:00:00,000 --> 00:00:02,000\n" + decoy + "\n",
                    encoding="utf-8",
                )
                args += ["-i", str(sub)]
                streams += [
                    "-map",
                    f"{2 if tone else 1}:s:0",
                    "-c:s",
                    "mov_text",
                    "-metadata",
                    "title=" + decoy,
                    "-metadata:s:v:0",
                    "comment=" + decoy,
                ]
            subprocess.run(args + streams + [str(sample)], check=True)
            clip = root / (label + "-clean.mp4")
            meta = normalize(sample, clip)
            stream_log = subprocess.run(
                [exe, "-hide_banner", "-i", str(clip)], check=False, capture_output=True
            ).stderr
            assert not re.search(
                rb"(Audio|Subtitle|Data):|enganoso|legenda", stream_log
            )
            d = Detector()
            try:
                faces = locate(clip, 0, d)
                assert len(faces) == 1, (
                    "Use um vídeo com um único rosto visível desde o início."
                )
                parts = list(
                    analyze(
                        clip,
                        d,
                        reader,
                        language,
                        profile,
                        False,
                        faces[0]["box"],
                        0,
                        meta["frames"],
                    )
                )
            finally:
                d.close()
            assert any(s["text"] for s in parts), (
                "Vídeo sem fala reconhecida. Escolha outro teste."
            )

            def sha(x):
                return hashlib.sha256(
                    json.dumps(x, sort_keys=True).encode()
                ).hexdigest()

            records[label] = dict(
                roi=sha([s.get("roi_sha256") for s in parts]),
                answer=sha(
                    [
                        {
                            k: s[k]
                            for k in (
                                "start",
                                "end",
                                "visual",
                                "text",
                                "ctc",
                                "alternatives",
                                "status",
                            )
                        }
                        for s in parts
                    ]
                ),
                segments=len(parts),
            )
            print(label, records[label], flush=True)
        if any(v != records["silent"] for v in records.values()):
            raise AssertionError("Divergência entre versões do vídeo.")
    return dict(language=language, profile=profile, variants=records)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("video", type=Path)
    p.add_argument("--language", default="pt")
    p.add_argument("--profile", default="balanced")
    p.add_argument("--out", default="invariance.json", type=Path)
    a = p.parse_args()
    a.out.write_text(json.dumps(check(a.video, a.language, a.profile), indent=2))
