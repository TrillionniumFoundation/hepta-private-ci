"""Recompute recent multi-head, protected delivery, fee-mix and synthetic QVI evidence."""

import json
import math
import hashlib
from statistics import fmean as mean
from itertools import permutations
from across import git

JOINT = "61199b5a875be068f58f63f08003f889c9a7afad"
CONTROL = "aa89e977b3d6d5a5bba407cf7b32e350c504aa16"
BASE = "experiments/multimodal_output_portfolio/"
PANEL = "joint_feedback_20261224/"
SYNTH = "hepta_controlled_training_20261225/results/qualification_v1/"
files = {}


def read(name, tip=JOINT, folder=PANEL):
    path = tip + ":" + BASE + folder + name + ".json"
    body = git("show", path)
    files[name] = hashlib.sha256(body).hexdigest()
    return json.loads(body)


def close(x, y):
    if not abs(x - y) < 2e-10:
        raise ValueError((x, y))


def head():
    data = read("head-interventions")
    result = {}
    values = []
    for name, row in data["panels"].items():
        r = read("stream-" + name)
        v = r["prices"]["optional"]
        assert len(v) == 24 and r["n"] == row["n"] and row["groups"] == r["groups"]
        a, b, c, d = [mean(v[i::8]) for i in (2, 3, 6, 7)]
        effect = dict(B_A=b - a, D_C=d - c, D_B=d - b, interaction=d - c - b + a)
        for k, y in effect.items():
            close(y, r["changes"][k])
        contributions = []
        for i, x, edge in zip(
            (j for j in range(24) if j & 2), row["values"], row["edge"], strict=True
        ):
            assert len(x) == 8
            close(x[0], r["prices"]["cut"][i])
            close(x[-1], v[i])
            marg = [0.0, 0.0, 0.0]
            for order in permutations(range(3)):
                mask = 0
                for bit in order:
                    new = mask | (1 << bit)
                    marg[bit] += (x[new] - x[mask]) / 6
                    mask = new
            for observed, reported in zip(marg, edge, strict=True):
                close(observed, reported)
            close(sum(marg), x[-1] - x[0])
            contributions.append(marg)
        avg = list(map(mean, zip(*row["values"], strict=True)))
        values.append(avg)
        ref = mean([x for i, x in enumerate(v) if not i & 2])
        for i, x in enumerate(avg):
            close(x - avg[0], row["mean"][i])
            close(x - ref, row["control"][i])
        result[name] = dict(
            n=row["n"],
            groups=row["groups"],
            effect=effect,
            shapley=list(map(mean, zip(*contributions, strict=True))),
            without_energy_vs_all=avg[5] - avg[7],
            without_energy_vs_cut=avg[5] - avg[0],
            without_energy_vs_refit=avg[5] - ref,
            reported_group_signs_vs_cut=row["signs"][5][3:],
            reported_group_signs_vs_all=row["primary"][3:],
        )
    M = [max(max(p) - p[i] for p in values) for i in range(8)]
    w = [min(p[i] - p[0] for p in values) for i in range(8)]
    for k in range(8):
        close(M[k], data["regret"][k])
        close(w[k], data["worst"][k])
    assert M.index(min(M)) == w.index(max(w)) == 5
    return dict(panels=result, max_regret=M, min_advantage=w)


def utility(x):
    return x - 0.45 * (math.hypot(x - 0.6, 0.35) - 0.35)


def mix(x):
    lo, hi = min(x), max(x)
    price = mean(map(utility, x))
    for _ in range(64):
        mid = (lo + hi) / 2
        if utility(mid) < price:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def market():
    data = read("matched-request")
    rows = data["by_fee"]
    assert data["records"] == 84 and data["simulator"] and data["used_dev"]
    for price, r in zip([0, 1, 4, 16, 64, 256], rows, strict=True):
        assert price == r["fee"] and 0 <= r["released"] <= r["purchased"] <= 84
        assert r["balance"] == 84 * 256 - price * r["purchased"]
    out = {}
    for k, j in [("full", 0), ("positive", 1)]:
        est = {field: mix([r[field] for r in rows[j:]]) for field in data[k]}
        for key, v in est.items():
            close(v, data[k][key])
        out[k] = dict(
            vs_decline=est["after"] - est["before"],
            vs_static=est["after"] - est["static"],
            changes=[
                est[b] - est[a]
                for a, b in [
                    ("before", "disclosed"),
                    ("disclosed", "content"),
                    ("content", "after"),
                ]
            ],
        )
        close(sum(out[k]["changes"]), out[k]["vs_decline"])
    # Hold all conditional decisions fixed, vary the mass at zero fee only.
    increments = [utility(r["after"]) - utility(r["static"]) for r in rows]
    positive = mean(increments[1:])
    assert increments[0] < 0 < positive
    p = positive / (positive - increments[0])
    close(p * increments[0] + (1 - p) * positive, 0)
    out.update(delta_utility=increments, break_even_free_probability=p)
    return out


def intervals():
    out = {}
    for phase in ("training", "evaluation"):
        table = read("interval-" + phase)
        base = read("sure-edit-" + phase)
        assert table["n"] == 8 and table["leaves"] == 584
        agg = {}
        for mode in ["edit", "signal"]:
            prev = None
            for radius in (0, 2, 8, 32, 128, 255):
                row = table["rows"][mode + str(radius)]
                credit = row["credit"]
                for i, g in enumerate(credit):
                    assert (
                        g["n"] == 136
                        and 0 <= g["spent"] <= g["credit"]
                        and 0 <= g["moved"] <= g["funded"] <= 136
                    )
                    if prev:
                        assert all(
                            prev[i][key] >= g[key]
                            for key in ("credit", "moved", "funded", "share", "spent")
                        )
                        assert g["unsafe"] >= prev[i]["unsafe"]
                prev = credit
                for i, key in enumerate(["hard_fixed", "hard_budget", "hard_direct"]):
                    value = row["ce"][i] - base["summaries"]["base"][key]["ce"]
                    close(value, row["gains"][i])
                    assert (
                        0
                        <= row["limit"][int(i == 2)]
                        <= row["worst"][i] + 1e-10
                        <= value + 2e-10
                    )
                    if radius in (0, 255):
                        close(
                            row["ce"][i],
                            base["summaries"][
                                mode + "_sure" if radius == 0 else "base"
                            ][key]["ce"],
                        )
                agg[mode + str(radius)] = [
                    sum(g["unsafe"] for g in credit),
                    sum(g["moved"] for g in credit),
                    row["gains"][1],
                ]
        out[phase] = agg
    return out


def qvi():
    d = read("qualification", CONTROL, SYNTH)
    a = d["directions"]
    assert (
        d["benchmark_rows_read"] == 0 and not d["continuous_or_global_optimality_claim"]
    )
    errors = [
        abs(v["analytic"] - v["central"]) / (1 + abs(v["analytic"]) + abs(v["central"]))
        for v in a["comparisons"]
    ]
    assert len(errors) == a["count"] == 54
    assert max(errors) == a["maximum_scaled_error"]
    roots = [d["initial_metrics"]["root_ce"]]
    for t in d["synthetic_descent"]["updates"]:
        close(roots[-1], -t["loss_before"])
        assert t["loss_after"] < t["loss_before"]
        roots.append(-t["loss_after"])
    return dict(
        n=3,
        real_rows=d["benchmark_rows_read"],
        checks=len(errors),
        max_error=max(errors),
        roots=roots,
        best_archived_static=max(t["root_ce"] for t in d["static_bypass_candidates"]),
    )


if __name__ == "__main__":
    print(
        json.dumps(
            dict(
                head=head(),
                fee=market(),
                interval=intervals(),
                qvi=qvi(),
                sources=files,
            ),
            allow_nan=False,
            indent=1,
        )
    )
