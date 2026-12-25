"""Compare 4 observations x 9 modes x 2 frozen trained models; freeze before run."""
import argparse
import json
from pathlib import Path
import platform
import time
import traceback
import numpy as np
from native_compare_support import (
    SCIENCE_COMMIT, PROFILE, ROUTES, admitted_model, cdf_record, fixed_rows,
    png_roundtrip, request_bytes, sha, source_admission, state_flat, trace_execution, words)

TOLERANCE = 1e-10


def write_json(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n")


class Checks:
    def __init__(self):
        self.failures, self.errors = [], {}

    def equal(self, name, reference, actual):
        wrong_type = type(reference) in (bool, int, str) and type(reference) is not type(actual)
        if wrong_type or reference != actual:
            self.failures.append({"name": name, "reference": reference, "native": actual})

    def exact_array(self, name, reference, actual):
        a, b = np.asarray(reference), np.asarray(actual)
        if a.shape != b.shape or not np.array_equal(a, b):
            self.failures.append({"name": name, "kind": "exact array mismatch"})

    def close(self, name, reference, actual):
        a, b = np.asarray(reference, dtype=np.float64), np.asarray(actual, dtype=np.float64)
        if a.shape != b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():
            self.failures.append({"name": name, "kind": "finite shape mismatch"})
            return
        absolute = float(np.max(np.abs(a-b))) if a.size else 0.
        scaled = float(np.max(np.abs(a-b)/np.maximum(1., np.maximum(np.abs(a), np.abs(b))))) if a.size else 0.
        self.errors[name] = {"max_absolute": absolute, "max_scaled": scaled, "coordinates": int(a.size)}
        if scaled > TOLERANCE:
            self.failures.append({"name": name, "kind": "scaled tolerance exceeded", "max_scaled": scaled})


def compare_case(native, request, observed, mode, parameters, mean, binding,
                 export_manifest, encoder_digest, initial_digest, modules, directory):
    _, inference, core, q, runtime, _ = modules
    with trace_execution(q, runtime) as trace:
        if mode < 2:
            options = {"policy_uniforms": np.array([[.37, .73]])} if mode == 0 else {}
            result = inference.infer_controlled(parameters, mean, observed[None],
                mode="sampled" if mode == 0 else "greedy", token_uniforms=np.array([.37]), **options)
        else:
            result = inference.infer_static(parameters, mean, observed[None],
                route=ROUTES[mode-2], token_uniforms=np.array([.37]))
    check = Checks()
    identities = {"schema": "hepta.hcsn.qvi.all-boundary-control-native-probe.v2", "profile": PROFILE,
        "model_digest": binding["output_model_digest"], "control_digest": export_manifest["control_sha256"],
        "binding": binding, "source_digest": request[12:44].hex(),
        "input_digest": sha(b"hepta.hcsn.qvi.observed-checkerboard.v1"+words(observed)),
        "request_digest": sha(request), "model_f64_roundtrip": True, "control_f64_roundtrip": True,
        "mode": mode, "token_uniform": .37, "policy_uniforms": [.37, .73] if mode == 0 else [0., 0.],
        "initial_encoder_digest": encoder_digest, "authority": "deny_all"}
    for name, expected in identities.items():
        check.equal(name, expected, native[name])
    check.exact_array("observed_pixels", observed, native["observed_pixels"])
    if mode == 0:
        first = state_flat(native["decisions"][0]["state_before"])
        initial_digest = sha(b"hepta.hcsn.qvi.initial-state-words.v1"+words(first))
    check.equal("initial_state_digest", initial_digest, native["initial_state_digest"])
    generation = int(result["generations"][0])
    route = result["routes"][0, :generation].tolist()
    charged, calls = int(result["charged_work"][0]), int(result["controller_calls"][0])
    exact = {"route": route, "executed_ticks": result["qvi_tick_examples"],
        "inner_base_charged_units": 3+16*generation, "charged_units": charged,
        "remaining_units": 38-charged, "controller_calls": calls,
        "initialization_calls": 1, "paired_head_calls": 1,
        "sampled_token": int(result["sampled_tokens"][0])}
    for name, expected in exact.items():
        check.equal(name, expected, native[name])
    for name, expected in {"initial_calls": 1, "head_calls": 1,
                           "actor_calls": calls, "tick_calls": 16*generation}.items():
        check.equal("reference_spy_"+name, expected, trace[name])
    values = {"encoded": trace["encoded"], "state": result["terminal_state"][0],
        "boundary_features": 2*(result["terminal_state"][0, :8]-q.LOW)/q.SPAN-1,
        "logits": result["outputs"][0], "token_probabilities": result["token_probabilities"][0],
        "image": result["continuous_images"][0], "event_count": trace["events"],
        "maximum_mass_error": result["maximum_mass_error"]}
    for name, expected in values.items():
        actual = state_flat(native[name]) if name == "state" else native[name]
        check.close(name, expected, actual)
    check.exact_array("image_u8", result["image_u8"][0], native["image_u8"])
    check.equal("decision_count", calls, len(native["decisions"]))
    control_margins, decisions = [], []
    for i, (reference, captured, actual) in enumerate(zip(result["decisions"], trace["decisions"], native["decisions"])):
        action = int(reference["actions"][0])
        before = int(reference["budget_before_controller"][0])
        fields = {"generation": i, "action": action, "budget_before_controller": before,
                  "budget_after_action": before-1-(2 if action == 0 else 16),
                  "refinement_ticks": 0 if action == 0 else 16}
        for name, expected in fields.items():
            check.equal(f"decision_{i}_{name}", expected, actual[name])
        check.close(f"decision_{i}_state", captured["state"], state_flat(actual["state_before"]))
        for a, b in (("features", "actor_features"), ("logits", "logits"), ("probabilities", "probabilities")):
            check.close(f"decision_{i}_{b}", captured[a], actual[b])
        if mode == 0 and i < 2:
            control_margins.append(cdf_record(captured["probabilities"], actual["probabilities"], (.37, .73)[i]))
        decisions.append({**fields, "forced_emit": i == 2})
    token_margin = cdf_record(result["token_probabilities"][0], native["token_probabilities"], .37)
    png = png_roundtrip(native["image_u8"], directory/"native.png")
    arrays = {"reference_"+k: np.asarray(v) for k, v in values.items()}
    arrays.update(reference_initial=trace["initial"], reference_image_u8=result["image_u8"][0])
    for i, captured in enumerate(trace["decisions"]):
        arrays.update({f"reference_decision_{i}_{k}": v for k, v in captured.items()})
    np.savez_compressed(directory/"reference_arrays.npz", **arrays)
    return {"passed": not check.failures, "failures": check.failures, "errors": check.errors,
            "route": route, "charged_units": charged, "decisions": decisions,
            "control_cdf_margins": control_margins, "token_cdf_margin": token_margin,
            "initial_state_digest": initial_digest, "native_png": png}, initial_digest


def run(args, output, receipt):
    modules = source_admission(args.study.resolve())
    study = modules[0]
    descriptor_raw = args.models.read_bytes()
    entries = json.loads(descriptor_raw)
    if (type(entries) is not list or len(entries) != 2
            or [e.get("panel") for e in entries] != ["cold", "warm"]
            or any(set(e) != {"panel", "export", "run", "previous_run", "native_results"} for e in entries)):
        raise ValueError("Exactly cold then warm joint17 descriptors are required")
    (output/"MODELS.original.json").write_bytes(descriptor_raw)
    receipt.update(models_descriptor_sha256=sha(descriptor_raw),
                   scientific_source_manifest_sha256=modules[-1], reference_source_sha256=study.source_identity())
    cases, model_records = [], []
    for entry in entries:
        panel = entry["panel"]
        export, current, previous, native_root = (Path(entry[k]).resolve() for k in
                                                  ("export", "run", "previous_run", "native_results"))
        p, mean, binding, manifest, encoder_digest = admitted_model(export, current, previous, panel, study)
        requests = {r["name"]: r for r in manifest["requests"]}
        expected_names = {f"case{i:02d}_mode{mode:02d}.hcsni" for i in range(4) for mode in range(9)}
        if len(manifest["requests"]) != 36 or set(requests) != expected_names:
            raise ValueError("Fixed 36-request matrix differs")
        model_records.append({"panel": panel, "binding": binding,
            "export_manifest_sha256": sha((export/"EXPORT_MANIFEST.json").read_bytes()),
            "checkpoint_step": 240, "seed": 17, "arm": "joint", "actual_envelope_words_equal": True,
            "original_checkpoint_archive_verified": True})
        for i, observed in enumerate(fixed_rows()):
            initial_digest = None
            for mode in range(9):
                name = f"case{i:02d}_mode{mode:02d}"
                directory = output/panel/name
                directory.mkdir(parents=True, exist_ok=False)
                request = (export/"requests"/(name+".hcsni")).read_bytes()
                descriptor = requests[name+".hcsni"]
                if (request != request_bytes(observed, mode) or len(request) != 580
                        or descriptor != {"name": name+".hcsni", "bytes": 580,
                                          "sha256": sha(request), "mode": mode}):
                    raise ValueError("Prospective request changed: "+name)
                (directory/"request.original.hcsni").write_bytes(request)
                native_raw = (native_root/(name+".json")).read_bytes()
                (directory/"native.original.json").write_bytes(native_raw)
                record, initial_digest = compare_case(json.loads(native_raw), request, observed, mode,
                    p, mean, binding, manifest, encoder_digest, initial_digest, modules, directory)
                record.update(panel=panel, observation=i, mode=mode,
                              request_sha256=sha(request), native_stdout_sha256=sha(native_raw))
                write_json(directory/"COMPARISON.json", record)
                cases.append(record)
                receipt.update(completed_cases=len(cases), cases=cases)
    if len(cases) != 72 or study.source_identity() != receipt["reference_source_sha256"]:
        raise AssertionError("Incomplete matrix or changed frozen reference")
    receipt.update(status="passed" if all(c["passed"] for c in cases) else "failed",
        models=model_records, completed_cases=72, reference_lazy_forward_calls=72,
        maximum_scaled_error=max(v["max_scaled"] for c in cases for v in c["errors"].values()),
        failures=sum(len(c["failures"]) for c in cases),
        compared_continuous_coordinates=sum(v["coordinates"] for c in cases for v in c["errors"].values()),
        native_png_files=72, private_media_read=False, benchmark_rows_read=0,
        confirmation_rows_read=0, optimizer_updates=0, candidate_selection=False,
        sampled_path_universal_bitwise_equivalence_claimed=False,
        boundary_scope="fixed uniforms only; each actual/reference CDF margin and gap retained",
        original_archive_admission_shared_with_exporter=True,
        numerical_reference="unchanged source-bound infer_controlled/infer_static; wrappers delegate once")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--study", type=Path, required=True)
    parser.add_argument("--models", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parent
    sources = {name: sha((root/name).read_bytes()) for name in
               ("compare_all_boundary_control.py", "native_compare_support.py", "export_all_boundary_control.py")}
    started = time.perf_counter()
    receipt = {"schema": "hepta.native-all8.numpy-parity.v1", "status": "running",
               "source_sha256": sources, "science_commit": SCIENCE_COMMIT,
               "fixed_scaled_tolerance": TOLERANCE, "planned_cases": 72,
               "python": platform.python_version(), "numpy": np.__version__, "completed_cases": 0}
    try:
        run(args, args.output, receipt)
    except Exception as error:
        receipt.update(status="failed", error=repr(error), traceback=traceback.format_exc())
    finally:
        if {n: sha((root/n).read_bytes()) for n in sources} != sources:
            receipt.update(status="failed", source_changed_during_run=True)
        receipt["wall_seconds"] = time.perf_counter()-started
        write_json(args.output/"qualification.json", receipt)
        files = {str(p.relative_to(args.output)): {"bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
                 for p in sorted(args.output.rglob("*")) if p.is_file()}
        write_json(args.output/"FILE_MANIFEST.json", {"files": files})
        print(json.dumps({k: v for k, v in receipt.items() if k not in ("cases", "reference_source_sha256")}))
    if receipt["status"] != "passed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
