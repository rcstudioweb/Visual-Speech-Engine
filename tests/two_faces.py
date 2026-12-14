"""Integration test with two authorized face videos on a synthetic split screen."""

import subprocess
import sys
import tempfile
from pathlib import Path

from imageio_ffmpeg import get_ffmpeg_exe

from engine.media import normalize
from engine.vision import Detector, locate, tracked


def main():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        clips = []
        for i, video in enumerate(sys.argv[1:3]):
            clip = tmp / f"{i}.mp4"
            normalize(video, clip)
            clips.append(str(clip))
        both = tmp / "split.mp4"
        subprocess.run(
            [
                get_ffmpeg_exe(),
                "-loglevel",
                "error",
                "-i",
                clips[0],
                "-i",
                clips[1],
                "-filter_complex",
                "[0:v]scale=320:248[l];[1:v]scale=320:248[r];[l][r]hstack=inputs=2",
                "-t",
                "1.6",
                "-an",
                str(both),
            ],
            check=True,
        )
        detector = Detector()
        try:
            targets = locate(both, 0, detector)
            assert len(targets) == 2, targets
            for i, face in enumerate(targets):
                samples = list(
                    tracked(both, 0, 40, face["box"], detector, lambda i: None)
                )
                coords = [s.coords[:, 0].mean() for s in samples if s.patch is not None]
                print(i, len(coords), min(coords), max(coords))
                assert len(coords) > 32
                assert all((x > 0.5) == bool(i) for x in coords)
        finally:
            detector.close()


if __name__ == "__main__":
    main()
