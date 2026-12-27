"""Check that seven weighted paths deploy as one table under the same HIA debit contract."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import numpy as np

from av_data import digest, dump, weights
from av_opt import ETA
from bank_data import raw, read
from bank_opt import deliver
from cross_actor_eval import policies, reduce_table
from cross_actor_mix import locks
from debit import UNIT
from joint_dates_check import replay, scores
from native_debit import bind, ELF
from reserve_live import Retain
from resource_opt import aggregate, require


def run(root, image):
    record = json.loads(Path("cross-actor-results.json").read_bytes())
    frozen = json.loads(Path("cross-mix-freeze.json").read_bytes())
    require(all(digest(k) == v for section in (record, frozen)
                for k, v in section["sources"].items()), "sources")
    parents = locks(root)
    data = raw(root, "outer")
    panels = {tag: read(root, "outer", tag) for tag in ("ordinary", "script")}
    x, y, w = data["x"], data["y"], weights(data["ids"])
    n = len(x)
    fn = bind(image)
    calls = 0

    def count(*args):
        nonlocal calls
        calls += 1
        return fn(*args)

    engine = Retain(root, count)
    result = {}
    for key, (anchor, method, objective) in policies():
        alias = f"{anchor}_feedback_{method}{objective}"
        rows = []
        for subset in ("ordinary", "script"):
            ref = frozen["models"][f"{subset}_{anchor}_{method}_{objective}"]
            rows.append(reduce_table(root, parents, subset, anchor, np.array(ref["x"])))
        engine.extra[alias] = np.stack([r[:360].reshape(30, 4, 3) for r in rows])
        engine.keep[alias] = np.stack([r[360:] for r in rows])
        full = [replay(engine, alias, x[j:j+96], 3) for j in range(0, n, 96)]
        out, q, cash = [np.concatenate(items) for items in zip(*full)]
        shift, err = 0., 0.
        for subset, d in panels.items():
            ix = d["ix"]
            detail = record["groups"][subset]["trace"][key]
            require(sha256(q[ix].astype("<u4").tobytes()).hexdigest() == detail["units"], "identity")
            _, _, _, ref = deliver(d["prior"], d["y"], d["offers"], q[ix]/UNIT, d["scale"])
            err = max(err, float(abs(out[ix]-ref).max()))
            shift = max(shift, detail["rounding"])
        for end in range(3):
            for i in range(0, n, 71):
                z, a, c = replay(engine, alias, x[i:i+71], end)
                require(np.array_equal(a, q[i:i+71, :end+1]) and
                        np.array_equal(c, cash[i:i+71, :end+1]) and
                        abs(z-out[i:i+71, :end+1]).max() < 1.e-10, "short delivery")
        receipt = np.concatenate((q.sum(3), cash[:, :, None]), axis=2)
        net = scores(out, receipt, y, engine.scale)
        ce = aggregate(net.ravel(), np.repeat(w/4., 4), ETA)[0]
        discrepancy = ce-record["groups"]["all"]["policies"][key]["ce"]
        require(abs(discrepancy) <= shift+1.e-10 and err < 1.e-10, "delivered result")
        result[key] = dict(ce=ce, delta=discrepancy, output=err, lower=int(cash.min()))
    size = len(result)*n
    require(calls == size*40, "debits")
    return dict(models=result, rows=size, calls=calls, stops=size*4, coordinates=size*4*171,
                elf=ELF, sources={k: digest(k) for k in (
                    "cross-actor-results.json", "cross_actor_live.py", "reserve_live.py",
                    "joint_dates_check.py", "bank_live.py")})


if __name__ == "__main__":
    result = run(Path(os.environ["AV_CACHE"]), Path(sys.argv[1]))
    dump(Path("cross-actor-live.json"), result)
    print(result["calls"], max(x["output"] for x in result["models"].values()))
