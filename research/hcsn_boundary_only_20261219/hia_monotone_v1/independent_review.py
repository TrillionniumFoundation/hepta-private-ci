"""Independent rational and emitted-Core audit; never invokes HIA services."""

import argparse
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import json
from math import comb, factorial
from pathlib import Path
import shutil
import time


Q = 1 << 28
R = 4 * Q
UMAX = (1 << 64) - 1
OLD_SOURCE_SHA256 = "81c1e73c5e59d228facaca3e52e1e32915bc43ceaa772a4e4d54002c299043e2"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def rational(value):
    return {"numerator": value.numerator, "denominator": value.denominator}


def decode(value):
    return F(value["numerator"], value["denominator"])


def independent_coefficients(channel):
    # Independently construct powers in x=s/4, then change polynomial basis.
    exp_power = [F((-4) ** k, factorial(k)) for k in range(21)]
    if channel == "call":
        power = exp_power[:]
        power[0] -= 1
        power[1] += 4
    else:
        power = [(exp_power[k] if k <= 20 else F(0)) +
                 (4 * exp_power[k - 1] if k else F(0)) for k in range(22)]
    degree = len(power) - 1
    coefficients = [sum((power[j] * F(comb(k, j), comb(degree, j))
                        for j in range(k + 1)), F(0)) for k in range(degree + 1)]
    recovered = [comb(degree, j) * sum(((-1) ** (j - k) * comb(j, k) * coefficients[k]
                                      for k in range(j + 1)), F(0)) for j in range(degree + 1)]
    assert recovered == power
    rounded = []
    for coefficient in coefficients:
        scaled = coefficient * Q
        whole, remainder = divmod(scaled.numerator, scaled.denominator)
        rounded.append(whole + int(2 * remainder >= scaled.denominator))
    assert all(value >= 0 for value in coefficients)
    assert all((a <= b if channel == "call" else a >= b)
               for a, b in zip(coefficients, coefficients[1:]))
    assert all((a <= b if channel == "call" else a >= b)
               for a, b in zip(rounded, rounded[1:]))
    errors = [abs(F(value, Q) - coefficient) for value, coefficient in zip(rounded, coefficients)]
    assert max(errors) <= F(1, 2 * Q)
    assert rounded[0:2] == ([0, 0] if channel == "call" else [Q, Q])
    if channel == "risk":
        assert max(coefficients) <= 1
    taylor = F(4 ** 21, factorial(21)) * (1 if channel == "call" else 5)
    encoded_error = taylor + F(2 * degree + 1, 2 * Q)
    real_error = encoded_error + F(1, 2 * Q)
    gate = F(4, 10 ** 7) if channel == "call" else F(2, 10 ** 6)
    assert real_error < gate and R * max(rounded) < 1 << 63
    return {"degree": degree, "power_coefficients": [rational(v) for v in power],
            "exact_coefficients": [rational(v) for v in coefficients], "rounded_coefficients": rounded,
            "quantization_errors": [rational(v) for v in errors],
            "power_backtransform_exact": True, "exact_and_integer_order_verified": True,
            "taylor_error": rational(taylor), "encoded_error": rational(encoded_error),
            "nearest_input_error": rational(real_error), "unchanged_gate": rational(gate),
            "product_and_sum_bound": R * max(rounded),
            "de_casteljau_nodes": degree * (degree + 1) // 2,
            "rounded_depth": degree, "call_upper_projection": channel == "call"}


def verify_declared_analytic(derived, declared):
    assert declared["degree"] == derived["degree"]
    assert declared["convex_combinations"] == derived["de_casteljau_nodes"]
    assert declared["checked_arithmetic_operations"] == 4 * derived["de_casteljau_nodes"] + 1
    assert declared["encoded_coefficients"] == derived["rounded_coefficients"]
    assert [decode(x) for x in declared["exact_coefficients"]] == [decode(x) for x in derived["exact_coefficients"]]
    assert [decode(x) for x in declared["coefficient_quantization_error"]] == [decode(x) for x in derived["quantization_errors"]]
    assert decode(declared["polynomial_error"]) == decode(derived["taylor_error"])
    assert decode(declared["encoded_input_error"]) == decode(derived["encoded_error"])
    assert decode(declared["nearest_real_input_error"]) == decode(derived["nearest_input_error"])
    assert declared["largest_product_or_sum_bound"] == derived["product_and_sum_bound"]
    row = [(x, x) for x in derived["rounded_coefficients"]]
    for index, saved in enumerate(declared["levels"], start=1):
        row = [(min(a[0], b[0]), max(a[1], b[1])) for a, b in zip(row, row[1:])]
        assert saved["level"] == index
        assert saved["output_intervals"] == [list(x) for x in row]
        assert saved["largest_product_or_sum_bound"] == R * max(x[1] for x in row)
    assert len(row) == 1 and len(declared["levels"]) == derived["degree"]


def verify_core_exact_algorithm(program, channel, derived):
    assert set(program) == {"schema", "module", "exports", "functions"}
    assert program["schema"] == "hepta.hia.program.v6"
    function, = program["functions"]
    assert program["exports"] == [function["name"]] == [channel + "_q28"]
    assert set(function) == {"name", "params", "returns", "effects", "entry", "blocks"}
    argument, = function["params"]
    assert argument["type"] == "u64" and function["returns"] == ["u64"]
    assert function["effects"] == ["trap"] and function["entry"] == "entry"
    blocks = {b["id"]: b for b in function["blocks"]}
    assert len(blocks) == len(function["blocks"]) == 3
    assert set(blocks) == {"entry", "calculate", "invalid"}
    assert all(set(b) == {"id", "params", "ops", "term"} for b in blocks.values())
    entry, body, invalid = (blocks[name] for name in ("entry", "calculate", "invalid"))
    assert entry["params"] == function["params"]
    assert invalid["params"] == [] and invalid["ops"] == []
    assert invalid["term"] == {"op": "trap", "code": "bounds"}
    defined = {argument["name"]}
    types = {argument["name"]: "u64"}

    def consume(ops, cursor, opcode, args, kind="u64", attrs=None):
        op = ops[cursor]
        assert set(op) == {"op", "args", "out", "attrs"}
        assert op["op"] == opcode and op["args"] == args
        assert op["attrs"] == ({} if attrs is None else attrs)
        out, = op["out"]
        assert set(out) == {"name", "type"} and out["type"] == kind
        assert out["name"] not in defined
        assert all(name in defined for name in args)
        defined.add(out["name"])
        types[out["name"]] = kind
        return out["name"]

    maximum = consume(entry["ops"], 0, "const", [], attrs={"value": R})
    valid = consume(entry["ops"], 1, "compare.le", [argument["name"], maximum], "bool")
    assert len(entry["ops"]) == 2
    assert entry["term"] == {"op": "branch", "cond": valid,
        "then": {"target": "calculate", "args": [argument["name"]]},
        "else": {"target": "invalid", "args": []}}
    margin, = body["params"]
    assert margin["type"] == "u64" and margin["name"] not in defined
    defined.add(margin["name"])
    types[margin["name"]] = "u64"
    ops = body["ops"]
    denominator = consume(ops, 0, "const", [], attrs={"value": R})
    complement = consume(ops, 1, "int.sub.checked", [denominator, margin["name"]])
    cursor, row = 2, []
    for coefficient in derived["rounded_coefficients"]:
        row.append(consume(ops, cursor, "const", [], attrs={"value": coefficient}))
        cursor += 1
    while len(row) > 1:
        following = []
        for left, right in zip(row, row[1:]):
            lhs = consume(ops, cursor, "int.mul.checked", [complement, left])
            rhs = consume(ops, cursor + 1, "int.mul.checked", [margin["name"], right])
            total = consume(ops, cursor + 2, "int.add.checked", [lhs, rhs])
            following.append(consume(ops, cursor + 3, "int.div.checked", [total, denominator]))
            cursor += 4
        row = following
    value = row[0]
    if channel == "call":
        below = consume(ops, cursor, "compare.le", [value, margin["name"]], "bool")
        value = consume(ops, cursor + 1, "select", [below, value, margin["name"]])
        cursor += 2
    assert cursor == len(ops) and body["term"] == {"op": "ret", "values": [value]}
    return {"single_function_and_export": True, "only_u64_and_bool_values": True,
        "guard_dominates_arithmetic": True, "acyclic_graph": {"entry": ["calculate", "invalid"], "calculate": [], "invalid": []},
        "canonical_integer_recurrence_matched": True, "ssa_values": len(defined),
        "checked_arithmetic_operations": 4 * derived["de_casteljau_nodes"] + 1,
        "exceeds_parent_reported_64_operation_native_profile": 4 * derived["de_casteljau_nodes"] + 1 > 64,
        "opcode_counts": dict(Counter(op["op"] for block in blocks.values() for op in block["ops"])),
        "hia_admission_or_native_execution": False}


def interpret_core(program, argument):
    if type(argument) is not int or not 0 <= argument <= UMAX:
        raise ValueError("outside the declared unsigned ABI")
    function, = program["functions"]
    blocks = {b["id"]: b for b in function["blocks"]}
    current, arguments, counts = function["entry"], [argument], Counter()
    for _ in range(3):
        block = blocks[current]
        values = {p["name"]: value for p, value in zip(block["params"], arguments)}
        for op in block["ops"]:
            code = op["op"]
            args = [values[name] for name in op["args"]]
            counts[code] += 1
            if code == "const":
                value = op["attrs"]["value"]
            elif code == "compare.le":
                value = args[0] <= args[1]
            elif code == "select":
                value = args[1] if args[0] else args[2]
            elif code == "int.sub.checked":
                value = args[0] - args[1]
            elif code == "int.add.checked":
                value = args[0] + args[1]
            elif code == "int.mul.checked":
                value = args[0] * args[1]
            elif code == "int.div.checked":
                if args[1] == 0:
                    return {"status": "trapped"}, dict(counts)
                value = args[0] // args[1]
            else:
                raise AssertionError(code)
            out, = op["out"]
            if out["type"] == "bool":
                assert type(value) is bool
            else:
                assert out["type"] == "u64" and type(value) is int
                if not 0 <= value <= UMAX:
                    return {"status": "trapped"}, dict(counts)
            values[out["name"]] = value
        term = block["term"]
        if term["op"] == "ret":
            return {"status": "returned", "values": [values[name] for name in term["values"]]}, dict(counts)
        if term["op"] == "trap":
            return {"status": "trapped"}, dict(counts)
        edge = term["then"] if values[term["cond"]] else term["else"]
        current, arguments = edge["target"], [values[name] for name in edge["args"]]
    raise AssertionError("verified acyclic graph exceeded its block bound")


def rational_de_casteljau(derived, argument, channel):
    x = F(argument, R)
    row = derived["rounded_coefficients"][:]
    while len(row) > 1:
        fractions = [(1 - x) * a + x * b for a, b in zip(row, row[1:])]
        row = [v.numerator // v.denominator for v in fractions]
    return min(argument, row[0]) if channel == "call" else row[0]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("generated")
    parser.add_argument("output")
    args = parser.parse_args()
    started = time.perf_counter()
    directory = Path(__file__).resolve().parent
    generated = Path(args.generated)
    destination = Path(args.output)
    destination.mkdir(parents=True, exist_ok=False)
    snapshots = destination / "sources"
    snapshots.mkdir()
    artifacts = destination / "generated"
    artifacts.mkdir()
    source_names = ["monotone.py", "proof.py", "build_core.py", "independent_review.py"]
    for optional in ("ARITHMETIC_PROOF_ZH.md", "WORKLOAD_PROTOCOL.json"):
        if (directory / optional).exists():
            source_names.append(optional)
    source_identities = {}
    for name in source_names:
        shutil.copy2(directory / name, snapshots / name)
        source_identities[name] = digest(directory / name)
    old_path = directory.parent / "hia_channels_v1/fixed_point.py"
    shutil.copy2(old_path, snapshots / "old_v1_fixed_point.py")
    manifest = json.loads((generated / "artifact_manifest.json").read_text())
    generated_identities = {}
    for name in [*manifest["generated"], "artifact_manifest.json"]:
        path = generated / name
        shutil.copy2(path, artifacts / name)
        generated_identities[name] = {"sha256": digest(path), "bytes": path.stat().st_size}
    freeze = {"utc_start": datetime.now(timezone.utc).isoformat(), "sources": source_identities,
        "generated": generated_identities, "old_v1_source_sha256": digest(old_path),
        "scope": "Independent exact rational and structural Core review; no HIA service, new qualification, or native execution"}
    dump(destination / "SOURCE_INPUT_FREEZE.json", freeze)
    raw = {"derived": {}, "core_structure": {}, "workload_replay": [], "old_counterexample_replay": [], "failures": []}
    try:
        assert digest(old_path) == OLD_SOURCE_SHA256
        for name, identity in manifest["sources"].items():
            assert source_identities[name] == identity, name
        for name, identity in manifest["generated"].items():
            assert generated_identities[name] == identity, name
        analytic = json.loads((artifacts / "analytic_bounds.json").read_text())
        assert analytic["abi"] == "u64 -> u64" and analytic["encoded_domain"] == [0, R]
        programs = {}
        for channel in ("call", "risk"):
            derived = independent_coefficients(channel)
            raw["derived"][channel] = derived
            verify_declared_analytic(derived, analytic["channels"][channel])
            program = json.loads((artifacts / (channel + "_program.json")).read_text())
            programs[channel] = program
            raw["core_structure"][channel] = verify_core_exact_algorithm(program, channel, derived)
            workload = json.loads((artifacts / (channel + "_workload.json")).read_text())
            assert workload["schema"] == "hepta.hia.agent.workload.v1" and len(workload["cases"]) <= 512
            for index, case in enumerate(workload["cases"]):
                assert case["function"] == channel + "_q28" and len(case["arguments"]) == 1
                observed, counts = interpret_core(program, case["arguments"][0])
                raw["workload_replay"].append({"channel": channel, "index": index, "case": case,
                    "observed": observed, "opcode_counts": counts, "passed": observed == case["expected"]})
                assert observed == case["expected"], (channel, index)
                if observed["status"] == "trapped":
                    assert not any(name.startswith("int.") for name in counts)
        old_source = snapshots / "old_v1_fixed_point.py"
        old_namespace = {"__name__": "old_q28_independent_review"}
        exec(compile(old_source.read_text(), str(old_source), "exec"), old_namespace)
        for channel, pair in (("call", (15, 16)), ("risk", (67108864, 67108865))):
            original = old_namespace[channel + "_q28"]
            before = [original(value) for value in pair]
            after = [interpret_core(programs[channel], value)[0]["values"][0] for value in pair]
            independently_replayed = [rational_de_casteljau(raw["derived"][channel], value, channel) for value in pair]
            assert after == independently_replayed
            assert (before[0] > before[1] and after[0] <= after[1]) if channel == "call" else (
                before[0] < before[1] and after[0] >= after[1])
            raw["old_counterexample_replay"].append({"channel": channel, "inputs": list(pair),
                "old_v1_outputs_unchanged": before, "new_core_outputs": after,
                "independent_rational_node_replay": independently_replayed, "passed": True})
    except Exception as error:
        raw["failures"].append({"type": type(error).__name__, "message": str(error)})
    unchanged = all(digest(directory / name) == identity for name, identity in source_identities.items())
    generated_unchanged = all(digest(generated / name) == identity["sha256"] for name, identity in generated_identities.items())
    dump(destination / "RAW_REVIEW.json", raw)
    summary = {"independent_channels": len(raw["derived"]), "exact_coefficient_count": sum(
            len(value["rounded_coefficients"]) for value in raw["derived"].values()),
        "all_rational_and_structural_checks_passed": not raw["failures"] and len(raw["core_structure"]) == 2,
        "workload_cases": len(raw["workload_replay"]), "workload_cases_passed": sum(x["passed"] for x in raw["workload_replay"]),
        "old_counterexamples_preserved_and_fixed": len(raw["old_counterexample_replay"]),
        "source_identity_unchanged": unchanged, "generated_identity_unchanged": generated_unchanged,
        "old_v1_source_unchanged": digest(old_path) == OLD_SOURCE_SHA256,
        "failures": raw["failures"], "wall_seconds_after_imports": time.perf_counter() - started,
        "hia_tool_calls": 0, "native_executions": 0, "new_qualification_claimed": False}
    summary["passed"] = bool(summary["all_rational_and_structural_checks_passed"] and unchanged and
        generated_unchanged and summary["old_v1_source_unchanged"] and len(raw["old_counterexample_replay"]) == 2)
    dump(destination / "SUMMARY.json", summary)
    dump(destination / "FILES.json", {str(path.relative_to(destination)): {"sha256": digest(path), "bytes": path.stat().st_size}
         for path in sorted(destination.rglob("*")) if path.is_file() and "__pycache__" not in path.parts})
    print(json.dumps(summary, indent=2))
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
