"""Independent exact review of the radius-switch Core; no native tool calls.

The oracle below does not import the builder or call its reference function.
The u64 interpreter consumes the frozen Core JSON and is not native execution.
"""
import argparse
from collections import Counter
import copy
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import random

Q = 65536
A_MAX = 1048576
X_MAX = 1099511627775
Q_MAX = 17592186044415
U64_MAX = 18446744073709551615
PARAMS = ("gain", "history", "quotient", "residual", "radius", "side")
ALLOWED = {"const", "int.sub.checked", "int.mul.wrap", "int.add.wrap",
           "compare.ne", "select"}


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False)+"\n").encode()


def ceil_fraction(value):
    return -(-value.numerator//value.denominator)


def oracle(words):
    if (len(words) != 6 or any(type(x) is not int for x in words)
            or any(x < 0 or x > U64_MAX for x in words)):
        raise ValueError("outside the six-u64 ABI")
    a, h, quotient, b, radius, side = words
    if (a > A_MAX or h > X_MAX or quotient > Q_MAX or b > X_MAX
            or radius > X_MAX or side not in (0, 1)):
        return {"status": "trapped"}
    value = F(a, Q)*h
    if quotient != value.numerator//value.denominator:
        return {"status": "trapped"}
    incoming = ceil_fraction(value)+b
    if (side == 1 and incoming < radius) or (side == 0 and incoming > radius):
        return {"status": "trapped"}
    # This formula is intentionally separate from the select/subtract program.
    exact_positive_part = max(F(0), value+b-radius)
    return {"status": "returned", "values": [ceil_fraction(exact_positive_part)]}


class ArithmeticTrap(Exception):
    pass


def interpret(program, words):
    fn, = program["functions"]
    block, = fn["blocks"]
    if (tuple(p["name"] for p in fn["params"]) != PARAMS
            or block["params"] != fn["params"]
            or fn["returns"] != ["u64"] or fn["entry"] != block["id"]
            or any(p["type"] != "u64" for p in fn["params"])):
        raise AssertionError("unexpected scalar ABI")
    if len(words) != 6 or any(type(x) is not int or not 0 <= x <= U64_MAX for x in words):
        raise ValueError("outside the six-u64 ABI")
    values = dict(zip(PARAMS, words))
    try:
        for ins in block["ops"]:
            op = ins["op"]
            if op not in ALLOWED:
                raise AssertionError("unsupported local interpreter operation: "+op)
            args = [values[k] for k in ins["args"]]
            if op == "const":
                result = ins["attrs"]["value"]
                assert type(result) is int and 0 <= result <= U64_MAX
            elif op == "int.sub.checked":
                if args[0] < args[1]:
                    raise ArithmeticTrap()
                result = args[0]-args[1]
            elif op == "int.mul.wrap":
                result = (args[0]*args[1]) & U64_MAX
            elif op == "int.add.wrap":
                result = (args[0]+args[1]) & U64_MAX
            elif op == "compare.ne":
                result = args[0] != args[1]
            elif op == "select":
                assert type(args[0]) is bool
                result = args[1] if args[0] else args[2]
            out, = ins["out"]
            assert out["name"] not in values
            assert (out["type"] == "bool" and type(result) is bool
                    or out["type"] == "u64" and type(result) is int
                    and 0 <= result <= U64_MAX)
            values[out["name"]] = result
        assert block["term"]["op"] == "ret"
        return {"status": "returned",
                "values": [values[k] for k in block["term"]["values"]]}
    except ArithmeticTrap:
        return {"status": "trapped"}


def extended_rows(workload):
    rows = {tuple(c["arguments"]) for c in workload["cases"]}
    rng = random.Random(2026123106)
    for i in range(4096):
        a = rng.randrange((Q if i % 3 == 0 else A_MAX)+1)
        h = rng.randrange(X_MAX+1)
        b = 0 if i % 2 == 0 else rng.randrange(X_MAX+1)
        product = F(a, Q)*h
        q = product.numerator//product.denominator
        incoming = ceil_fraction(product)+b
        options = [0, X_MAX, min(incoming, X_MAX), rng.randrange(X_MAX+1)]
        if incoming:
            options.append(min(incoming-1, X_MAX))
        if incoming < X_MAX:
            options.append(incoming+1)
        radius = options[i % len(options)]
        side = int(incoming >= radius)
        rows.update(((a, h, q, b, radius, 0), (a, h, q, b, radius, 1),
                     (a, h, q+1, b, radius, side),
                     (a, h, q+(1 << 48), b, radius, side)))
        if q:
            rows.add((a, h, q-1, b, radius, side))
    for i, limit in enumerate((A_MAX, X_MAX, Q_MAX, X_MAX, X_MAX, 1)):
        for value in (0, 1, limit, limit+1, (1 << 53)+1, 1 << 63, U64_MAX):
            for side in (0, 1):
                row = [Q, 1, 1, 0, 1, side]
                row[i] = value
                rows.add(tuple(row))
    for a in (0, 1, Q-1, Q, Q+1, A_MAX):
        for h in (0, 1, X_MAX):
            for b in (0, X_MAX):
                exact = F(a, Q)*h
                q, incoming = exact.numerator//exact.denominator, ceil_fraction(exact)+b
                for radius in {0, X_MAX, min(incoming, X_MAX)}:
                    rows.update((a, h, q, b, radius, side) for side in (0, 1))
    return sorted(rows)


def witness_row(a, h, b, radius):
    z = F(a, Q)*h
    quotient = z.numerator//z.denominator
    side = int(ceil_fraction(z)+b >= radius)
    return (a, h, quotient, b, radius, side)


def composition_checks(program):
    rng = random.Random(2026123107)
    branches, maximum_rounding_gap = Counter(), F(0)
    for _ in range(1024):
        c, a = rng.randrange(Q+1), rng.randrange(A_MAX+1)
        m, old_s, b = (rng.randrange(1 << 32) for _ in range(3))
        phase_row = witness_row(c, m, old_s, 0)
        phase = interpret(program, phase_row)
        assert phase == oracle(phase_row)
        h, = phase["values"]
        assert h <= X_MAX
        incoming = ceil_fraction(F(a, Q)*h)+b
        new_s = rng.randrange(min(X_MAX, 2*incoming+4)+1)
        row = witness_row(a, h, b, new_s)
        observed = interpret(program, row)
        assert observed == oracle(row)
        out, = observed["values"]
        alpha, contraction = F(a, Q), F(c, Q)
        phase_rounding = F(h)-contraction*m-old_s
        migration_rounding = F(incoming-b)-alpha*h
        rounding_budget = alpha*phase_rounding+migration_rounding
        continuous = max(F(0), alpha*(contraction*m+old_s)+b-new_s)
        p = alpha*contraction
        d = max(F(0), alpha*old_s+b-new_s)
        assert 0 <= phase_rounding < 1 and 0 <= migration_rounding < 1
        assert continuous <= out <= continuous+rounding_budget
        assert out <= p*m+d+rounding_budget
        assert rounding_budget < alpha+1
        maximum_rounding_gap = max(maximum_rounding_gap, F(out)-continuous)
        branches["d_positive" if d else "d_zero"] += 1
        branches["positive_output" if out else "zero_output"] += 1
    # The physical q=1/2, old S=2, initial H=3 example, unit 1/8.
    phase = interpret(program, witness_row(Q//2, 8, 16, 0))
    assert phase["values"] == [20]
    examples = []
    for radius, expected_m, expected_exit in ((80, 0, 80), (8, 34, 25)):
        boundary_row = witness_row(2*Q, 20, 2, radius)
        excess = interpret(program, boundary_row)
        assert excess["values"] == [expected_m]
        following = interpret(program, witness_row(Q//2, expected_m, radius, 0))
        assert following["values"] == [expected_exit]
        examples.append({"unit":"1/8", "old_phase_exit":"5/2",
                         "incoming":"21/4", "new_radius":str(F(radius, 8)),
                         "new_excess":str(F(expected_m, 8)),
                         "following_phase_exit":str(F(expected_exit, 8))})
    # Up-rounding the radius changes what the returned excess refers to.
    misuse = interpret(program, witness_row(0, 0, 1, 1))
    assert misuse["values"] == [0]
    assert max(F(0), F(1)-F(1, 2)) == F(1, 2) > misuse["values"][0]
    floor_variant = interpret(program, witness_row(0, 0, 1, 0))
    assert floor_variant["values"] == [1]
    return {"cases":1024, "branches":dict(branches),
            "maximum_observed_rounding_gap":str(maximum_rounding_gap),
            "physical_examples":examples,
            "radius_rounding_counterexample":{
                "incoming":"1", "original_real_radius":"1/2",
                "upward_integer_radius":1, "returned_excess":0,
                "actual_excess_above_original_radius":"1/2",
                "upward_radius_safe_only_when_reference_is_redefined":True,
                "floor_radius_excess_bound":1}}


def mutation_checks(program):
    cases = [
        ("remove_quotient_guard", "check_quotient", "remove",
         (Q, 1, (1 << 48)+1, 0, 0, 1)),
        ("remove_side_guard", "check_side", "remove", (Q, 1, 1, 0, 0, 2)),
        ("remove_orientation_check", "distance", "zero", (Q, 1, 1, 0, 0, 0)),
        ("round_down", "round_up", "zero", (1, 1, 0, 0, 0, 1)),
    ]
    results = []
    for name, output, action, row in cases:
        altered = copy.deepcopy(program)
        ops = altered["functions"][0]["blocks"][0]["ops"]
        if action == "remove":
            ops[:] = [o for o in ops if o["out"][0]["name"] != output]
        else:
            for ins in ops:
                if ins["out"][0]["name"] == output:
                    ins["op"], ins["args"], ins["attrs"] = "const", [], {"value":0}
        expected, wrong = oracle(row), interpret(altered, row)
        assert wrong != expected, name
        results.append({"mutation":name, "arguments":list(row),
                        "correct":expected, "mutated":wrong, "detected":True})
    return results


def review(inputs, output):
    root = Path(__file__).resolve().parents[3]
    manifest = json.loads((inputs/"SOURCE_MANIFEST.json").read_bytes())
    expected_files = {"radius_switch_bound.core.json", "workload.json",
                      "objective.json", "cost_policy.json", "CONTRACT.json"}
    assert set(manifest["files"]) == expected_files
    for name, identity in manifest["files"].items():
        raw = (inputs/name).read_bytes()
        assert len(raw) == identity["bytes"]
        assert hashlib.sha256(raw).hexdigest() == identity["sha256"]
    builder = Path(__file__).with_name("build_hia_radius_switch_bound.py")
    assert hashlib.sha256(builder.read_bytes()).hexdigest() == manifest["builder_sha256"]
    program = json.loads((inputs/"radius_switch_bound.core.json").read_bytes())
    workload = json.loads((inputs/"workload.json").read_bytes())
    ops = program["functions"][0]["blocks"][0]["ops"]
    assert len(ops) == 26
    old_builder = Path(__file__).with_name("build_hia_migration_bound.py")
    old_hash_before = hashlib.sha256(old_builder.read_bytes()).hexdigest()
    old_core_path = root/"research/cell_system_review_20261231/hia_migration_bound_inputs/migration_bound.core.json"
    old_core = json.loads(old_core_path.read_bytes())
    baseline_operators = {o["op"] for o in old_core["functions"][0]["blocks"][0]["ops"]}
    assert {o["op"] for o in ops} <= baseline_operators == ALLOWED
    for case in workload["cases"]:
        assert case["function"] == "cell_morphology_radius_switch"
        assert case["expected"] == oracle(case["arguments"])
        assert interpret(program, case["arguments"]) == case["expected"]
    rows = extended_rows(workload)
    counts = Counter()
    for row in rows:
        expected, observed = oracle(row), interpret(program, row)
        assert expected == observed, (row, expected, observed)
        counts[expected["status"]] += 1
    maximum = witness_row(A_MAX, X_MAX, X_MAX, 0)
    assert interpret(program, maximum) == {"status":"returned", "values":[17*X_MAX]}
    composition = composition_checks(program)
    mutations = mutation_checks(program)
    assert hashlib.sha256(old_builder.read_bytes()).hexdigest() == old_hash_before
    report = {
        "schema":"hepta.cell.radius-switch-independent-review.v1",
        "status":"passed",
        "builder_sha256":manifest["builder_sha256"],
        "reviewer_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "core_sha256":manifest["files"]["radius_switch_bound.core.json"]["sha256"],
        "workload_sha256":manifest["files"]["workload.json"]["sha256"],
        "baseline_builder_sha256_unchanged":old_hash_before,
        "baseline_core_sha256":hashlib.sha256(old_core_path.read_bytes()).hexdigest(),
        "operation_count":len(ops), "operators":sorted(ALLOWED),
        "operators_subset_of_existing_affine_core":True,
        "frozen_workload_cases":len(workload["cases"]),
        "independent_unique_cases":len(rows), "case_counts":dict(counts),
        "independent_case_stream_sha256":hashlib.sha256(canonical(rows)).hexdigest(),
        "mismatch_count":0, "composition":composition, "mutations":mutations,
        "bounds":{
            "maximum_gain_history_product":A_MAX*X_MAX,
            "maximum_guarded_quotient_product":Q_MAX*Q,
            "maximum_valid_quotient":16*X_MAX,
            "maximum_incoming_and_answer":17*X_MAX},
        "native_admitted":False, "native_executed":False,
        "agentd_qualified":False, "universal_equivalence_proved":False,
        "scope":"independent Fraction oracle, local u64 interpreter and finite composition/mutation cases only; no native/VM execution, adoption, RSI or performance claim"}
    with output.open("xb") as stream:
        stream.write(json.dumps(report, indent=2, allow_nan=False).encode()+b"\n")
    print(json.dumps({k: report[k] for k in ("status", "operation_count",
        "frozen_workload_cases", "independent_unique_cases", "case_counts",
        "mismatch_count", "core_sha256", "native_executed")}, indent=2))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    base = Path(__file__).resolve().parents[3]/"research/cell_system_review_20261231"
    parser.add_argument("--inputs", type=Path, default=base/"hia_radius_switch_inputs")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    review(args.inputs, args.output)
