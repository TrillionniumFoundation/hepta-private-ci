"""Build and check the v2 front obligations, then prove sign simplifications."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import signal
import time
import z3
from binding import bind
from core_model import reference
from model_x64 import Executor
from qualify import Theory

EXPECTED = {
    "model_x64.py": "6944922a449bb9bc2409638118896b7b1613c0c0b1f6e75dae0cd78f24345701",
    "binding.py": "d5f83e118be4f8b2c548afe7f8a32f60c8922b12a5c73f21f4acb0af5fd6aff8",
    "core_model.py": "5a11f1d666fd9a552bea88fbab2970a858f60a8e37237eceba682c9cdceb73fc",
    "qualify.py": "ad95961062a40fecfbaa6ed259a16ebde5bdb8c59e4d3a8ac806261881ecd2d9",
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


def nodes(expression):
    seen, pending, result = set(), [expression], []
    while pending:
        item = pending.pop()
        if item.get_id() in seen:
            continue
        seen.add(item.get_id())
        result.append(item)
        pending.extend(item.children())
    return result


def variables(expression):
    return sorted(str(item) for item in nodes(expression)
                  if z3.is_const(item) and item.decl().kind() == z3.Z3_OP_UNINTERPRETED)


def save_query(path, formulas, ctx):
    solver = z3.Solver(ctx=ctx)
    solver.add(*formulas)
    raw = solver.to_smt2().encode()
    if len(raw) > 16 * 1024**2:
        raise ValueError("query byte budget")
    path.write_bytes(raw)
    return solver, digest(raw)


def check(path, formulas, ctx, expected, timeout_ms):
    solver, query_hash = save_query(path, formulas, ctx)
    solver.set(timeout=timeout_ms)
    started = time.perf_counter()
    result = str(solver.check())
    record = {"query": path.name, "query_sha256": query_hash, "expected": expected,
              "result": result, "timeout_ms": timeout_ms, "seconds": time.perf_counter() - started}
    if result == "unknown":
        record["reason"] = solver.reason_unknown()
    elif result == "sat" and expected == "unsat":
        record["complete_model"] = solver.model().sexpr()
    return record


def prepare(root, output, signs, report):
    if z3.get_version_string() != "4.15.4":
        raise ValueError("requires z3-solver 4.15.4.0")
    for name, expected in EXPECTED.items():
        if digest((root / name).read_bytes()) != expected:
            raise ValueError("reviewed model identity: " + name)
    if digest((root / "native/program.core.json").read_bytes()) != "735b77d8b9fb143c9866c34520674eedab8b6e2f6fd17bc23ad8c9f4f77d976b":
        raise ValueError("reviewed Core identity")
    image = (root / "program.so").read_bytes()
    binding = bind(image, "q32_mul")
    report["binding"] = binding["binding"]
    t = Theory(60000, 2, signs)
    expected_abort, expected_value = reference(z3, "q32_mul", t.words)
    machine = Executor(t, binding, t.words, None, acyclic_scalar_calls=True)
    outcomes = machine.run()
    false = z3.BoolVal(False, ctx=t.ctx)
    coverage = z3.Or(*[row["path"] for row in outcomes], false)
    abort = z3.Or(*[row["path"] for row in outcomes if row["kind"] == "abort"], false)
    value = t.bv(0)
    for row in outcomes:
        value = z3.If(row["path"], row["value"], value)
    image_base = machine.codebase - t.bv(0x1020)
    assumptions = [z3.UGE(machine.sp, 16384), z3.ULE(machine.sp, (1 << 64) - 16),
                   machine.sp & t.bv(15) == 8,
                   z3.UGE(machine.codebase, 0x1020), z3.ULE(machine.codebase, (1 << 64) - 65536),
                   z3.Or(z3.ULE(machine.sp + t.bv(8), image_base),
                         z3.UGE(machine.sp - t.bv(16384), image_base + t.bv(0x3000)))]
    front = [
        ("caller_contract_nonvacuous", z3.BoolVal(True, ctx=t.ctx), "sat"),
        ("native_memory_and_arithmetic_faults", z3.Or(*machine.faults, false), "unsat"),
        ("sysv_stack_alignment_and_preservation", z3.Or(*machine.abi_faults, false), "unsat"),
        ("all_inputs_reach_terminal_outcome", z3.Not(coverage), "unsat"),
    ]
    report["model_counts"] = {"instructions": len(machine.code), "steps": machine.steps,
                              "terminal_paths": len(outcomes), "maximum_stack_bytes": -machine.minimum_stack_offset}
    report["front_obligations"] = []
    for name, violation, expected in front:
        record = check(output / (name + ".smt2"), [*assumptions, violation], t.ctx, expected, 5000)
        report["front_obligations"].append(record)
        write_json(output / "PREPARED.json", report)
        if record["result"] != expected:
            raise RuntimeError("front obligation not established: " + name)
    report["front_four_passed"] = True
    violation = z3.Or(abort != expected_abort, z3.And(z3.Not(abort), value != expected_value))
    _, original_hash = save_query(output / "original_refinement.smt2", [*assumptions, violation], t.ctx)
    _, stronger_hash = save_query(output / "violation_only.smt2", [violation], t.ctx)
    report["factorization"] = {
        "original_query_sha256": original_hash, "stronger_query_sha256": stronger_hash,
        "assumption_variables": variables(z3.And(*assumptions)), "violation_variables": variables(violation),
        "logic": "UNSAT(V) entails UNSAT(A and V), while all four front obligations retain the complete v2 caller conditions",
    }
    replacements = []
    report["sign_lemmas"] = []
    for node in nodes(violation):
        if not z3.is_app_of(node, z3.Z3_OP_SLEQ):
            continue
        left, right = node.children()
        if not z3.is_bv_value(left) or left.as_long() != 0 or not z3.is_app_of(right, z3.Z3_OP_CONCAT):
            continue
        high = right.arg(0)
        if not z3.is_bv_value(high) or high.size() != 1 or right.size() != 64:
            continue
        replacement = z3.BoolVal(high.as_long() == 0, ctx=t.ctx)
        record = check(output / ("sign_lemma_" + str(len(replacements)) + ".smt2"),
                       [node != replacement], t.ctx, "unsat", 1000)
        record.update(expression=node.sexpr(), replacement=str(replacement))
        report["sign_lemmas"].append(record)
        write_json(output / "PREPARED.json", report)
        if record["result"] != "unsat":
            raise RuntimeError("sign rewrite not proved")
        replacements.append((node, replacement))
    pruned = z3.simplify(z3.substitute(violation, *replacements))
    _, pruned_hash = save_query(output / "sign_pruned.smt2", [pruned], t.ctx)
    report["proved_sign_pruning"] = {"original_DAG_nodes": len(nodes(violation)),
                                      "pruned_DAG_nodes": len(nodes(pruned)), "query_sha256": pruned_hash,
                                      "variables": variables(pruned), "sign_lemma_count": len(replacements)}
    multiplications = [{"width": node.size(), "expression": node.sexpr()}
                       for node in nodes(pruned) if z3.is_app_of(node, z3.Z3_OP_BMUL)]
    write_json(output / "MULTIPLICATIONS.json", multiplications)
    report["preparation_complete"] = True


def main():
    signal.alarm(55)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--signs", required=True, choices=("00", "01", "10", "11"))
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    args.out.mkdir(parents=True, exist_ok=False)
    report = {"schema": "hepta.q32.refinement.preparation.v3", "reviewed_sources": EXPECTED,
              "preparation_source_sha256": digest(Path(__file__).read_bytes()), "solver_version": z3.get_version_string(),
              "input_partition": {"fixed_sign_bits": args.signs, "remaining_input_bits": 126},
              "front_four_passed": False, "preparation_complete": False,
              "refinement_status": "pending", "all_obligations_passed": False,
              "scope": "proof preparation and proved rewrites, not a completed refinement result or execution authority"}
    tree = ast.parse((root / "qualify.py").read_text())
    for statement in ast.walk(tree):
        if isinstance(statement, ast.Assign) and isinstance(statement.targets[0], ast.Subscript):
            key = statement.targets[0].slice
            if isinstance(key, ast.Constant) and key.value == "assumptions":
                report["external_contract"] = ast.literal_eval(statement.value)
    try:
        prepare(root, args.out, args.signs, report)
    except Exception as exc:
        report["failure"] = {"type": type(exc).__name__, "message": str(exc)}
    write_json(args.out / "PREPARED.json", report)
    print(json.dumps({k: report.get(k) for k in ["input_partition", "front_four_passed", "preparation_complete", "failure", "proved_sign_pruning"]}), flush=True)
    raise SystemExit(0 if report["preparation_complete"] else 1)


if __name__ == "__main__":
    main()
