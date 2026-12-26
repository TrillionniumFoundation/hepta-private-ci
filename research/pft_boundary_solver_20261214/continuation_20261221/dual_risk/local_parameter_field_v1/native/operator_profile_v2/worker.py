"""Observe one unmodified frozen actual driver and compare its old-track outputs."""
import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback
from observer import Observer
from load_boundary import LoadBoundary


def identity(path):
    path = Path(path)
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024*1024):
            digest.update(chunk)
    return {"bytes": path.stat().st_size, "sha256": digest.hexdigest()}


def read_json(path):
    return json.loads(Path(path).read_text())


def atomic_json(path, value):
    path = Path(path)
    temp = path.with_suffix(path.suffix+".tmp")
    temp.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n")
    temp.replace(path)


def check_manifest(base, mapping):
    observed = {}
    for name, expected in mapping.items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("manifest contains an uncontained path")
        item = identity(base/relative)
        if item != expected:
            raise ValueError("manifest identity differs: "+name)
        observed[name] = item
    return observed


def scientific_projection(value):
    if isinstance(value, dict):
        if set(value) == {"path", "bytes", "sha256", "arrays"}:
            return {"path": value["path"], "arrays": scientific_projection(value["arrays"])}
        return {k: scientific_projection(v) for k, v in value.items()}
    if isinstance(value, list):
        return [scientific_projection(v) for v in value]
    return value


def compare_outputs(reference, output, file_manifest):
    import numpy as np
    checks, arrays = {}, {}
    for name in file_manifest:
        if not name.endswith(".npz"):
            continue
        with np.load(reference/name, allow_pickle=False) as old, np.load(output/name, allow_pickle=False) as new:
            if set(old.files) != set(new.files):
                raise ValueError("saved array keys differ: "+name)
            equal = True
            for key in old.files:
                left, right = old[key], new[key]
                same = (left.shape == right.shape and left.dtype == right.dtype
                        and left.tobytes(order="C") == right.tobytes(order="C"))
                arrays[name+"/"+key] = bool(same)
                equal = equal and same
            checks[name] = bool(equal)
    old, new = read_json(reference/"RESULTS.json"), read_json(output/"RESULTS.json")
    selected = ("completed", "all_scientific_checks", "checks", "model_counts",
        "panels", "teacher", "baseline_greedy", "field_greedy", "routing",
        "old96_risk_half_mean_squared_logit_change", "parent_state_before", "parent_state_after",
        "backbone_state_before", "backbone_state_after", "head_before", "software")
    for name in selected:
        checks["result/"+name] = scientific_projection(old[name]) == scientific_projection(new[name])
    checks["field_calls_and_rows"] = all(old["field_cost"][k] == new["field_cost"][k] for k in
        ("calls_started", "calls_completed", "rows_started", "rows_completed", "failed_calls"))
    return {"checks": checks, "saved_array_equalities": arrays,
        "array_count": len(arrays), "all_equal": all(checks.values()) and all(arrays.values()),
        "full_vocabulary_hashes_compared_in_scientific_projection": True,
        "reference_result": identity(reference/"RESULTS.json"),
        "replay_result": identity(output/"RESULTS.json")}


def make_observer(runtime, field, observations, evidence, maximum_events):
    observer = Observer(maximum_events)
    for name, function in (
        ("observation", runtime.ActualModel.observation),
        ("field_apply", field.LocalParameterField.apply),
        ("field_coordinates", field.LocalParameterField.coordinates),
        ("field_timer_envelope", observations.FieldTiming.apply),
        ("save_observation", observations.save_observation),
        ("parent_statistics", evidence.parent_statistics), ("panel_metrics", evidence.panel_metrics),
        ("path_metrics", evidence.path_metrics), ("compact_actual", evidence.compact_actual),
        ("save_npz", evidence.save_npz), ("write_result_json", evidence.write_new)):
        observer.register(name, function)

    def discover(returned):
        model_runtime = returned[0]
        observer.register("backbone_forward", model_runtime.model.gpt_neox.forward,
                          model_runtime.model.gpt_neox)
        observer.register("head_forward", model_runtime.model.embed_out.forward,
                          model_runtime.model.embed_out)
        np, torch = runtime.np, model_runtime.torch

        def classify(function):
            name, owner = getattr(function, "__name__", ""), getattr(function, "__self__", None)
            if name == "numpy" and isinstance(owner, torch.Tensor) and owner.dtype == torch.float32:
                return "f32_tensor_numpy_view"
            if name == "copy" and isinstance(owner, np.ndarray) and owner.dtype == np.float32:
                return "f32_numpy_output_copy"
            return None

        observer.register_c(runtime.ActualModel.observation, classify)

    observer.after_load(runtime.load_model, discover)
    return observer


def main():
    parser = argparse.ArgumentParser()
    for name in ("study-dir", "candidate-dir", "model-path", "corpus", "reference-dir", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--expected-source-manifest-sha256", required=True)
    parser.add_argument("--frozen-commit", required=True)
    args = parser.parse_args()
    started, cpu_started = time.monotonic(), time.process_time()
    out, own = args.output, Path(__file__).resolve().parent
    report = {"schema": "pft.operator-profile.worker.v2", "completed": False,
        "all_checks_passed": False, "scientific_launches": 0, "automatic_retries": 0,
        "new_unseen_inputs_used": False, "fitting_calls": 0, "native_compilations": 0,
        "scientific_functions_or_model_hooks_modified": False, "frozen_commit": args.frozen_commit}
    observer = checkpoint = None
    try:
        if identity(own/"SOURCE_MANIFEST.json")["sha256"] != args.expected_source_manifest_sha256:
            raise ValueError("profile source manifest differs")
        manifest, protocol = read_json(own/"SOURCE_MANIFEST.json"), read_json(own/"PROTOCOL.json")
        report["source_files"] = check_manifest(own, manifest["files"])
        study, family = args.study_dir, args.study_dir/"local_parameter_field_v1"
        actual = family/"actual_v1"
        if identity(actual/"MANIFEST.json")["sha256"] != protocol["science_manifest_sha256"]:
            raise ValueError("original scientific manifest differs")
        science = read_json(actual/"MANIFEST.json")
        for name, expected in science["source_sha256"].items():
            if identity(study/name)["sha256"] != expected:
                raise ValueError("original source differs: "+name)
        if identity(args.reference_dir/"PUBLIC_ARTIFACTS.json")["sha256"] != protocol["reference_manifest_sha256"]:
            raise ValueError("reference public manifest differs")
        reference_files = read_json(args.reference_dir/"PUBLIC_ARTIFACTS.json")["files"]
        report["reference_files"] = check_manifest(args.reference_dir, reference_files)
        reference = read_json(args.reference_dir/"RESULTS.json")
        if identity(args.reference_dir/"RESULTS.json")["sha256"] != protocol["reference_result_sha256"]:
            raise ValueError("reference result differs")
        if identity(args.corpus)["sha256"] != reference["third_panel_provenance"]["corpus_sha256"]:
            raise ValueError("replay corpus differs; no download or replacement allowed")
        report["environment"] = {"python": platform.python_version(),
            "packages": {k: importlib.metadata.version(k) for k in protocol["packages"]},
            "thread_environment": {k: os.environ.get(k) for k in protocol["thread_environment"]}}
        if (report["environment"]["python"] != protocol["python"]
                or report["environment"]["packages"] != protocol["packages"]
                or report["environment"]["thread_environment"] != protocol["thread_environment"]):
            raise ValueError("fixed replay environment differs")
        sys.path[:0] = [str(actual), str(family), str(study/"fresh64")]
        spec = importlib.util.spec_from_file_location("_frozen_actual_driver", actual/"run.py")
        driver = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(driver)
        import runtime
        import field
        import observations
        import evidence
        for module, expected_path in (
            (runtime, study/"fresh64/runtime.py"), (evidence, study/"fresh64/evidence.py"),
            (field, family/"field.py"), (observations, actual/"observations.py")):
            if Path(module.__file__).resolve() != expected_path.resolve():
                raise ValueError("scientific import resolved outside its bound source")
        observer = make_observer(runtime, field, observations, evidence, protocol["max_profile_events"])
        sys.argv = [str(actual/"run.py"), "--manifest-sha256", protocol["science_manifest_sha256"],
            "--candidate-dir", str(args.candidate_dir), "--model-path", str(args.model_path),
            "--corpus", str(args.corpus), "--output", str(out/"actual_results"),
            "--max-seconds", str(protocol["scientific_max_seconds"])]
        checkpoint = LoadBoundary(runtime.load_model, observer)
        checkpoint.start()
        report["scientific_launches"] = 1
        try:
            report["scientific_exit_code"] = driver.main()
        finally:
            if checkpoint.profile_started:
                observer.stop()
            checkpoint.close()
            report["profile"] = observer.report()
            report["profile"]["load_boundary"] = checkpoint.report()
            atomic_json(out/"PROFILE.json", report["profile"])
        result = read_json(out/"actual_results/RESULTS.json")
        report["science_completed"] = result["completed"]
        report["all_scientific_checks"] = result["all_scientific_checks"]
        report["equivalence"] = compare_outputs(args.reference_dir, out/"actual_results", reference_files)
        expected_counts = protocol["expected_observed_calls"]
        stats = report["profile"]["stats"]
        report["profile_count_checks"] = {name: name in stats and
            stats[name]["calls_started"] == count and stats[name]["return_events"] == count
            for name, count in expected_counts.items()}
        report["post_source_files"] = check_manifest(own, manifest["files"])
        report["completed"] = True
        report["all_checks_passed"] = bool(report["scientific_exit_code"] == 0
            and report["science_completed"] and report["all_scientific_checks"]
            and report["equivalence"]["all_equal"] and report["profile"]["complete"]
            and report["profile"]["load_boundary"]["complete"]
            and report["profile"]["profile_restored_to_none"]
            and all(report["profile_count_checks"].values()))
    except BaseException as error:
        raw = traceback.format_exc()
        (out/"WORKER_FAILURE.private.txt").write_text(raw)
        for name in ("study_dir", "candidate_dir", "model_path", "corpus", "reference_dir", "output"):
            raw = raw.replace(str(getattr(args, name)), "<"+name+">")
        raw = raw.replace(str(own), "<profile-source>")
        (out/"WORKER_FAILURE.txt").write_text(raw)
        report["failure"] = {"type": type(error).__name__, "message": raw.splitlines()[-1]}
    finally:
        if observer is not None and sys.getprofile() is observer.function:
            observer.stop()
        if checkpoint is not None:
            checkpoint.close()
        if observer is not None and "profile" not in report:
            report["profile"] = observer.report()
            report["profile"]["load_boundary"] = checkpoint.report() if checkpoint is not None else None
            atomic_json(out/"PROFILE.json", report["profile"])
        report["wall_seconds"] = time.monotonic()-started
        report["cpu_seconds"] = time.process_time()-cpu_started
        report["maximum_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        atomic_json(out/"WORKER_RESULTS.json", report)
    print(json.dumps({k: report.get(k) for k in
        ("completed", "all_checks_passed", "scientific_launches", "science_completed",
         "all_scientific_checks", "wall_seconds", "cpu_seconds")}))
    return 0 if report["all_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
