"""Verified upstream assets. This module never goes online during inference."""

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "models"
ONNX = "https://huggingface.co/eschmechel/auto-avsr-lrs3-vsr-int8-onnx/resolve/main/"
EN = "https://huggingface.co/Amanvir/LRS3_V_WER19.1/resolve/main/"
DRIVE = "https://drive.usercontent.google.com/download?id={}&export=download&confirm=t"
ASSETS = {
    "face.task": (
        "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
        "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff",
    ),
    "pt.zip": (
        DRIVE.format("1SkK8pn39WtRhOhQHmG-9R0Xp676XS2Y_"),
        "96c28604cd334ed37112176734f874c5043f51e396003c450cc4254681c3f68a",
    ),
    "tokens.json": (
        ONNX + "tokens.json",
        "97f0f20cfebadaf51f7cdb9e7a26835fa0fbd6a956701434e899a4f9934d979c",
    ),
    "en.onnx": (
        ONNX + "lipread_ctc.int8.onnx",
        "da02d72ee472eb3d7d50f7dd309bfe81973acb4cac8bb770dd86aa97872f195b",
    ),
    "lm.zip": (
        DRIVE.format("1zqv3qs8DkN_GHZ_aso8Or6AyBgZl06bB"),
        "b54b8566cdb273ad856fd0922a072185ff7377121944e18418e83e98be120d55",
    ),
    "fullconfig.json": (
        EN + "model.json",
        "e062e8c58579f54cb51087e639e674781189809905db4162efe0fe1325356d4f",
    ),
    "full.pth": (
        EN + "model.pth",
        "e740cef369abeabd0ba2c18e37a0661342e1d94d432d6caa77755a11821d8fe3",
    ),
}
GROUPS = {
    "pt": ["face.task", "pt.zip"],
    "en": ["face.task", "tokens.json", "en.onnx"],
    "lm": ["lm.zip"],
    "full": ["tokens.json", "fullconfig.json", "full.pth"],
}
_checked = {}


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for buf in iter(lambda: f.read(1 << 20), b""):
            h.update(buf)
    return h.hexdigest()


def verified(name):
    path = MODELS / name
    if not path.is_file():
        raise FileNotFoundError(f"Falta {name}. Rode o instalador de modelos.")
    sig = (path.stat().st_size, path.stat().st_mtime_ns)
    if _checked.get(name) != sig:
        if digest(path) != ASSETS[name][1]:
            raise ValueError(f"SHA-256 inválido para {name}. Reinstale os modelos.")
        _checked[name] = sig
    return path


def installed():
    return {k: all((MODELS / f).is_file() for f in v) for k, v in GROUPS.items()}
