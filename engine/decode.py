"""Visual-only inference. Public entry points take only an array of grayscale mouth crops."""

import gc
import io
import json
import os
import sys
import zipfile
from argparse import Namespace
from difflib import SequenceMatcher

import numpy as np
import psutil

from .assets import ROOT, installed, verified

sys.path.insert(0, str(ROOT / "vendor"))
THREADS = max(1, min(6, int(os.getenv("VSE_THREADS", "4")), os.cpu_count() or 1))
PROFILES = ("auto", "fast", "balanced", "max")


def policy(lang, profile):
    if profile not in PROFILES or lang not in ("pt", "en"):
        raise ValueError("Idioma ou perfil inválido")
    have = installed()
    if profile == "auto":
        profile = (
            "balanced" if psutil.virtual_memory().available > 2.5 * 2**30 else "fast"
        )
    if lang == "pt":
        return ("pt", {"fast": 3, "balanced": 8, "max": 20}[profile])
    if profile == "fast" or not have["full"]:
        return ("int8", 0)
    return ("full", 12 if profile == "max" else 5)


def render(ids, vocabulary):
    s = "".join(vocabulary[i] for i in ids if 0 < i < len(vocabulary) - 1)
    return " ".join(
        s.replace("▁", " ")
        .replace("<space>", " ")
        .replace("<unk>", "�")
        .lower()
        .split()
    )


def greedy(logits, tokens):
    ids = logits.argmax(-1)
    return render(ids[np.r_[True, ids[1:] != ids[:-1]]], tokens)


def disagreement(text, others):
    words = text.split()
    indices = set()
    for s in others:
        for tag, i, j, _, _ in SequenceMatcher(
            None, words, s.split(), autojunk=False
        ).get_opcodes():
            if tag != "equal":
                indices.update(range(i, j))
    return sorted(indices)


def unpack(name):
    import torch

    with zipfile.ZipFile(verified(name)) as z:
        conf = json.loads(
            z.read(next(k for k in z.namelist() if k.endswith("/model.json")))
        )
        with z.open(next(k for k in z.namelist() if k.endswith("/model.pth"))) as f:
            weights = torch.load(
                io.BytesIO(f.read()), weights_only=True, map_location="cpu"
            )
    return Namespace(**(conf[2] if isinstance(conf, list) else conf)), weights


def load_tokens():
    return json.loads(verified("tokens.json").read_text(encoding="utf-8"))


class Network:
    def __init__(self, key, device):
        self.key, self.device, self.lm = key, device, None
        if key == "int8":
            import onnxruntime as ort

            options = ort.SessionOptions()
            options.intra_op_num_threads = THREADS
            options.inter_op_num_threads = 1
            self.net = ort.InferenceSession(
                str(verified("en.onnx")), options, providers=["CPUExecutionProvider"]
            )
            self.tokens = load_tokens()
            return
        import torch
        from espnet.nets.pytorch_backend.e2e_asr_transformer import E2E

        torch.set_num_threads(THREADS)
        if key == "pt":
            args, state = unpack("pt.zip")
            self.tokens = args.char_list
        else:
            args = Namespace(**json.loads(verified("fullconfig.json").read_bytes())[2])
            state = torch.load(
                verified("full.pth"), weights_only=True, map_location="cpu"
            )
            self.tokens = load_tokens()
        if args.transformer_input_layer != "conv3d":
            raise ValueError("O checkpoint precisa de entrada visual.")
        self.net = E2E(len(self.tokens), args)
        self.net.load_state_dict(state, strict=True, assign=True)
        del state
        self.net.eval().to(device)

    def rerank(self, paths):
        # Score only complete visual hypotheses, without generating any tokens.
        import torch
        from espnet.nets.pytorch_backend.lm.transformer import TransformerLM

        if self.lm is None:
            args, state = unpack("lm.zip")
            self.lm = TransformerLM(len(self.tokens), args)
            self.lm.load_state_dict(state, strict=True, assign=True)
            self.lm.eval().to(self.device)
        ids = torch.nn.utils.rnn.pad_sequence(
            [p.yseq for p in paths], batch_first=True
        ).to(self.device)
        x, y = ids[:, :-1], ids[:, 1:]
        lm = self.lm
        h, _ = lm.encoder(lm.embed(x), lm._target_mask(x))
        lp = lm.decoder(h).log_softmax(-1).gather(-1, y[..., None]).squeeze(-1)
        sums = (lp * (y != 0)).sum(1).tolist()
        return [float(p.score) + 0.25 * v for p, v in zip(paths, sums)]

    def predict(self, crops, width, use_lm=False):
        if (
            crops.ndim != 3
            or crops.shape[1:] != (88, 88)
            or crops.dtype != np.uint8
            or not 1 <= len(crops) <= 400
        ):
            raise ValueError("Entrada esperada de 1 a 400 quadros uint8 de 88 × 88.")
        arr = (crops.astype(np.float32) / 255.0 - 0.421) / 0.165
        if self.key == "int8":
            lp = self.net.run(["log_probs"], {"video": arr[None, None]})[0]
            ctc = greedy(lp, self.tokens)
            return self.result(ctc, ctc, [ctc], False, width)
        import torch
        from espnet.nets.batch_beam_search import BatchBeamSearch

        with torch.inference_mode():
            encoded = self.net.encode(torch.from_numpy(arr[None]).to(self.device))
            lp = self.net.ctc.log_softmax(encoded[None])[0].cpu().numpy()
            ctc = greedy(lp, self.tokens)
            if not width or not ctc:
                return self.result(ctc, ctc, [ctc], False, 0)
            n = len(self.tokens)
            decoder = (
                BatchBeamSearch(
                    beam_size=width,
                    vocab_size=n,
                    scorers=self.net.scorers(),
                    weights={"ctc": 0.1, "decoder": 0.9},
                    sos=n - 1,
                    eos=n - 1,
                    token_list=self.tokens,
                    pre_beam_score_key="decoder",
                )
                .eval()
                .to(self.device)
            )
            paths = decoder(encoded)[:width]
            texts = [render(h.yseq[1:-1].tolist(), self.tokens) for h in paths]
            if not texts:
                return self.result(ctc, ctc, [ctc], False, width)
            base = texts[0]
            reranked = use_lm and self.key == "pt" and len(paths) > 1
            if reranked:
                scores = self.rerank(paths)
                texts = [
                    texts[i]
                    for i in sorted(range(len(paths)), key=lambda i: -scores[i])
                ]
            return self.result(ctc, base, texts, reranked, width)

    def result(self, ctc, base, texts, lm, width):
        unique = list(dict.fromkeys(texts))
        best, alternatives = unique[0], [t for t in unique[1:4] if t]
        return dict(
            text=best,
            visual=base,
            ctc=ctc,
            alternatives=alternatives,
            ambiguous=disagreement(best, alternatives[:2]),
            lm=bool(lm),
            model={
                "int8": "Auto-AVSR INT8",
                "pt": "CMU-MOSEAS PT",
                "full": "Auto-AVSR FP32",
            }[self.key],
            beam=width,
            device=self.device,
        )


class Reader:
    """Keep one checkpoint resident, including during a long job."""

    def __init__(self):
        self.net = None
        self.auto_profile = None
        self.cpu = os.environ.get("VSE_DEVICE") == "cpu"

    def close(self):
        self.net = None
        gc.collect()
        if "torch" in sys.modules:
            import torch

            if torch.cuda.is_available():
                torch.cuda.empty_cache()

    def read(self, crops, language, profile, lm=False):
        if profile == "auto":
            # Avoid switching the English checkpoint mid-video as its own allocation changes available RAM.
            if self.auto_profile is None:
                self.auto_profile = (
                    "balanced"
                    if psutil.virtual_memory().available > 2.5 * 2**30
                    else "fast"
                )
            profile = self.auto_profile
        key, width = policy(language, profile)
        device = "cpu"
        if key != "int8" and not self.cpu:
            import torch

            if torch.cuda.is_available() and (
                (
                    self.net is not None
                    and self.net.device == "cuda"
                    and self.net.key == key
                )
                or torch.cuda.mem_get_info()[0]
                >= (2500 if key == "full" else 1200) * 2**20
            ):
                device = "cuda"
        try:
            if self.net is None or (key, device) != (self.net.key, self.net.device):
                self.close()
                self.net = Network(key, device)
            return self.net.predict(crops, width, lm)
        except RuntimeError:
            if device != "cuda":
                raise
        self.cpu = True
        self.close()
        result = self.read(crops, language, profile, lm)
        result["fallback"] = "CUDA indisponível, nova tentativa em CPU"
        return result
