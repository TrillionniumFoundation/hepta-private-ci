"""Verify trajectory identities, paired contrasts and post-training pricing experiments."""

from pathlib import Path
import json
import hashlib
import math
from statistics import mean, median
import numpy as np
from contract_host import schedule, check
from contract_sequence import HOST, ARMS, DIGEST
from byte_net import PREFIX


def load(path):
    return json.loads(Path(path).read_text())


def summarize(panel, audit):
    if (panel["device"], panel["text"], panel["confirmation_text"]) != (
        "cpu",
        PREFIX,
        DIGEST,
    ):
        raise ValueError("wrong inputs")
    table = load("contract_table_host.json")
    assert panel["coefficients"] == [table["co"], table["amt"]]
    pairs = list(zip(panel["records"], audit["rows"], schedule(HOST), strict=True))
    wires = []
    for r, b, (s, k) in pairs:
        check(r, s, k)
        assert (
            b["file"] == r["file"]
            and (b["seed"], b["method"]) == (s, k)
            and b["byte_scores_equal"]
        )
        if k in ARMS[:5]:
            p = b["physical"]
            assert p["prices"] == audit["tokens"] * 90 and len(p["directions"]) == 2
            assert p["bounds"]["clip_upper"] == 0
            wires.append(p)
        else:
            assert "physical" not in b
    by = {k: [r for r, b, _ in pairs if r["method"] == k] for k in ARMS}
    stats = {}
    blocks = {}
    for k, rows in by.items():
        assert [r["seed"] for r in rows] == HOST
        primary = [r["test"]["confirmation"] for r in rows]
        blocks[k] = np.array([r["blocks"] for r in primary])
        stats[k] = dict(
            bpb=mean(x["bpb"] for x in primary),
            seeds=[x["bpb"] for x in primary],
            other=mean(r["test"]["bpb"] for r in rows),
            accuracy=mean(x["correct"] / x["n"] for x in primary),
            selected=[r["best"] for r in rows],
            median_wall=median(r["wall"] for r in rows),
            median_cpu=median(r["process"] for r in rows),
            parameters=rows[0]["parameters"],
            validation=[mean(r["history"][i][1] for r in rows) for i in range(9)],
        )
    pairs = {}
    for term in [
        "amount-uniform",
        "exponent-plainexp",
        "amount-reset",
        "amount-exponent",
        "uniform-plainexp",
        "amount-local",
        "amount-gru",
        "amount-recency",
        "uniform-local",
        "plainexp-local",
        "amount-uniform-exponent+plainexp",
    ]:

        def evaluate(expr):
            group = expr.split("-")
            return blocks[group[0]] - sum(blocks[q] for q in group[1:])

        delta = sum(evaluate(expr) for expr in term.split("+"))
        seeds = delta.mean(1)
        # Display variability over non-overlapping contiguous slices of this same passage.
        spans = delta.mean(0).reshape(16, 16).mean(1)
        pairs[term] = dict(
            mean=float(seeds.mean()),
            seeds=seeds.tolist(),
            negative=int((seeds < 0).sum()),
            contiguous_8192=spans.tolist(),
            negative_spans=int((spans < 0).sum()),
        )
    summary = {
        k: max(p[k] for p in wires)
        for k in [
            "loss_error",
            "roundtrip",
            "velocity_error",
            "logit_error",
            "gradient_error",
        ]
    }
    summary.update(
        prices=sum(p["prices"] for p in wires),
        changed=sum(p["top_changes"] for p in wires),
        tokens=audit["tokens"] * len(wires),
        count=len(wires),
        directions=2 * len(wires),
        directional_error=max(g["error"] for p in wires for g in p["directions"]),
    )
    if not all(math.isfinite(v) for v in summary.values()):
        raise ValueError("nonfinite")
    return dict(stats=stats, pairs=pairs, physical=summary)


if __name__ == "__main__":
    digest = hashlib.sha256(Path("contract_cpu.json").read_bytes()).hexdigest()
    assert digest == load("contract_progress.json")["sha256"]
    out = summarize(load("contract_cpu.json"), load("contract_replay.json"))
    print(json.dumps(out, allow_nan=False, indent=1))
