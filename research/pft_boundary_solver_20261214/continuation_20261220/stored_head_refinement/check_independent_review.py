"""Focused independent checks; synthetic bytes/arrays only, no checkpoint load."""

import ast
from contextlib import nullcontext
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

import numpy as np

from refinement import protection_metrics


ROOT = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    runner = load("stored_refinement_independent_runner", ROOT / "run_model_experiment.py")
    reference = load("stored_refinement_frozen_metrics", ROOT / "../probability_boundary/run_model_experiment.py")
    source_names = ["refinement.py", "run_model_experiment.py", "PROTOCOL.json", "INPUTS.json",
                    "execute_registered.py", "../probability_boundary/run_model_experiment.py"]
    before = {name: sha(ROOT / name) for name in source_names}
    records = []

    # The 17th row exercises a partial block. Every metric uses all 50,304 columns.
    rng = np.random.default_rng(5142026)
    parent = rng.normal(size=(17, 50304)).astype(np.float32)
    candidate = parent.copy()
    writable = np.array([0, 3, 19], dtype=np.int64)
    candidate[:, writable] += np.float32(.125)
    candidate[:, -1] -= np.float32(.0625)
    labels = rng.integers(0, 50304, size=17, dtype=np.int64)
    observed = protection_metrics(parent, candidate, labels, writable)
    expected = reference.panel_metrics(parent, candidate, labels)
    differences = {}
    for name, value in expected.items():
        if isinstance(value, str) or isinstance(value, int):
            assert observed[name] == value, name
        else:
            actual_array, expected_array = np.asarray(observed[name]), np.asarray(value)
            np.testing.assert_allclose(actual_array, expected_array, atol=2e-14, rtol=2e-14, err_msg=name)
            differences[name] = float(np.max(np.abs(actual_array - expected_array), initial=0.0))
    assert observed["parent_top1"] == parent.argmax(1).tolist()
    assert observed["candidate_top1"] == candidate.argmax(1).tolist()
    assert observed["max_nonwritable_logit_drift"] == float(np.max(np.abs(
        candidate[:, -1].astype(np.float64) - parent[:, -1].astype(np.float64))))
    assert observed["metric_row_block"] == 16
    records.append({"case": "full_V_streamed_metrics_match_frozen_vectorized_reference",
                    "rows": 17, "vocabulary": 50304, "maximum_numeric_difference": max(differences.values()),
                    "all_common_fields_checked": sorted(expected), "metric_row_block": 16})
    del parent, candidate

    # Registration is exercised against a new, tiny fixture tree, never the real checkpoint.
    with tempfile.TemporaryDirectory(prefix="independent_binding_", dir=ROOT) as temp:
        base = Path(temp)
        source, model = base / "stored_head_refinement", base / "model"
        source.mkdir()
        model.mkdir()
        (base / "output_margin").mkdir()
        (base / "probability_boundary").mkdir()
        model_map = {}
        for name in ["config.json", "generation_config.json", "model.safetensors",
                     "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json"]:
            (model / name).write_text("synthetic fixture bytes for " + name)
            model_map[name] = sha(model / name)
        inherited = base / "output_margin/SOURCE_FREEZE.json"
        inherited.write_text(json.dumps({"model": model_map}))
        fixture_input = base / "output_margin/tiny_input.bin"
        fixture_input.write_bytes(b"synthetic input only")
        manifest = {"files": {
            "inherited_source_freeze": {"path": "../output_margin/SOURCE_FREEZE.json", "sha256": sha(inherited)},
            "synthetic_input": {"path": "../output_margin/tiny_input.bin", "sha256": sha(fixture_input)}}}
        for name in ["run_model_experiment.py", "refinement.py", "execute_registered.py",
                     "../probability_boundary/run_model_experiment.py"]:
            (source / name).write_text("synthetic source bytes: " + name)
        (source / "PROTOCOL.json").write_text("{}")
        (source / "INPUTS.json").write_text(json.dumps(manifest))
        paths = ["run_model_experiment.py", "refinement.py", "execute_registered.py", "PROTOCOL.json", "INPUTS.json",
                 "../probability_boundary/run_model_experiment.py"] + [v["path"] for v in manifest["files"].values()]
        good = {"files": {name: sha(source / name) for name in paths}, "model": model_map}

        def validate(freeze, should_pass):
            (source / "SOURCE_FREEZE.json").write_text(json.dumps(freeze))
            try:
                runner.validate_registration(source, model)
            except ValueError as error:
                assert not should_pass
                return str(error)
            assert should_pass
            return "accepted complete synthetic registration"

        records.append({"case": "required_bindings_positive_synthetic_fixture", "result": validate(good, True)})
        missing = copy.deepcopy(good)
        del missing["files"]["../probability_boundary/run_model_experiment.py"]
        records.append({"case": "missing_external_helper_rejected", "result": validate(missing, False)})
        mismatch = copy.deepcopy(good)
        mismatch["files"]["../output_margin/tiny_input.bin"] = "0" * 64
        records.append({"case": "manifest_freeze_disagreement_rejected", "result": validate(mismatch, False)})
        wrong_model = copy.deepcopy(good)
        wrong_model["model"]["config.json"] = "f" * 64
        records.append({"case": "substituted_model_identity_rejected", "result": validate(wrong_model, False)})
        (model / "config.json").write_text("changed synthetic bytes")
        records.append({"case": "changed_model_bytes_rejected", "result": validate(good, False)})

    # Execute the actual finalizer AST with synthetic cleanup callbacks and failure objects.
    # This tests failure propagation without importing torch or invoking a model function.
    tree = ast.parse((ROOT / "run_model_experiment.py").read_text())
    function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "full_model_validation")
    outer = next(n for n in function.body if isinstance(n, ast.Try) and n.finalbody)
    finalizer = compile(ast.fix_missing_locations(ast.Module(body=outer.finalbody, type_ignores=[])),
                        "<actual_validation_finalizer_ast>", "exec")
    limits = {"backbone_calls": 44, "head_calls": 44, "prompts": 209, "input_tokens": 27280}

    def finalization_case(fault):
        report = {"repair_confirmed": True, "full_model_joint_passed": True}
        counts = limits.copy()
        if fault == "count_overrun":
            counts["head_calls"] += 1
        events = []

        def remove():
            events.append("remove_hook")
            if fault == "hook_removal":
                raise OSError("synthetic hook removal failure")

        def restore(_):
            events.append("restore_full_head")
            if fault == "restore":
                raise OSError("synthetic restoration failure")

        def check_digest(path):
            if fault == "digest_io" and path == "candidate":
                raise OSError("synthetic hash read failure")
            if (fault == "candidate_changed" and path == "candidate") or (fault == "commit_changed" and path == "commit"):
                return "changed"
            return "expected"

        scope = {"report": report, "failure": OSError("synthetic observations write failure") if fault == "observation_write" else None,
                 "handle": SimpleNamespace(remove=remove), "torch": SimpleNamespace(no_grad=nullcontext),
                 "model": SimpleNamespace(embed_out=SimpleNamespace(weight=SimpleNamespace(copy_=restore))),
                 "parent_head": object(), "parent_state": "parent", "runtime": SimpleNamespace(
                     state_digest=lambda: "parent", counter=counts), "digest": check_digest,
                 "selected_path": "candidate", "committed": {"selected_candidate_sha256": "expected"},
                 "commitment_path": "commit", "committed_sha": "expected", "layouts": [],
                 "protocol": {"resource_limit": {"full_model_count_limits": limits}}}
        exec(finalizer, scope)
        assert report["full_model_joint_passed"] is True
        assert report["repair_confirmed"] is (fault == "none")
        assert (scope["failure"] is None) is (fault == "none")
        assert events == ["remove_hook", "restore_full_head"]
        return {"case": "actual_finalizer_" + fault, "repair_confirmed": report["repair_confirmed"],
                "raw_joint_observation_preserved": report["full_model_joint_passed"], "cleanup_attempted": events}

    for fault in ["none", "observation_write", "restore", "candidate_changed", "commit_changed", "hook_removal", "count_overrun", "digest_io"]:
        records.append(finalization_case(fault))

    protocol = json.loads((ROOT / "PROTOCOL.json").read_text())
    layout = {"shape": [16, 128], "stride": [16384, 1], "dtype": "torch.float32",
              "weight_shape": [50304, 128], "weight_stride": [128, 1], "weight_dtype": "torch.float32"}
    assert runner.layout_matches(layout, protocol)
    for key, replacement in [("stride", [128, 1]), ("weight_dtype", "torch.float64"), ("shape", [1, 128])]:
        bad = {**layout, key: replacement}
        assert not runner.layout_matches(bad, protocol)
    records.append({"case": "layout_gate_rejects_contiguous_saved_view_wrong_dtype_or_shape", "negative_cases": 3})

    # Check the exact committed-byte persistence code with a small synthetic NPZ.
    with tempfile.TemporaryDirectory(prefix="independent_commit_", dir=ROOT) as temp:
        tiny = Path(temp)
        runner.save_arrays(np, tiny / "candidate.npz", selected_rows=np.array([[1., 2.]], dtype=np.float32))
        runner.write_json(tiny / "COMMIT.json", {"sha256": sha(tiny / "candidate.npz")})
        with np.load(tiny / "candidate.npz", allow_pickle=False) as archive:
            np.testing.assert_array_equal(archive["selected_rows"], [[1., 2.]])
        assert json.loads((tiny / "COMMIT.json").read_text())["sha256"] == sha(tiny / "candidate.npz")
        try:
            runner.write_json(tiny / "COMMIT.json", {})
        except FileExistsError:
            pass
        else:
            raise AssertionError("commit overwrite accepted")
    records.append({"case": "exclusive_fsync_writers_preserve_small_candidate_commit", "actual_checkpoint_bytes": 0})

    assert "torch" not in sys.modules and "transformers" not in sys.modules
    after = {name: sha(ROOT / name) for name in source_names}
    assert after == before
    result = {"schema": "pft.stored-head-independent-focused-review.v1", "passed": True,
              "records": records, "record_count": len(records), "source_sha256": before,
              "review_script_sha256": sha(Path(__file__)), "actual_checkpoint_loads": 0,
              "actual_stored_head_calls": 0, "actual_model_forward_calls": 0,
              "torch_imported": False, "source_bytes_unchanged": True,
              "scope": "Full-V synthetic metrics, tiny registration fixtures, actual finalizer AST with fake callbacks, layout predicate and small fsync writers. No actual inference, kernel-equivalence or successful repair claim."}
    (ROOT / "INDEPENDENT_REVIEW_CHECKS.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"passed": True, "records": len(records), "actual_head_or_model_calls": 0}))


if __name__ == "__main__":
    main()
