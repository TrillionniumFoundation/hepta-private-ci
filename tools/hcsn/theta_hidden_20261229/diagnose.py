"""Post hoc diagnosis of the public scalar example and a separate Q61 indistinguishability pair."""
import json
import math
from pathlib import Path
import sys
import tempfile
from decimal import localcontext

sys.path.insert(0, str(Path(__file__).resolve().parent))
from issuer import Q, S, canonical, digest, dot, feature, geometry, need, prior_row, save
from fit import predictions
from hia import Kernel, initialize, pack, sse

LOCK = "tools/hcsn/theta_edit_selection_20261229/SELECTION.lock.json"
SHA = "8dc8cb5c5488c133e44345cdc64149643386800122e9b9377d5cf101428a5675"


def truth(t):
    # Only used for the known 81-date exercise. Avoid overflow for large t.
    if t < 80:
        u = math.exp(t) * math.erfc(math.sqrt(t))
    else:
        term = 1.0
        values = [term]
        for k in range(1, 21):
            term *= -(2*k-1) / (2*t)
            values.append(term)
        u = math.fsum(values) / math.sqrt(math.pi * t)
    return u + 0.05 * t * (t-0.2) / (1+t)**3


def forward(rates, row, t):
    return math.fsum(w * math.exp(-r*t) for r, w in zip(rates, row, strict=True))


def l2(a):
    return math.sqrt(math.fsum(x*x for x in a))


def intervals(dates, errors):
    groups = {"early": lambda t: t < 0.01, "inside": lambda t: 0.01 <= t <= 100,
              "late": lambda t: t > 100, "all": lambda t: True}
    return {name: dict(count=sum(test(t) for t in dates),
                       sse=math.fsum(e*e for t, e in zip(dates, errors) if test(t)))
            for name, test in groups.items()}


def indistinguishable(g, engine):
    # The columns coincide at zero and vanish at all other visible dates in Q61.
    rates = g["rates"]
    p = prior_row(g)
    i, j = 96, 100
    move = min(p[i], p[j]) // 4
    need(move > 0 and rates[i] > 5000 and rates[j] > rates[i], "fast pair")
    training = g["train_dates"]
    observed = training + g["retained_dates"]
    grid = [feature(rates, t) for t in observed]
    need(all(x[i] == x[j] == (S if t == 0 else 0) for x,t in zip(grid, observed)), "feature null")
    separated = feature(rates, 0.001)
    need(separated[i] != separated[j], "feature separation")
    output = []
    for sign in (1, -1):
        temp = p.copy()
        temp[i] += sign * move
        temp[j] -= sign * move
        row, _ = engine.transition(p, temp)
        readings = [engine.run(row, x) for x in grid]
        need(readings == [dot(p, x) for x in grid], "indistinguishable")
        output.append(engine.run(row, separated))
        restored, _ = engine.transition(row, p)
        need(pack(restored) == pack(p), "undo")
    gap = abs(output[0] - output[1])
    need(gap > 0, "positive lower bound")
    return dict(indices=[i,j], rates=[rates[i],rates[j]], move_q48=move,
                responses_equal=len(grid), prior_q48=[p[i],p[j]],
                input_at_probe_q61=[separated[i],separated[j]], probe_date=0.001,
                output_q61=output, gap_q61=gap, minimax_absolute=gap/(2*S),
                minimax_squared=gap*gap/(4*S*S))


def diagnose(g, source, kernel):
    raw = (source / LOCK).read_bytes()
    need(digest(raw) == SHA, "selection lock")
    prior = json.loads(raw)
    fixture = prior["fixture"]
    need(g["prior"] == prior["prior"] and all(g[k] == fixture[k] for k in
         ("rates", "train_dates", "retained_dates")), "geometry identity")
    rates, base = g["rates"], g["prior"]
    candidate = {r["id"]: r["candidate"] for r in prior["candidates"] if "candidate" in r}
    train, keep = g["train_dates"], g["retained_dates"]
    lo, hi = math.log(1e-3), math.log(1e3)
    test = [math.exp(lo + k * ((hi-lo) / 80) + 0.013) for k in range(81)]
    y = fixture["train_targets"]
    need(max(abs(truth(t)-z) for t,z in zip(train,y)) < 1e-13, "known target")
    with localcontext() as ctx:
        ctx.prec = 54
        fit = predictions(g, [[round(x*S) for x in y]], test)["rows"][0]
    q = prior_row(g)
    row, moves = kernel.transition(q, fit["positive"]["weights"])
    values = [kernel.run(row, feature(rates, t)) for t in test]
    need(values == fit["positive"]["predictions"], "native agreement")
    kept = [kernel.run(row, feature(rates, t)) for t in keep]
    sampled = [kernel.run(row, feature(rates, t)) for t in train]
    restored, _ = kernel.transition(row, q)
    need(pack(restored) == pack(q), "undo")
    results = {}
    rows = {"prior": base, "original": candidate["original_unregularized"],
            "truncated": candidate["tsvd_1e-8"], "validation_ridge": candidate["ridge_1e-8"],
            "positive": [v/Q for v in row]}
    for name, weights in rows.items():
        if name == "positive":
            predicted = [v/S for v in values]
            learn = [v/S for v in sampled]
            anchors = [v/S for v in kept]
        else:
            predicted = [forward(rates, weights, t) for t in test]
            learn = [forward(rates, weights, t) for t in train]
            anchors = [forward(rates, weights, t) for t in keep]
        errors = [a - truth(t) for a, t in zip(predicted, test)]
        peak = max(range(81), key=lambda k: abs(errors[k]))
        results[name] = dict(segments=intervals(test, errors),
            train_sse=math.fsum((a-b)**2 for a,b in zip(learn, y)),
            update_norm=l2(a-b for a,b in zip(weights,base)), minimum=min(weights),
            nonpositive=sum(a <= 0 for a in weights), peak_date=test[peak],
            peak_error=errors[peak], max_retention=max(abs(a-forward(rates,base,t))
            for t,a in zip(keep, anchors)), drift_if_clock_scaled=abs(
                forward(rates, weights, 0.34) - forward(rates,base,0.34)))
    delta = [a-b for a,b in zip(rows["original"],rows["truncated"])]
    def effect(dates):
        return l2(forward(rates,delta,t) for t in dates)
    s = prior["projected_training_singular_values"]
    ranks = [sum(v > f*s[0] for v in s) for f in (1e-10, 1e-8)]
    need(ranks == [30,28], "critical modes")
    change = dict(ranks=ranks, marginal_singular_values=s[28:30],
                  retained_condition=s[0]/s[29], coefficient_norm=l2(delta), train_norm=effect(train),
                  anchor_norm=effect(keep), test_norm=effect(test), test_over_train=effect(test)/effect(train))
    ratio = results["original"]["segments"]["all"]["sse"] / results["prior"]["segments"]["all"]["sse"]
    pair = indistinguishable(g, kernel)
    return dict(lock_sha256=SHA, original_over_prior=ratio, observations=results,
                direct_difference=change, q48_positive=row, move_maxima=moves,
                indistinguishable=pair, native_reads=kernel.reads, native_writes=kernel.writes)


if __name__ == "__main__":
    initialize(sys.argv[1])
    source = Path(sys.argv[2])
    g = geometry(sys.argv[3])
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as folder:
        result = diagnose(g, source, Kernel(folder, source))
    save(sys.argv[4], canonical(result))
    print("diagnosis SHA256", digest(canonical(result)))
