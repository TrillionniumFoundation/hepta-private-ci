"""Compare real causal execution against floating paths and independent stopping requests."""
import json
import os
from pathlib import Path
import sys
import time
import numpy as np
import torch

from av_data import digest, dump, weights, CUTS
from av_opt import ETA
from dates_data import TIMES
from dates_eval import PANELS
from dates_opt import FEES
from debit import UNIT, PRICES
from joint_dates import evaluate, tasks
from joint_dates_data import normalized
from joint_dates_live import Stream
from native_debit import bind, ELF
from novel_eval import scenario
from resource_opt import require, aggregate


def replay(stream, net, raw, end):
    reads = 0
    last = 0

    def get(l, r):
        nonlocal reads, last
        require(l == last and r == TIMES[reads] and reads <= end, "future access")
        last, reads = r, reads+1
        return raw[:, l:r]

    result = stream.run(net, get, lambda k: k == end)
    require(reads == end+1 and last == TIMES[end], "chunk count")
    return result


def scores(out, taken, target, scale):
    units = taken[:, :, :4].astype(np.int64)
    balance = 16*UNIT - (units @ PRICES).cumsum(1) - (FEES*UNIT).astype(int)
    require(np.array_equal(balance, taken[:, :, 4]) and balance.min() >= 0
            and units.sum(1).max() <= UNIT, "receipt")
    err = (out-target[:, None])**2
    loss = np.stack([err[:, :, l:r].sum(2)/(r-l if i else 2.)
                     for i, (l, r) in enumerate(zip(CUTS, CUTS[1:]))], 2)
    q = 1.-loss/scale
    require(out.min() >= -1.e-12 and out.max() <= 1.+1.e-12 and
            abs(out[:, :, :27].sum(2)-1.).max() < 1.e-11, "content")
    return q.sum(2)/8.+q.min(2)/2.-(FEES+(units @ PRICES).cumsum(1)/(16*UNIT))/256.


def run(root, image):
    record = json.loads(Path("joint-dates-results.json").read_bytes())
    info = json.loads(Path("novel-panel.json").read_bytes())
    trace = root/"joint-dates"/"offline.dat"
    require(digest(trace) == record["trace"] and
            record["training"] == digest("joint-dates-freeze.json"), "frozen")
    paths = np.fromfile(trace, dtype="<u4").reshape(-1, 4, 5)
    debit = bind(image)
    calls = 0

    def counted(*args):
        nonlocal calls
        calls += 1
        return debit(*args)

    stream = Stream(root, counted)
    offset, stops, rows, spot = 0, 0, {}, []
    for panel in PANELS:
        ids, raw, target = scenario(root, panel, info)
        ref = record["groups"][panel]
        n = len(raw)
        w = weights(ids)
        p = np.stack([e(raw[:, :k]) for e, k in zip(stream.expert, TIMES)] +
                     [np.broadcast_to(stream.base, target.shape)], 1)
        tensors = tuple(torch.tensor(k, dtype=torch.float64) for k in
                        (normalized(raw, stream.stats), p,
                         np.full((n, 1), float(ref["subset"] == "script")), target))
        spot.append(raw[:1].copy())
        results = {}
        for key, spec in tasks():
            net = stream.load(key)
            expected = paths[offset:offset+n]
            offset += n
            start = time.perf_counter()
            output, receipts = [], []
            for first in range(0, n, 96):
                live, taken = replay(stream, net, raw[first:first+96], 3)
                output.append(live)
                receipts.append(taken)
            seconds = time.perf_counter()-start
            out = np.concatenate(output)
            taken = np.concatenate(receipts)
            for end in range(3):
                # Actually stop early with a different batch partition.
                for first in range(0, n, 80):
                    early, log = replay(stream, net, raw[first:first+80], end)
                    require(np.array_equal(log, taken[first:first+80, :end+1]) and
                            abs(early-out[first:first+80, :end+1]).max() < 1.e-10, "short prefix")
            stops += n*4
            y, _, _, float_out, a, *_ = evaluate(net, tensors)
            require(np.array_equal((a*UNIT).astype("<u4"), expected[:, :, :4]), "raw path")
            delta = abs(taken[:, :, :4].astype(np.int64)-expected[:, :, :4])
            live = scores(out, taken, target, np.asarray(stream.meta["scale"]))
            ce = aggregate(live.ravel(), np.repeat(w/4., 4), ETA)[0]
            diff = abs(ce-ref["models"][key]["ce"])
            require(diff <= abs(live-y).max()+1.e-10 and np.all(delta[:, 0] == 0), "CE")
            if ref["subset"] == "script":
                require(not taken[:, :, 0].any(), "support")
            results[key] = dict(max_q24=int(delta.max()), moved=int((delta > 0).any((1, 2)).sum()),
                                output=float(abs(out-float_out).max()), score=float(abs(y-live).max()),
                                ce=ce, shift=diff, seconds=seconds)
        print(panel, max(x["score"] for x in results.values()), flush=True)
        rows[panel] = results
    require(offset == len(paths) and calls == 40*offset and stops == 4*offset, "path count")
    extra = 0
    mix = np.concatenate(spot)
    for key, _ in tasks():
        net = stream.load(key)
        for t in range(4):
            values, trace = replay(stream, net, mix, t)
            for i in range(len(mix)):
                value, single = replay(stream, net, mix[i:i+1], t)
                require(abs(values[i]-value[0]).max() < 1.e-10 and
                        np.array_equal(trace[i], single[0]), "mixed support")
                extra += 2
    require(calls == 10*(stops+extra), "debit count")
    return dict(results=rows, code=digest(__file__), stream=digest("joint_dates_live.py"),
                record=digest("joint-dates-results.json"), elf=ELF, calls=calls, stops=stops,
                extra=extra, coordinates=stops*171, raw=offset)


if __name__ == "__main__":
    report = run(Path(os.environ["AV_CACHE"]), Path(sys.argv[1]))
    dump(Path("joint-dates-live.json"), report)
    print({k: v for k, v in report.items() if k != "results"})
