"""Audit the second holdout offline. Run from the experiment root with -m sequence.fresh_check.

All differences and strict wins use the round's reference against the row model.
Use --stdlib PATH to also reconstruct raw windows from the matching CPython tree.
"""
import argparse
import ast
import base64
import csv
from fractions import Fraction as Q
from hashlib import sha256
import io
import json
from pathlib import Path
import re
from statistics import median
import subprocess
import sys
import tempfile
import zlib

from sequence.fresh import D, NEW, MODULES
from sequence.mixture import dot, independent, nearest
from sequence.quote import NAMES
from sequence.transfer import MODES


TASKS = (
    ("transfer", "tune_hx", MODES, range(101, 172, 14), 2400),
    ("quote", "quote", NAMES, range(211, 282, 14), 2400),
    ("root", "implicit", ["explicit", "implicit"], range(919, 962, 14), 1200),
)
FILES = next(ast.literal_eval(n.value) for n in ast.parse((D/"byte.py").read_text()).body
             if isinstance(n, ast.Assign) and n.targets[0].id == "FILES")
PRIOR = " ".join(FILES + MODULES).split()
UNIFORM = [Q(1, 17)] * 17
# First transfer metadata record, before any scores. Includes names in file order.
MANIFEST = "e66e84bbd8753ed06679ff4f5122b0118dad2d77db237d593988f600a899858e"


def payload(task, args):
    """Regenerate the runner but never execute its embedded CUDA payload."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"fresh.py"
        subprocess.run([sys.executable, "-B", "-m", "sequence.fresh", path, task],
                       cwd=D.parent, check=True)
        tree = ast.parse(path.read_text())
    call = tree.body[-1].value
    assert call.func.id == "run" and len(call.args) == 4
    assert ast.literal_eval(call.args[2]) == FILES[:2] + NEW
    assert ast.literal_eval(call.args[3]) == args
    prior = [n for n in ast.walk(tree) if isinstance(n, ast.Assign)
             and getattr(n.targets[0], "id", None) == "old_files"]
    assert len(prior) == 1 and ast.literal_eval(prior[0].value) == PRIOR
    assert any(isinstance(n, ast.Assert) and ast.unparse(n.test) == "row not in old_bytes"
               for n in ast.walk(tree))
    return [sha256(zlib.decompress(base64.b64decode(ast.literal_eval(a.args[0].args[0])))).hexdigest()
            for a in call.args[:2]]


def windows(folder):
    """Stronger optional audit using actual source bytes, independent of the runner."""
    def read(name):
        path = folder/(name+".py")
        if not path.is_file():
            path = folder/name/"__init__.py"
        return path.read_bytes().replace(b"\r\n", b"\n")
    prior = b"".join(map(read, PRIOR))
    seen = set()
    out = []
    for k, group in enumerate(FILES[:2] + NEW):
        rows = []
        for name in group.split():
            raw = read(name)
            for offset in range(0, len(raw)-128, 128):
                item = raw[offset:offset+129]
                if k >= 2:
                    assert item not in prior, (name, offset)
                if item not in seen:
                    rows.append(item)
                    seen.add(item)
        out.append([len(rows), sha256(b"".join(rows)).hexdigest()])
    return out


def check(rows, job, data, modes, seeds, steps):
    assert len(data) == 19 and len({h for _, h in data}) == 19
    assert all(type(n) is int and 24 <= n <= 100000 and re.fullmatch("[0-9a-f]{64}", h)
               for n, h in data)
    assert job["steps"] == steps and job["width"] == 128 and job["parameters"] == 327936
    assert job["train_rows"] == data[0][0] == 12852 and job["dev_rows"] == data[1][0]//24*24 == 1200
    assert job["first_test_file_rows"] == data[2][0]//24*24
    grads = [r for r in rows if "checks" in r]
    assert sorted(g["mode"] for g in grads) == sorted(set(modes)-{"lif"})
    for g in grads:
        assert g["test"] == "gradient" and len(g["checks"]) == 11 and "seed" not in g
        for i, (a, b) in enumerate(g["checks"]):
            assert abs(a-b) <= Q("0.000003") + Q(".015")*abs(a)
            assert (a == b == 0) == (g["mode"] == "attention" and i == 10)
    fits = [r for r in rows if "seed" in r]
    expected = {(m, seed) for m in modes for seed in seeds}
    assert len(rows) == len(grads)+len(fits) and len(fits) == len(expected)
    runs = {(r["mode"], r["seed"]): r for r in fits}
    assert runs.keys() == expected  # No duplicate, missing or extra seed/model pair.
    for r in fits:
        curve, files = r["dev_bpb"], r["files"]
        assert len(curve) == 8 and len(files) == 17 and min(curve+files) > 0
        assert r["at"] in range(steps//8, steps+1, steps//8)
        assert curve[r["at"]//(steps//8)-1] == min(curve)
        assert abs(sum(files)/17-r["test_bpb"]) <= Q("0.00000011")
        assert 0 < r["ms"] < 1000000 and r["bytes"] > 0
        assert r["first_ms"] == -1 or 0 < r["first_ms"] <= r["ms"]
        if min(curve) != Q("2.12"):  # Printed precision cannot resolve an exact threshold tie.
            assert (min(curve) < Q("2.12")) == (r["first_ms"] > 0)
        if steps == 1200:
            swaps = r["switches"]
            assert len(swaps) == 2 and all(len(s) == 2 and min(s) > 0 for s in swaps)
            assert abs(swaps[0][0]-min(curve)) <= Q("0.0000001")
            assert abs(swaps[0][1]-r["test_bpb"]) <= Q("0.0000001")
    return {m: [runs[m, s] for s in seeds] for m in modes}


def summary(runs, ref, model, data, fresh):
    """File scores and paired differences are exact rationals of archived decimals."""
    blocks = [n//24 for n, _ in data[2:]]
    weights = [Q(n, sum(blocks)) for n in blocks]
    def avg(m):
        return [sum(col)/len(runs[m]) for col in zip(*(r["files"] for r in runs[m]), strict=True)]
    def wins(p):
        return sum(dot(p, a["files"]) < dot(p, b["files"])
                   for a, b in zip(runs[ref], runs[model], strict=True))
    scores = avg(model)
    gap = [a-b for a, b in zip(avg(ref), scores, strict=True)]
    diff = dot(UNIFORM, gap)
    values = [dot(UNIFORM, scores), dot(weights, scores), diff, dot(weights, gap)]
    fields = [f"{float(x):.9f}" for x in values]
    fields += [sum(d < 0 for d in gap), wins(UNIFORM), wins(weights)] if ref != model else [""]*3
    fields += [f'{float(median(r["ms"] for r in runs[model])):.4f}']
    if fresh:
        tv = ""
        if ref != model:
            v = gap if diff <= 0 else [-x for x in gap]
            radius = nearest(v, UNIFORM)
            independent(v, UNIFORM, radius)
            tv = "unattainable" if radius is None else f"{float(radius):.9f}"
        fields.append(tv)
    return fields


def report(stdlib=None):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    cols = "file_bpb byte_bpb ref_minus_file ref_minus_byte ref_file_wins ref_seed_wins ref_byte_seed_wins median_ms".split()
    writer.writerow(["run", "reference", "model", "seeds", "windows", *cols, "tv_tie",
                     *("old_"+c for c in cols), "changed_curves", "changed_points", "changed_steps"])
    assert len(set(NEW)) == len(NEW) == len(MODULES) == 17 and not set(NEW).intersection(PRIOR)
    corpus = json.loads((D/"corpus.json").read_text())
    assert list(corpus["modules"]) == MODULES
    old = corpus["128"][:2] + [e["digest"] for e in corpus["modules"].values()]
    assert sum(n//24*24 for n, _ in old[2:]) == 5832
    earlier = {h for _, h in old + corpus["128"]}
    data = windows(stdlib) if stdlib is not None else None
    for task, ref, modes, seeds, steps in TASKS:
        hashes = payload(task, [steps, len(seeds), 7, 7+len(modes)])
        def load(prefix):
            lines = (D/(prefix+task+".jsonl")).read_text().splitlines()
            meta, job, *rows = [json.loads(s, parse_float=Q) for s in lines]
            assert [meta["table"], meta["source"]] == hashes
            assert meta["python"] == corpus["python"]
            return meta, job, check(rows, job, meta["data"], modes, seeds, steps)
        base, old_job, prior = load("")
        new, job, runs = load("fresh_")
        assert base["data"] == old and new["data"][:2] == old[:2]
        assert new["test"] == NEW and new["older_files"] == len(PRIOR)
        packed = json.dumps([NEW, new["data"]], separators=(",", ":")).encode()
        assert sha256(packed).hexdigest() == MANIFEST
        assert not earlier.intersection(h for _, h in new["data"][2:])
        if data is None:
            data = new["data"]
        assert data == new["data"] and old_job["device"] == job["device"]
        count = sum(n//24*24 for n, _ in data[2:])
        assert count == 3672 and sum(n for n, _ in data[2:]) == 3838
        for model in modes:
            pairs = list(zip(prior[model], runs[model], strict=True))
            assert all(a["seed"] == b["seed"] and a["bytes"] == b["bytes"] for a, b in pairs)
            changed = [sum(x != y for x, y in zip(a["dev_bpb"], b["dev_bpb"], strict=True))
                       for a, b in pairs]
            writer.writerow([task, ref, model, len(seeds), count, *summary(runs, ref, model, data, True),
                             *summary(prior, ref, model, old, False), sum(n > 0 for n in changed),
                             sum(changed), sum(a["at"] != b["at"] for a, b in pairs)])
    return out.getvalue()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Checks require enabled assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--stdlib", type=Path, help="matching CPython Lib directory for full byte audit")
    args = parser.parse_args()
    text = report(args.stdlib)
    filename = D/"fresh.csv"
    if args.write:
        filename.write_text(text)
    assert filename.read_text() == text and len(text.splitlines()) == 17
    print("Verified 92 paired replays, 165 directional checks (one inactive), 13 TV radii via LP.")
    print("Reconstructed all source windows." if args.stdlib else
          "Checked window manifests across runs. Use --stdlib for raw byte verification.")
