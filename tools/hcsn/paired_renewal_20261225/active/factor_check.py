"""Recreate initialization, sampling, metrics, first step and checkpoint predictions."""

import json
import sys
from pathlib import Path
from statistics import fmean, median

import numpy as np
import torch

from byte_net import raw, split
from check_training import verify
from cuda_learn import CURVE_HASH, TEXT, digest, initialize
from factor_src import source
from factorial_gpu import ARMS, CONTROL, MAIN, SEEDS


def check(meta):
    if (
        meta["controls"] != CONTROL
        or meta["original"] != MAIN
        or digest(source().encode()) != CONTROL
    ):
        raise ValueError("control source")
    panel = {}
    entries = {}
    schedule = []
    if len(meta["runs"]) != 24:
        raise ValueError("size")
    for r in meta["runs"]:
        key = r["step"], r["arm"]
        if key in entries:
            raise ValueError("duplicate")
        entries[key] = r
    for step, seed in enumerate([SEEDS[0], *SEEDS, SEEDS[0]]):
        idx = max(0, step - 1) % 4
        w, loc = initialize(seed)
        for k in ARMS[idx:] + ARMS[:idx]:
            r = entries[step, k]
            schedule.append([step, k, seed])
            if (
                r["seed"] != seed
                or r["start"] != digest(w.tobytes())
                or r["index"] != digest(loc.tobytes())
            ):
                raise ValueError("sampling")
            device = r["device"]
            if (
                device["arch"] != 89
                or device["table"] != CURVE_HASH
                or device["text"] != TEXT
                or device["source"] != (MAIN if k == "hybrid" else CONTROL)
            ):
                raise ValueError("binding")
            if (
                set(device) != set(entries[0, k]["device"])
                or device != entries[0, k]["device"]
            ):
                raise ValueError("device")
            if [z[0] for z in r["history"]] != list(range(50, 301, 50)) or min(
                r["history"], key=lambda a: a[1]
            )[:2] != [r["at"], r["val"]]:
                raise ValueError("selection")
            if (
                not r["fit_call"]
                >= r["total"]
                >= r["history"][-1][2]
                >= r["evaluation"]
                > 0
            ):
                raise ValueError("time")
            if 0 < step <= 4:
                panel[seed, k] = r
    if meta["schedule"] != schedule:
        raise ValueError("order")
    res = {"arms": {}, "effects": {}}
    for k in ARMS:
        rows = [panel[s, k] for s in SEEDS]
        info = {
            t: fmean(r[t] for r in rows)
            for t in [
                "val",
                "test",
                "total",
                "fit_call",
                "evaluation",
                "init",
                "step1",
                "replay",
            ]
        }
        info["times"] = [r["total"] for r in rows]
        info["hit"] = fmean(r["correct"][1] / 32768 for r in rows)
        info["median"] = median(info["times"])
        info["test_repeat_delta"] = entries[5, k]["test"] - entries[1, k]["test"]
        info["warmup"] = entries[0, k]["fit_call"]
        res["arms"][k] = info
    for a, b in [
        ("hybrid", "sighybrid"),
        ("cross", "sigcross"),
        ("hybrid", "cross"),
        ("sighybrid", "sigcross"),
    ]:
        diff = [panel[s, a]["test"] - panel[s, b]["test"] for s in SEEDS]
        res["effects"][a + "-" + b] = dict(
            delta=diff, mean=fmean(diff), wins=sum(x < 0 for x in diff)
        )
    return res


def run(path, archive):
    torch.set_num_threads(1)
    splits = split(raw(path), "cpu")
    with np.load(archive, allow_pickle=False) as a:
        meta = json.loads(a["meta"].tobytes())
        meta["archive_sha256"] = digest(Path(archive).read_bytes())
        meta["summary"] = check(meta)
        meta["cpu"] = {}
        for k in ARMS:
            row = next(r for r in meta["runs"] if r["step"] == 1 and r["arm"] == k)
            data = {
                n.removeprefix(k + "_"): a[n] for n in a.files if n.startswith(k + "_")
            }
            meta["cpu"][k] = verify(row, data, *splits, k)
        meta["pass"] = all(q["pass"] for q in meta["cpu"].values())
        return meta


if __name__ == "__main__":
    record = run(*sys.argv[1:])
    print(json.dumps(record, allow_nan=False, indent=1))
