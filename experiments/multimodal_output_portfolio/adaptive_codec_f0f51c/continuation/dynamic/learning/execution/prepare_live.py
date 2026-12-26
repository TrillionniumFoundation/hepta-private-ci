"""Package only the shared decoder, training means and codebooks for each installed model."""

import argparse
import json
import os
from pathlib import Path

import empirical as e
import numpy as np
import select_portfolio as select
import torch
from train_coverage import frozen_context
from train_rate import open_tables

import schedule6

HERE = Path(__file__).resolve().parent
LOCK = HERE / "decoders_v1.json"
KEYS = tuple(f"{seed}{arm}" for seed in (17, 71, 131) for arm in ("HP", "HS", "FP"))


def sources():
    return {
        p.name: e.digest(p) for p in [Path(__file__), select.LOCK, schedule6.NATIVE]
    }


def bundle(repo, root, books, folder, destination):
    _, parent, const, _, meta, _ = frozen_context(repo, root)
    _, plans = open_tables(books)
    models = select.verified()["models"]
    headers = json.loads(schedule6.NATIVE.read_text())["verified"]["headers"]
    dest = destination / "decoders"
    dest.mkdir()
    results = {}
    for k in KEYS:
        seed = int(k[:-2])
        model, fit = select.get_model(seed, k[-2:], parent, meta, root, folder)
        if fit != models[k]["fit"]:
            raise ValueError("fit differs")
        path = dest / (k + ".npz")
        arrays = {"default": const.template, "fixed": plans["P", 384].fixed}
        for tag in "PG":
            for name in ("basis", "index", "widths", "clip"):
                arrays[tag + "_" + name] = getattr(plans[tag, 384], name)
        for key, weights in model.state_dict().items():
            if not key.startswith("encode."):
                arrays["w_" + key] = weights.detach().numpy()
        with path.open("xb") as f:
            np.savez(f, **arrays)
        results[k] = {
            "decoder": e.digest(path),
            "size": path.stat().st_size,
            "model": models[k]["model"],
            "table": headers[k],
        }
    return {"sources": sources(), "installed": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for label in ("repo", "root", "books", "folder", "destination"):
        parser.add_argument(label, type=Path)
    torch.set_num_threads(1)
    os.umask(0o077)
    out = bundle(**vars(parser.parse_args()))
    with LOCK.open("x") as f:
        print(json.dumps(out, sort_keys=True, indent=2), file=f)
    print(len(out["installed"]))
