"""Fetch model assets to temporary files and atomically install only known SHA-256s."""

import shutil
import sys
import time
import urllib.request

from engine.assets import ASSETS, GROUPS, MODELS, digest, verified


def download(name):
    url, expected = ASSETS[name]
    dst = MODELS / name
    if dst.exists() and digest(dst) == expected:
        print(name, "verificado")
        return
    tmp = dst.with_suffix(dst.suffix + ".part")
    for attempt in range(3):
        try:
            request = urllib.request.Request(
                url, headers={"User-Agent": "VisualSpeech/1.0 (research installer)"}
            )
            with (
                urllib.request.urlopen(request, timeout=130) as response,
                tmp.open("wb") as f,
            ):
                total = int(response.headers.get("Content-Length", 0))
                if "text/html" in response.headers.get("Content-Type", ""):
                    raise ValueError(
                        "Servidor devolveu HTML em lugar dos pesos. Confira cotas do provedor."
                    )
                if total and shutil.disk_usage(MODELS).free < total + 128 * 1024**2:
                    raise ValueError("Espaço em disco insuficiente.")
                while chunk := response.read(1024**2):
                    f.write(chunk)
                    pct = f" {100 * f.tell() / total:.1f}%" if total else ""
                    print(
                        f"\r{name}  {f.tell() / 2**20:.1f} MiB{pct}    ",
                        flush=True,
                        end="",
                    )
            if digest(tmp) != expected:
                raise ValueError(f"O SHA-256 recebido diverge de {expected}.")
            tmp.replace(dst)
            print(" OK")
            return
        except Exception as e:
            print(f"\nTentativa {attempt + 1} falhou. {e}")
            tmp.unlink(missing_ok=True)
            if attempt == 2:
                raise
            time.sleep(2**attempt)


def main():
    MODELS.mkdir(exist_ok=True)
    cmd = sys.argv[1:] or ["all"]
    if cmd == ["check"]:
        for f in ASSETS:
            if (MODELS / f).exists():
                print(verified(f).name, "OK")
            else:
                print(f, "ausente")
        return
    group = {**GROUPS, "core": GROUPS["pt"] + GROUPS["en"], "all": list(ASSETS)}
    if any(c not in group for c in cmd):
        sys.exit("Use models.py all, core, pt, en, full, lm ou check.")
    failed = []
    for f in dict.fromkeys(k for c in cmd for k in group[c]):
        try:
            download(f)
        except Exception:
            failed.append(f)
            print("Origem", ASSETS[f][0])
    if failed:
        sys.exit(
            "Downloads pendentes: "
            + ", ".join(failed)
            + ". Execute models.py novamente ou veja README.md."
        )


if __name__ == "__main__":
    main()
