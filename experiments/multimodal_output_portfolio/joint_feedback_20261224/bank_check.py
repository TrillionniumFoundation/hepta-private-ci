"""Check every tabulated policy online at all four delivery times, sharing the ridge calculation."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import time

import numpy as np
import torch
from av_data import digest, dump, weights
from av_opt import ETA
from bank_data import raw, read, select
from bank_eval import actions
from bank_live import BankStream
from bank_opt import deliver
from bank_policy import BASE, CONTRASTS
from dates_opt import FEES
from debit import UNIT
from joint_dates_check import replay, scores
from native_debit import bind, ELF
from resource_opt import aggregate, require


def run(root, image):
    torch.set_num_threads(1)
    mark = json.loads(Path("bank-results.json").read_bytes())
    frozen = json.loads(Path("bank-freeze.json").read_bytes())
    d = raw(root, "outer")
    require(all(digest(k) == v for k, v in mark["sources"].items()), "binding")
    debit = bind(image)
    calls = 0

    def counted(*args):
        nonlocal calls
        calls += 1
        return debit(*args)

    stream = BankStream(root, counted)
    ids, x, target = d["ids"], d["x"], d["y"]
    w = weights(ids)
    n = len(ids)
    panels = {}
    for subset in ("ordinary", "script"):
        env = read(root, "outer", subset)
        ref = {tag: (group, a) for tag, group, a in actions(env, subset, frozen, root)}
        panels[subset] = env, ref
    summary = {}
    for key in stream.plans:
        start = time.perf_counter()
        long = [replay(stream, key, x[i:i+64], 3) for i in range(0, n, 64)]
        seconds = time.perf_counter()-start
        out, shares, cash = [np.concatenate(z) for z in zip(*long)]
        for end in range(3):
            for i in range(0, n, 97):
                z, t, b = replay(stream, key, x[i:i+97], end)
                require(abs(z-out[i:i+97, :end+1]).max() < 1.e-10
                        and np.array_equal(t, shares[i:i+97, :end+1])
                        and np.array_equal(b, cash[i:i+97, :end+1]), "delivery")
        error, shift = 0., 0.
        for subset, (env, ref) in panels.items():
            group, a = ref[key]
            idx = env["ix"]
            taken = shares[idx]
            fingerprint = sha256(np.asarray(taken, dtype="<u4").tobytes()).hexdigest()
            check = mark["groups"][subset]["models"][key]
            require(check["integer"] == fingerprint and np.array_equal(taken, np.floor(a*UNIT)), "units")
            guess, _, _, path = deliver(env["prior"], env["y"], select(env, group), taken/UNIT, env["scale"])
            error = max(error, float(abs(out[idx]-path).max()))
            shift = max(shift, check["rounding"])
        records = np.concatenate([shares.sum(3), cash[:, :, None]], 2)
        net = scores(out, records, target, stream.scale)
        ce = aggregate(net.ravel(), np.repeat(w/4., 4), ETA)[0]
        diff = ce-mark["groups"]["all"]["models"][key]["ce"]
        require(error < 1.e-10 and abs(diff) <= shift+1.e-10, "numeric execution")
        summary[key] = dict(ce=ce, difference=diff, output=error, seconds=seconds,
                            min_cash=int(cash.min()))
        if key == BASE:
            print(key, summary[key], flush=True)
    rows = len(summary)*n
    require(calls == 40*rows and len(summary) == 29, "count")
    # Warm repeated costs for the primary held-batch comparisons. Full horizon, no short circuits.
    order = (BASE, *CONTRASTS, "old_preset")
    timings = {key: [] for key in order}
    before = calls
    for r in range(5):
        for key in order[r:]+order[:r]:
            start = time.perf_counter()
            for i in range(0, n, 64):
                replay(stream, key, x[i:i+64], 3)
            timings[key].append(time.perf_counter()-start)
    require(calls-before == 16*n*len(order)*5, "timed calls")
    return dict(rows=rows, stops=4*rows, calls=before, coordinates=rows*4*171,
                timed_calls=calls-before, seconds=timings, models=summary, elf=ELF,
                sources={k: digest(k) for k in ("bank_live.py", "bank_check.py", "bank-results.json",
                                                "joint_dates_check.py", "joint_dates_live.py")})


if __name__ == "__main__":
    result = run(Path(os.environ["AV_CACHE"]), Path(sys.argv[1]))
    dump(Path("bank-live.json"), result)
    print(result["rows"], result["calls"], max(v["output"] for v in result["models"].values()))
