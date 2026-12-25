"""Observe the fixed official replay without adding or changing model calls."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import sys
import time


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--scan-dir", type=Path, required=True)
    parser.add_argument("--bindings", type=Path, required=True)
    parser.add_argument("--execution-label", required=True)
    parser.add_argument("--science-budget-seconds", type=float, required=True)
    args = parser.parse_args()
    source, work, output = args.source.resolve(), args.work.resolve(), args.output.resolve()
    sys.path.insert(0, str(source))
    import numpy as np
    from weightcode.common.identity import params_sha256
    from weightcode.data import scan as data_scan
    from weightcode.examples import scan
    from weightcode.evalkit import scanskill as readout
    from weightcode.sandbox.program import UnisolatedRunner

    if np.__version__ != "2.5.4":
        raise RuntimeError("LOCKED_NUMPY_VERSION_MISMATCH")
    bindings = json.loads(args.bindings.read_text())
    expected = bindings["expected"]
    output.mkdir(parents=True, exist_ok=True)
    detail = output / "science"
    detail.mkdir()
    started = time.monotonic()
    captured = {}
    original_replay = scan.replay_session
    original_readout = readout.scan_readout_arrays
    config = io.StringIO()
    with contextlib.redirect_stdout(config):
        np.show_config()
    write_json(detail / "environment.json", {
        "python": platform.python_version(), "implementation": platform.python_implementation(),
        "numpy": np.__version__, "platform": platform.system(), "architecture": platform.machine(),
        "execution_label": args.execution_label, "logical_cpus_visible": os.cpu_count(),
        "blas_config": config.getvalue(), "threads_requested": 4,
        "program_deadline_seconds": 300, "program_address_space_bytes": 8 * 2**30,
        "stored_parameter_dtype": "float32", "reference_forward_arithmetic": "float64",
        "returned_logits_dtype": "float32", "llm_calls": 0,
    })

    def observe_replay(*pos, **kw):
        if "child" in captured:
            raise RuntimeError("MULTIPLE_REPLAY_CALLS")
        instance = pos[0]
        before = params_sha256(instance.params)
        began = time.monotonic()
        replay = original_replay(*pos, **kw)
        captured["program_replay_seconds"] = time.monotonic() - began
        if params_sha256(instance.params) != before:
            raise RuntimeError("ORIGINAL_PARENT_MUTATED")
        changed = {key: int(np.count_nonzero(instance.params[key] != replay.child[key]))
                   for key in instance.params}
        captured["weight_count"] = int(sum(v.size for v in instance.params.values()))
        captured["changed_scalar_count"] = sum(changed.values())
        captured["changed_by_tensor"] = {k: v for k, v in changed.items() if v}
        captured["base_canonical_sha256"] = before
        captured["child_canonical_sha256"] = params_sha256(replay.child)
        captured["child"] = replay.child
        captured["instance"] = instance
        np.savez(detail / "child_model.npz", **replay.child)
        return replay

    def observe_readout(new, old, forward, base_params, child, batch_size=1024, **kwargs):
        if "counts" in captured or kwargs.get("base_pred") is not None:
            raise RuntimeError("UNEXPECTED_OFFICIAL_READOUT_CALL")
        predictions = []
        original_predict = readout.predict

        def observe_predict(*pos, **kw):
            result = original_predict(*pos, **kw)
            predictions.append(np.asarray(result).copy())
            return result

        readout.predict = observe_predict
        began = time.monotonic()
        try:
            result = original_readout(new, old, forward, base_params, child, batch_size, **kwargs)
        finally:
            readout.predict = original_predict
        captured["readout_seconds"] = time.monotonic() - began
        if len(predictions) != 4:
            raise RuntimeError("OFFICIAL_PREDICTION_CALL_COUNT_CHANGED")
        assembled = {k: np.concatenate([new[k], old[k]], axis=0) for k in new}
        captured["test_canonical_sha256"] = params_sha256(assembled)
        stored, counts, command_sets = {}, {}, {}
        for index, (name, arrays) in enumerate((("new", new), ("old", old))):
            base, edited = predictions[2 * index:2 * index + 2]
            y = np.asarray(arrays["y"])
            if y.ndim != 2 or y.shape != base.shape or y.shape != edited.shape:
                raise RuntimeError("PER_ROW_SHAPE_MISMATCH")
            mask = y != -1
            if not np.all(mask.any(axis=1)):
                raise RuntimeError("VACUOUS_CORRECT_ROW_REFUSED")
            rb = np.all((base == y) | ~mask, axis=1)
            rc = np.all((edited == y) | ~mask, axis=1)
            counts[name] = {"n": len(y), "base_correct": int(rb.sum()), "child_correct": int(rc.sum()),
                            "fixed": int((~rb & rc).sum()), "broken": int((rb & ~rc).sum())}
            for k, value in arrays.items():
                stored[name + "__" + k] = value
            stored[name + "__base_prediction"] = base
            stored[name + "__child_prediction"] = edited
            stored[name + "__base_correct"] = rb
            stored[name + "__child_correct"] = rc
            command_sets[name] = set(data_scan.decode(arrays["x"]))
            official = result[name]
            if (official["n"] != len(y) or official["fixed"] != counts[name]["fixed"]
                    or official["broken"] != counts[name]["broken"]
                    or abs(official["em_base"] - rb.mean()) > 1e-15
                    or abs(official["em_child"] - rc.mean()) > 1e-15):
                raise RuntimeError("INDEPENDENT_READOUT_DISAGREES")
        captured["counts"] = counts
        captured["command_sets"] = command_sets
        captured["test_arrays"] = {"new": new, "old": old}
        captured["base_predictions"] = {"new": predictions[0], "old": predictions[2]}
        np.savez_compressed(detail / "paired_predictions.npz", **stored)
        write_json(detail / "official_full_readout.json", result)
        return result

    scan.replay_session, readout.scan_readout_arrays = observe_replay, observe_readout
    try:
        runner = UnisolatedRunner(python=Path(sys.executable), memory_bytes=8 * 2**30, threads=4)
        official = scan.run(work, runner, scan_dir=args.scan_dir, batch_size=1024,
                            log=lambda line: print(str(line).replace(str(work), "<replay-work>"), flush=True))
    finally:
        scan.replay_session, readout.scan_readout_arrays = original_replay, original_readout

    # The saved model and row arrays are re-opened before declaring replication.
    with np.load(detail / "child_model.npz", allow_pickle=False) as f:
        saved_child = params_sha256({k: f[k] for k in f.files})
    if saved_child != captured["child_canonical_sha256"]:
        raise RuntimeError("CHILD_SAVE_ROUNDTRIP_MISMATCH")
    with np.load(detail / "paired_predictions.npz", allow_pickle=False) as f:
        recovered = {k: np.concatenate([f["new__" + k], f["old__" + k]], axis=0)
                     for k in (key.removeprefix("new__") for key in f.files if key.startswith("new__"))
                     if k not in {"base_prediction", "child_prediction", "base_correct", "child_correct"}}
        if params_sha256(recovered) != captured["test_canonical_sha256"]:
            raise RuntimeError("TEST_SAVE_ROUNDTRIP_MISMATCH")
        for name in ("new", "old"):
            y = f[name + "__y"]
            rb = np.all((f[name + "__base_prediction"] == y) | (y == -1), axis=1)
            rc = np.all((f[name + "__child_prediction"] == y) | (y == -1), axis=1)
            if not (np.array_equal(rb, f[name + "__base_correct"])
                    and np.array_equal(rc, f[name + "__child_correct"])):
                raise RuntimeError("PREDICTION_SAVE_ROUNDTRIP_MISMATCH")

    program = work / "downloads/hf/records/sessions" / expected["session"] / "final/centroid_meanrow_floor.py"
    if hashlib.sha256(program.read_bytes()).hexdigest() != expected["program_sha256"]:
        raise RuntimeError("PROGRAM_HASH_CHANGED_AFTER_REPLAY")
    spec = importlib.util.spec_from_file_location("reviewed_grammar_only", program)
    grammar_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(grammar_module)
    grammar = grammar_module._commands()  # Pure enumeration; update is not called again.
    no_jump = {x for x in grammar if "jump" not in x.split()}
    jump_sample = set([x for x in grammar if "jump" in x.split() and x != "jump"][::8])
    refs = {" ".join(next(p for p in ("walk", "look", "run") if p not in x.split()) if t == "jump" else t
                     for t in x.split()) for x in jump_sample}
    queried_forms = no_jump | jump_sample | refs
    coverage = {"all_grammar_count": len(grammar), "all_grammar_unique": len(set(grammar)),
                "jump_free_count": len(no_jump), "sampled_jump_count": len(jump_sample),
                "replacement_reference_unique_count": len(refs),
                "grammar_model_query_forms_unique": len(queried_forms),
                "grammar_derived_labels_used": False,
                "actual_recorded_training_experience_labels_used": True,
                "final_test_labels_given_to_update": False,
                "input_overlap": {name: {"grammar_universe": len(forms & set(grammar)),
                                          "grammar_model_query_forms": len(forms & queried_forms),
                                          "n_unique_test_inputs": len(forms)}
                                  for name, forms in captured["command_sets"].items()}}
    write_json(detail / "input_form_coverage.json", coverage)

    checks = {key: captured[key] == expected[key] for key in
              ("base_canonical_sha256", "child_canonical_sha256", "test_canonical_sha256",
               "weight_count", "changed_scalar_count")}
    for part in ("new", "old"):
        for metric in ("n", "base_correct", "child_correct"):
            checks[part + "_" + metric] = captured["counts"][part][metric] == expected[part + "_" + metric]
    checks["official_matches_paper"] = bool(official["matches_paper"])
    checks["saved_child_roundtrip"] = saved_child == captured["child_canonical_sha256"]

    # Only generated replay outputs and reviewed source notices are copied, not historical session paths/data.
    replay_roots = list((work / "runs").glob("*/replay"))
    if len(replay_roots) != 1:
        raise RuntimeError("UNEXPECTED_REPLAY_DIRECTORY_COUNT")
    replay_root = replay_roots[0]
    selected = [replay_root / "run/stdout.txt", replay_root / "run/stderr.txt",
                replay_root / "run/program_run.json", replay_root / "run/out/result.json",
                replay_root / "run/out/deltas.npz"]
    selected += [p for p in (replay_root / "patch").rglob("*") if p.is_file()]
    for path in selected:
        if path.is_file():
            dest = detail / "program_outputs" / path.relative_to(replay_root)
            dest.parent.mkdir(parents=True, exist_ok=True)
            if path.suffix in {".json", ".txt"}:
                text = path.read_text().replace(str(work), "<replay-work>").replace(sys.prefix, "<isolated-python>")
                dest.write_text(text)
            else:
                shutil.copyfile(path, dest)
    (detail / "licenses").mkdir()
    shutil.copyfile(source / "LICENSE", detail / "licenses/WeightCode-MIT.txt")
    shutil.copyfile(args.scan_dir / "LICENSE", detail / "licenses/SCAN-BSD-3-Clause.txt")
    official = json.loads(json.dumps(official).replace(sys.prefix, "<isolated-python>"))
    write_json(detail / "official_summary.json", official)
    result = {"schema": "weightcode-scan-independent-replay-v1", "completed": True,
              "strict_replication_passed": all(checks.values()), "checks": checks,
              "execution_label": args.execution_label, "source_commit": bindings["official_source"]["commit"],
              "actual": {key: captured[key] for key in
                         ("base_canonical_sha256", "child_canonical_sha256", "test_canonical_sha256",
                          "weight_count", "changed_scalar_count", "changed_by_tensor", "counts")},
              "numerics": bindings["numerics"], "scope": bindings["scope"], "input_form_coverage": coverage,
              "elapsed_seconds": time.monotonic() - started,
              "program_replay_seconds": captured["program_replay_seconds"],
              "readout_seconds": captured["readout_seconds"],
              "max_rss_self_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "max_rss_child_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
              "official_gain_points": official["gain_points"], "official_clean_points": official["clean_points"]}
    write_json(detail / "independent_verification.json", result)
    write_json(output / "reproduction_result.json", result)
    ablations = {}
    for label, tensor_names, expected_changes in (
            ("embedding_only", ("tok_emb.weight",), 128),
            ("output_only", ("head.weight", "head.bias"), 129)):
        remaining = args.science_budget_seconds - (time.monotonic() - started)
        required = max(30.0, 0.75 * captured["readout_seconds"] + 10.0)
        if remaining < required:
            ablations[label] = {"state": "not_run_budget_gate", "remaining_seconds": remaining,
                                "required_seconds": required}
            write_json(detail / "ablation_status.json", ablations)
            continue
        ablations[label] = {"state": "running", "expected_changed_scalar_count": expected_changes}
        write_json(detail / "ablation_status.json", ablations)
        began = time.monotonic()
        instance = captured["instance"]
        parameters = dict(instance.params)
        parameters.update({k: captured["child"][k] for k in tensor_names})
        change_count = sum(int(np.count_nonzero(parameters[k] != instance.params[k])) for k in parameters)
        if change_count != expected_changes:
            raise RuntimeError("ABLATION_EDIT_SUPPORT_MISMATCH")
        ablation_arrays, ablation_counts = {}, {}
        for part, arrays in captured["test_arrays"].items():
            pred = readout.predict(instance.forward, parameters, arrays["x"], 1024)
            base = captured["base_predictions"][part]
            y = np.asarray(arrays["y"])
            rb = np.all((base == y) | (y == -1), axis=1)
            rc = np.all((pred == y) | (y == -1), axis=1)
            ablation_arrays[part + "__prediction"] = pred
            ablation_arrays[part + "__correct"] = rc
            ablation_counts[part] = {"n": len(y), "base_correct": int(rb.sum()),
                                      "child_correct": int(rc.sum()), "fixed": int((~rb & rc).sum()),
                                      "broken": int((rb & ~rc).sum())}
        np.savez(detail / (label + "_model.npz"), **parameters)
        np.savez_compressed(detail / (label + "_predictions.npz"), **ablation_arrays)
        with np.load(detail / (label + "_model.npz"), allow_pickle=False) as f:
            saved_hash = params_sha256({k: f[k] for k in f.files})
        if saved_hash != params_sha256(parameters):
            raise RuntimeError("ABLATION_SAVE_ROUNDTRIP_MISMATCH")
        ablations[label] = {"state": "completed", "elapsed_seconds": time.monotonic() - began,
                            "changed_scalar_count": change_count, "canonical_sha256": saved_hash,
                            "counts": ablation_counts, "tensor_names": list(tensor_names)}
        write_json(detail / "ablation_status.json", ablations)
        print(json.dumps({"ablation": label, **ablations[label]}), flush=True)
    result["ablations"] = ablations
    result["elapsed_seconds_with_ablations"] = time.monotonic() - started
    result["max_rss_self_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result["max_rss_child_kib"] = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    write_json(output / "reproduction_result.json", result)
    print(json.dumps({"completed": True, "strict_replication_passed": result["strict_replication_passed"],
                      "counts": captured["counts"], "elapsed_seconds": result["elapsed_seconds"]}), flush=True)


if __name__ == "__main__":
    main()
