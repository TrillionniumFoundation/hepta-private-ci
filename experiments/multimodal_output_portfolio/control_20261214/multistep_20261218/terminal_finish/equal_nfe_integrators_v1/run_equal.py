#!/usr/bin/env python3
"""Run 24 frozen equal-NFE paths once; score only after generation has ended."""
import argparse
import json
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

sys.dont_write_bytecode = True
from admission import prepare, read_json, sha, verify_inputs, write_json


def execute(args):
    wall, cpu = time.perf_counter(), time.process_time()
    here = Path(__file__).resolve().parent
    protocol = read_json(here / "PROTOCOL.json")
    output, asset = args.output.resolve(), args.asset_root.resolve()
    prefix, finish = args.prefix_root.resolve(), args.finish_root.resolve()
    if any(output.is_relative_to(root) for root in (asset, prefix, finish)):
        raise ValueError("All old asset/result namespaces must remain read only")
    output.mkdir(parents=True, exist_ok=False)
    result = {
        "schema": "muni-equal-nfe-integrators-v1", "complete": False,
        "failures": [], "cases": [], "boundary_checks": [],
        "training_steps": 0, "new_noise_draws": 0, "encoder_forward_calls": 0,
        "clip_forward_calls": 0, "policy_trained": False,
        "experiment_kind": "Exploration after seeing the old eight-image results.",
        "unit": "One action/path controls all eight images together.",
        "source_git_blobs": protocol["source_git_blobs"],
        "protocol_sha256": sha(here / "PROTOCOL.json"),
        "quality_improvement_required": False,
        "independent_content_generalization_claim": False,
    }
    ctx, meter, rng = None, None, None
    hooks, endpoints, trajectories, arrays = [], {}, {}, {}
    completed = {"calls": 0}
    deadline, memory = protocol["runtime"]["science_seconds"], protocol["runtime"]["memory_max_bytes"]

    def alarm(signum, frame):
        raise TimeoutError("Frozen equal-NFE source deadline")

    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(deadline)
    try:
        ctx = prepare(asset, prefix, finish, here)
        np, torch, Q, P = ctx["np"], ctx["torch"], ctx["Q"], ctx["P"]
        from integrators import FixedIntegrator, array_sha
        from reporting import score, verify_run
        model = ctx["model"]
        result["runtime"] = {
            "packages": ctx["versions"], "precision": ctx["precision"],
            "python": sys.version, "device": "cpu",
            "threads": torch.get_num_threads(), "interop_threads": torch.get_num_interop_threads(),
        }

        def guard():
            if (time.perf_counter() - wall > deadline
                    or resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 > memory):
                raise RuntimeError("Frozen time or resident-memory limit exceeded")
            if P.check(torch, "cpu_reference") != ctx["precision"]:
                raise RuntimeError("Original precision profile changed")

        def pre(module, values):
            guard()
            if meter is not None and meter.calls >= 384:
                raise ValueError("No extra physical decoder invocation is admitted")

        def post(module, values, value):
            completed["calls"] += 1
            guard()

        hooks.append(model.register_forward_pre_hook(pre))
        meter = Q.LinearMeter(model, is_flow=True)
        hooks.append(model.register_forward_hook(post))
        rng = torch.get_rng_state().clone()
        prior = ctx["prefix_result"]["cases"]
        old_trace = read_json(prefix / "results/EXECUTED_LEDGER.json")["image_flow"]["trace"]
        trace_fields = ctx["prefix_protocol"]["trace_fields"]
        for old in prior:
            for method in protocol["methods"]:
                result["cases"].append({
                    "key": old["key"], "method": method["name"],
                    "integrator": method["integrator"], "steps": method["steps"],
                    "nfe_cap": 16, "status": "not_started",
                })
        first_field_by_cohort = {}
        for index, row in enumerate(result["cases"]):
            old = prior[index // 2]
            key, method, steps = row["key"], row["integrator"], row["steps"]
            parts = key.split("_")
            seed, posterior = int(parts[0][4:]), parts[1]
            base = ctx["contexts"][f"seed{seed}__{posterior}__context"]
            context_array = base if "_matched_" in key else base[(np.arange(8) + 1) % 8]
            context = torch.from_numpy(context_array.copy())
            noise = torch.from_numpy(ctx["noises"][f"seed{seed}__flow_noise"].copy())
            if array_sha(context) != old["context_sha256"] or array_sha(noise) != old["initial_noise_sha256"]:
                raise AssertionError("Exact old context/noise identity required")
            if index < 2:
                before = meter.calls
                try:
                    FixedIntegrator(model, ctx["space"], context, noise, ctx["binding"],
                                    meter, lambda: completed["calls"], method, steps, nfe_budget=15)
                except ValueError:
                    if meter.calls != before:
                        raise AssertionError("Budget rejection spent physical work")
                    result["boundary_checks"].append({
                        "case": method + "_budget15", "rejected": True, "new_calls": 0})
                else:
                    raise AssertionError("An unreserved complete path was accepted")
            action = FixedIntegrator(
                model, ctx["space"], context, noise, ctx["binding"],
                meter, lambda: completed["calls"], method, steps)
            row["status"] = "running"
            label = key + "__" + row["method"]
            try:
                value = action.run().cpu().numpy().copy()
            except BaseException:
                row["status"] = "failed"
                raise
            finally:
                row["execution"] = action.receipt
                trajectories.update({
                    label + "__" + name: value for name, value in action.arrays.items()})
            endpoints[label] = value
            arrays[label + "__generated_standardized"] = value
            row["status"] = "complete"
            first = action.receipt["fields"][0]
            new_events = meter.trace[first["trace_offset"]:first["trace_offset"] + 2]
            expected = old_trace[50 * (index // 2):50 * (index // 2) + 2]
            if any(a[field] != b[field] for a, b in zip(new_events, expected, strict=True) for field in trace_fields):
                raise AssertionError("Initial real field input differs from the old common initial state")
            if key in first_field_by_cohort and first["velocity_sha256"] != first_field_by_cohort[key]:
                raise AssertionError("Repeated identical first fields differ")
            first_field_by_cohort[key] = first["velocity_sha256"]
            row["initial_trace_matches_old_prefix"] = True
            if index < 2:
                before = meter.calls
                try:
                    action.run()
                except RuntimeError:
                    if meter.calls != before:
                        raise AssertionError("Repeated consumed path entered the model")
                    result["boundary_checks"].append({
                        "case": method + "_consumed", "rejected": True, "new_calls": 0})
                else:
                    raise AssertionError("A consumed path was reusable")
            write_json(output / "PROGRESS.json", {
                "phase": "generation", "completed_paths": len(endpoints),
                "entered_batch_nfe": meter.calls, "completed_batch_nfe": completed["calls"]})
        result["mechanism_checks"] = verify_run(
            ctx, result["cases"], meter, completed["calls"], result["boundary_checks"])
        if len(trajectories) != 336 or len(endpoints) != 24:
            raise AssertionError("Every accepted state and returned field must be retained")
        verify_inputs(ctx)
        guard()
        result["complete"] = True
    except BaseException:
        result["failures"].append(traceback.format_exc())
    finally:
        signal.alarm(0)
        for handle in hooks:
            handle.remove()
        if ctx is not None:
            try:
                after = ctx["Q"].module_hashes(ctx["model"])
                result["decoder_weights_unchanged"] = after == ctx["hashes"]
                result["generation_rng_unchanged"] = rng is None or ctx["torch"].equal(rng, ctx["torch"].get_rng_state())
                write_json(output / "MODEL_BINDING.json", {
                    "before": ctx["hashes"], "after": after,
                    "definition": ctx["definition"], "binding": ctx["binding"]})
                if not result["decoder_weights_unchanged"] or not result["generation_rng_unchanged"]:
                    raise AssertionError("Model tensors or generation RNG changed")
            except BaseException:
                result["complete"] = False
                result["failures"].append(traceback.format_exc())
        if meter is not None:
            write_json(output / "EXECUTED_LEDGER.json", {
                "image_flow": meter.report(), "completed_calls": completed["calls"]})
            meter.close()
        if ctx is not None and endpoints:
            try:
                scored, quality = score(ctx, result["cases"], endpoints)
                arrays.update(scored)
                result["post_generation_quality"] = quality
                verify_inputs(ctx)
                if result["complete"] and (len(arrays) != 360 or len(quality["new_rows"]) != 24):
                    raise AssertionError("All new output metrics must be retained")
            except BaseException:
                result["complete"] = False
                result["failures"].append(traceback.format_exc())
        if ctx is not None:
            try:
                if sum(value.nbytes for value in list(arrays.values()) + list(trajectories.values())) > protocol["output_uncompressed_max_bytes"]:
                    raise ValueError("Registered numerical artifact size bound exceeded")
                for name, values in (("OUTPUTS.npz", arrays), ("TRAJECTORIES.npz", trajectories)):
                    if values:
                        with (output / name).open("xb") as stream:
                            ctx["np"].savez_compressed(stream, **values)
            except BaseException:
                result["complete"] = False
                result["failures"].append(traceback.format_exc())
    result["actual_new_work"] = {
        "entered_batch_nfe": 0 if meter is None else meter.calls,
        "completed_batch_nfe": completed["calls"],
        "sample_nfe": 0 if meter is None else 8 * meter.calls,
        "decoder_linear_mac": 0 if meter is None else meter.macs,
    }
    result["historical_acquisition_batch_nfe"] = {"natural36": 792, "prefix": 600, "finish": 72}
    result["cost_exclusions"] = ["CLIP", "encoder", "full-media decoder", "non-Linear operations", "service overhead"]
    result["cpu_seconds_before_publication"] = time.process_time() - cpu
    result["wall_seconds_before_publication"] = time.perf_counter() - wall
    result["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    if result["wall_seconds_before_publication"] > deadline or result["peak_rss_bytes"] > memory:
        result["complete"] = False
        result["failures"].append("Final source time/memory bound exceeded")
    for publication in range(2):
        write_json(output / "RESULT.json", result)
        write_json(output / "PROGRESS.json", {
            "phase": "finished", "complete": result["complete"],
            "completed_paths": len(endpoints), **result["actual_new_work"]})
        files = [{"path": path.name, "bytes": path.stat().st_size, "sha256": sha(path)}
                 for path in sorted(output.iterdir()) if path.is_file() and path.name != "artifact-manifest.json"]
        write_json(output / "artifact-manifest.json", {"complete": result["complete"], "files": files})
        if time.perf_counter() - wall <= deadline or not result["complete"]:
            break
        result["complete"] = False
        result["failures"].append("Result publication exceeded the frozen source deadline")
    print(json.dumps({
        "complete": result["complete"], "completed_paths": len(endpoints),
        "new_work": result["actual_new_work"], "final_wall_seconds": time.perf_counter() - wall,
        "final_cpu_seconds": time.process_time() - cpu,
        "manifest_sha256": sha(output / "artifact-manifest.json"),
    }), flush=True)
    return 0 if result["complete"] else 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--asset-root", type=Path, required=True)
    parser.add_argument("--prefix-root", type=Path, required=True)
    parser.add_argument("--finish-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    sys.exit(execute(parser.parse_args()))
