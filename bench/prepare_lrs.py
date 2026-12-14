"""Extract only visual frames and references from the research mirror, with fixed splits."""

import argparse
import json
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from engine.assets import digest


def prepare(source, root, split):
    column, first, count, sha = {
        "dev": (
            0,
            0,
            6,
            "83ed27da72318d23ac316fcbbdb7834818fe90e095cce036b5c69d3d5a0e71cb",
        ),
        "test": (
            1,
            661,
            100,
            "61f3e122b33e849d82ecd30ba5fb0f5e358c3c575a5ae70d2f8bdb6a34f0b19e",
        ),
        "holdout": (
            1,
            761,
            200,
            "61f3e122b33e849d82ecd30ba5fb0f5e358c3c575a5ae70d2f8bdb6a34f0b19e",
        ),
    }[split]
    if digest(source) != sha:
        raise ValueError(
            f"Verifique a parte {column} do Parquet de referência e a versão."
        )
    root.mkdir(parents=True, exist_ok=True)
    rows = []
    for batch in pq.ParquetFile(source).iter_batches(
        24, columns=["idx", "video", "label"]
    ):
        for i in range(len(batch)):
            idx = batch.column("idx")[i].as_py()
            if not first <= idx < first + count:
                continue
            a = (
                batch.column("video")[i]
                .values.flatten()
                .flatten()
                .to_numpy()
                .reshape(-1, 96, 96)
            )
            name = f"{split}{idx - first}.npy"
            np.save(root / name, a)
            rows.append(
                dict(
                    path=name,
                    reference=batch.column("label")[i].as_py().strip(),
                    language="en",
                    idx=idx,
                    split=split,
                )
            )
        if len(rows) == count:
            break
    assert len(rows) == count and len({r["idx"] for r in rows}) == count
    (root / (split + ".json")).write_text(json.dumps(rows), encoding="utf-8")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("--split", choices=["dev", "test", "holdout"], default="test")
    a = p.parse_args()
    prepare(a.source, a.root, a.split)
