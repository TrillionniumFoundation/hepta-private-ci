"""Execute new policies on paid chunks with real debits and independent early deliveries."""
import json
import os
from pathlib import Path
import sys
import time

import numpy as np
import torch
from av_data import digest, dump, weights
from av_opt import ETA
from condition import tasks
from condition_eval import load
from dates_eval import PANELS
from debit import UNIT
from joint_dates_check import replay, scores
from joint_dates_live import Stream
from native_debit import bind, ELF
from novel_eval import scenario
from resource_opt import aggregate, require


def run(root, image):
    frozen = json.loads(Path("condition-freeze.json").read_bytes())
    ref = json.loads(Path("condition-results.json").read_bytes())
    info = json.loads(Path("novel-panel.json").read_bytes())
    path = root/"condition"/"offline.dat"
    require(digest(path) == ref["trace"] and digest("condition-freeze.json") == ref["training"]
            and all(digest(k) == v for k, v in frozen["sources"].items()), "record")
    traces = np.fromfile(path, dtype="<u4").reshape(-1, 4, 5)
    debit = bind(image)
    calls = 0

    def counted(*args):
        nonlocal calls
        calls += 1
        return debit(*args)

    stream = Stream(root, counted)
    scale = np.array(stream.meta["scale"])
    offset, panels, spot = 0, {}, []
    for panel in PANELS:
        people, x, y = scenario(root, panel, info)
        spot.append(x[:1].copy())
        group = ref["groups"][panel]
        n = len(x)
        w = weights(people)
        summary = {}
        for key, spec in tasks():
            net = load(root, frozen, key, spec, scale)
            expected = traces[offset:offset+n]
            offset += n
            started = time.perf_counter()
            long = [replay(stream, net, x[i:i+96], 3) for i in range(0, n, 96)]
            spent = time.perf_counter()-started
            out, receipts = [np.concatenate(z) for z in zip(*long)]
            for end in range(3):
                for i in range(0, n, 80):
                    early, trace = replay(stream, net, x[i:i+80], end)
                    require(np.array_equal(trace, receipts[i:i+80, :end+1]) and
                            abs(early-out[i:i+80, :end+1]).max() < 1.e-10, "early stop")
            delta = abs(receipts[:, :, :4].astype(np.int64)-expected[:, :, :4])
            require(np.all(delta[:, 0] == 0), "initial reservation")
            if group["subset"] == "script":
                require(not receipts[:, :, 0].any(), "support")
            netval = scores(out, receipts, y, scale)
            ce = aggregate(netval.ravel(), np.repeat(w/4., 4), ETA)[0]
            stage = [aggregate(z, w, ETA)[0] for z in netval.T]
            other = group["models"][key]
            summary[key] = dict(ce=ce, seconds=spent, stages=stage, delta=ce-other["ce"],
                                moved=int((delta > 0).any((1, 2)).sum()), units=int(delta.max()),
                                max_stage=float(abs(np.array(stage)-other["stages"]).max()))
        panels[panel] = summary
        print(panel, max(abs(v["delta"]) for v in summary.values()), flush=True)
    require(len(traces) == offset and calls == 40*offset, "all debits")
    mix = np.concatenate(spot)
    extra = 0
    for key, spec in tasks():
        net = load(root, frozen, key, spec, scale)
        values, trace = replay(stream, net, mix, 3)
        for i in range(len(mix)):
            one, log = replay(stream, net, mix[i:i+1], 3)
            require(abs(values[i]-one[0]).max() < 1.e-10 and np.array_equal(trace[i], log[0]),
                    "mixed support")
            extra += 2
    require(calls == 40*offset+16*extra, "calls")
    return dict(panels=panels, rows=offset, stops=4*offset, extra=extra, calls=calls, elf=ELF,
                sources={k: digest(k) for k in ("condition-results.json", "condition_live.py",
                                                 "joint_dates_check.py", "joint_dates_live.py",
                                                 "condition_eval.py")})


if __name__ == "__main__":
    result = run(Path(os.environ["AV_CACHE"]), Path(sys.argv[1]))
    dump(Path("condition-live.json"), result)
    print({k: v for k, v in result.items() if k not in ("panels", "sources")})
