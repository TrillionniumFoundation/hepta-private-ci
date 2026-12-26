"""Training moments for a root where the unconstrained optimum uses three tickets."""

import argparse
import json
import os
from pathlib import Path

import allocation as a
import empirical as e
import material_dynamic as md
import numpy as np
import select_portfolio as sel
import torch
from build_inputs import labels
from train_coverage import frozen_context
from train_rate import open_tables

HERE = Path(__file__).resolve().parent
LOCK = HERE / "witness_v1.json"


def build(repo, root, books, folder):
    _, parent, const, raw, meta, law = frozen_context(repo, root)
    _, plans = open_tables(books)
    views = md.captures(raw, const, plans)
    m, fit = sel.get_model(17, "HS", parent, meta, root, folder)
    data, stamps = sel.material(
        "train", raw, const, plans, views, labels(raw), m, 17, "HS"
    )
    m = np.stack([np.exp(-4 * e.rewards(data[k])[1]) for k in a.MODES], 1)
    cells = a.Cells.from_law(law)
    g = 1
    rows = cells.root == g
    q = (
        (cells.mix[rows].T @ m[rows].reshape(rows.sum(), -1)) / cells.mass[g, :, None]
    ).reshape(4, *a.SHAPE)
    return {
        "source": e.digest(Path(__file__)),
        "record": fit["record"],
        "stamps": stamps,
        "model": "17HS",
        "root": g,
        "shape": list(q.shape),
        "table": e.compress(q),
        "mass": cells.mass[g].tolist(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for k in ("repo", "root", "books", "folder"):
        parser.add_argument(k, type=Path)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    os.umask(0o077)
    r = build(**vars(parser.parse_args()))
    with LOCK.open("x") as f:
        print(json.dumps(r, allow_nan=False, sort_keys=True, indent=2), file=f)
    print(r["shape"], r["table"]["sha256"])
