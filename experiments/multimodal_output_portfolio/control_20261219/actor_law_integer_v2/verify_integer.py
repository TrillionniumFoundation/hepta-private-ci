"""Independent original-matrix, leaf-law, allocator and log checks; no optimizer."""
import ast
import json
import struct
from fractions import Fraction as F


def frac(value):
    return F(int(value[0]), int(value[1]))


def rows(raw):
    return [({j: F(int(n), int(d)) for j, n, d in r["terms"]} if isinstance(r["terms"], list)
             else {int(j): frac(v) for j, v in r["terms"].items()}, frac(r["rhs"])) for r in raw]


def dot(terms, values):
    return sum((v * values[j] for j, v in terms.items()), F(0))


def verify(output, mapping, prior, objective, independent_log_source):
    read = lambda name: json.loads((output / name).read_bytes())
    rec = lambda v: F(int(v["numerator"]), int(v["denominator"]))
    log_ast = ast.parse(independent_log_source)
    log_nodes = [n for n in log_ast.body if isinstance(n, ast.FunctionDef) and n.name == "logarithm"]
    assert len(log_nodes) == 1
    log_scope = {"F": F}
    exec(compile(ast.Module(body=log_nodes, type_ignores=[]), "bound-independent-log", "exec"), log_scope)
    logarithm = log_scope["logarithm"]
    base_e, base_f = rows(mapping["equalities"]), rows(mapping["greater_equal_inequalities"])
    eb = base_e + rows(prior["extra_equalities"]["fixed_root_public_history"])
    ec = base_e + rows(prior["extra_equalities"]["fixed_root_actor_input"])
    baseline = [frac(v) for v in mapping["baseline_occupancy"]]
    extra = []
    for c in range(8):
        for h in range(1, 9):
            n, reach = 9 * c + h, baseline[45 * c + (h - 1) // 2] / 2
            for a in range(5):
                extra.append(({5 * n + a: F(-1)}, -10 * reach / 16))
                extra += [({5 * n + a: F(-2), 5 * n + b: F(-1)}, -22 * reach / 16)
                          for b in range(5) if b != a]
    problem, result, dual = read("PROBLEM.json"), read("RESULT.json"), read("C_K_DUAL_BOUND.json")
    inequalities = base_f + extra
    assert len(eb) == 152 and len(ec) == 272 and len(inequalities) == 1992
    assert rows(problem["K_rows"]) == extra
    assert all(dot(r, baseline) == b for r, b in ec) and all(dot(r, baseline) >= b for r, b in inequalities)
    costs, grid = [], objective["grid"]
    assert grid == 2**192
    for side in (0, 1):
        coefficients = [F(0)] * 360
        for leaf in mapping["leaves"]:
            interval = objective["unique_exponential_intervals"][str(leaf["shifted_exponent_numerator_q32"])]
            coefficients[leaf["variable"]] += frac(leaf["chance"]) * F(interval[side], 8 * grid)
        assert coefficients == [frac(v) for v in objective["cost_lower" if side == 0 else "cost_upper"]]
        costs.append(coefficients)
    y, lam = [frac(v) for v in dual["y"]], [frac(v) for v in dual["lambda"]]
    assert len(y) == 272 and len(lam) == 1992 and min(lam) >= 0
    reduced = [costs[0][j] - sum((r.get(j, F(0)) * w for (r, _), w in zip(ec + inequalities, y + lam)), F(0)) for j in range(360)]
    assert min(reduced) >= 0 and reduced == [frac(v) for v in dual["column_slacks"]]
    lower = sum((b * w for (_, b), w in zip(ec + inequalities, y + lam)), F(0))
    assert lower == frac(dual["cost_lower"])
    assert min(F(v[0], grid) for v in objective["unique_exponential_intervals"].values()) >= F(1, 8192)
    bound = max(lower, F(1, 8192))
    center, ck = F(mapping["center_q32_raw"], mapping["Q"]), result["C_K"]
    assert frac(ck["cost_lower"]) == bound
    assert frac(ck["ce_upper"]) >= center - logarithm(bound)[0]
    base_ce = [rec(objective["baseline_interval"]["ce_interval"][s]) for s in ("lower", "upper")]
    assert frac(ck["quantized_gain_upper"]) == frac(ck["ce_upper"]) - base_ce[0]
    assert frac(ck["unquantized_gain_upper"]) == frac(ck["quantized_gain_upper"]) + F(1, 2**32)
    checks = {"exact_dual_columns": 360, "nonnegative_multipliers": 1992,
              "independently_reconstructed_K_rows": 1600, "baseline_exactly_feasible": True,
              "prior_exponential_intervals_reused_without_new_claim": True,
              "new_optimizer_calls": 0, "new_model_calls": 0}
    if not result["H_K_verified"]:
        assert (output / "H_K_REJECTED_OR_UNKNOWN.json").exists() and result["alias_separation"] is None
        return {**checks, "status": "PASS", "integer_witness": "not established"}
    witness, law, interval = read("H_K_WITNESS.json"), read("H_K_INTERVAL_INPUT.json"), read("H_K_INTERVAL.json")
    values = [frac(v) for v in witness["values"]]
    assert len(values) == 360 and min(values) > 0
    assert all(dot(r, values) == b for r, b in eb)
    slacks = [dot(r, values) - b for r, b in inequalities]
    assert min(slacks) >= 0 and slacks == [frac(v) for v in witness["original_and_K_slacks"]]
    node_counts = []
    for n in range(72):
        reach = sum(values[5 * n:5 * n + 5], F(0))
        rational = [16 * v / reach for v in values[5 * n:5 * n + 5]]
        assert all(v.denominator == 1 for v in rational)
        k = [int(v) for v in rational]
        assert min(k) >= 1 and max(k) <= 10 and sum(k) == 16 and sorted(k) != [1, 1, 1, 3, 10]
        node_counts.append(k)
        if n % 9 == 0:
            assert values[5 * n:5 * n + 5] == baseline[5 * n:5 * n + 5]
    histories = {}
    for group in prior["actual_input_groups"]:
        for node, history in zip(group["nodes"], group["public_histories"], strict=True):
            histories.setdefault(history, []).append(node)
    groups = sorted((sorted(nodes) for nodes in histories.values()), key=min)
    assert len(groups) == 64 and sorted(n for nodes in groups for n in nodes) == list(range(72))
    assert all(all(node_counts[n] == node_counts[nodes[0]] for n in nodes) for nodes in groups)
    suffix_groups = [nodes for nodes in groups if nodes[0] % 9]
    assert problem["groups"] == suffix_groups
    assert witness["counts"] == [v for nodes in suffix_groups for v in node_counts[nodes[0]]]
    means, mass = [[F(0)] * 4 for _ in range(8)], [F(0)] * 8
    assert law["eta_f64_bits"] == "3ff0000000000000" and len(law["atoms"]) == 584
    for leaf, atom in zip(mapping["leaves"], law["atoms"], strict=True):
        weight = frac(leaf["chance"]) * values[leaf["variable"]]
        assert atom["count"] == 1024 * weight and type(atom["count"]) is int and atom["count"] > 0
        assert atom["reward_q32_raw"] == leaf["reward_q32_raw"] and atom["continuation_f64_bits"] == "0000000000000000"
        c = leaf["context"]
        mass[c] += weight
        for m in range(4):
            means[c][m] += weight * frac(leaf["quality"][m])
    assert mass == [1] * 8 and sum(a["count"] for a in law["atoms"]) == 8192
    assert means == [[frac(v) for v in row] for row in witness["quality_means"]]
    for original, (terms, rhs) in zip(mapping["greater_equal_inequalities"], base_f, strict=True):
        if original["kind"] == "quality":
            assert means[original["context"]][original["modality"]] == dot(terms, values) >= rhs
    partition = [sum((c * v for c, v in zip(coefficient, values)), F(0)) for coefficient in costs]
    assert partition == [frac(v) for v in witness["partition_interval"]]
    assert partition == [rec(interval["partition_interval"][s]) for s in ("lower", "upper")]
    assert frac(witness["ce_lower"]) == rec(interval["ce_interval"]["lower"]) <= center - logarithm(partition[1])[1]
    assert rec(interval["ce_interval"]["upper"]) >= center - logarithm(partition[0])[0]
    assert frac(witness["quantized_gain_lower"]) == frac(witness["ce_lower"]) - base_ce[1]
    assert frac(witness["unquantized_gain_lower"]) == frac(witness["quantized_gain_lower"]) - F(1, 2**32)
    words = read("ALLOCATOR_WORDS.json")
    assert len(words["rows"]) == 64 and words["torch_forwards"] == 0 and words["full_1320_enumeration"] is False
    for nodes, row in zip(groups, words["rows"], strict=True):
        p = [F(v) for v in struct.unpack("<5f", bytes.fromhex(row["probabilities_f32le_hex"]))]
        assert min(p) > 0 and sum(p) == 1 and max(p) < 19 * min(p) and frac(row["ratio"]) == max(p) / min(p)
        quotas = [11 * v for v in p]
        floors = [q.numerator // q.denominator for q in quotas]
        winners = sorted(range(5), key=lambda i: (-(quotas[i] - floors[i]), i))[:11 - sum(floors)]
        generated = [1 + floors[i] + int(i in winners) for i in range(5)]
        assert row["nodes"] == nodes and row["counts"] == generated == node_counts[nodes[0]]
    separation = result["alias_separation"]
    assert separation["strict_cost_separation"] == (partition[1] < bound)
    if partition[1] < bound:
        gap = frac(separation["quantized_ce_gap_lower"])
        assert 0 <= gap <= max(F(0), -logarithm(partition[1] / bound)[1])
        assert frac(separation["unquantized_ce_gap_lower"]) == gap - F(1, 2**32)
        assert separation["unquantized_strictly_positive"] == (gap > F(1, 2**32))
    else:
        assert separation["quantized_ce_gap_lower"] is None and separation["unquantized_ce_gap_lower"] is None
    return {**checks, "status": "PASS", "integer_witness": "exactly feasible public law",
            "original_32_floors": True, "physical_K_nodes": 72, "independent_allocator_rows": 64,
            "same_law_atoms": 584, "shared_nn_realization_claimed": False}
