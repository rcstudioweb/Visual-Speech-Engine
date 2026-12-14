"""Streaming composition, bounded windows and abstention."""

import base64
import hashlib
import tempfile
from pathlib import Path

import cv2
import numpy as np

from .media import FPS, normalize
from .vision import Detector, locate, tracked


def chunks(iterator):
    # Split on tracking gaps or long quiet periods. For uninterrupted speech prefer
    # a locally quiet boundary near the end of a 10s window.
    current = []
    for x in iterator:
        if current and ((x.patch is None) != (current[-1].patch is None)):
            yield current
            current = []
        current.append(x)
        if x.patch is None:
            if len(current) >= 250:
                yield current
                current = []
            continue
        if len(current) >= 40 and len(current) % 5 == 0:
            tail = np.array([s.gap for s in current[-18:]])
            if np.ptp(tail) < 0.023 and np.mean(tail) < 0.05:
                yield current
                current = []
                continue
        if len(current) == 250:
            gaps = np.array([s.gap for s in current])
            cut = min(
                range(173, 245),
                key=lambda n: float(
                    np.std(gaps[n - 5 : n + 5]) + 0.3 * np.mean(gaps[n - 5 : n + 5])
                ),
            )
            yield current[:cut]
            current = current[cut:]
    if current:
        yield current


def assess(samples):
    if samples[0].patch is None:
        return (
            {},
            [
                "Rosto perdido ou seleção ambígua. Selecione novamente no início do trecho."
            ],
            [],
        )

    def med(key):
        return float(np.median([getattr(x, key) for x in samples]))

    gap = np.array([s.gap for s in samples])
    span = float(np.percentile(gap, 95) - np.percentile(gap, 5))
    outside = np.mean([np.any((x.coords < 0) | (x.coords > 1)) for x in samples])
    metrics = dict(
        width_px=round(med("width"), 1),
        contrast=round(med("contrast"), 2),
        sharpness=round(med("sharp"), 2),
        yaw_proxy=round(med("yaw"), 3),
        aperture_range=round(span, 3),
        clipped_frames=int(round(outside * len(samples))),
    )
    fail, warn = [], []
    if len(samples) < 10:
        fail.append("Trecho curto demais")
    if med("width") < 14:
        fail.append("Boca pequena demais")
    elif med("width") < 38:
        warn.append("Poucos pixels nos lábios")
    if med("yaw") > 0.55:
        fail.append("Rosto muito de perfil")
    elif med("yaw") > 0.28:
        warn.append("Rosto inclinado para o lado")
    if outside > 0.45:
        fail.append("Boca fora do quadro")
    if med("contrast") < 6 or med("sharp") < 1.8:
        fail.append("Imagem sem detalhe suficiente")
    elif med("sharp") < 12 or med("contrast") < 15:
        warn.append("Pouco detalhe ou contraste")
    if span < 0.032:
        fail.append("Sem articulação visual suficiente")
    elif span < 0.075:
        warn.append("Pouca variação de abertura")
    if np.mean([s.contrast < 6 for s in samples]) > 0.12:
        fail.append("Possível oclusão")
    return metrics, fail, warn


def segment(samples, reader, language, profile, lm):
    metrics, fail, warn = assess(samples)
    data = dict(
        start=samples[0].idx / FPS,
        end=(samples[-1].idx + 1) / FPS,
        metrics=metrics,
        text="",
        visual="",
        ctc="",
        ambiguous=[],
        alternatives=[],
        lm=False,
        language=language,
        profile=profile,
        track=[],
    )
    if samples[0].patch is not None:
        data["track"] = [
            [s.idx, *s.coords.round(5).reshape(-1).tolist()] for s in samples[::3]
        ]
        mid = samples[len(samples) // 2].patch
        data["thumbnail"] = base64.b64encode(cv2.imencode(".png", mid)[1]).decode()
        crops = np.stack([s.patch for s in samples])
        data["roi_sha256"] = hashlib.sha256(crops.tobytes()).hexdigest()
        if not fail:
            res = reader.read(crops, language, profile, lm)
            data.update(res)
            if not res["text"] or not res["ctc"]:
                fail.append("Sem hipótese visual suficiente")
                data["text"] = ""
            if res["ambiguous"]:
                warn.append("Há divergência entre hipóteses")
            if res["beam"] and res["ctc"] != res["visual"]:
                warn.append("CTC e atenção divergem")
            if res["visual"] != res["text"]:
                warn.append("O modelo de língua mudou a ordem")
            if res.get("fallback"):
                warn.append(res["fallback"])
    if language == "pt" and not fail:
        warn.append("Português experimental")
    data.update(
        status="unreadable" if fail else ("uncertain" if warn else "hypothesis"),
        warnings=fail + warn,
    )
    return data


def analyze(
    path,
    detector,
    reader,
    language,
    profile,
    lm,
    target,
    start,
    stop,
    update=lambda *a: None,
):
    done = 0
    scanned = 0

    def tick(i):
        nonlocal scanned
        scanned = i - start + 1
        update("Rastreando os lábios", (0.5 * scanned + 0.5 * done) / (stop - start))

    for group in chunks(tracked(path, start, stop, target, detector, tick)):
        progress = (0.5 * scanned + 0.5 * done) / (stop - start)
        update("Decodificando o trecho", progress)
        result = segment(group, reader, language, profile, lm)
        done += len(group)
        update("Organizando resultados", (0.5 * scanned + 0.5 * done) / (stop - start))
        yield result


def analyze_file(path, reader, language, profile, lm=False, target=None):
    with tempfile.TemporaryDirectory() as root:
        clip = Path(root) / "silent.mp4"
        info = normalize(path, clip)
        detector = Detector()
        try:
            if target is None:
                faces = locate(clip, 0, detector)
                if len(faces) != 1:
                    if not faces:
                        return [dict(text="")], info["duration"]
                    raise ValueError(
                        "Especifique a caixa normalizada 'target' no manifesto."
                    )
                target = faces[0]["box"]
            return list(
                analyze(
                    clip,
                    detector,
                    reader,
                    language,
                    profile,
                    lm,
                    target,
                    0,
                    info["frames"],
                )
            ), info["duration"]
        finally:
            detector.close()
