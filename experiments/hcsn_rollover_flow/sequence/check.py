"""Rebuild the CUDA payloads, check recorded paired runs and regenerate their summary."""
from pathlib import Path
from statistics import mean, stdev, median
from hashlib import sha256
import ast
import base64
import csv
import io
import json
import math
import subprocess
import sys
import tempfile
import zlib

from flow.kernel import LOOK

D = Path(__file__).resolve().parent
MODES = "hx leak lif no_call no_risk attn delay".split()
PAIRS = "relative hx_attn leak_attn risk_bank small_risk matched_bank attn_hx attn_leak".split()


TUNED = "tune_hx tune_small tune_leak tune_nocall tune_norisk tune_tanh".split()


def control(path, cmd):
    # Inspect emitted literal without evaluating the runner.
    subprocess.run([sys.executable, "-B", "-m", "sequence.cuda_run", path, *cmd],
                   cwd=D.parent, check=True)
    node = ast.parse(path.read_text()).body[-1].value
    assert node.func.id == "run"
    source = node.args[1].args[0].args[0]
    return sha256(zlib.decompress(base64.b64decode(ast.literal_eval(source)))).hexdigest()


def read(task, modes, cmd, data):
    rows = [json.loads(t) for t in (D / (task+".jsonl")).read_text().splitlines()]
    meta, job = rows[:2]
    with tempfile.TemporaryDirectory() as tmp:
        assert control(Path(tmp)/"test.py", cmd) == meta["source"]
    assert meta["table"] == sha256(LOOK.astype("<f4").tobytes()).hexdigest()
    assert meta["data"] == data
    assert job["steps"] == 1600 and job["width"] == 128
    assert [job[x+"_rows"] for x in ("train", "dev", "test")] == [12852, 1200, 2544]
    assert job["parameters"] == (131072 if task == "main" else 327936 if task == "tune" else 327680)
    grads = [r for r in rows[2:] if "test" in r]
    assert sorted(r["mode"] for r in grads) == sorted(set(modes) - {"lif"})
    for r in grads:
        assert len(r["checks"]) == math.ceil(job["parameters"] / 32768)
        for a,b in r["checks"]:
            assert abs(a-b) <= (1e-6+.01*abs(a) if task == "main" else 3e-6+.015*abs(a))
    runs = [r for r in rows[2:] if "seed" in r]
    assert len(runs)+len(grads)+2 == len(rows)
    assert len(runs) == len(modes)*5
    assert {r["mode"] for r in runs} == set(modes)
    for r in runs:
        assert len(r["dev_bpb"]) == 4
        assert min(r["dev_bpb"]) == r["dev_bpb"][r["at"]//400-1]
        assert r["at"] in (400,800,1200,1600) and 0 < r["ms"] < 1e6
        assert math.isfinite(r["test_bpb"]) and r["test_bpb"] > 0
    return {m: sorted((r for r in runs if r["mode"]==m),key=lambda r:r["seed"]) for m in modes}


def summarize():
    data = json.loads((D/"main.jsonl").read_text().splitlines()[0])["data"]
    out = io.StringIO()
    wr = csv.writer(out, lineterminator="\n")
    wr.writerow(["group","model","test_bpb_mean","bpb_sd","dev_bpb_mean",
                 "ms_median","tokens_s","tensor_MiB","wins_vs_hx","count"])
    total = 0
    for task, modes, cmd in (("main",MODES,[]),("deep",MODES,["blocks"]),
                             ("controls",PAIRS,["controls"]), ("tune",TUNED,["tune"])):
        results = read(task,modes,cmd,data)
        if "hx" in results:
            hx = results["hx"]
        for m,a in results.items():
            assert [r["seed"] for r in a] == [17,31,45,59,73]
            losses = [r["test_bpb"] for r in a]
            ms = median(r["ms"] for r in a)
            assert len(set(r["bytes"] for r in a)) == 1
            wr.writerow([task,m,round(mean(losses),6),round(stdev(losses),6),
                         round(mean(min(r["dev_bpb"]) for r in a),6),round(ms,3),
                         round(1600*24*128*1000/ms),round(a[0]["bytes"]/2**20,2),
                         sum(l < r["test_bpb"] for l,r in zip(losses,hx)),len(a)])
            total += len(a)
    assert total == 140
    return out.getvalue()


if __name__=="__main__":
    out = summarize()
    if "--print" in sys.argv:
        print(out, end="")
    else:
        assert (D / "summary.csv").read_text() == out
        print("Verified four CUDA source hashes, 230 gradient checks and 140 paired training runs.")
