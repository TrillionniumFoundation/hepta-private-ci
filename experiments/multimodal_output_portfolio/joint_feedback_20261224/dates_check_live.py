"""Compare dynamic HIA debits and all 171 output coordinates with frozen offline calculations."""
import json
import os
from pathlib import Path
import sys
import time
import numpy as np

from av_data import CUTS, digest, dump, load, weights
from av_opt import ETA
from dates_data import TIMES, SIG, predict
from dates_eval import PANELS
from dates_live import Engine
from dates_opt import choices, FEES
from debit import UNIT
from native_debit import bind, ELF
from novel_eval import scenario
from resource_opt import require, aggregate


def replay(engine, x, end, kind):
    current = 0
    reads = 0

    def get(a, b):
        nonlocal current, reads
        require(a == current and b <= TIMES[end], "read beyond delivery")
        current = b
        reads += 1
        return x[:, a:b].copy()

    result = engine.run(kind, get, lambda t: t == end)
    require(current == TIMES[end] and reads == end+1, "read count")
    return result


def reference(pred, taken, end):
    prior = pred[:, 4]
    out = []
    for m, (a, b) in enumerate(zip(CUTS, CUTS[1:])):
        w = taken[:, :end+1, m].astype(float)/UNIT
        u = np.column_stack([w, 1.-w.sum(1)])
        cols = [*range(end+1), 4]
        out.append(np.einsum("ij,ijk->ik", u, pred[:, cols, a:b]))
    return np.column_stack(out)


def evaluate(root, image):
    record = json.loads(Path("dates-results.json").read_bytes())
    info = json.loads(Path("novel-panel.json").read_bytes())
    path = root/"dates"/"private.dat"
    require(digest(path) == record["trace"] and record["freeze"] == digest("dates-freeze.json"),
            "traces")
    plans = np.fromfile(path, dtype="<u4").reshape(-1, 4, 5)
    ids, train, y = load(root, 0)
    debit = bind(image)
    calls = 0

    def counted(*args):
        nonlocal calls
        calls += 1
        return debit(*args)

    engine = Engine(root, counted)
    pos = 0
    summaries = {}
    alltest, offline = [], []
    count, peak = 0, 0.
    for panel in PANELS:
        actors, x, targets = scenario(root, panel, info)
        n = len(x)
        ref = record["panels"][panel]
        _, pred = predict((None, ids, train, y, x))
        w = weights(actors)
        baseline = {}
        for name, spec in choices():
            if spec[0] == ref["calibration"]:
                baseline[name.split("_", 1)[1]] = plans[pos:pos+n]
                pos += n
        alltest.append(x[:2].copy())
        offline.append({k: baseline["forward_"+k+"_feedback"][:2] for k in SIG})
        for kind in SIG:
            tag = f"forward_{kind}_feedback"
            expected = baseline[tag]
            rows = []
            start = time.perf_counter()
            for end in range(4):
                z = []
                for j in range(0, n, 32):
                    out, taken = replay(engine, x[j:j+32], end, kind)
                    refrows = expected[j:j+32, :end+1]
                    require(np.array_equal(taken, refrows), "causal plan")
                    error = abs(out-reference(pred[j:j+32], taken, end)).max()
                    peak = max(peak, float(error))
                    count += len(out)
                    z.append(out)
                out = np.concatenate(z)
                err = (out-targets)**2
                loss = np.stack([err[:, a:b].sum(1)/(b-a if i else 2.)
                                 for i, (a, b) in enumerate(zip(CUTS, CUTS[1:]))], 1)
                q = 1.-loss/engine.scale
                used = 16.-expected[:, end, 4].astype(float)/UNIT-FEES[end]
                net = q.sum(1)/8.+q.min(1)/2.-(FEES[end]+used/16.)/256.
                ce = aggregate(net, w, ETA)[0]
                old = ref["policies"][tag]
                require(abs(ce-old["stages"][end]) <= old["rounding"]+1.e-11, "delivered score")
                rows.append(float(ce))
            summaries[panel+"_"+kind] = dict(stages=rows, seconds=time.perf_counter()-start)
    require(pos == len(plans) and peak < 1.e-10 and calls == count*10, "all paths")
    # A single batch may contain both known and unfamiliar early script prefixes.
    mixed = np.concatenate(alltest)
    extra = 0
    for kind in SIG:
        target = np.concatenate([v[kind] for v in offline])
        for t in range(4):
            y, steps = replay(engine, mixed, t, kind)
            require(np.array_equal(steps, target[:, :t+1]), "joint support")
            for j in range(len(mixed)):
                one, r = replay(engine, mixed[j:j+1], t, kind)
                require(abs(one-y[j]).max() < 1.e-10 and np.array_equal(r[0], steps[j]),
                        "single request")
                extra += 2
    require(extra == 256 and calls == (count+extra)*10, "mix")
    return dict(record=digest("dates-results.json"), engine=digest("dates_live.py"),
                check=digest(__file__), elf=ELF, paths=count, extra=extra, calls=calls,
                outputs=count*171, max_error=peak, summary=summaries)


if __name__ == "__main__":
    result = evaluate(Path(os.environ["AV_CACHE"]), Path(sys.argv[1]))
    dump(Path("dates-live.json"), result)
    print({k: v for k, v in result.items() if k != "summary"})
