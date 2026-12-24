"""Evaluate calibration-locked capital, with the same response triples for paired contrasts."""
import json
import os
from pathlib import Path
import numpy as np

from av_data import digest, dump
from av_opt import ETA
from joint_votes import ORDER, Problem
from joint_votes_fit import inputs, tasks
from resource_opt import require


def locked():
    book = json.loads(Path("joint-votes-freeze.json").read_bytes())
    require(book["order"] == list(ORDER) and all(digest(k) == v for k, v in book["sources"].items()),
            "capital lock")
    return book


def summaries(law, moments):
    rows = {}
    for key, (block, risk, width) in tasks():
        row = rows[key] = law.contrast(moments[key], moments["L"])
        row["ce"] = float(-np.log(law.expected(moments[key]))/ETA)
        refs = {}
        if width == 8:
            refs["narrow"] = key[:-1]+"4"
        if block != "single":
            refs["single"] = key.replace(block, "single")
        if block == "joint":
            refs["split"] = key.replace("joint", "split")
        if risk == "robust":
            refs["independent"] = key.replace("robust", "independent")
        for tag, ref in refs.items():
            row["vs_"+tag] = law.contrast(moments[key], moments[ref])
    return dict(reference=float(-np.log(law.expected(moments["L"]))/ETA), models=rows)


def run(root):
    book = locked()
    panels = {}
    for stage in ("cal", "outer"):
        data = inputs(root, stage)
        bank = {}
        for name, (block, kind, width) in tasks():
            p = Problem(data, block != "single", width, kind == "robust")
            row = book["models"][name]
            bank[name] = p.moments(np.array(row["x"]))[0]
            if "L" in bank:
                require(np.array_equal(bank["L"], p.base), "reference")
            bank["L"] = p.base
        result = summaries(data["law"], bank)
        for key, r in result["models"].items():
            if stage == "cal":
                target = r["lower"] if "robust" in key else r["independent"]
                lock = book["models"][key]["pooled"]
                require(abs(target+np.log(lock["upper"])/ETA) < 1.e-9, "training optimum")
            print(stage, key, "%.9f" % r["lower"], "%.9f" % r["independent"],
                  "%.9f" % r["upper"], flush=True)
        panels[stage] = result
    return dict(panels=panels, sources={k: digest(k) for k in (
        "joint_votes_eval.py", "joint-votes-freeze.json", "audience-outer-bank.json",
        "audience-live.json", "audience_transport.py")})


if __name__ == "__main__":
    os.umask(0o077)
    dump(Path("joint-votes-results.json"), run(Path(os.environ["AV_CACHE"])))
