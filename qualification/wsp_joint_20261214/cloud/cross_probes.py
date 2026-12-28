"""Join published-model probe outcomes from prior HeptaRuntime runs by MATH-500 row."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr


DIGESTS = {
    "qnet_result.json": "6604ba04c336fba9a7fd3e9560d296fd4ac3f3cd316ecce5f1ffc2445b1bca6d",
    "qmath_result.json": "42b7b55c80b55f85bad89c4e98f4b600481de87a3484873856a98df18586a5e8",
    "q4base_result.json": "0488acb76199c626b12cd9ef0ef7c73208376ba19067530e835feac6f0d2fa15",
    "q4edit_result.json": "3d9f063abdd7c9693d5994eebff2959901fa5ff11ebd9e920a7f7960c569833d",
    "colab4.json": "39edd940a6e42428573ed09606ebcdab5914f67c5320b6ebb8c2c640d88f1c05",
}


def read(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGESTS[path.name]:
        raise ValueError(f"hash mismatch for {path.name}")
    return json.loads(raw)


def mean_ci(delta, draws):
    return dict(n=int(delta.size), mean=float(delta.mean()),
                ci95=None if np.ptp(delta) == 0 else
                np.quantile(delta[draws].mean(axis=1), [.025, .975]).tolist(),
                gained=int((delta > 0).sum()), lost=int((delta < 0).sum()))


def compare(x, y, draws):
    # Positive means favorable on each diagnostic. Include zero differences
    # when calculating Spearman, report them separately for sign agreement.
    assert x.shape == y.shape and draws.shape[1] == len(x)
    return dict(x=mean_ci(x, draws), y=mean_ci(y, draws),
                both_improve=int(((x > 0) & (y > 0)).sum()),
                both_worsen=int(((x < 0) & (y < 0)).sum()),
                discordant=int(((x * y) < 0).sum()),
                any_zero=int(((x * y) == 0).sum()),
                spearman=float(spearmanr(x, y).statistic))


def run(root, suffix_file):
    choice, short, qb, qe = [read(root / f"{k}_result.json") for k in
                              ("qnet", "qmath", "q4base", "q4edit")]
    suffix = read(suffix_file)
    for record in (choice, short, qb, qe, suffix):
        assert record["stage"] == "complete"
        for key in ("ref", "data", "matrices"):
            assert record[key] == suffix[key]
    assert all(m["restored"] == m["source"] for m in suffix["matrices"])
    a = {k: np.asarray(v["rows"]).T for k, v in suffix["arms"].items()}
    assert np.array_equal(a["base"], a["restore"])
    assert all(v.shape == (6, 500) and np.array_equal(v[0], a["base"][0]) for v in a.values())
    n = a["base"][0]
    assert (n > 1).all()
    rng = np.random.default_rng(19129)
    draws = rng.integers(0, 500, (10000, 500))
    g = {k: (a["base"][1] - z[1]) / n for k, z in a.items()}
    result = {
        "model_revision": suffix["ref"], "dataset_revision": suffix["data"][0],
        "changed_bf16": sum(m["changed"] for m in suffix["matrices"]),
        "suffix_nll_gain": {k: mean_ci(v, draws) for k, v in g.items()},
        "interaction_15_19": mean_ci(g["edit"] - g["only15"] - g["only19"], draws),
        "first_vs_rest": compare(a["base"][2] - a["edit"][2],
                                 (g["edit"]*n + a["edit"][2] - a["base"][2]) / (n-1), draws)
    }
    def choices(name):
        logits = np.asarray(choice["arms"][name]["logits"]).reshape(-1, 2, 2)
        return ((logits[:,0,0] - logits[:,0,1]) + (logits[:,1,1] - logits[:,1,0])) / 2
    idx = [i for i, _, _ in choice["items"]]
    assert len(set(idx)) == len(idx) == 311
    assert np.array_equal(choices("base"), choices("restore"))
    sub = rng.integers(0, len(idx), (10000, len(idx)))
    result["choice_vs_suffix"] = {
        k: compare(choices(k) - choices("base"), g[k][idx], sub)
        for k in ("edit", "only15", "only19", "reverse", "roll")
    }
    assert qb["ids"] == qe["ids"] and len(set(qb["ids"])) == 32
    def unique(record, arm):
        rows = record["arms"][arm]["rows"]
        return np.array([r["grams"]["4096"] / (min(4096, r["n"]) - 7) for r in rows])
    result["less_repetition_vs_suffix"] = compare(
        unique(qe, "edit") - unique(qb, "base"), g["edit"][qb["ids"]],
        rng.integers(0, 32, (10000, 32)))
    ordered = sorted(short["rows"])
    assert [r[0] for r in ordered] == list(range(500))
    for i, y, _ in choice["items"]:
        assert y == ordered[i][2].strip()
    assert qb["answers"] == [ordered[i][2] for i in qb["ids"]]
    short_exact = np.array([[int(p[0].strip() == "\\boxed{" + y.strip() + "}")
                             for p in (b, e)] for _, _, y, _, b, e in ordered]).T
    result["short_only_boxed"] = dict(
        base=int(short_exact[0].sum()), edit=int(short_exact[1].sum()),
        **mean_ci(short_exact[1] - short_exact[0], draws))
    result["fixed_boxed_prefix_suffix_all_tokens_top1"] = dict(
        base=int(a["base"][5].sum()), edit=int(a["edit"][5].sum()),
        **mean_ci(a["edit"][5] - a["base"][5], draws))
    return result


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1]), Path(sys.argv[2])), indent=2, allow_nan=False))
