#!/usr/bin/env python3
"""Run one frozen, resumed 25-step path for each existing Natural36 context."""
import argparse
import gc
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import signal
import sys
import time
import traceback

sys.dont_write_bytecode = True


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as handle:
        while block := handle.read(1048576):
            value.update(block)
    return value.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text())


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def checked(path, expected):
    if digest(path) != expected:
        raise AssertionError("Frozen file identity differs: " + str(path))


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def peak_rss():
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(value if sys.platform == "darwin" else value * 1024)


def boundary_checks(PrefixCursor, model, space, context, noise, binding, meter,
                    np, array_sha, output, checkpoint=None):
    """Every deliberately rejected operation must leave its state and calls intact."""
    receipts = []

    def fresh(**kwargs):
        return PrefixCursor(model, space, context, noise, binding, **kwargs)

    def snapshot(cursor):
        return None if cursor is None else {
            "step": cursor.k, "failed": cursor.failed, "budget": cursor.total_budget,
            "remaining": cursor.remaining_nfe, "binding": identity(cursor.binding),
            **{name: array_sha(getattr(cursor, name)) for name in
               ("state", "context", "grid", "grid_pos", "y", "y_null")}}

    def reject(name, action, cursor=None):
        before, calls = snapshot(cursor), meter.calls
        try:
            action()
        except (ValueError, RuntimeError) as error:
            if snapshot(cursor) != before or meter.calls != calls:
                raise AssertionError("Rejected operation changed state/work: " + name)
            receipts.append({"case": name, "rejected": True, "new_calls": 0,
                             "state_unchanged": True, "error_type": type(error).__name__})
        else:
            raise AssertionError("Invalid operation was accepted: " + name)

    if checkpoint is None:
        for budget in (-1, True, 1.5, 51):
            reject("budget_" + repr(budget), lambda budget=budget: fresh(nfe_budget=budget))
        for budget in (0, 1):
            cursor = fresh(nfe_budget=budget)
            reject("insufficient_" + str(budget), lambda: cursor.advance_to(1), cursor)
        for target in (-1, True, 1.5, 26):
            cursor = fresh()
            reject("target_" + repr(target), lambda target=target: cursor.advance_to(target), cursor)
        cursor = fresh()
        reject("intermediate_terminal_output", cursor.terminal_output, cursor)
        for name in ("state", "context", "grid"):
            cursor = fresh()
            getattr(cursor, name).reshape(-1)[1] += .01
            reject("modified_live_" + name, lambda: cursor.advance_to(1), cursor)
    else:
        path, receipt = checkpoint
        cursor = fresh()
        reject("checkpoint_digest", lambda: cursor.restore(path, "0" * 64), cursor)
        wrong = dict(binding, decoder_state_sha256="0" * 64)
        cursor = PrefixCursor(model, space, context, noise, wrong)
        reject("checkpoint_model_binding", lambda: cursor.restore(path, receipt["sha256"]), cursor)
        cursor = PrefixCursor(model, space, context + .01, noise, binding)
        reject("checkpoint_context_binding", lambda: cursor.restore(path, receipt["sha256"]), cursor)
        with np.load(path, allow_pickle=False) as archive:
            state, metadata = archive["state"].copy(), archive["metadata"].copy()
        state.reshape(-1)[0] += 1.
        modified = output / "negative_modified_checkpoint.npz"
        with modified.open("xb") as handle:
            np.savez_compressed(handle, state=state, metadata=metadata)
        cursor = fresh()
        reject("checkpoint_state_checksum", lambda: cursor.restore(modified, digest(modified)), cursor)
    return receipts


def execute(args):
    started, cpu_started = time.perf_counter(), time.process_time()
    here, asset_root, output = Path(__file__).resolve().parent, args.asset_root.resolve(), args.output.resolve()
    protocol = read_json(here / "PROTOCOL.json")
    admission_path = asset_root / "admission_prepared_v3/admission.json"
    checked(admission_path, protocol["original_admission_sha256"])
    admission = read_json(admission_path)
    original = Path(admission["scientific_output"]).resolve()
    if output.is_relative_to(original):
        raise ValueError("The original scientific namespace is read only")
    output.mkdir(parents=True, exist_ok=False)
    report = {"schema": "muni-fixed-grid-persistent-prefix-run-v1", "complete": False,
              "failures": [], "cases": [], "boundary_checks": [], "phases": {},
              "protocol_sha256": digest(here / "PROTOCOL.json"), "training_steps": 0,
              "new_noise_draws": 0, "encoder_forward_calls": 0, "clip_forward_calls": 0,
              "checkpoint_scope": "New cursor objects restored in the same process and model instance.",
              "reference_scope": "Frozen historical uninterrupted 25-step arrays and all call traces.",
              "cost_scope": "Decoder-only linear MAC; total observed wall/CPU includes this process's imports, loading, verification and checkpoint I/O. Cached encoder/CLIP forward costs excluded.",
              "prefix_quality_evaluated": False, "heldout_population_claim": False}
    meter, model, before_hashes, binding, handles = None, None, None, None, []
    completed = {"calls": 0}
    ledger, endpoints, active_precision, rng_before = {}, {}, None, None

    def alarm(signum, frame):
        raise TimeoutError("Prospectively frozen 600-second science deadline")

    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(int(protocol["science_seconds"]))
    try:
        for name, expected in protocol["new_sources"].items():
            checked(here / name, expected)
        for name, expected in protocol["cached_sources"].items():
            checked(asset_root / name, expected)
        for name, expected in protocol["original_files"].items():
            checked(original / name, expected)
        versions = {name: importlib.metadata.version(name) for name in protocol["packages"]}
        if versions != protocol["packages"] or versions != admission["package_versions"]:
            raise AssertionError("Exact original dependency versions required")
        if admission["route"] != "cpu_reference":
            raise AssertionError("The frozen historical CPU reference route is required")
        os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
        import numpy as np
        import torch
        sys.path.insert(0, str(asset_root / "sources"))
        import quality_components as Q
        import quality_precision as P
        from prefix_cursor import PrefixCursor, array_sha
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.set_grad_enabled(False)
        torch.use_deterministic_algorithms(True)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
        active_precision = P.configure(torch, "cpu_reference")
        if active_precision != admission["precision_profile"]:
            raise AssertionError("Original CPU precision profile differs")

        def guard():
            if time.perf_counter() - started > protocol["science_seconds"]:
                raise TimeoutError("Science deadline exceeded")
            if peak_rss() > protocol["memory_max_bytes"]:
                raise MemoryError("Observed peak RSS exceeds frozen cap")
            if P.check(torch, "cpu_reference") != active_precision:
                raise AssertionError("Runtime precision drift")
            report["precision_checks"] = report.get("precision_checks", 0) + 1

        report["runtime"] = {"python": platform.python_version(), "packages": versions,
                             "device": "cpu", "threads": torch.get_num_threads(),
                             "interop_threads": torch.get_num_interop_threads(),
                             "precision": active_precision, "deterministic": True}
        old_result, old_ledger = read_json(original / "result.json"), read_json(original / "executed_ledger.json")
        old_bindings = read_json(original / "muni_weight_bindings.json")
        arrays = {}
        for name in ("inputs", "noises", "outputs"):
            with np.load(original / (name + ".npz"), allow_pickle=False) as archive:
                arrays[name] = {key: archive[key].copy() for key in archive.files}
        tick = time.perf_counter()
        report["phases"]["imports_inputs_and_verification_seconds"] = tick - started
        guard()
        models, space, loaded_binding = Q.load_muni(admission["paths"], torch.device("cpu"))
        model = models["image_decoder_net"]
        del models
        gc.collect()
        before_hashes = Q.module_hashes(model)
        old_decoder = next(row for row in old_bindings["bindings"] if row["model"] == "image_decoder_net")
        expected_hashes = {row["parameter"]: row["sha256"] for row in old_decoder["tensor_bindings"]}
        if len(before_hashes) != 75 or before_hashes != expected_hashes:
            raise AssertionError("All 75 decoder tensor identities must match the original")
        for key in ("definition_ast_sha256", "sampler_ast_sha256"):
            if loaded_binding[key] != old_bindings[key]:
                raise AssertionError("Loaded definition identity changed: " + key)
        binding = {"decoder_state_sha256": identity(before_hashes),
                   "source_bundle_sha256": identity(protocol["cached_sources"]),
                   "new_sources_sha256": identity(protocol["new_sources"]),
                   "precision": active_precision, "packages": versions}
        write_json(output / "MODEL_BINDING.json", {"binding": binding, "before": before_hashes,
                                                   "after": None, "definition": loaded_binding})
        report["phases"]["model_load_and_binding_seconds"] = time.perf_counter() - tick
        guard()
        handles.append(model.register_forward_pre_hook(lambda module, values: guard()))
        meter = Q.LinearMeter(model, is_flow=True)

        def post_hook(module, values, result):
            completed["calls"] += 1
            guard()

        handles.append(model.register_forward_hook(post_hook))
        references = {row["key"]: row for row in old_result["rows"] if row["steps"] == 25}
        rng_before = torch.get_rng_state().clone()
        for seed in protocol["flow_seeds"]:
            noise = torch.from_numpy(arrays["noises"][f"seed{seed}__flow_noise"].copy())
            for posterior in protocol["posterior_types"]:
                base_context = arrays["inputs"][f"seed{seed}__{posterior}__context"]
                for context_type in protocol["context_types"]:
                    key = f"seed{seed}_{posterior}_{context_type}_steps25"
                    reference = references[key]
                    context_array = base_context if context_type == "matched" else base_context[(np.arange(8) + 1) % 8]
                    context = torch.from_numpy(context_array.copy())
                    if array_sha(context) != reference["context_sha256"] or array_sha(noise) != reference["initial_noise_sha256"]:
                        raise AssertionError("Exact original plan context/noise required")
                    first = not report["cases"]
                    if first:
                        report["boundary_checks"].extend(boundary_checks(PrefixCursor, model, space, context, noise, binding, meter, np, array_sha, output))
                    row = {"key": key, "complete": False, "checkpoints": [],
                           "context_sha256": array_sha(context), "initial_noise_sha256": array_sha(noise)}
                    report["cases"].append(row)
                    cursor = PrefixCursor(model, space, context, noise, binding)
                    calls_before, mac_before, completed_before = meter.calls, meter.macs, completed["calls"]
                    case_started, checkpoint_seconds = time.perf_counter(), 0.
                    for step in protocol["checkpoint_steps"]:
                        cursor.advance_to(step)
                        checkpoint_path = output / f"{key}_prefix{step}.npz"
                        tick = time.perf_counter()
                        receipt = cursor.save(checkpoint_path)
                        state_sha = array_sha(cursor.state)
                        row["checkpoints"].append({"file": receipt["file"], "bytes": receipt["bytes"],
                                                   "sha256": receipt["sha256"], "step": step,
                                                   "state_sha256": state_sha, "u": float(cursor.grid[step])})
                        if step < 25:
                            del cursor
                            cursor = PrefixCursor(model, space, context, noise, binding)
                            cursor.restore(checkpoint_path, receipt["sha256"])
                            if array_sha(cursor.state) != state_sha or cursor.k != step:
                                raise AssertionError("Checkpoint tensor round-trip failed")
                        checkpoint_seconds += time.perf_counter() - tick
                        if first and step == 1:
                            report["boundary_checks"].extend(boundary_checks(PrefixCursor, model, space, context, noise, binding, meter, np, array_sha, output, (checkpoint_path, receipt)))
                        write_json(output / "PROGRESS.json", {"complete": False, "current": key,
                                                             "step": step, "entered_calls": meter.calls,
                                                             "completed_calls": completed["calls"]})
                    no_op_state, no_op_calls = array_sha(cursor.state), meter.calls
                    cursor.advance_to(25)
                    if meter.calls != no_op_calls or array_sha(cursor.state) != no_op_state:
                        raise AssertionError("Terminal no-op changed state or spent work")
                    final = cursor.terminal_output().cpu().numpy()
                    expected = arrays["outputs"][key + "__generated_standardized"]
                    row["endpoint_sha256"] = array_sha(final)
                    row["historical_endpoint_sha256"] = array_sha(expected)
                    row["endpoint_max_absolute_error"] = float(np.max(np.abs(final.astype(np.float64) - expected)))
                    if final.dtype != expected.dtype or final.shape != expected.shape or final.tobytes() != expected.tobytes():
                        raise AssertionError("Byte-exact historical endpoint mismatch: " + key)
                    old_trace = old_ledger["image_flow"]["trace"][reference["flow_trace_start"]:reference["flow_trace_stop"]]
                    new_trace = meter.trace[calls_before:]
                    if len(new_trace) != 50 or len(old_trace) != 50:
                        raise AssertionError("Exactly 50 decoder calls per plan required")
                    for index, (new, old) in enumerate(zip(new_trace, old_trace, strict=True)):
                        if any(new[field] != old[field] for field in protocol["trace_fields"]):
                            raise AssertionError(f"Historical call-trace mismatch: {key}, call {index}")
                    if meter.macs - mac_before != 27446476800 or completed["calls"] - completed_before != 50:
                        raise AssertionError("Per-plan actual MAC/completed-call count differs")
                    if array_sha(context) != reference["context_sha256"] or array_sha(noise) != reference["initial_noise_sha256"]:
                        raise AssertionError("Original caller input tensors changed")
                    row.update(complete=True, trace_events_equal=50, entered_calls=50, completed_calls=50,
                               decoder_linear_mac=27446476800, terminal_noop_calls=0,
                               checkpoint_io_seconds=checkpoint_seconds, wall_seconds=time.perf_counter() - case_started)
                    endpoints[key] = final.copy()
        report["generation_rng_unchanged"] = torch.equal(rng_before, torch.get_rng_state())
        if not report["generation_rng_unchanged"] or len(report["cases"]) != 12 or meter.calls != 600 or completed["calls"] != 600 or meter.macs != 329357721600:
            raise AssertionError("Complete fixed generation/cost/RNG contract differs")
        for name, expected in protocol["original_files"].items():
            checked(original / name, expected)
        guard()
        report["complete"] = True
    except Exception:
        report["failures"].append(traceback.format_exc())
    finally:
        signal.alarm(0)
        for handle in handles:
            handle.remove()
        if meter is not None:
            ledger = meter.report()
            meter.close()
        if model is not None and before_hashes is not None:
            try:
                after_hashes = Q.module_hashes(model)
                report["decoder_weights_unchanged"] = before_hashes == after_hashes
                write_json(output / "MODEL_BINDING.json", {"binding": binding, "before": before_hashes,
                                                           "after": after_hashes, "definition": loaded_binding})
                if not report["decoder_weights_unchanged"]:
                    raise AssertionError("Loaded decoder weights changed")
            except Exception:
                report["complete"] = False
                report["failures"].append(traceback.format_exc())
        if rng_before is not None:
            report["generation_rng_unchanged"] = torch.equal(rng_before, torch.get_rng_state())
            if not report["generation_rng_unchanged"]:
                report["complete"] = False
                report["failures"].append("CPU RNG state changed after generation admission")
    report["actual_cost"] = {"entered_batch_calls": 0 if meter is None else meter.calls,
                             "completed_batch_calls": completed["calls"],
                             "entered_sample_calls": 0 if meter is None else 8 * meter.calls,
                             "decoder_linear_mac": 0 if meter is None else meter.macs}
    write_json(output / "EXECUTED_LEDGER.json", {"image_flow": ledger, "completed_calls": completed["calls"]})
    if endpoints:
        with (output / "ENDPOINTS.npz").open("xb") as handle:
            np.savez_compressed(handle, **endpoints)
    report["peak_rss_bytes"] = peak_rss()
    report["cpu_seconds_before_publication"] = time.process_time() - cpu_started
    report["wall_seconds_before_publication"] = time.perf_counter() - started
    if report["wall_seconds_before_publication"] > protocol["science_seconds"] or report["peak_rss_bytes"] > protocol["memory_max_bytes"]:
        report["complete"] = False
        report["failures"].append("Observed source time or RSS cap exceeded")
    write_json(output / "RESULT.json", report)
    write_json(output / "PROGRESS.json", {"complete": report["complete"], "cases": len(report["cases"]), **report["actual_cost"]})
    files = [{"path": path.name, "bytes": path.stat().st_size, "sha256": digest(path)}
             for path in sorted(output.iterdir()) if path.is_file() and path.name != "artifact-manifest.json"]
    write_json(output / "artifact-manifest.json", {"complete": report["complete"], "weights_bundled": False, "files": files})
    elapsed = time.perf_counter() - started
    if report["complete"] and (elapsed > protocol["science_seconds"] or peak_rss() > protocol["memory_max_bytes"]):
        report["complete"] = False
        report["failures"].append("Final publication exceeded the source time or RSS cap")
        write_json(output / "RESULT.json", report)
        write_json(output / "PROGRESS.json", {"complete": False, "cases": len(report["cases"]), **report["actual_cost"]})
        files = [{"path": path.name, "bytes": path.stat().st_size, "sha256": digest(path)}
                 for path in sorted(output.iterdir()) if path.is_file() and path.name != "artifact-manifest.json"]
        write_json(output / "artifact-manifest.json", {"complete": False, "weights_bundled": False, "files": files})
    elapsed = time.perf_counter() - started
    success = report["complete"]
    print(json.dumps({"complete": success, "cases": len(report["cases"]),
                      "final_publication_seconds": elapsed, "final_cpu_seconds": time.process_time() - cpu_started,
                      "final_peak_rss_bytes": peak_rss(), "errors": report["failures"],
                      "manifest_sha256": digest(output / "artifact-manifest.json")}))
    return 0 if success else 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--asset-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    sys.exit(execute(parser.parse_args()))
