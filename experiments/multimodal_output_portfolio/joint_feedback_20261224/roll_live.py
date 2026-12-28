"""One settled ledger. Recompute every shorter delivery with no access to future chunks."""
import json
import os
from pathlib import Path
import sys
import time

import numpy as np
from av_data import digest, dump, weights
from av_opt import ETA
from bank_data import raw
from joint_dates_check import replay, scores
from joint_dates_live import Stream
from native_debit import bind, ELF
from resource_opt import aggregate, require
from roll_eval import load, locks, models


def run(root, image):
    ref = json.loads(Path("roll-results.json").read_bytes())
    path = root/"roll"/"booked.dat"
    require(digest(path) == ref["trace"] and all(digest(k) == v for k, v in ref["sources"].items()),
            "prior results")
    planned = np.fromfile(path, dtype="<u4").reshape(-1, 4, 4)
    calls = 0
    pay = bind(image)

    def debit(*args):
        nonlocal calls
        calls += 1
        return pay(*args)

    engine = Stream(root, debit)
    lock = locks()
    stages, offset = {}, 0
    for stage in ("cal", "outer"):
        data = raw(root, stage)
        x, target = data["x"], data["y"]
        n, w = len(x), weights(data["ids"])
        rows = {}
        for name, spec in models():
            net = load(root, lock, name, spec, engine.meta["scale"])
            start = time.perf_counter()
            full = [replay(engine, net, x[i:i+96], 3) for i in range(0, n, 96)]
            seconds = time.perf_counter()-start
            out, actual = [np.concatenate(z) for z in zip(*full)]
            for end in range(3):
                for i in range(0, n, 81):
                    short, q = replay(engine, net, x[i:i+81], end)
                    require(np.array_equal(q, actual[i:i+81, :end+1]) and
                            abs(short-out[i:i+81, :end+1]).max() < 1.e-10, "stop or batch dependence")
            diff = abs(planned[offset:offset+n].astype(np.int64)-actual[:, :, :4])
            offset += n
            require(not diff[:, 0].any() and not actual[data["novel"], :, 0].any(), "first paid use")
            netval = scores(out, actual, target, np.asarray(engine.meta["scale"]))
            ce = aggregate(netval.ravel(), np.repeat(w/4., 4), ETA)[0]
            by_date = [aggregate(col, w, ETA)[0] for col in netval.T]
            old = ref["panels"][stage]["all"]["models"][name]
            rows[name] = dict(ce=ce, seconds=seconds, moved=int((diff > 0).any((1, 2)).sum()),
                              units=int(diff.max()), stages=by_date, delta=ce-old["ce"],
                              max_stage=float(abs(np.array(by_date)-old["stages"]).max()))
            if len(rows) % 6 == 0:
                print(stage, len(rows), calls, flush=True)
        stages[stage] = rows
    require(offset == len(planned) and calls == 40*offset, "coverage")
    return dict(panels=stages, rows=offset, calls=calls, stops=4*offset, elf=ELF, sources={k: digest(k)
        for k in ("roll_live.py", "roll-results.json", "joint_dates_check.py", "joint_dates_live.py",
                  "native_debit.py")})


if __name__ == "__main__":
    result = run(Path(os.environ["AV_CACHE"]), Path(sys.argv[1]))
    dump(Path("roll-live.json"), result)
    print(result["calls"], max(abs(r["delta"]) for p in result["panels"].values() for r in p.values()))
