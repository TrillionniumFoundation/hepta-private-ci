"""FIT-head inference and DEV-only portfolio selection; no TEST label interface."""
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import sys
import numpy as np

DENOM = 1 << 48


def write(path, value):
    with Path(path).open("x") as handle:
        json.dump(value, handle, sort_keys=True, separators=(",", ":"), allow_nan=False)
        handle.write("\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def table48(values):
    values = [Fraction.from_float(float(v)) for v in values]
    assert min(values) >= 0 and sum(values) > 0
    exact = [DENOM * v / sum(values) for v in values]
    counts = [v.numerator // v.denominator for v in exact]
    ranking = sorted(range(len(counts)), key=lambda j: (-(exact[j] - counts[j]), j))
    for j in ranking[:DENOM - sum(counts)]:
        counts[j] += 1
    assert sum(counts) == DENOM
    return counts


def predict(model, context, mask, gram):
    x = np.r_[np.asarray(context), [float(bool(mask & (1 << j))) for j in range(4)]]
    z = (x - model["center"]) / model["scale"]
    y = z @ np.asarray(model["weights"]) + model["intercept"]
    n = len(model["active"])
    sorted_y = np.sort(y[n:])[::-1]
    threshold = (np.cumsum(sorted_y) - 1) / np.arange(1, n + 1)
    last = np.flatnonzero(sorted_y > threshold)[-1]
    p0 = np.asarray(table48(np.maximum(y[n:] - threshold[last], 0))) / DENOM
    p1 = np.eye(n)[int(np.argmin(y[:n]))]
    d = p1 - p0
    d2 = float(d @ gram @ d)
    assert d2 >= -2e-12
    low, high = 1 / (2 + 5 / 76 + 3 / 16), 1 / (1 + 5 / 76 + 3 / 16)
    predicted_w = np.clip(y[:n], low, high)
    return dict(p0=p0, p1=p1, D=max(0.0, d2),
                delta_w=float(d @ predicted_w),
                linear=float(2 * d @ (gram @ p0 - np.clip(y[n:] @ gram, 0, 1))))


def conditional_lambda(prediction, family, price):
    dw, d2 = prediction["delta_w"], prediction["D"]
    linear = 0.0 if family == "centered_proxy" else prediction["linear"]
    if price == "zero":
        return float(dw < 0)
    if price == "infinity":
        return float(linear < 0) if d2 < 1e-14 else float(np.clip(-linear / (2 * d2), 0, 1))
    slope = dw + price * linear
    if d2 < 1e-14:
        return float(slope < 0)
    return float(np.clip(-slope / (2 * price * d2), 0, 1))


def measure(coefficients, lambdas):
    weights = np.array([r["mass"] for r in coefficients], dtype=np.float64)
    weights /= weights.sum()
    w = np.array([r["W0"] for r in coefficients])
    dw = np.array([r["delta_W"] for r in coefficients])
    r0 = np.array([r["R0"] for r in coefficients])
    linear = np.array([r["L"] for r in coefficients])
    d2 = np.array([r["D"] for r in coefficients])
    t = np.asarray(lambdas)
    return dict(W=float(weights @ (w + t * dw)),
                R=float(weights @ (r0 + linear * t + d2 * t * t)))


def optimal_constant(coefficients, cap):
    weights = np.array([r["mass"] for r in coefficients], dtype=np.float64)
    weights /= weights.sum()
    a, b, c, dw = [float(weights @ np.array([r[k] for r in coefficients]))
                   for k in ("D", "L", "R0", "delta_W")]
    minimum = float(np.clip(-b / (2 * a), 0, 1)) if a > 1e-14 else float(b < 0)
    if a * minimum**2 + b * minimum + c > cap:
        return minimum, False
    # Monotone bisection around the convex minimum includes the entire interval.
    left, right = 0.0, 1.0
    if c > cap:
        lo, hi = 0.0, minimum
        for _ in range(64):
            mid = (lo + hi) / 2
            if a * mid**2 + b * mid + c <= cap:
                hi = mid
            else:
                lo = mid
        left = hi
    if a + b + c > cap:
        lo, hi = minimum, 1.0
        for _ in range(64):
            mid = (lo + hi) / 2
            if a * mid**2 + b * mid + c <= cap:
                lo = mid
            else:
                hi = mid
        right = lo
    return (right if dw < 0 else left), True


def choose(candidates, cap):
    feasible = [r for r in candidates if r["metrics"]["R"] <= cap + 1e-12]
    if feasible:
        return min(feasible, key=lambda r: (r["metrics"]["W"], r["metrics"]["R"], r["id"])), True
    return min(candidates, key=lambda r: (r["metrics"]["R"], r["metrics"]["W"], r["id"])), False


def learn(inputs, output):
    inputs, output = Path(inputs), Path(output)
    output.mkdir(exist_ok=False)
    manifest = json.loads((inputs / "MANIFEST.json").read_text())
    for filename, digest in manifest.items():
        assert sha(inputs / filename) == digest, filename
    plan = json.loads((inputs / "PROTOCOL.json").read_text())
    prices = ["zero", *np.logspace(-4, 4, 81).tolist(), "infinity"]
    selections, records = [], []
    for fold in range(4):
        data = json.loads((inputs / f"fold-{fold}.json").read_text())
        model, gram = data["model"], np.asarray(data["gram"])
        dev, test, co = data["dev_contexts"], data["test_contexts"], data["dev_coefficients"]
        assert [r["index"] for r in dev] == [r["index"] for r in co]
        assert set(r["index"] for r in dev).isdisjoint(r["index"] for r in test)
        pd = [predict(model, r["context"], r["mask"], gram) for r in dev]
        pt = [predict(model, r["context"], r["mask"], gram) for r in test]
        candidates = []
        for family in plan["candidate_families"]:
            for pi, price in enumerate(prices):
                ts = [conditional_lambda(p, family, price) for p in pd]
                candidates.append(dict(id=f"{family}-{pi:03d}", family=family,
                                       price=price, metrics=measure(co, ts)))
        deployed = {}
        fold_selection = dict(fold=fold, candidates=candidates, choices={})
        for cap in plan["caps"]:
            tag = f"r{round(cap * 100):03d}"
            best, feasible = choose(candidates, cap)
            constant, constant_ok = optimal_constant(co, cap)
            baseline = dict(id="optimal_constant", family="constant", constant=constant,
                            metrics=measure(co, [constant] * len(co)))
            union, union_ok = choose([best, baseline], cap)
            fold_selection["choices"][tag] = dict(conditional=best, constant=baseline, union=union,
                                                   conditional_feasible=feasible,
                                                   constant_feasible=constant_ok, union_feasible=union_ok)
            deployed[f"constant_{tag}"] = [constant] * len(test)
            deployed[f"conditional_{tag}"] = [conditional_lambda(p, best["family"], best["price"]) for p in pt]
            deployed[f"union_{tag}"] = (deployed[f"constant_{tag}"] if union["family"] == "constant"
                                         else deployed[f"conditional_{tag}"])
        for i, (row, p) in enumerate(zip(test, pt, strict=True)):
            all_t = dict(distribution=0.0, atom=1.0, **{k: v[i] for k, v in deployed.items()})
            policies = {}
            for name, t in all_t.items():
                counts = table48((1 - t) * p["p0"] + t * p["p1"])
                policies[name] = dict(lambda_value=t, counts={str(j): n for j, n in zip(model["active"], counts) if n})
            records.append(dict(index=row["index"], fold=fold, mask=row["mask"],
                                public_sha256=row["public_sha256"], policies=policies))
        selections.append(fold_selection)
    assert len(records) == len({r["index"] for r in records}) == 410
    write(output / "DEV_SELECTION.json", selections)
    write(output / "FROZEN_TABLES.json", records)
    write(output / "FREEZE.json", dict(inputs=sha(inputs / "MANIFEST.json"),
          protocol=sha(inputs / "PROTOCOL.json"), source=sha(__file__),
          files={p.name: sha(p) for p in sorted(output.iterdir())},
          test_labels_received=False, new_encoder_calls=0, new_core_steps=0, new_optimizer_steps=0))
    print(json.dumps(dict(status="frozen", output=str(output), policies=8, contexts=410)), flush=True)


if __name__ == "__main__":
    learn(*sys.argv[1:])
