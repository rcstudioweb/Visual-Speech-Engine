import argparse
import platform
import shutil
import sys

import numpy as np
import psutil
from imageio_ffmpeg import get_ffmpeg_version

from engine.assets import ASSETS, MODELS, ROOT, installed, verified
from engine.decode import THREADS, Reader
from engine.vision import Detector


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--smoke", action="store_true")
    args = p.parse_args()
    import cv2
    import mediapipe
    import onnxruntime
    import torch

    print(platform.platform(), platform.machine(), sys.version.split()[0])
    print(
        f"RAM disponível {psutil.virtual_memory().available / 2**30:.1f} GiB | disco livre {shutil.disk_usage(ROOT).free / 2**30:.1f} GiB"
    )
    print(
        "FFmpeg",
        get_ffmpeg_version(),
        "OpenCV",
        cv2.__version__,
        "MediaPipe",
        mediapipe.__version__,
    )
    print("PyTorch", torch.__version__, "ONNX Runtime", onnxruntime.__version__)
    print(
        "CPU",
        THREADS,
        "threads | CUDA",
        torch.cuda.get_device_name(0) if torch.cuda.is_available() else "indisponível",
    )
    for name in ASSETS:
        if (MODELS / name).exists():
            verified(name)
    have = installed()
    print("Grupos instalados", have)
    if not (have["pt"] or have["en"]):
        sys.exit("Nenhum par detector + modelo pronto.")
    d = Detector()
    d.close()
    if args.smoke:
        # Shape/finite execution only. Noise does not test recognition accuracy.
        reader = Reader()
        image = np.random.default_rng(10).integers(0, 256, (25, 88, 88), dtype=np.uint8)
        for group, lang, profile in [
            ("pt", "pt", "fast"),
            ("en", "en", "fast"),
            ("full", "en", "balanced"),
        ]:
            if not have[group]:
                continue
            response = reader.read(image, lang, profile, lang == "pt" and have["lm"])
            print("Execução sintética OK", response["model"], response["device"])
        reader.close()


if __name__ == "__main__":
    main()
