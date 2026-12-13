"""Convert the numeric V10 archive to arrays without individual records.

python pack.py /path/to/CellR10/recursion/next
"""
from collections import Counter
from pathlib import Path
import csv
import gzip
import hashlib
import json
import sys

import numpy as np


def load(folder):
    hashes = {}

    def rows(name):
        path = folder / name
        hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        stream = gzip.open if name.endswith(".gz") else open
        with stream(path, "rt", encoding="utf-8-sig") as fp:
            return list(csv.DictReader(fp))

    bank = np.full((20, 256, 16), np.nan)
    for r in rows("bank.csv.gz"):
        bank[int(r["half"]), :, int(r["local"])] = [float(r[str(i)]) for i in range(256)]
    assert np.isfinite(bank).all()
    held = rows("held.csv.gz")
    assert len(held) == 4 * 137
    pay = np.array([[int(r[f"a{i}"]) for i in [71, 70, 50, 49, 53, 69]] for r in held])
    denom = np.array([int(r["n_audit"]) for r in held])
    assert np.all(denom > 0) and np.all((pay >= 0) & (pay <= denom[:, None]))
    groups = [(r["panel"], r["cluster"]) for r in held]
    counts = Counter(groups)
    names = ["time", "sim"]
    # Every project has exactly four replicates, weighted equally within each cluster.
    assert all([int(r["rep"]) for r in held[i:i+4]] == list(range(4)) and
               len({r["project"] for r in held[i:i+4]}) == 1 for i in range(0, len(held), 4))
    assert [len({k for k in counts if k[0] == n}) for n in names] == [16, 12]
    numer = np.array([names.index(k[0]) for k in groups])
    weight = np.array([counts[k] * [16, 12][names.index(k[0])] for k in groups])
    action = np.full((3, 256, len(held)), 255, np.uint8)
    for r in rows("actions.csv.gz"):
        action[int(r["gen"]) - 8, int(r["worker"])] = [int(r[str(i)]) for i in range(len(held))]
    assert (action < 6).all()
    modes = ["self", "frozen", "swap_top", "swap_judge", "swap_both"]
    trace = np.full((5, 10, 64, 10), -1, np.int16)
    for r in rows("paths.csv.gz"):
        if r["method"] in modes:
            trace[modes.index(r["method"]), int(r["gen"])-1, int(r["path"])] = [
                int(r[f"{key}{i}"]) for key in ["writer", "nominee"] for i in range(4)
            ] + [int(r[k]) for k in ["worker", "writer"]]
    assert (trace >= 0).all()
    ref = np.full((5, 3, 2), np.nan)
    for r in rows("summary.csv"):
        if r["method"] in modes:
            ref[modes.index(r["method"]), int(r["generation"])-8, names.index(r["panel"])] = float(r["macro"])
    assert np.isfinite(ref).all()
    codes = (71, 70, 50, 49, 53, 69)
    history = rows("../history.csv.gz") + rows("../holdout.csv.gz")
    assert len(history) == 364*4
    prior = np.array([[int(r[k]) for k in ["n_gate","n_audit",*[f"g{i}" for i in codes],
                     *[f"a{i}" for i in codes]]] for r in history])
    gate = np.array([[int(r[k]) for k in ["n_gate",*[f"g{i}" for i in codes]]] for r in held])
    np.savez_compressed("v10_inputs.npz", bank=bank, pay=pay, denom=denom, panel=numer,
                        prior=prior, gate=gate,
                        weight=weight, action=action, trace=trace, reference=ref)
    hashes["v10_inputs.npz"] = hashlib.sha256(Path("v10_inputs.npz").read_bytes()).hexdigest()
    Path("sources.json").write_text(json.dumps(hashes, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    load(Path(sys.argv[1]))
