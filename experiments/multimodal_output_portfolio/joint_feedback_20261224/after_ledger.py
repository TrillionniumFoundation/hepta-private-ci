"""Population comparisons at the actual receipts, including ties and nearly null proposals."""
from hashlib import sha256
import json
import os
from pathlib import Path
import numpy as np

from after_paths import NAMES, compile_plan, frozen, orders, out_of_fold, strategies
from av_data import digest, dump
from bank_data import raw, read
from bank_eval import compare_single, summarize
from bank_opt import deliver
from cross_mix import Mix, combine
from debit import UNIT
from reserve_eval import comparison
from resource_opt import require


def switch(root, tables):
    d = read(root, "cal", "ordinary")
    a = out_of_fold(root, tables, "ordinary", "L", d)
    p = Mix(d, a, "floor")
    # Three rational coefficients chosen after observing the training solution.
    terms = {"feedback_floor": 86, "p1_single_forward": 23, "p2_feedback_fixed": 891}
    w = np.array([terms.get(name, 0)/1000. for name in NAMES])
    marginal = p.direction(w)[0]
    result = {}
    for part in (4, 8, 16, 32):
        capital = w/part+(1.-1./part)*p.anchor
        value = p.planes(capital)[0]
        score = deliver(d["prior"], d["y"], d["offers"], combine(a, capital), d["scale"])[0]
        true = min(compare_single(score[d["ids"] == who])-b
                   for who, b in zip(np.unique(d["ids"]), p.initial, strict=True))
        require(abs(value-true) < 1.e-11 and value <= marginal/part+1.e-11, "directional gain")
        result[str(part)] = value
    require(max(result.values()) > 0., "strict joint update")
    return dict(numerators=terms, denominator=1000, slope=marginal, one_over=result)


def run(root):
    result = json.loads(Path("after-results.json").read_bytes())
    live = json.loads(Path("after-live.json").read_bytes())
    fit = json.loads(Path("after-mix-freeze.json").read_bytes())
    tables = frozen(root)
    for item in (result, live, fit):
        require(all(digest(k) == v for k, v in item["sources"].items()), "evidence")
    data = raw(root, "outer")
    ids = data["ids"]
    packed, shifted = {}, {}
    for subset in ("ordinary", "script"):
        d = read(root, "outer", subset)
        for anchor in ("L", "H"):
            ref = None
            for tag, w, k in [("hold", np.eye(25)[0], 0), *strategies(fit, subset, anchor)]:
                key = anchor+"_"+tag
                plan = compile_plan(root, tables, subset, anchor, w)
                a = np.floor(orders(d, anchor, plan, k)*UNIT).astype("<u4")
                if tag == "hold":
                    ref = a
                else:
                    detail = result["outer"][subset]["trace"][key]
                    require(sha256(a.tobytes()).hexdigest() == detail["units"], "settled")
                    diff = abs(a.astype(np.int64)-ref)
                    changed = shifted.setdefault(key, [0, 0])
                    changed[0] += int((diff > 0).any((1, 2, 3)).sum())
                    changed[1] = max(changed[1], int(diff.max()))
                values = deliver(d["prior"], d["y"], d["offers"], a/UNIT, d["scale"])[:3]
                if key not in packed:
                    packed[key] = [np.full((len(ids), *v.shape[1:]), np.nan) for v in values]
                for dest, v in zip(packed[key], values, strict=True):
                    dest[d["ix"]] = v
    rows = {}
    totals = {key: float(summarize(ids, *parts, d["scale"])["ce"]) for key, parts in packed.items()}
    for key in live["models"]:
        require(abs(totals[key]-live["models"][key]["ce"]) < 1.e-10, "settled utility")
        base = key[0]+"_hold"
        record = comparison(ids, packed[key], packed[base])
        z = packed[key][0]
        score = packed[base][0]
        diff = np.array([compare_single(z[ids == who])-compare_single(score[ids == who])
                         for who in np.unique(ids)])
        count, largest = shifted[key]
        record.update(changed=count, units=largest, over_micro=int((diff > 1.e-6).sum()),
                      under_micro=int((diff < -1.e-6).sum()))
        rows[key] = record
    return dict(models=rows, switch=switch(root, tables), anchors={k: v for k, v in totals.items()
                if k.endswith("_hold")}, sources={k: digest(k) for k in (
                   "after_ledger.py", "after-live.json", "after-results.json", "after-mix-freeze.json")})


if __name__ == "__main__":
    info = run(Path(os.environ["AV_CACHE"]))
    dump(Path("after-ledger.json"), info)
    print(info["switch"])
    print(info["models"]["L_p1_single_floor"])
