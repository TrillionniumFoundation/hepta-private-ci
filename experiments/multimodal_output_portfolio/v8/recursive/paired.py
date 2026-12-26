"""对照保持外部评价与部署时的规划方式不变，只改变训练递归。"""
from pathlib import Path
import json
import numpy as np
from nested import Rule, tx
from fit_nested import initial, train
from replicate import benchmark


def paired():
    out = {}
    for kind in ("power", "harmonic"):
        rule = Rule(kind)
        records = []
        for seed in (9442, 41157, 60883):
            plain = train(seed, Rule(kind, 1.))
            nested = train(seed, rule)
            for offset in (3000, 3001):
                data = tx.population(16, seed + offset)
                before = benchmark(initial(seed), data, 8, rule)
                flat = benchmark(plain, data, 8, rule)
                after = benchmark(nested, data, 8, rule)
                records.append(dict(seed=seed, population=seed + offset,
                                    before=before["utility"], flat_fit=flat["utility"],
                                    nested_fit=after, delta_fit=after["utility"] - flat["utility"]))
                print(kind, seed, offset, "complete", flush=True)
        avg = {k: float(np.mean([r["nested_fit"][k] for r in records]))
               for k in ("utility", "gain_pre", "gain_flat", "changed_T_given_nested_S")}
        avg.update({k: float(np.mean([r[k] for r in records]))
                    for k in ("before", "flat_fit", "delta_fit")})
        out[kind] = dict(records=records, means=avg)
    return out


if __name__ == "__main__":
    result = paired()
    Path("paired.json").write_text(json.dumps(result, allow_nan=False, sort_keys=True,
                                              indent=2) + "\n")
