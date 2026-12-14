#!/bin/sh
set -eu
cd "$(dirname "$0")"
for python in python3.12 python3.11 python3; do
    if command -v "$python" >/dev/null 2>&1; then
        exec "$python" install.py "$@"
    fi
done
echo "Instale Python 3.11 ou 3.12 de 64 bits."
exit 1
