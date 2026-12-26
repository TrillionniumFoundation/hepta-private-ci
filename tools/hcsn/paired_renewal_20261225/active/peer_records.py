"""Recompute peer-branch metrics from observations, with one immutable revision."""

import gzip
from hashlib import sha256
from statistics import mean, median
import subprocess
import json

PEER = "61c66971f670a31ff1c34cbeb8bd6af2b9824b0c"
MAIN = "6d5a8bf82d759059b71fd3bceec0faa4602bfeb6"
PREV = "5bb826a44b29a15edfb3edafcae25be5f0c24461"


def raw(path):
    return subprocess.check_output(
        ["git", "--no-lazy-fetch", "show", PEER + ":tools/hcsn/" + path]
    )


def paired(rows, methods, first, second):
    grouped = {}
    stats = {}
    for row in rows:
        k = row["seed"], row["n"], row["initialization"]
        g = grouped.setdefault(k, {})
        a = row["method"]
        assert a not in g and a in methods and row["training_seconds"] > 0
        g[a] = row
    assert len(grouped) == 16 and all(set(g) == set(methods) for g in grouped.values())
    for n in (64, 256):
        stats[n] = {}
        for m in methods:
            sub = [g[m] for k, g in grouped.items() if k[1] == n]
            assert len(sub) == 8
            stats[n][m] = dict(
                nll=mean(r["test"]["nll"] for r in sub),
                wall=median(r["training_seconds"] for r in sub),
            )
    x, y = first, second
    pairs = [(g[x], g[y]) for g in grouped.values()]
    times = [a["training_seconds"] / b["training_seconds"] for a, b in pairs]
    return dict(
        sizes=stats,
        ratio=[x, y],
        faster=sum(t < 1 for t in times),
        wall=[min(times), median(times), max(times)],
        paired_objective=max(abs(a["objective"] - b["objective"]) for a, b in pairs),
        paired_test=max(abs(a["test"]["nll"] - b["test"]["nll"]) for a, b in pairs),
    )


def proper(items):
    methods = ("target_only", "strict_output", "proper_logit")
    assert (
        len(items) == 12
        and len({(r["group"], r["protected"], r["level"]) for r in items}) == 12
    )
    results = {}
    for m in methods:
        q = [r["methods"][m] for r in items]
        assert all(u["status"] == "returned" for u in q)
        records = {}
        for k in ["query", "older"]:
            a = [u["evaluation"][k] for u in q]
            b = [r["methods"]["target_only"]["evaluation"][k] for r in items]
            assert all(x["n"] == y["n"] for x, y in zip(a, b, strict=True))
            n = sum(x["n"] for x in a)
            records[k] = dict(
                n=n,
                hits=sum(x["hits"] for x in a),
                nll=sum(x["mean_nll"] * x["n"] for x in a) / n,
                brier=sum(x["mean_brier"] * x["n"] for x in a) / n,
                wins=sum(x["hits"] > y["hits"] for x, y in zip(a, b, strict=True)),
                losses=sum(x["hits"] < y["hits"] for x, y in zip(a, b, strict=True)),
                logloss_wins=sum(
                    x["mean_nll"] < y["mean_nll"] for x, y in zip(a, b, strict=True)
                ),
            )
        results[m] = records
    return results


def run():
    paths = [
        "coupled_force_20261225/PANEL_CPU3.json",
        "fisher_update_20261225/RESULTS_CPU2.json",
        "strict_output_20261225/proper_logit_edit/evidence/records.jsonl.gz",
        "learning_contract_20261225/VALIDATION.json",
    ]
    loaded = [raw(x) for x in paths]
    panel, fisher, shd, rust = loaded
    a, b = json.loads(panel), json.loads(fisher)
    assert a["synthetic_only"] and a["status"] == "passed" and b["complete"]
    assert not any(q["failure"] for q in b["runs"])
    pair = paired(
        a["rows"],
        ["analytic_lbfgsb", "torch_lbfgsb", "source_em"],
        "analytic_lbfgsb",
        "torch_lbfgsb",
    )
    fisher = paired(
        b["runs"],
        ["analytic_lbfgsb", "explicit_fisher"],
        "explicit_fisher",
        "analytic_lbfgsb",
    )
    scores = proper([json.loads(r) for r in gzip.decompress(shd).splitlines()])
    v = json.loads(rust)
    matches = {}
    for item in ("lib.rs", "hcsn_candidate.rs"):
        path = ":codex-rs/hepta-learning-artifacts/src/" + item
        obs = [
            subprocess.check_output(
                ["git", "--no-lazy-fetch", "rev-parse", ref + path], text=True
            ).strip()
            for ref in (PREV, MAIN, PEER)
        ]
        assert obs[0] == obs[1]
        matches[item] = dict(main=obs[0], peer=obs[2])
    return dict(
        peer=PEER,
        main=MAIN,
        previous=PREV,
        inputs={p: sha256(u).hexdigest() for p, u in zip(paths, loaded, strict=True)},
        force=pair,
        fisher=fisher,
        readout=scores,
        v2=dict(
            status=v["status"],
            ignored=len(v["ignored_tests"]),
            attempts=[r["exit_code"] for r in v["validation_runs"]],
            adoption=v["production_adoption"],
            bp=v["bp_replacement_claim"],
            artifacts=matches,
        ),
    )


if __name__ == "__main__":
    print(json.dumps(run(), indent=1, allow_nan=False))
