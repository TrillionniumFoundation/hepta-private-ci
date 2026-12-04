"""Exact algebraic witnesses, not a native Hepta fit or an authorized dataset.

Uses Fraction and the fixed CellHead Q24 arithmetic rule. No model, network,
teacher, random search, external package or background worker is involved.
"""

from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import time


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def dot(left, right):
    return sum((a * b for a, b in zip(left, right, strict=True)), F(0))


def predict(head, x):
    return [dot(row, [x, F(1)]) for row in head]


def loss(head, rows):
    return sum((sum((p - t) ** 2 for p, t in zip(predict(head, x), y, strict=True))
                for x, y in rows), F(0))


def objective(head, parent, rows, ridge):
    penalty = sum((a - b) ** 2
                  for arow, brow in zip(head, parent, strict=True)
                  for a, b in zip(arow, brow, strict=True))
    return loss(head, rows) + ridge * penalty


def direction_coefficients(parent, candidate, rows):
    a = F(0)
    b = F(0)
    for x, targets in rows:
        before = predict(parent, x)
        after = predict(candidate, x)
        for old, new, target in zip(before, after, targets, strict=True):
            delta = new - old
            a += delta * delta
            b += (old - target) * delta
    return a, b


def toward_zero_div(numerator, denominator):
    require(denominator > 0, "positive denominator required")
    result = abs(numerator) // denominator
    return result if numerator >= 0 else -result


def round_half_away(value):
    absolute = abs(value)
    rounded = (2 * absolute.numerator + absolute.denominator) // (2 * absolute.denominator)
    return rounded if value >= 0 else -rounded


def freeze(head, scale):
    return [[round_half_away(value * scale) for value in row] for row in head]


def q24_predict(frozen, x_q24, scale):
    return [toward_zero_div(row[0] * x_q24 + row[1] * scale, scale) for row in frozen]


def q24_loss(frozen, rows, scale):
    total = 0
    for x, target in rows:
        x_scaled = x * scale
        require(x_scaled.denominator == 1, "feature is not exactly Q24")
        expected = [t * scale for t in target]
        require(all(t.denominator == 1 for t in expected), "target is not exactly Q24")
        predicted = q24_predict(frozen, int(x_scaled), scale)
        total += sum((p - int(t)) ** 2 for p, t in zip(predicted, expected, strict=True))
    return F(total, scale * scale)


def serial(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {key: serial(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [serial(item) for item in value]
    return value


def main():
    wall_start, cpu_start = time.perf_counter(), time.process_time()
    scale = 1 << 24
    parent = [[F(-3, 4), F(3, 4)], [F(3, 4), F(1, 4)]]
    ridge = F(2)
    training = [(F(-1, 2), [F(0), F(1)])] * 3 + [(F(1, 2), [F(1), F(0)])] * 3
    groups = {"A": [(F(0), [F(1), F(0)])], "B": [(F(1), [F(1), F(0)])]}
    gram = [[sum(z[i] * z[j] for x, _ in training for z in [[x, F(1)]])
             + (ridge if i == j else 0) for j in range(2)] for i in range(2)]
    rhs = [[sum(y[action] * z[j] for x, y in training for z in [[x, F(1)]])
            + ridge * parent[action][j] for j in range(2)] for action in range(2)]
    require(gram[0][1] == gram[1][0] == 0, "this witness has diagonal Gram")
    candidate = [[rhs[i][j] / gram[j][j] for j in range(2)] for i in range(2)]
    require(candidate == [[F(0), F(9, 16)], [F(0), F(7, 16)]], "unconstrained ridge solution")
    directions = {name: direction_coefficients(parent, candidate, rows) for name, rows in groups.items()}
    require(directions["A"] == (F(9, 128), F(3, 32)), "A polynomial differs")
    require(directions["A"][0] > 0 and directions["A"][1] > 0,
            "A must reject every positive real step, without enumerating steps")

    # Hard preservation at x=0 fixes both biases. The remaining scalar normal
    # equation gives slope=(rhs_slope - gram_cross * fixed_bias)/gram_slope.
    constrained = [[(rhs[i][0] - gram[0][1] * parent[i][1]) / gram[0][0], parent[i][1]]
                   for i in range(2)]
    require(constrained == [[F(0), F(3, 4)], [F(0), F(1, 4)]], "constrained solution")
    before = {name: loss(parent, rows) for name, rows in groups.items()}
    unconstrained = {name: loss(candidate, rows) for name, rows in groups.items()}
    after = {name: loss(constrained, rows) for name, rows in groups.items()}
    require(all(after[name] <= before[name] for name in groups), "strict source gate must pass")
    require(objective(constrained, parent, training, ridge) < objective(parent, parent, training, ridge),
            "constrained candidate must improve the actual ridge objective")
    require(objective(candidate, parent, training, ridge) < objective(constrained, parent, training, ridge),
            "unconstrained optimum must retain its objective advantage")
    frozen = {"parent": freeze(parent, scale), "unconstrained": freeze(candidate, scale),
              "constrained": freeze(constrained, scale)}
    for name, head in [("parent", parent), ("unconstrained", candidate), ("constrained", constrained)]:
        require(q24_loss(frozen[name], training, scale) == loss(head, training), "Q24 training witness differs")
        for rows in groups.values():
            require(q24_loss(frozen[name], rows, scale) == loss(head, rows), "Q24 retention witness differs")

    # Rounding a real nullspace update need not keep it in the integer nullspace.
    perfect = [[F(0), F(1)], [F(0), F(0)]]
    exact_null = [[F(1, 3 * scale), F(1) - F(1, scale)], [F(0), F(0)]]
    protected = [(F(3), [F(1), F(0)])]
    require(predict(perfect, F(3)) == predict(exact_null, F(3)), "continuous protection")
    quantized_loss = q24_loss(freeze(exact_null, scale), protected, scale)
    require(quantized_loss == F(1, scale * scale), "Q24 can break exact real preservation")

    # Preserving both x=0 and x=1 outputs imposes delta_bias=0 and
    # delta_slope+delta_bias=0 separately in each output, hence only delta=0.
    protected_basis = [[F(0), F(1)], [F(1), F(1)]]
    determinant = protected_basis[0][0] * protected_basis[1][1] - protected_basis[0][1] * protected_basis[1][0]
    require(determinant != 0, "all-output protection spans the complete affine space")

    source_root = Path("/tmp/hepta-work-53623e2a")
    relative_sources = ["codex-rs/hepta-neuron/src/cell_head.rs",
                        "codex-rs/hepta-neuron/src/cell_head_ridge.rs",
                        "codex-rs/hepta-neuron/src/cell_head_update_source_retention_tests.rs"]
    source_hashes = {path: hashlib.sha256((source_root / path).read_bytes()).hexdigest() for path in relative_sources}
    report = {
        "status": "EXACT_ALGEBRA_AND_Q24_RULE_WITNESSES_PASSED",
        "native_rust_execution": False,
        "authorized_source_or_runtime_batch_constructed": False,
        "new_optimizer_implemented_in_product": False,
        "fixed_source_commit": "d2b83c515900ec7f7b67701344ea7ef72f12cb6f",
        "fixed_source_sha256": source_hashes,
        "scale": scale,
        "parent": parent, "unconstrained_ridge": candidate, "protected_A_ridge": constrained,
        "parent_source_losses": before, "unconstrained_source_losses": unconstrained,
        "protected_A_source_losses": after,
        "direction_polynomials_Aalpha2_plus_2Balpha": directions,
        "any_positive_real_interpolation_fails_A": True,
        "training_loss": {"parent": loss(parent, training), "unconstrained": loss(candidate, training),
                          "protected_A": loss(constrained, training)},
        "ridge_objective": {"parent": objective(parent, parent, training, ridge),
                            "unconstrained": objective(candidate, parent, training, ridge),
                            "protected_A": objective(constrained, parent, training, ridge)},
        "quantized_parameters": frozen,
        "rounding_counterexample": {"continuous_output": predict(exact_null, F(3)),
                                     "rounded_output_q24": q24_predict(freeze(exact_null, scale), 3 * scale, scale),
                                     "rounded_squared_loss": quantized_loss},
        "all_retention_output_protection_rank": 2,
        "all_retention_output_protection_only_zero_update": True,
        "limits": ["Synthetic numerical rows, not a native fit or independent user benefit experiment.",
                   "The no-positive-step proof is over real interpolation; quantized steps may remain unchanged.",
                   "Selecting constraints from evaluated retention makes those observations development data.",
                   "Full-rank no-update proof concerns preserving all outputs, or zero-loss exact real retention."],
        "wall_seconds": time.perf_counter() - wall_start,
        "cpu_seconds": time.process_time() - cpu_start,
    }
    target = Path(__file__).with_name("retention_feasibility_exact_result.json")
    with target.open("x", encoding="utf-8") as handle:
        json.dump(serial(report), handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps({"output": str(target), "status": report["status"],
                      "wall_seconds": report["wall_seconds"], "cpu_seconds": report["cpu_seconds"]}))


if __name__ == "__main__":
    main()
