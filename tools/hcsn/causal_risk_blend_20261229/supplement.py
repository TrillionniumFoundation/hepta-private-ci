"""Only two missing historical parent trajectories and the missing short-panel four-mode trace."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
sys.dont_write_bytecode = True
import numpy as np

ROOT = Path(__file__).resolve().parent
PREV = ROOT.with_name("causal_history_20261229")
GUARD = ROOT.with_name("causal_guard_20261229")
sys.path.insert(0, str(PREV))
import history as hist
from history import need, read, sha, RISK, STEM, WIDTH

sys.path[:0] = [str(STEM), str(RISK), str(GUARD)]
PINS = {PREV/"history.py":"a26d852e3f1372e13162d6f0a812960aa486570d1180cd89ac8f1743776f7d17",
        RISK/"policy.py":"91b1fe5bebb18408c0eb9ee2bd18f3a68b042856f2aacb3d772ea079c1b084ea",
        GUARD/"guard.py":"44a6d984fe2dee1e81dfaa630deb53d3dfae91366a0e79abdbb67719c3874122",
        GUARD/"verify_native.py":"edd0b4ca227c8951df6fd24d3d57abf37c682f2443b8cc1fe77f6faff2a53a32"}
for path, pin in PINS.items():
    read(path, pin)
import guard
import policy
import native
from stem import Stem


def sources():
    data, doc = hist.assemble()
    need(bytes.fromhex((PREV/"history.hex").read_text()) == data, "parent fixture")
    records = {("short" if p=="transfer" else "long", sz):(c, spans, y, x)
               for p, sz, c, spans, y, x in guard.decode(data)}
    short = json.loads((STEM/"reserve.json").read_bytes())
    keys = {e[1] for r in short+json.loads((STEM/"panel.json").read_bytes()) for e in r["events"]}
    long = [r for r in json.loads((RISK/"public_panel.json").read_bytes()) if keys.isdisjoint(r["run_ids"])]
    rows = {"short":[[x[2] for x in r["events"]] for r in short], "long":[r["y"] for r in long]}
    for tag, started in [("short",4), ("long",8)]:
        y = [bit for row in rows[tag] for bit in row[started:]]
        rec = records[(tag,"0.1B")]
        need(y == rec[2].tolist() and [len(r)-started for r in rows[tag]]
             == [length for group,length in rec[1]], "timeline")
    return records, rows, doc


def timeline(rows, warm):
    failure = np.zeros((len(rows), max(map(len,rows))-1), np.int32)
    valid = np.zeros_like(failure, dtype=bool)
    for i, row in enumerate(rows):
        n = len(row)-1
        failure[i,:n] = 1-np.array(row[:-1])
        valid[i,:n] = True
    score = valid.copy()
    score[:,:warm-1] = False
    return failure, valid, score


def run(tag):
    records, rows, doc = sources()
    short = tag == "four"
    obs, valid, score = timeline(rows["short" if short else "long"], 4 if short else 8)
    summary = dict(name=tag, release=hist.RELEASE, fixture=doc["data_sha256"], cpu_only=True,
                   backprop_steps=0, optimizer_steps=0, threads=1, inputs=int(valid.sum()),
                   padding=int((~valid).sum()), targets=int(score.sum()), python=sys.version.split()[0],
                   numpy=np.__version__, role="new replay of missing predictions only")
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        op = native.Native(tmp)
        start = time.monotonic()
        if short:
            risk, _, info = policy.native_filter(obs, op)
            success = 1.-risk[score]
            summary["filter"] = info
            summary["max_error_from_unquantized_filter"] = float(abs(risk-policy.oracle(obs)).max())
            raw = success.astype("<f8").tobytes()
        else:
            path = STEM/"results"/tag/"weights.npz"
            model = Stem.load(path)
            expected = json.loads((path.parent/"manifest.json").read_bytes())
            need(model.preset == tag and model.materialize() == expected, "physical identity")
            summary.update(weights=expected["weights"], full_f32=expected["sha256"],
                           blob=sha(path.read_bytes()), input_shape=list(obs.shape))
            event = np.zeros((*obs.shape,32),np.float32)
            event[:,:,0] = np.where(valid,1-2*obs,0)
            hidden,_ = model.run(event,native=op)
            success = model.predict(hidden)[:,:,2,0][score]
            raw = success.astype("<f4").tobytes()
            need(op.report["pairs"] == obs.size*model.layers*model.d, "physical states")
        need(np.all((0 <= success) & (success <= 1)), "score domain")
        summary.update(native=op.report, seconds=time.monotonic()-start, raw_sha256=sha(raw))
    return raw, summary


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("tag", choices=["four", "0.5B", "1B"])
    p.add_argument("--new", type=Path, required=True)
    a = p.parse_args()
    a.new.mkdir(exist_ok=True, mode=0o700)
    dest = a.new/(a.tag+".hex")
    note = a.new/(a.tag+".json")
    need(not dest.exists() and not note.exists(), "new output required")
    data, meta = run(a.tag)
    with dest.open("x") as f:
        print(data.hex(), file=f)
    with note.open("x") as f:
        print(json.dumps(meta, indent=2, allow_nan=False), file=f)
    print(meta)
