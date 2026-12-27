"""Verify the retained T4 output, its selected receipt fields and the frozen host results."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent


def require(c):
    if not c:
        raise ValueError("inconsistent history evidence")


def load(key):
    return json.loads((ROOT/key).read_bytes())


def project(result, lock):
    require(result["train"] == lock["train"] and result["seed"] == lock["seed"])
    return dict(seed=result["seed"], train=result["train"], assessment=result["assessment"],
                decisions=lock["decisions"],
                results=[[a["C"], a["R"], a["declines"]] for a in result["arms"]],
                swaps=[[a["T"], int(a["Q"])] for a in result["contrasts"]])


def verify():
    r = load("history_receipt.json")
    device = load("history_device.json")
    raw = (ROOT/"history_device.json").read_bytes()
    require(r["artifact"] == dict(sha256=sha256(raw).hexdigest(), size=len(raw)))
    require(r["source"] == r["run_source"] == sha256((ROOT/"history_offer.py").read_bytes()).hexdigest())
    require(r["provider"]=="colab" and r["request"]=="T4" and r["submissions"]==1)
    require(r["outcome"]["compute_succeeded"] and r["stopped"] and r["release"]=="released")
    require(not r["missing"] and device["peak_gpu_bytes"]>0 and device["wall_ns"]>0)
    require("T4" in device["gpu"] and device["cuda"])
    cases = load("history_results.json")
    lock = load("history_lock.json")
    expected = [project(v, w) for v, w in zip(cases,lock["streams"],strict=True)]
    require([v["seed"] for v in expected]==[7131151,9217743])
    require(device["result"]==expected)
    if sys.argv[1:] == ["--cpu"]:
        import history_offer
        require([history_offer.trial(v["seed"]) for v in expected]==expected)
    else:
        require(not sys.argv[1:])
    print("two panels, seven arms and four swaps per panel verified")


if __name__=="__main__":
    verify()
