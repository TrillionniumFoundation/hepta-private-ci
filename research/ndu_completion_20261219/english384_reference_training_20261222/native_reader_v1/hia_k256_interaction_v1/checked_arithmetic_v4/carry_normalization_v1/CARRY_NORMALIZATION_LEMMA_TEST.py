"""Four fixed carry queries; no Core/ELF execution and no multiplication assumptions."""
import argparse
import hashlib
import json
import os
import time
from pathlib import Path

ORIGINAL = Path("/home/qian/.cache/ndu-hia-checked-arithmetic-282018-v4/artifact_partition_run_v1/queries/04-terminal_pair_04_09.smt2")
ORIGINAL_PIN = (8185, "06d27ccdb1ae22c71840515fb2076f3bb861ae56033f63e597c43a987c96d41a")
QUERY_NAMES = ("wide64_increment_never_overflows", "split_guard_equals_wide64_trap",
               "wrong_drop_high_carry", "wrong_nonstrict_upper_bound")
EXPECTED = ("unsat", "unsat", "sat", "sat")


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read_original():
    need(ORIGINAL.resolve(strict=True) == ORIGINAL and not ORIGINAL.is_symlink(), "original real path")
    before = ORIGINAL.stat()
    need(before.st_size == ORIGINAL_PIN[0], "original size")
    raw = ORIGINAL.read_bytes()
    after = ORIGINAL.stat()
    fields = ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid", "st_nlink",
              "st_size", "st_mtime_ns", "st_ctime_ns")
    metadata = [str(getattr(before, k)) for k in fields]
    need(metadata == [str(getattr(after, k)) for k in fields]
         and (len(raw), pin(raw)["sha256"]) == ORIGINAL_PIN, "original full pin/metadata")
    return raw, {"path": str(ORIGINAL), **pin(raw), "metadata": metadata}


def write_new(path, raw, cap):
    need(len(raw) <= cap, "retained output size")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        need(stream.write(raw) == len(raw), "complete output write")
        stream.flush()
        os.fsync(stream.fileno())
    need(path.read_bytes() == raw, "complete output readback")
    return pin(raw)


def dump(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def original_instance(z, theory, raw, check):
    statements = z.parse_smt2_string(raw.decode("utf-8"), ctx=theory.ctx)
    check("five_original_assertions", len(statements) == 5)
    check("original_violation_is_true", z.is_true(z.simplify(statements[4])))
    pending, seen, matches = [statements[3]], set(), []
    while pending:
        theory.check_time()
        node = pending.pop()
        if node.get_id() in seen:
            continue
        seen.add(node.get_id())
        check_limit = len(seen) <= 8192
        need(check_limit, "original AST node bound")
        pending.extend(node.children())
        if not z.is_not(node) or not z.is_or(node.arg(0)) or node.arg(0).num_args() != 2:
            continue
        comparison = node.arg(0).arg(1)
        if comparison.decl().kind() != z.Z3_OP_ULEQ or comparison.num_args() != 2:
            continue
        q, low_sum = comparison.children()
        if not z.is_bv(q) or q.size() != 47 or low_sum.decl().kind() != z.Z3_OP_BADD:
            continue
        if low_sum.num_args() != 2 or not z.eq(low_sum.arg(0), q):
            continue
        inc = low_sum.arg(1)
        if inc.decl().kind() != z.Z3_OP_ITE or inc.size() != 47:
            continue
        if not (z.is_bv_value(inc.arg(1)) and inc.arg(1).as_long() == 0
                and z.is_bv_value(inc.arg(2)) and inc.arg(2).as_long() == 1):
            continue
        predicate = inc.arg(0)
        a = z.Concat(z.BitVecVal(0, 17, ctx=theory.ctx), q)
        b = z.If(predicate, theory.bv(0), theory.bv(1))
        total = a + b
        expected = z.Not(z.Or(z.Not(z.Extract(63, 47, total) == z.BitVecVal(0, 17, ctx=theory.ctx)),
                              z.ULE(q, q + z.If(predicate, z.BitVecVal(0, 47, ctx=theory.ctx),
                                               z.BitVecVal(1, 47, ctx=theory.ctx)))))
        if z.eq(node, expected):
            matches.append((node, q, predicate, a, b))
    check("exactly_one_same_q_same_predicate_split_trap", len(matches) == 1)
    node, q, predicate, a, b = matches[0]
    check("original_guard_becomes_false_after_one_proved_rewrite",
          z.is_false(z.simplify(z.substitute(statements[3], (node, z.BoolVal(False, ctx=theory.ctx))))))
    value = theory.normalized(a + b, "u64")
    folded = theory.checked_add_trap(value, a, b, "u64")
    check("new_source_folds_actual_wide_trap", z.is_false(folded))
    certificate = theory.add_range_folds[-1]
    check("actual_bounds_use_64_bit_strict_limit",
          certificate["logical_width"] == 64
          and certificate["upper_a"] == str((1 << 47) - 1)
          and certificate["upper_b"] == "1"
          and certificate["upper_sum"] == str(1 << 47)
          and certificate["strict_limit"] == str(1 << 64)
          and certificate["assumptions_added"] == [])
    return {"original_query": {**pin(raw), "utf8": raw.decode("utf-8")},
            "matched_split_trap_smt2": node.sexpr(),
            "same_q_smt2": q.sexpr(), "same_predicate_smt2": predicate.sexpr(),
            "wide64_trap_smt2": z.ULT(value, a).sexpr(),
            "replacement_smt2": "false", "certificate": certificate,
            "ast_nodes_visited": len(seen), "input_domain_assumptions_added": [],
            "identity_basis": "universal free-q/p lemma instantiated by identical ASTs"}


def run(z, Theory, out, raw, report, started):
    theory = Theory(z, timeout_ms=12000)
    theory.deadline = min(theory.deadline, started + 12.0)
    def check(name, ok):
        report["checks"].append({"name": name, "passed": bool(ok)})
        need(ok, name)
        theory.check_time()
    report["original_transform"] = original_instance(z, theory, raw, check)
    q = z.BitVec("q47", 47, ctx=theory.ctx)
    p = z.Bool("round_down", ctx=theory.ctx)
    a = z.ZeroExt(17, q)
    b64 = z.If(p, theory.bv(0), theory.bv(1))
    b47 = z.If(p, z.BitVecVal(0, 47, ctx=theory.ctx), z.BitVecVal(1, 47, ctx=theory.ctx))
    total = a + b64
    wide_trap = z.ULT(total, a)
    split_trap = z.Not(z.Or(z.Not(z.Extract(63, 47, total) == z.BitVecVal(0, 17, ctx=theory.ctx)),
                           z.ULE(q, q + b47)))
    check("zero_ext_upper", theory.unsigned_upper(a, [128]) == (1 << 47) - 1)
    check("concat_upper", theory.unsigned_upper(z.Concat(z.BitVecVal(0, 17, ctx=theory.ctx), q), [128]) == (1 << 47) - 1)
    check("ite_upper", theory.unsigned_upper(b64, [128]) == 1)
    check("free_lemma_trap_folds", z.is_false(theory.checked_add_trap(theory.normalized(total, "u64"), a, b64, "u64")))
    x = z.BitVec("full64", 64, ctx=theory.ctx)
    check("unknown_full_range", theory.unsigned_upper(x, [128]) == (1 << 64) - 1)
    check("multiplication_not_inspected", theory.unsigned_upper(x * x, [128]) == (1 << 64) - 1)
    check("exhausted_bound_falls_back", theory.unsigned_upper(a, [0]) == (1 << 64) - 1)
    xv = theory.normalized(x + theory.bv(1), "u64")
    check("unknown_width_overflow_keeps_original", z.eq(theory.checked_add_trap(xv, x, theory.bv(1), "u64"), z.ULT(xv, x)))
    maximum = theory.bv((1 << 64) - 1)
    boundary = theory.normalized(maximum + theory.bv(1), "u64")
    check("sum_equal_limit_keeps_original", z.eq(theory.checked_add_trap(boundary, maximum, theory.bv(1), "u64"),
                                                z.ULT(boundary, maximum)))
    queries = (wide_trap, z.Xor(split_trap, wide_trap),
               z.Not(z.ULE(q, q + b47)), z.ULT(maximum + theory.bv(1), maximum))
    for index, (name, formula, expected) in enumerate(zip(QUERY_NAMES, queries, EXPECTED)):
        theory.check_time()
        solver = z.Solver(ctx=theory.ctx)
        solver.add(formula)
        encoded = (solver.sexpr() + "\n(check-sat)\n").encode()
        filename = "%02d-%s.smt2" % (index, name)
        query_pin = write_new(out / filename, encoded, 65536)
        theory.check_time()
        milliseconds = min(2000, max(1, int((theory.deadline - time.monotonic()) * 1000)))
        solver.set(timeout=milliseconds)
        before = time.monotonic()
        answer = str(solver.check())
        row = {"name": name, "expected": expected, "result": answer,
               "query_file": filename, "query_pin": query_pin, "solver_timeout_ms": milliseconds,
               "elapsed_seconds": time.monotonic() - before,
               "reason_unknown": solver.reason_unknown() if answer == "unknown" else None}
        if answer == "sat":
            model = solver.model()
            if index == 2:
                row["counterexample"] = {"q47": str(model.eval(q, model_completion=True).as_long()),
                                         "round_down": z.is_true(model.eval(p, model_completion=True))}
            else:
                row["counterexample"] = {"a64": str((1 << 64) - 1), "b64": "1", "wrapped_sum": "0"}
        report["queries"].append(row)
        write_new(out / (filename + ".result.json"), dump(row), 4096)
        check(name + "_expected_result", answer == expected)
        if index == 2:
            check("wrong_drop_high_exact_boundary", row["counterexample"] == {"q47": str((1 << 47) - 1),
                                                                           "round_down": False})
    check("four_queries_once", [x["name"] for x in report["queries"]] == list(QUERY_NAMES))
    report["shared_deadline_seconds"] = 12
    report["per_query_timeout_ms"] = 2000
    report["normalization_records"] = theory.add_range_folds


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", type=Path, required=True)
    args = parser.parse_args()
    need(not args.result.exists() and args.result.parent.is_dir(), "new result in admitted run directory")
    out = args.result.parent / "lemma_queries"
    need(not out.exists(), "fresh lemma query directory")
    os.mkdir(out, 0o700)
    report = {"schema": "hepta.hia.carry-normalization-lemma-result.v1",
              "complete": False, "checks": [], "queries": [], "first_error": None, "late_errors": [],
              "native_Z3_called": False, "target_ELF_executed": False,
              "original_before": None, "original_after": None}
    started = time.monotonic()
    raw = None
    try:
        import z3
        from hepta.hia_safe_core import _Theory
        need(z3.get_version_string() == "4.15.4", "fixed Z3 version")
        raw, report["original_before"] = read_original()
        report["native_Z3_called"] = True
        run(z3, _Theory, out, raw, report, started)
        report["complete"] = True
    except BaseException as exc:
        report["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
    try:
        if raw is not None:
            again, report["original_after"] = read_original()
            need(raw == again and report["original_before"] == report["original_after"], "original unchanged")
    except BaseException as exc:
        report["late_errors"].append({"type": type(exc).__name__, "message": str(exc)})
    report["complete"] = report["complete"] and not report["late_errors"]
    report["actual_solver_query_count"] = len(report["queries"])
    report["actual_check_count"] = len(report["checks"])
    report["elapsed_before_result"] = time.monotonic() - started
    write_new(args.result, dump(report), 1 << 20)
    return 0 if report["complete"] and report["first_error"] is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
