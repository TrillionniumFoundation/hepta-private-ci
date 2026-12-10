"""Exact anchored decomposition, no model evaluation, one shared solve.

Reports feature/target-domain, moment, diagonal addition and solver terms.
The diagonal is reconstructed under one correctly rounded FP64 addition;
all other terms use exact arithmetic on the supplied bits.
"""
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path
import sys

from audit_moment_bits import UNIT, integer, rne, require

D = range(8)


def real(x):
    return F(integer(x if isinstance(x, str) else f"{x:016x}"), UNIT)


def mul(a, x):
    return [sum(a[i][j]*x[j] for j in D) for i in D]


def diff(a, b):
    return [x-y for x, y in zip(a, b, strict=True)]


def add_vectors(vectors):
    return [sum(col) for col in zip(*vectors, strict=True)]


def subm(a, b):
    return [diff(x, y) for x, y in zip(a, b, strict=True)]


def parts(src, ridge):
    rows = sorted(src["rows"], key=lambda x: x["row_id"])
    design = [[real(x) for x in row["features_bits_hex"]] + [F(1)] for row in rows]
    y = [real(row["targets_bits_hex"][0]) for row in rows]
    gram = [[sum(v[i]*v[j] for v in design) for j in D] for i in D]
    cross = [sum(v[i]*t for v, t in zip(design, y, strict=True)) for i in D]
    c = src["candidate"]
    theta = [real(x) for x in c["weights_bits_hex"][0] + c["bias_bits_hex"]]
    saved = [[real(src["gram"]["bits"][8*i+j]) for j in D] for i in D]
    saved_cross = [real(x) for x in src["cross"]["bits"]]
    normal = [r[:] for r in gram]
    not_rounded = [r[:] for r in saved]
    arithmetic_input = [r[:] for r in saved]
    for i in range(7):
        normal[i][i] += ridge
        not_rounded[i][i] += ridge
        exact = not_rounded[i][i] * UNIT * UNIT
        require(exact.denominator == 1, "diagonal scale")
        arithmetic_input[i][i] = real(rne(exact.numerator))
    terms = {
        "moment": add_vectors([mul(subm(gram, saved), theta), diff(saved_cross, cross)]),
        "diagonal": mul(subm(not_rounded, arithmetic_input), theta),
        "solver": diff(mul(arithmetic_input, theta), saved_cross),
    }
    require(add_vectors(terms.values()) == diff(mul(normal, theta), cross), "residual identity")
    return {"A": normal, "h": cross, "theta": theta, "terms": terms, "rows": rows}


def solve(a, rhs):
    cols = list(rhs)
    m = [a[i][:] + [rhs[k][i] for k in cols] for i in D]
    for i in D:
        pivot = m[i][i]
        require(pivot > 0, "nonpositive Schur pivot")
        m[i] = [v / pivot for v in m[i]]
        for j in D:
            if j != i:
                x = m[j][i]
                m[j] = [v - x*p for v, p in zip(m[j], m[i], strict=True)]
    ans = {c: [m[i][8+j] for i in D] for j, c in enumerate(cols)}
    for c in cols:
        require(mul(a, ans[c]) == rhs[c], "transport identity")
    return ans


def main(root, v3):
    pins = {}
    def get(prefix, path):
        base = root if prefix == "v2" else v3
        raw = (base / path).read_bytes()
        pins[prefix + "/" + path] = hashlib.sha256(raw).hexdigest()
        return json.loads(raw)

    epoch = get("v2", "EPOCH.json")
    ridge = real(epoch["ridge_bits_hex"])
    baseline = parts(get("v2", "baseline/CASE.json"), ridge)
    old_singleton = get("v2", "MERGED.json")
    old_singleton["rows"] = get("v2", "FLOAT64_PARTITION_CASES.json")["rows"]
    alternatives = {"v2_batch1": parts(old_singleton, ridge)}
    if v3:
        e = get("v3", "EPOCH.json")
        for key in ("ridge_bits_hex", "frozen_parameters", "flow_config", "feature_names",
                    "dataset_sha256", "loss", "penalty", "mask", "source_rows", "target_contract"):
            require(epoch[key] == e[key], "epoch contract differs: " + key)
        alternatives["v3_batch1"] = parts(get("v3", "MERGED.json"), ridge)
    rhs = {}
    domain_changes = {}
    for key, alt in alternatives.items():
        changed = []
        for left, right in zip(baseline["rows"], alt["rows"], strict=True):
            for field in ("row_id", "step", "episode_id", "inputs_bits_hex", "targets_bits_hex",
                          "dt_bits_hex", "boundary_bits_hex"):
                require(left[field] == right[field], "source relation: " + field)
            for i in range(7):
                if left["features_bits_hex"][i] != right["features_bits_hex"][i]:
                    changed.append([left["row_id"], i])
        domain_changes[key] = changed
        rhs[key, "feature"] = diff(diff(baseline["h"], alt["h"]),
                                   mul(subm(baseline["A"], alt["A"]), alt["theta"]))
        for term in ("moment", "diagonal", "solver"):
            rhs[key, term] = diff(baseline["terms"][term], alt["terms"][term])
    transported = solve(baseline["A"], rhs)
    results = {}
    for key, alt in alternatives.items():
        delta = diff(baseline["theta"], alt["theta"])
        scales = [1+max(abs(x), abs(y)) for x, y in zip(baseline["theta"], alt["theta"], strict=True)]
        peak = max(D, key=lambda i: abs(delta[i])/scales[i])
        columns = {name: col for (k, name), col in transported.items() if k == key}
        require(add_vectors(columns.values()) == delta, "exact parameter identity")
        results[key] = {"all_eight_exact_identities": True, "changed_feature_bits": domain_changes[key],
                        "max_scaled_index": peak, "max_scaled_difference": float(abs(delta[peak])/scales[peak]),
                        "theta_delta": [str(x) for x in delta], "scale": [str(x) for x in scales],
                        "contributions": {n: {"exact": [str(x) for x in col],
                                              "signed_at_peak": float(col[peak]),
                                              "signed_scaled_at_peak": float(col[peak]/scales[peak]),
                                              "max_scaled_absolute": float(max(abs(col[i])/scales[i] for i in D))}
                                          for n, col in columns.items()}}
    print(json.dumps({"schema": "hepta.hcsn-anchored-parameter-identity.v1", "reference": "v2_batch2",
                      "direction": "reference minus each alternative, all terms transported by inverse exact reference A",
                      "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                      "shared_integer_oracle_sha256": hashlib.sha256(Path(__file__).with_name("audit_moment_bits.py").read_bytes()).hexdigest(),
                      "inputs_sha256": pins, "ridge_bits_hex": epoch["ridge_bits_hex"],
                      "condition": "reconstructed diagonal assumes a single IEEE nearest-even add, no fused or extended arithmetic",
                      "exact_shared_rational_eliminations": 1, "right_hand_sides": len(rhs),
                      "new_model_calls": 0, "new_float_solver_calls": 0, "comparisons": results},
                     sort_keys=True, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) == 3 else None)

