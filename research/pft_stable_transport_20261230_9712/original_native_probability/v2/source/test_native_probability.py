"""Synthetic Decimal oracle and rejection gates; never opens research NPZ files."""
import contextlib
import copy
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import tempfile
import time
import zipfile
import numpy as np

SOURCE = Path(__file__).parent
sys.path.insert(0, str(SOURCE))
import native_probability_core as core
import native_probability_audit as runner


def expect_error(fn, message=None):
    try:
        fn()
    except Exception as error:
        if message is not None and message not in str(error):
            raise AssertionError((message, type(error).__name__, str(error)))
        return {"type": type(error).__name__, "message": str(error)}
    raise AssertionError("expected_failure_not_observed")


def fraction(record):
    return Fraction(int(record["numerator"]), int(record["denominator"]))


def decimal(value):
    return Decimal(value.numerator) / Decimal(value.denominator)


def exp_oracle():
    values = [Fraction(0), Fraction(1, 2**149), Fraction(75, 2**149), Fraction(1, 1024),
              Fraction(1, 3), Fraction(1, 2), Fraction(1, 2) + Fraction(1, 2**24),
              Fraction(1), Fraction(2), Fraction(4), Fraction(8), Fraction(16),
              Fraction(32), Fraction(64) - Fraction(1, 2**15), Fraction(64)]
    rows = []
    with localcontext() as ctx:
        ctx.prec = 180
        for x in values:
            trace = core.new_trace()
            lower, upper, witness = core.exp_negative(x, trace)
            reference = (-decimal(x)).exp()
            assert decimal(lower) <= reference <= decimal(upper)
            assert upper - lower < Fraction(1, 2**115)
            assert trace["work"]["exp_attempted"] == trace["work"]["exp_completed"] == 1
            assert trace["work"]["series_terms_attempted"] == trace["work"]["series_terms_completed"] == 33
            assert trace["work"]["squares_completed"] == witness["range_reductions"] <= 7
            rows.append({"x": core.ratio(x), "range_reductions": witness["range_reductions"]})
    return {"cases": len(rows), "decimal_precision": 180, "rows": rows, "oracle_is_numeric_not_proof": True}


def groups_oracle():
    rows = []
    targets = list(range(6))
    for group, gap in enumerate([Fraction(4), Fraction(17, 4), Fraction(5), Fraction(8), Fraction(16), Fraction(63)]):
        row = [Fraction(-other, 64) for other in range(7)]
        row[group] = gap
        rows.append(row)
    trace = {}
    result = core.execute_groups(rows, targets, trace)
    with localcontext() as ctx:
        ctx.prec = 180
        for row, target, group in zip(rows, targets, result["groups"]):
            reference = Decimal(1) / sum((decimal(value - row[target])).exp() for value in row)
            assert decimal(fraction(group["probability_lower"])) <= reference <= decimal(fraction(group["probability_upper"]))
    shifted = core.execute_groups([[v + 16 for v in row] for row in rows], targets)
    assert result["groups"] == shifted["groups"]
    assert result["all_lower_bounds_ge_9_over_10"]
    assert trace["work"]["groups_completed"] == 6 and trace["work"]["exp_completed"] == 36
    return {"groups": 6, "translation_invariance": True, "trace": trace}


def partial_cap():
    trace = core.new_trace()
    error = expect_error(lambda: core.exp_negative(Fraction(1, 2**3000), trace), "bit_cap")
    assert trace["work"]["series_terms_attempted"] > trace["work"]["series_terms_completed"] > 0
    assert trace["work"]["exp_attempted"] == 1 and trace["work"]["exp_completed"] == 0
    assert trace["work"]["max_canonical_fraction_bits_observed"] > 8192
    return {"error": error, "trace": trace}


def group_failure(kind):
    rows = [[Fraction(5)] + [Fraction(0)] * 6 for _ in range(6)]
    targets = [0] * 6
    if kind == "tie": rows[2][1] = Fraction(5)
    if kind == "wrong_argmax": rows[2][1] = Fraction(6)
    if kind == "difference_cap": rows[2][0] = Fraction(65)
    if kind == "boolean_target": targets[2] = False
    if kind == "shape": rows[2] = [Fraction(0)] * 6
    trace = {}
    expect_error(lambda: core.execute_groups(rows, targets, trace))
    assert trace["status"] == "failed"
    assert trace["work"]["groups_attempted"] == 3 and trace["work"]["groups_completed"] == 2
    assert trace["work"]["exp_completed"] == 12
    json.dumps(trace, allow_nan=False)
    return trace


def promotion():
    values = np.array([0, 0x80000000, 1, 0x80000001, 0x00800000, 0x3f000000, 0x42800000], dtype=np.uint32).view(np.float32)
    trace = {"work": {}}
    result = runner.promote_logits(values[None], trace)[0]
    assert result == [Fraction(0), Fraction(0), Fraction(1, 2**149), -Fraction(1, 2**149),
                      Fraction(1, 2**126), Fraction(1, 2), Fraction(64)]
    assert trace["work"]["logits_promoted_completed"] == 7
    return trace


def zip_bytes(**arrays):
    stream = io.BytesIO()
    np.savez_compressed(stream, **arrays)
    return stream.getvalue()


def native_binding(input_sha):
    return {"schema": "hepta.joint_scale.native.v1", "input_sha256": input_sha,
            "protocol_sha256": "1" * 64, "source_manifest_sha256": "2" * 64,
            "construction_seal_sha256": "3" * 64, "all_native_structural_gates_passed": True,
            "baseline_all_bitwise_equal": True, "original_parameter_buffers_unchanged": True,
            "encoder_forwards": 0, "production_writes": 0,
            "calls": {"baseline_scorer_forwards": 6, "candidate_scorer_forwards": 6}}


def fixture(root, variant, source_root):
    logits = np.zeros((6, 7), dtype=np.float32)
    logits[:, 0] = 5
    targets = np.zeros(6, dtype=np.int64)
    if variant == "low_probability": logits[:, 0] = 1
    if variant == "late_tie": logits[2, 1] = 5
    if variant == "wrong_shape": logits = logits[:, :6]
    if variant == "wrong_dtype": logits = logits.astype(np.float64)
    if variant == "nonfinite": logits[0, 0] = np.nan
    if variant == "target_dtype": targets = targets.astype(np.float64)
    if variant == "target_range": targets[0] = 7
    arrays_raw = zip_bytes(candidate_logits=logits)
    inputs_raw = zip_bytes(target_slots=targets)
    specs = {"native_arrays": runner.file_spec("native_fixture.npz", arrays_raw),
             "original_input": runner.file_spec("input_fixture.npz", inputs_raw)}
    binding = native_binding(specs["original_input"]["sha256"])
    parent = dict(binding, record={"status": "replayed", "native_finite": True,
                  "native_logits_sha256": runner.digest(np.ascontiguousarray(logits).tobytes())},
                  artifacts=[specs["native_arrays"]])
    if variant == "parent_binding": parent["all_native_structural_gates_passed"] = False
    parent_raw = (json.dumps(parent, sort_keys=True) + "\n").encode()
    specs["native_result"] = runner.file_spec("parent_fixture.json", parent_raw)
    roles = {"core": "native_probability_core.py", "runner": "native_probability_audit.py",
             "operator": "native_probability_operator.py", "controls": "test_native_probability.py"}
    sources = {role: runner.file_spec(name, (source_root / name).read_bytes()) for role, name in roles.items()}
    protocol = {"schema": "hepta.original_native_probability.protocol.v1", "method": dict(runner.METHOD),
                "bound_files": specs, "source_files": sources, "array_key": "candidate_logits",
                "target_key": "target_slots", "scientific_forwards": 0, "weight_writes": 0,
                "scope": "real_softmax_of_exactly_promoted_sealed_native_F32_logits",
                "native_parent_binding": binding, "native_logits_array_sha256": parent["record"]["native_logits_sha256"],
                "target_slots_array_sha256": runner.digest(np.ascontiguousarray(targets).tobytes()),
                "synthetic_fixture": True}
    if variant == "input_digest": protocol["bound_files"]["original_input"]["sha256"] = "0" * 64
    if variant == "source_digest": protocol["source_files"]["core"]["sha256"] = "0" * 64
    if variant == "method": protocol["method"]["precision_bits"] = 127
    if variant == "boolean_forward_count": protocol["scientific_forwards"] = False
    if variant == "target_digest": protocol["target_slots_array_sha256"] = "0" * 64
    for role, raw in [("native_arrays", arrays_raw), ("original_input", inputs_raw), ("native_result", parent_raw)]:
        (root / specs[role]["name"]).write_bytes(raw)
    protocol_raw = (json.dumps(protocol, sort_keys=True) + "\n").encode()
    (root / "protocol.json").write_bytes(protocol_raw)
    out = root / "output"
    out.mkdir()
    return {"out_dir": str(out), "protocol_path": str(root / "protocol.json"),
            "protocol_identity": runner.file_spec("protocol.json", protocol_raw),
            "inputs": {role: str(root / spec["name"]) for role, spec in specs.items()}}


def end_to_end(parent, variant):
    with tempfile.TemporaryDirectory(dir=parent, prefix="mock-") as temporary:
        root = Path(temporary)
        request = fixture(root, variant, SOURCE)
        with contextlib.redirect_stdout(io.StringIO()):
            code = runner.execute(request)
        result = json.loads((Path(request["out_dir"]) / runner.OUTPUTS["public"]).read_text())
        assert result["scientific_forwards"] == result["weight_writes"] == result["model_parameter_arrays_loaded"] == 0
        assert result["cost"]["wall_seconds"] > 0
        assert "/dev/shm/" not in json.dumps(result) and "/workspace/" not in json.dumps(result)
        if variant == "success":
            assert code == 0 and result["all_groups_passed"] and result["group_count"] == 6
            assert result["trace"]["work"]["array_loads_completed"] == 2
            assert result["trace"]["work"]["logits_promoted_completed"] == 42
            assert result["trace"]["work"]["exp_completed"] == 36
        elif variant == "low_probability":
            assert code == 1 and result["status"] == "bounded_below_threshold"
            assert result["group_count"] == 6 and result["trace"]["status"] == "completed"
        else:
            assert code == 1 and result["status"] == "failed" and result["trace"]["status"] == "failed"
            if variant == "late_tie":
                assert result["trace"]["work"]["groups_attempted"] == 3
                assert result["trace"]["work"]["groups_completed"] == 2
                assert result["trace"]["work"]["exp_completed"] == 12
        if variant not in {"source_digest", "method", "boolean_forward_count"}:
            assert result["source_bindings_verified_after_execution"]
        return {"returncode": code, "status": result["status"], "trace": result["trace"],
                "source_after": result["source_bindings_verified_after_execution"]}


def source_after_mutation(parent):
    with tempfile.TemporaryDirectory(dir=parent, prefix="mutation-") as temporary:
        root = Path(temporary)
        copied = root / "source"
        copied.mkdir()
        for source in SOURCE.glob("*.py"):
            shutil.copyfile(source, copied / source.name)
        mutated = copied / "native_probability_core.py"
        source = mutated.read_text()
        hook = "    from pathlib import Path\n    with Path(" + repr(str(mutated)) + ").open('ab') as stream: stream.write(b'\\n# synthetic mutation\\n')\n"
        source = source.replace("def audit_groups(logits, targets, trace):\n", "def audit_groups(logits, targets, trace):\n" + hook, 1)
        mutated.write_text(source)
        request = fixture(root, "success", copied)
        old = runner.__file__
        runner.__file__ = str(copied / "native_probability_audit.py")
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                code = runner.execute(request)
        finally:
            runner.__file__ = old
        result = json.loads((Path(request["out_dir"]) / runner.OUTPUTS["public"]).read_text())
        assert code == 1 and result["status"] == "failed" and not result["all_groups_passed"]
        assert result["source_bindings_verified_before_execution"] and not result["source_bindings_verified_after_execution"]
        assert result["trace"]["work"]["exp_completed"] == 36
        assert result["trace"]["work"]["groups_completed"] == 6
        assert "/dev/shm/" not in json.dumps(result)
        return {"status": result["status"], "trace": result["trace"], "source_after": False}


def duplicate_member():
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        z.writestr("candidate_logits.npy", b"one")
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            z.writestr("candidate_logits.npy", b"two")
    trace = {"work": {}}
    expect_error(lambda: runner.extract_array(stream.getvalue(), "candidate_logits", "<f4", (6, 7), np, trace), "member")
    assert trace["work"]["array_loads_attempted"] == 1 and trace["work"].get("array_loads_completed", 0) == 0
    return trace


def main():
    q = json.load(sys.stdin)
    out = Path(q["out_dir"])
    started = time.perf_counter()
    before = resource.getrusage(resource.RUSAGE_SELF)
    rows = []
    def run(name, operation):
        try:
            detail = operation()
            rows.append({"name": name, "passed": True, "detail": detail})
        except Exception as error:
            rows.append({"name": name, "passed": False, "error_type": type(error).__name__, "error": str(error)})
    run("Decimal_exp_independent_oracle", exp_oracle)
    run("Decimal_softmax_and_translation", groups_oracle)
    run("exact_binary32_promotion", promotion)
    run("late_fraction_bit_cap_trace", partial_cap)
    for kind in ["tie", "wrong_argmax", "difference_cap", "boolean_target", "shape"]:
        run("group_failure_" + kind, lambda kind=kind: group_failure(kind))
    for x in [Fraction(-1), Fraction(65), 0.5]:
        run("exp_reject_" + str(x), lambda x=x: expect_error(lambda: core.exp_negative(x, core.new_trace())))
    run("duplicate_JSON_reject", lambda: expect_error(lambda: runner.parse_json('{"x":1,"x":2}'), "duplicate"))
    run("NaN_JSON_reject", lambda: expect_error(lambda: runner.parse_json('{"x":NaN}'), "nonfinite"))
    run("duplicate_NPZ_member_reject", duplicate_member)
    for variant in ["success", "low_probability", "late_tie", "wrong_shape", "wrong_dtype", "nonfinite",
                    "target_dtype", "target_range", "input_digest", "parent_binding", "source_digest",
                    "method", "boolean_forward_count", "target_digest"]:
        run("pipeline_" + variant, lambda variant=variant: end_to_end(out, variant))
    run("source_after_mutation_reject", lambda: source_after_mutation(out))
    trace = {"old": 7}
    run("nonempty_trace_reject", lambda: expect_error(lambda: core.execute_groups([], [], trace), "empty"))
    assert trace == {"old": 7}
    after = resource.getrusage(resource.RUSAGE_SELF)
    result = {"schema": "hepta.native_probability.synthetic_controls.v1", "cases": rows,
              "passed": sum(r["passed"] for r in rows), "total": len(rows), "all_passed": all(r["passed"] for r in rows),
              "real_NPZ_inputs_read": 0, "real_audit_executions": 0, "scientific_forwards": 0,
              "source_identities": [runner.file_spec(p.name, p.read_bytes()) for p in sorted(SOURCE.glob("*.py"))],
              "cost": {"wall_seconds_after_imports": time.perf_counter() - started,
                       "cpu_user_seconds": after.ru_utime - before.ru_utime,
                       "cpu_system_seconds": after.ru_stime - before.ru_stime, "peak_rss_kib": after.ru_maxrss}}
    runner.save_new(out / "SYNTHETIC_CONTROLS.json", result)
    print(json.dumps({"passed": result["passed"], "total": result["total"], "all_passed": result["all_passed"],
                      "cost": result["cost"]}))
    return 0 if result["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
