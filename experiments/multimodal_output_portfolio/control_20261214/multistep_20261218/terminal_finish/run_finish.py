#!/usr/bin/env python3
"""Evaluate fixed terminal actions at saved prefixes; never select by target quality."""
import argparse
import json
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

sys.dont_write_bytecode = True
from finish_runtime import checked, prepare, sha, write_json


def execute(args):
    wall, cpu = time.perf_counter(), time.process_time()
    output, asset, prefix = args.output.resolve(), args.asset_root.resolve(), args.prefix_root.resolve()
    if output.is_relative_to(asset) or output.is_relative_to(prefix):
        raise ValueError("Original asset and prefix namespaces must remain read only")
    output.mkdir(parents=True, exist_ok=False)
    result = {"schema": "muni-explicit-terminal-actions-v1", "complete": False,
              "failures": [], "cases": [], "boundary_checks": [],
              "training_steps": 0, "new_noise_draws": 0, "encoder_forward_calls": 0,
              "clip_forward_calls": 0, "policy_trained": False,
              "scope": "Real frozen image-feature decoder; endpoint feature estimates, not pixels.",
              "cost_scope": "New physical work and inherited prefix work reported separately."}
    ctx, meter, hooks, generated = None, None, [], {}
    completed = {"calls": 0}
    rng = None

    def alarm(signum, frame):
        raise TimeoutError("Frozen 600 second science deadline")

    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(600)
    try:
        ctx = prepare(asset, prefix, Path(__file__).resolve().parent)
        np, torch, Q, P = ctx["np"], ctx["torch"], ctx["Q"], ctx["P"]
        from prefix_cursor import PrefixCursor
        from terminal_action import TerminalAction, array_sha
        import finish_metrics as M
        model, arrays = ctx["model"], ctx["arrays"]
        result["runtime"] = {"packages": ctx["versions"], "precision": ctx["precision"],
                             "torch_threads": torch.get_num_threads(), "device": "cpu"}
        result["source_git_blobs"] = ctx["protocol"]["source_git_blobs"]
        result["protocol_sha256"] = sha(Path(__file__).resolve().parent / "PROTOCOL.json")

        def guard():
            if time.perf_counter() - wall > 600 or resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 > 4294967296:
                raise RuntimeError("Frozen time or memory limit exceeded")
            if P.check(torch, "cpu_reference") != ctx["precision"]:
                raise RuntimeError("Precision profile changed")

        hooks.append(model.register_forward_pre_hook(lambda module, values: guard()))
        meter = Q.LinearMeter(model, is_flow=True)

        def post(module, values, value):
            completed["calls"] += 1
            guard()

        hooks.append(model.register_forward_hook(post))
        rng = torch.get_rng_state().clone()
        prior_cases = ctx["prefix_result"]["cases"]
        old_trace = json.loads((prefix / "results/EXECUTED_LEDGER.json").read_text())["image_flow"]["trace"]
        fields = ctx["prefix_protocol"]["trace_fields"]
        for index, old in enumerate(prior_cases):
            key = old["key"]
            parts = key.split("_")
            seed, posterior = int(parts[0][4:]), parts[1]
            context_type = "matched" if "_matched_" in key else "cyclic_shift_1"
            base = arrays["inputs"][f"seed{seed}__{posterior}__context"]
            context_array = base if context_type == "matched" else base[(np.arange(8) + 1) % 8]
            context = torch.from_numpy(context_array.copy())
            noise = torch.from_numpy(arrays["noises"][f"seed{seed}__flow_noise"].copy())
            if array_sha(context) != old["context_sha256"] or array_sha(noise) != old["initial_noise_sha256"]:
                raise AssertionError("Original context/noise binding differs")
            checkpoints = {row["step"]: row for row in old["checkpoints"]}
            for step, cap in ((0, 2), (1, 4), (7, 16), (25, 50)):
                cursor = PrefixCursor(model, ctx["space"], context, noise, ctx["binding"])
                if step:
                    saved = checkpoints[step]
                    cursor.restore(prefix / "results" / saved["file"], saved["sha256"])
                before = (meter.calls, completed["calls"], meter.macs)
                state_before = array_sha(cursor.state)
                if index == 0:
                    try:
                        TerminalAction(cursor, meter, lambda: completed["calls"], cap - 1).finish()
                    except ValueError:
                        if meter.calls != before[0] or array_sha(cursor.state) != state_before:
                            raise AssertionError("Budget rejection changed state or work")
                        result["boundary_checks"].append({"case": f"insufficient_{step}", "rejected": True, "new_calls": 0})
                    else:
                        raise AssertionError("Unreserved terminal action was accepted")
                action = TerminalAction(cursor, meter, lambda: completed["calls"], cap)
                row = {"key": key, "prefix_step": step, "nfe_cap": cap, "complete": False}
                result["cases"].append(row)
                action_wall, action_cpu = time.perf_counter(), time.process_time()
                try:
                    value = action.finish().cpu().numpy()
                finally:
                    row["execution"] = None if action.receipt is None else dict(action.receipt)
                    row["action_wall_seconds"] = time.perf_counter() - action_wall
                    row["action_cpu_seconds"] = time.process_time() - action_cpu
                if index == 0:
                    try:
                        action.finish()
                    except RuntimeError:
                        if meter.calls != before[0] + (0 if step == 25 else 2):
                            raise AssertionError("Consumed terminal action made new calls")
                        result["boundary_checks"].append({"case": f"repeat_{step}", "rejected": True, "new_calls": 0})
                    else:
                        raise AssertionError("Consumed action was reusable")
                if step < 25:
                    new_events = meter.trace[before[0]:]
                    expected = old_trace[50 * index + 2 * step:50 * index + 2 * step + 2]
                    if len(new_events) != 2 or any(a[f] != b[f] for a, b in zip(new_events, expected, strict=True) for f in fields):
                        raise AssertionError("Terminal vector field differs from original prefix input")
                    row["matching_prefix_trace_events"] = 2
                    if meter.macs - before[2] != 1097859072:
                        raise AssertionError("Terminal linear MAC differs")
                else:
                    row["matching_prefix_trace_events"] = 0
                if step in (0, 25):
                    old_key = key.replace("_steps25", "_steps1" if step == 0 else "_steps25")
                    reference = arrays["outputs"][old_key + "__generated_standardized"]
                    if value.dtype != reference.dtype or value.shape != reference.shape or value.tobytes() != reference.tobytes():
                        raise AssertionError("Registered endpoint reference differs")
                    row["historical_endpoint_byte_equal"] = True
                values = M.evaluate(value, arrays["inputs"]["standardized_target"],
                                    arrays["inputs"]["raw_clip_features"],
                                    arrays["inputs"]["original_mean"], arrays["inputs"]["original_std"])
                generated.update({f"{key}__finish{step}__{name}": item for name, item in values.items()})
                row.update(complete=True, quality=M.summarize(values), terminal_sha256=array_sha(torch.from_numpy(value)),
                           prefix_preserved=array_sha(cursor.state) == state_before)
                write_json(output / "PROGRESS.json", {"complete": False, "cases": len(result["cases"]),
                                                      "entered": meter.calls, "completed": completed["calls"]})
        if len(result["cases"]) != 48 or meter.calls != 72 or completed["calls"] != 72 or meter.macs != 39522926592:
            raise AssertionError("Frozen case or actual work count differs")
        for name, expected in ctx["prefix_protocol"]["original_files"].items():
            checked(ctx["original"] / name, expected)
        for name, expected in ctx["protocol"]["prefix_files"].items():
            checked(prefix / name, expected)
        guard()
        result["complete"] = True
    except Exception:
        result["failures"].append(traceback.format_exc())
    finally:
        signal.alarm(0)
        for hook in hooks:
            hook.remove()
        if ctx is not None:
            try:
                after = ctx["Q"].module_hashes(ctx["model"])
                result["decoder_weights_unchanged"] = after == ctx["hashes"]
                result["generation_rng_unchanged"] = rng is None or ctx["torch"].equal(rng, ctx["torch"].get_rng_state())
                write_json(output / "MODEL_BINDING.json", {"before": ctx["hashes"], "after": after,
                                                          "definition": ctx["definition"], "binding": ctx["binding"]})
                if not result["decoder_weights_unchanged"] or not result["generation_rng_unchanged"]:
                    raise AssertionError("Frozen decoder weights or RNG changed")
            except Exception:
                result["complete"] = False
                result["failures"].append(traceback.format_exc())
        if meter is not None:
            write_json(output / "EXECUTED_LEDGER.json", {"image_flow": meter.report(), "completed_calls": completed["calls"]})
            meter.close()
        if generated:
            with (output / "OUTPUTS.npz").open("xb") as handle:
                ctx["np"].savez_compressed(handle, **generated)
    result["actual_new_work"] = {"entered_batch_nfe": 0 if meter is None else meter.calls,
                                 "completed_batch_nfe": completed["calls"],
                                 "sample_nfe": 0 if meter is None else 8 * meter.calls,
                                 "decoder_linear_mac": 0 if meter is None else meter.macs}
    result["inherited_prefix_work"] = {"source_execution_batch_nfe": 600,
                                      "counted_as_new_work": False,
                                      "counterfactual_single_path_batch_nfe": [2, 4, 16, 50]}
    result["cpu_seconds_before_publication"] = time.process_time() - cpu
    result["wall_seconds_before_publication"] = time.perf_counter() - wall
    result["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    if result["wall_seconds_before_publication"] > 600 or result["peak_rss_bytes"] > 4294967296:
        result["complete"] = False
        result["failures"].append("Final source time or memory limit exceeded")
    write_json(output / "RESULT.json", result)
    write_json(output / "PROGRESS.json", {"complete": result["complete"], "cases": len(result["cases"]),
                                          **result["actual_new_work"]})
    files = [{"path": p.name, "bytes": p.stat().st_size, "sha256": sha(p)}
             for p in sorted(output.iterdir()) if p.is_file() and p.name != "artifact-manifest.json"]
    write_json(output / "artifact-manifest.json", {"complete": result["complete"], "files": files})
    final_wall = time.perf_counter() - wall
    if final_wall > 600:
        result["complete"] = False
        result["failures"].append("Result publication exceeded the 600 second source deadline")
        write_json(output / "RESULT.json", result)
        write_json(output / "PROGRESS.json", {"complete": False, "cases": len(result["cases"]), **result["actual_new_work"]})
        files = [{"path": p.name, "bytes": p.stat().st_size, "sha256": sha(p)}
                 for p in sorted(output.iterdir()) if p.is_file() and p.name != "artifact-manifest.json"]
        write_json(output / "artifact-manifest.json", {"complete": False, "files": files})
    success = result["complete"]
    print(json.dumps({"complete": success, "cases": len(result["cases"]), "new_work": result["actual_new_work"],
                      "final_wall_seconds": final_wall, "final_cpu_seconds": time.process_time() - cpu,
                      "manifest_sha256": sha(output / "artifact-manifest.json")}), flush=True)
    return 0 if success else 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--asset-root", type=Path, required=True)
    parser.add_argument("--prefix-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    sys.exit(execute(parser.parse_args()))
