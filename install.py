"""Cross-platform bootstrap. Only the installer and model manager need internet access."""

import argparse
import os
import platform
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
PY = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(*cmd):
    subprocess.run(list(map(str, cmd)), cwd=ROOT, check=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "--cuda",
        action="store_true",
        help="Instalar PyTorch CUDA 12.8 em vez da distribuição CPU",
    )
    p.add_argument(
        "--core",
        action="store_true",
        help="Somente PT e EN leve, sem o LM nem EN completo",
    )
    p.add_argument(
        "--test", action="store_true", help="Também instalar ferramentas de avaliação"
    )
    p.add_argument(
        "--models-only", action="store_true", help="Pular a instalação das dependências"
    )
    a = p.parse_args()
    if sys.version_info[:2] not in ((3, 11), (3, 12)) or sys.maxsize <= 2**32:
        sys.exit("É necessário Python 3.11 ou 3.12 de 64 bits.")
    print("Visual Speech Engine |", platform.platform(), platform.machine(), flush=True)
    print("Pesquisa e estudo privado. Consulte docs/LICENCAS.md antes do uso.")
    if not a.models_only:
        venv.EnvBuilder(with_pip=True).create(ENV)
        pip = [
            PY,
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "--timeout",
            "120",
        ]
        run(*pip, "--upgrade", "pip")
        run(*pip, "-r", "requirements.txt")
        opts = []
        if platform.system() != "Darwin" and platform.machine().lower() in (
            "amd64",
            "x86_64",
        ):
            target = "cu128" if a.cuda else "cpu"
            opts = ["--index-url", "https://download.pytorch.org/whl/" + target]
            spec = "torch==2.8.0+" + target
        else:
            spec = "torch==2.8.0"
        run(*pip, *opts, spec)
        if a.test:
            run(*pip, "-r", "requirements-dev.txt")
        run(PY, "-m", "pip", "check")
    run(PY, "models.py", "core" if a.core else "all")
    run(PY, "diagnose.py", "--smoke")
    print("Instalação concluída. Inicie o servidor com INICIAR.bat ou ./iniciar.sh.")


if __name__ == "__main__":
    main()
