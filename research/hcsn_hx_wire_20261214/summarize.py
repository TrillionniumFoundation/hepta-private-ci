"""Pair fits on the same speakers or examples, averaging seeds before bootstrap."""
import json
from pathlib import Path
import numpy as np
from experiment import SEEDS, MODELS


def paired(d, rng):
    means = d.mean(0)
    bootstrap = rng.choice(means, (10000, len(means))).mean(1)
    return [float(x) for x in (means.mean(),*np.quantile(bootstrap, [.025,.975]))]


def aggregate(name, records):
    result = {}
    groups = {}
    for kind in MODELS:
        fits = [records[f"{name}_{seed}_{kind}"] for seed in SEEDS]
        assert [r["seed"] for r in fits] == list(SEEDS)
        test = [r["test"] for r in fits]
        def bits(t):
            b = np.unpackbits(np.frombuffer(bytes.fromhex(t["correct"]), dtype="u1"))[:t["n"]]
            assert b.mean() == t["acc"]
            return b
        examples = np.array([bits(t) for t in test], dtype=float)
        if name == "audio":
            groups[kind] = np.array([[s["speaker"][k] for k in sorted(s["speaker"])] for s in test])
        else:
            groups[kind] = examples
        np.testing.assert_allclose(groups[kind].mean(1),examples.mean(1))
        row = dict(params=fits[0]["params"], acc=float(examples.mean()),
                   seed_sd=float(examples.mean(1).std(ddof=1)),
                   mean_ce=float(np.mean([r["ce"] for r in test])),
                   blank=float(np.mean([r["blank_one"] for r in fits])),
                   total_s=float(np.median([r["total_s"] for r in fits])),
                   train_s=float(np.median([r["train_s"] for r in fits])),
                   diagnostics={k:float(np.mean([r["diagnostics"][k] for r in fits]))
                                for k in fits[0]["diagnostics"]})
        if kind in ("hx", "excitable"):
            row["max_error"] = max(r["max_logit_lookup_error"] for r in fits)
            row["disagreements"] = sum(r["reference_disagreements"] for r in fits)
        result[kind] = row
    rng = np.random.default_rng(191)
    for k, row in result.items():
        row["hx_minus_model"] = paired(groups["hx"]-groups[k], rng)
        print(name,k,*(round(row[x],5) for x in ("acc","mean_ce","blank","total_s")),
              np.round(row["hx_minus_model"],5),round(row["diagnostics"].get("down_per_cell_step",0),5))
    return result


if __name__ == "__main__":
    root = Path("results")
    path = Path("runs.json")
    if root.exists():
        records = {f.stem:json.loads(f.read_text()) for f in sorted(root.glob("*.json"))}
        assert len(records) == 2*len(SEEDS)*len(MODELS)
        path.write_text(json.dumps(records, separators=(",", ":"),allow_nan=False)+"\n")
    else:
        records = json.loads(path.read_text())
    result = {n:aggregate(n,records) for n in ("audio","digits")}
    Path("summary.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
