"""Synthetic complete-loader, forward-budget, failure, and real-CLI controls."""
import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time
import types
import numpy as np

SOURCE = Path(__file__).parent
sys.path.insert(0, str(SOURCE))
import optimized_native_core as core
import optimized_native_binding as binding
import optimized_native_run as runner


class MockTensor:
    def __init__(self, value): self.value = value
    def detach(self): return self
    def cpu(self): return self
    def contiguous(self): return self
    def numpy(self): return self.value


def mock_torch():
    module = types.ModuleType("torch")
    module.__version__ = "2.13.0+cpu"
    module.version = types.SimpleNamespace(cuda=None, hip=None)
    module.cuda = types.SimpleNamespace(is_initialized=lambda: False)
    module.from_numpy = MockTensor
    module.set_num_threads = lambda n: None
    module.get_num_interop_threads = lambda: 1
    module.set_num_interop_threads = lambda n: None
    return module


def archive_bytes(arrays):
    stream = io.BytesIO()
    np.savez_compressed(stream, **arrays)
    return stream.getvalue()


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def fixture(root, variant):
    raw = {}
    original = {key: np.zeros(shape, np.float32) for key, shape in core.SHAPES.items()}
    original["base_ln_weight"][:] = 1
    original["base_w3"][:] = 1
    data = {key: value.astype(np.float64) for key, value in original.items()}
    for name in ["marker_m", "h1", "native_z", "captured_h3"]: data[name] = np.zeros((6, 7, 768), np.float64)
    for i in range(6): data["marker_m"][i, 0, 0] = i
    data["captured_logits"] = np.zeros((6, 7), np.float64)
    data["target_slots"] = np.zeros(6, np.int64)
    candidate = {key: value.copy() for key, value in original.items()}
    candidate["base_w1"][4, 0] = 0.125
    candidate["base_w3"][4:] = 2
    candidate.update(left=np.zeros((768, 2), np.float64), right=np.zeros((764, 2), np.float64),
                     selected_rows=np.arange(4, 768, dtype=np.int64), targets=np.zeros((6, 7), np.float64), u=np.array([0.5], np.float64))
    if variant == "bad_row": candidate["selected_rows"][0] = 3
    if variant == "duplicate_row": candidate["selected_rows"][1] = 4
    if variant == "nonselected_body_signed_zero": candidate["base_w1"][0, 0] = np.float32(-0.0)
    if variant == "nonselected_head": candidate["base_w3"][0] = 2
    if variant == "other_field": candidate["a1"][0, 0] = 1
    if variant == "nonfinite_candidate": candidate["base_w1"][4, 0] = np.nan
    if variant == "bad_u": candidate["u"][0] = 0
    if variant == "wrong_candidate_dtype": candidate["base_w1"] = candidate["base_w1"].astype(np.float64)
    raw["input"] = archive_bytes(data)
    raw["candidate"] = archive_bytes(candidate)
    raw["original_parameter_archive"] = archive_bytes(original)
    raw["global_freeze"] = json_bytes({"synthetic": True, "case": variant})
    names = {"input": "MOCK_INPUT.npz", "input_manifest": "MOCK_INPUT_MANIFEST.json", "candidate": "MOCK_CANDIDATE.npz",
             "candidate_manifest": "MOCK_CANDIDATE_MANIFEST.json", "construction_seal": "MOCK_SEAL.json",
             "construction_public": "MOCK_CONSTRUCTION.json", "strict_public": "MOCK_STRICT.json",
             "strict_operator": "MOCK_STRICT_OPERATOR.json", "global_freeze": "MOCK_FREEZE.json",
             "original_native_manifest": "MOCK_ORIGINAL_MANIFEST.json", "original_parameter_archive": "MOCK_ORIGINAL.npz",
             "native_source": "MOCK_NATIVE_SOURCE.py"}
    record = lambda role: binding.spec(names[role], raw[role])
    original_fields = {key: core.array_record(value) for key, value in original.items()}
    final_fields = {key: core.array_record(candidate[key]) for key in core.SHAPES}
    manifest = {"schema": "hepta.rank2-piecewise.candidate-manifest.v1", "parent_id": "synthetic-parent",
                "freeze_sha256": record("global_freeze")["sha256"], "candidate": record("candidate"),
                "candidate_arrays": {key: core.array_record(value) for key, value in candidate.items()},
                "original_fields": original_fields, "final_fields": final_fields}
    if variant == "stale_parent": manifest["original_fields"]["base_w1"]["sha256"] = "0" * 64
    raw["candidate_manifest"] = json_bytes(manifest)
    public = {"status": "constructed_and_receivers_verified", "bound_bytes_unchanged": True,
              "new_candidates_attempted": 1, "new_candidates_completed": 1, "native_Torch_forwards": 0,
              "freeze_sha256": record("global_freeze")["sha256"]}
    raw["construction_public"] = json_bytes(public)
    raw["construction_seal"] = json_bytes({"schema": "hepta.rank2-piecewise.seal.v1", "status": "constructed_and_receivers_verified",
        "freeze_sha256": record("global_freeze")["sha256"], "files": [record(role) for role in ["candidate", "candidate_manifest", "construction_public"]]})
    inp = record("input")
    raw["input_manifest"] = json_bytes({"private_artifact": {"filename": inp["name"], "bytes": inp["bytes"], "sha256": inp["sha256"]},
                                       "arrays": {key: core.array_record(value) for key, value in data.items()}})
    strict = {"schema": "hepta.rank2-optimized-strict.result.v1", "status": "evaluated", "freeze_sha256": "9" * 64,
              "all_six_probability_admissions": True, "all_six_strict_argmax": True,
              "head_bitwise_matches_new_u_and_original_base_w": True, "unchanged_other_eight_fields": True,
              "bound_bytes_unchanged": True, "completed_interval_graph_groups": 6,
              "head_rule_trace": {"verified": True, "u_binary64": 0.5},
              "new_artifact_sha256": {key: record(role)["sha256"] for key, role in [("candidate", "candidate"), ("manifest", "candidate_manifest"),
                  ("seal", "construction_seal"), ("result", "construction_public"), ("freeze", "global_freeze")]},
              "original_artifact_sha256": {"input": record("input")["sha256"], "input_manifest": record("input_manifest")["sha256"]}}
    if variant == "strict_reject": strict["all_six_probability_admissions"] = False
    if variant == "u_strict_mismatch": strict["head_rule_trace"]["u_binary64"] = 0.25
    raw["strict_public"] = json_bytes(strict)
    raw["strict_operator"] = json_bytes({"exit_code": 0, "timed_out": False, "operator_error": None, "freeze_sha256": "9" * 64})
    raw["original_native_manifest"] = json_bytes({"schema": "hepta.joint_scale.actual_parameter_buffers.v1", "input_sha256": record("input")["sha256"],
        "original_arrays": original_fields, "archives": [record("original_parameter_archive")]})
    source = '''def native_forward(data, parameters, torch, calls, label):
    for marker in data["marker_m"]:
        calls[label] += 1
        index = int(marker[0, 0])
        mode = MODE_LITERAL
        if mode == "baseline_exception" and label == "baseline_scorer_forwards" and index == 2: raise RuntimeError("mock_baseline_failure")
        if mode == "candidate_exception" and label == "candidate_scorer_forwards" and index == 3: raise RuntimeError("mock_candidate_failure")
        if mode == "extra_counter": calls[label] += 1
        h1 = np.zeros((1, 7, 768), np.float32)
        z = np.zeros((1, 7, 768), np.float32)
        h3 = np.zeros((1, 7, 768), np.float32)
        logits = np.zeros((1, 7), np.float32)
        if mode == "baseline_mismatch" and label == "baseline_scorer_forwards": z[0, 0, 0] = 1
        if label == "candidate_scorer_forwards":
            logits[0, 0] = 5
            z[:, :, 4:] = 6
            if mode == "candidate_nonfinite": logits[0, 0] = np.nan
            if mode == "candidate_h1": h1[0, 0, 0] = 1
            if mode == "applied_field_mutation": parameters["base_w1"].numpy()[0, 0] = 2
        return {"h1": h1, "z": z, "h3": h3, "logits": logits}
'''.replace("MODE_LITERAL", repr(variant))
    raw["native_source"] = source.encode()
    sources = {"core": "optimized_native_core.py", "binding": "optimized_native_binding.py", "runner": "optimized_native_run.py",
               "operator": "optimized_native_operator.py", "controls": "test_optimized_native.py"}
    protocol = {"schema": "hepta.optimized_native.protocol.v1", "source_files": {role: binding.spec(name, (SOURCE / name).read_bytes()) for role, name in sources.items()},
                "files": {role: record(role) for role in binding.ROLES}, "calls": {"baseline_scorer_forwards": 6, "candidate_scorer_forwards": 6},
                "torch": "2.13.0+cpu", "dtype": "float32", "parameter_fields": 10, "candidate_arrays": 15,
                "encoder_forwards": 0, "new_candidates": 0, "f64_reference_forwards": 0, "production_writes": 0,
                "groups_concatenated_as_inputs": False, "reconstruct_candidate": False, "parent_id": "synthetic-parent", "synthetic_fixture": True}
    for role, contents in raw.items(): (root / names[role]).write_bytes(contents)
    if variant == "bad_input_digest": protocol["files"]["input"]["sha256"] = "0" * 64
    if variant == "bad_source_digest": protocol["source_files"]["core"]["sha256"] = "0" * 64
    if variant == "bad_protocol": protocol = {"schema": "wrong"}
    protocol_raw = json_bytes(protocol)
    (root / "MOCK_PROTOCOL.json").write_bytes(protocol_raw)
    output = root / "output"
    output.mkdir()
    return {"out_dir": str(output), "protocol_path": str(root / "MOCK_PROTOCOL.json"),
            "protocol_identity": binding.spec("MOCK_PROTOCOL.json", protocol_raw),
            "inputs": {role: str(root / names[role]) for role in binding.ROLES}}


def check_result(request, variant, exit_code):
    out = Path(request["out_dir"])
    result = json.loads((out / "OPTIMIZED_NATIVE_RESULTS.public.json").read_text())
    witness = json.loads((out / "OPTIMIZED_NATIVE_WITNESS.private.json").read_text())
    work = result["trace"]["work"]
    assert result["new_candidates_constructed"] == result["encoder_forwards"] == result["production_writes"] == 0
    assert work["baseline_scorer_forwards_started"] <= 6 and work["candidate_scorer_forwards_started"] <= 6
    if variant == "success":
        assert exit_code == 0 and result["status"] == "replayed" and result["all_native_structural_gates_passed"]
        assert work["baseline_scorer_forwards_started"] == work["baseline_scorer_forwards_returned"] == 6
        assert work["candidate_scorer_forwards_started"] == work["candidate_scorer_forwards_returned"] == 6
        assert result["all_native_observation_gates_passed"]
        assert work["input_array_decodes_completed"] == 16 and work["candidate_array_decodes_completed"] == 15
        assert result["complete_final_field_roster_archived"]
    else:
        assert exit_code == 1 and result["status"] == "failed"
        if variant == "baseline_exception":
            assert work["baseline_scorer_forwards_started"] == 3 and work["baseline_scorer_forwards_returned"] == 2
            assert work["candidate_scorer_forwards_started"] == 0
        elif variant == "candidate_exception":
            assert work["baseline_scorer_forwards_started"] == 6
            assert work["candidate_scorer_forwards_started"] == 4 and work["candidate_scorer_forwards_returned"] == 3
        elif variant == "baseline_mismatch":
            assert work["baseline_scorer_forwards_started"] == work["baseline_scorer_forwards_returned"] == 1
            assert work["candidate_scorer_forwards_started"] == 0
        elif variant == "applied_field_mutation":
            assert work["baseline_scorer_forwards_started"] == work["candidate_scorer_forwards_started"] == 6
        elif variant in {"bad_protocol", "bad_source_digest", "bad_input_digest", "strict_reject", "bad_row", "duplicate_row",
                         "nonselected_body_signed_zero", "nonselected_head", "other_field", "nonfinite_candidate", "bad_u",
                         "wrong_candidate_dtype", "stale_parent", "u_strict_mismatch"}:
            assert work["baseline_scorer_forwards_started"] == work["candidate_scorer_forwards_started"] == 0
    assert "/dev/shm/" not in json.dumps(result) and "/workspace/" not in json.dumps(result)
    return {"status": result["status"], "work": work, "error": witness.get("error"), "cost": result["cost"]}


def case(parent, variant, cli=False):
    with tempfile.TemporaryDirectory(dir=parent, prefix="mock-") as temporary:
        request = fixture(Path(temporary), variant)
        if cli:
            harness = "import sys,runpy;sys.path.insert(0," + repr(str(SOURCE)) + ");from test_optimized_native import mock_torch;sys.modules['torch']=mock_torch();runpy.run_path(" + repr(str(SOURCE / "optimized_native_run.py")) + ",run_name='__main__')"
            executed = subprocess.run([sys.executable, "-I", "-B", "-c", harness], input=json.dumps(request).encode(), capture_output=True, timeout=20, check=False)
            if executed.stderr: raise AssertionError(executed.stderr.decode())
            code = executed.returncode
        else:
            with contextlib.redirect_stdout(io.StringIO()): code = runner.execute(request, torch_provider=mock_torch)
        return check_result(request, variant, code)


def main():
    q = json.load(sys.stdin)
    out = Path(q["out_dir"])
    before = resource.getrusage(resource.RUSAGE_SELF)
    started = time.perf_counter()
    results = []
    cases = ["success", "bad_row", "duplicate_row", "nonselected_body_signed_zero", "nonselected_head", "other_field",
             "nonfinite_candidate", "bad_u", "wrong_candidate_dtype", "stale_parent", "strict_reject", "u_strict_mismatch",
             "bad_input_digest", "bad_source_digest", "bad_protocol", "baseline_exception", "candidate_exception",
             "baseline_mismatch", "candidate_nonfinite", "candidate_h1", "applied_field_mutation", "extra_counter"]
    for variant, cli in [(x, False) for x in cases] + [("success", True), ("bad_input_digest", True)]:
        row = {"case": variant, "CLI": cli, "passed": False}
        try: row.update(passed=True, detail=case(out, variant, cli))
        except Exception as error: row.update(passed=False, error_type=type(error).__name__, error=str(error))
        results.append(row)
    after = resource.getrusage(resource.RUSAGE_SELF)
    report = {"schema": "hepta.optimized_native.mock_controls.v1", "cases": results,
              "passed": sum(r["passed"] for r in results), "total": len(results), "all_passed": all(r["passed"] for r in results),
              "real_input_NPZ_reads": 0, "real_candidate_NPZ_reads": 0, "actual_Torch_forwards": 0,
              "mock_backend_only": True, "original_native_function_not_executed_in_controls": True,
              "new_candidate_constructions": 0, "source_identities": [binding.spec(p.name, p.read_bytes()) for p in sorted(SOURCE.glob('*.py'))],
              "cost": {"wall_seconds_after_imports": time.perf_counter() - started,
                       "cpu_user_seconds_self": after.ru_utime - before.ru_utime,
                       "cpu_system_seconds_self": after.ru_stime - before.ru_stime, "peak_rss_self_kib": after.ru_maxrss}}
    runner.save_json(out / "MOCK_CONTROLS.json", report)
    print(json.dumps({"passed": report["passed"], "total": report["total"], "all_passed": report["all_passed"], "cost": report["cost"]}))
    return 0 if report["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
