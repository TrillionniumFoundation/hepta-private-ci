"""Read compact paired traces. Requires only Python, NumPy and SciPy."""
import argparse
import base64
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

ROOT = Path(__file__).resolve().parent


def digest(values):
    h = hashlib.sha256()
    for x in values:
        h.update(np.ascontiguousarray(x).tobytes())
    return h.hexdigest()


def archive(path):
    with np.load(path, allow_pickle=False) as data:
        return digest([data[f"{name}_{m}"] for name in ("input", "target") for m in range(4)]
                      + [data["factor_id"]])


def verify(result, expected_sha, source):
    data = result.read_bytes()
    assert hashlib.sha256(data).hexdigest() == expected_sha, result
    rows = json.loads(data)
    assert len(rows["runs"]) == 6
    if source:
        for split in ["train", "select", "test", "ood"]:
            assert archive(source/f"data_{split}.npz") == rows["inputs"][split], split
    return rows


def errors(row):
    n = row["n"]
    raw = np.unpackbits(np.frombuffer(base64.b64decode(row["errors"], validate=True), np.uint8))
    assert len(raw) == n == row["joint"]+raw.sum()
    assert all(row["joint"] <= num <= n for num in row["correct"])
    assert 0 <= row["ce"] <= row["utility"]+1e-12 <= 1.00001
    if row["head_roundtrip"] == [64]*4:
        assert all(num == row["semantic"] == row["joint"] for num in row["correct"])
    return raw.astype(bool)


def summarize(result):
    runs = result["runs"]
    out = dict()
    assert [(r['seed'], r['mode']) for r in runs] == [
        (i, m) for i in (11, 23, 37) for m in ("ordinary", "hepta")]
    assert len({r["parameters"] for r in runs}) == 1
    for r in runs:
        assert r["warm"] != r["final"] and min(r["moves"].values()) > 0
    assert all(a["warm"] == b["warm"] for a, b in zip(runs[::2], runs[1::2]))
    for split in runs[0]["trained"]:
        paired = []
        for a, b in zip(runs[::2], runs[1::2]):
            stat, ordinary, hepta = (a["static"][split], a["trained"][split], b["trained"][split])
            err, eo, eh = map(errors, (stat, ordinary, hepta))
            win, loss = int((eo & ~eh).sum()), int((eh & ~eo).sum())
            paired.append(dict(seed=a["seed"], joint_static_ordinary_hepta=[
                stat["joint"], ordinary["joint"], hepta["joint"]],
                hepta_win=win, hepta_loss=loss, hepta_vs_static_net=int(err.sum())-int(eh.sum()),
                p=float(binomtest(win, win+loss).pvalue) if win+loss else 1.))
        out[split] = {"paired": paired,
                      "mean": {kind: {k: float(np.mean([r[tag][split][k] for r in subset]))
                                      for k in ("joint", "ce", "utility", "posterior_ce")}
                               for kind, tag, subset in (("static", "static", runs[::2]),
                                                         ("ordinary", "trained", runs[::2]),
                                                         ("hepta", "trained", runs[1::2]))}}
    return out


def check(base, replay):
    for k in ("train", "select"):
        assert base["inputs"][k] == replay["inputs"][k]
    seeds = (11, 23, 37)
    kinds = ("static", "hepta", "ordinary", "hepta_drop", "ordinary_drop")
    runs = {(r["seed"], r["mode"]+("_drop" if not r["risk"] and r["mode"]!="static" else "")): r
            for r in replay["runs"]}
    assert len(runs)==len(replay["runs"])==len(kinds)*len(seeds)
    for b in base["runs"]:
        assert b["warm"] == runs[b["seed"], "static"]["sha256"]
        assert b["final"] == runs[b["seed"], b["mode"]]["sha256"]
    costs = {k: 0 if k=="static" else 2544 for k in kinds}
    out = {}
    for split in ("confirm", "confirm_ood"):
        out[split] = {}
        for mode in kinds:
            out[split][mode] = {}
            for rule in ("fixed", "dynamic", "full"):
                rows = [runs[seed, mode][split][rule] for seed in seeds]
                for seed, row in zip(seeds, rows):
                    _, order, level = runs[seed, mode]["selected"][rule]
                    assert len(set(order)) == len(order)
                    if rule == "dynamic":
                        assert len(order) == 4 and 0 < level < 1
                    else:
                        assert level is None and row["calls"] == 1
                    assert row["ce"] <= row["utility"]-row["mean_mac"]*replay["price"]+1.e-10
                    operations = (row["mean_mac"] - row["calls"]*costs[mode])*4096
                    assert operations % 64 == 0 and 0 <= operations <= 64*208*4096
                out[split][mode][rule] = {k:sum(r[k] for r in rows)/len(rows) for k in rows[0]}
    return out



def program(script, stop=False):
    if script == "train.py":
        return (ROOT/script).read_bytes()
    command = [sys.executable, str(ROOT/script)]
    if stop:
        command += ["--stop"]
    return subprocess.check_output(command)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    manifest = json.loads((ROOT/"runs.json").read_bytes())
    report = {}
    for name, prefix, programs in (("raw", "", ("train.py", "bundle.py")),
                                   ("positive", "positive_", ("repair.py", "repair.py"))):
        pair = []
        for stop, script in enumerate(programs):
            filename = prefix + ("stopping_result.json" if stop else "result.json")
            info = manifest[filename]
            code = program(script, script=="repair.py" and stop)
            assert hashlib.sha256(code).hexdigest() == info["source_sha256"]
            data = verify(ROOT/filename, info["result_sha256"], args.archive) if not stop else None
            if stop:
                payload = (ROOT/filename).read_bytes()
                assert hashlib.sha256(payload).hexdigest() == info["result_sha256"]
                data = json.loads(payload)
            pair.append(data)
        report[name] = dict(joint=summarize(pair[0]), stopping=check(*pair))
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
