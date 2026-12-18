#!/usr/bin/env python3
"""Generate fixed new-content counterfactuals once, without opening quality."""
import argparse
import gc
import hashlib
import json
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

sys.dont_write_bytecode = True
from common import checked, common_args, finite, guard, new_output, prepare, publish, read_json, save_npz, sha, verify_sources, write_json


def execute(args):
    started, cpu = time.perf_counter(), time.process_time()
    encoder_root = args.encoder_root.resolve()
    output = new_output(args, [args.asset_root.resolve(), args.prefix_root.resolve(),
                              args.finish_root.resolve(), args.images_root.resolve(), encoder_root])
    here = Path(__file__).resolve().parent
    result = {"schema": "muni-new8-counterfactual-generation-v1", "complete": False,
              "failures": [], "cases": {}, "prefix_trees": [], "quality_computed": False,
              "policy_fitted": False, "policy_executed": False, "new_noise_draws": 0,
              "clip_forward_calls_in_this_phase": 0, "encoder_forward_calls_in_this_phase": 0,
              "training_steps": 0, "shared_owner_begin_commit_executed": False,
              "counterfactual_unselected_work_refunded": False}
    ctx, meter, model, rng, before = None, None, None, None, None
    handles, arrays, endpoints = [], {}, {}
    completed = {"calls": 0}
    def alarm(signum, frame):
        raise TimeoutError("Frozen 600-second source generation limit")
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(600)
    try:
        ctx = prepare(args, here)
        np, torch, Q = ctx["np"], ctx["torch"], ctx["Q"]
        from integrators import FixedIntegrator
        from prefix_cursor import array_sha
        from prefix_plan import run_tree
        if (len(args.policy_freeze_sha256) != 64 or args.policy_freeze.stat().st_size > 262144):
            raise ValueError("A bounded, exact pre-generation old8-only policy freeze is required")
        checked(args.policy_freeze, args.policy_freeze_sha256)
        if not isinstance(read_json(args.policy_freeze), dict):
            raise ValueError("The reviewed policy freeze must be a JSON object")
        with (output / "INPUT_POLICY_FREEZE.original.json").open("xb") as handle:
            handle.write(args.policy_freeze.read_bytes())
        result["policy_freeze_sha256"] = args.policy_freeze_sha256
        manifest = read_json(checked(encoder_root / "artifact-manifest.json", args.encoder_manifest_sha256))
        if manifest["complete"] is not True:
            raise AssertionError("Complete one-time new8 encoding is required")
        entries = {row["path"]: row for row in manifest["files"]}
        def encoder_file(name):
            row = entries[name]
            return checked(encoder_root / name, row["sha256"])
        encoding = read_json(encoder_file("RESULT.json"))
        if (encoding["complete"] is not True or encoding["quality_computed"] is not False
                or encoding["entered_batches"] != {"clip": 1, "encoder": 1}
                or encoding["completed_batches"] != encoding["entered_batches"]):
            raise AssertionError("Actual encoder/CLIP costs and no-quality boundary required")
        index = read_json(encoder_file("POLICY_INPUT_INDEX.json"))
        if [r["path_id"] for r in index] != ["cohort_" + str(i).zfill(3) for i in range(12)]:
            raise AssertionError("All twelve fixed ordered cohorts are required")
        result["encoder_manifest_sha256"] = args.encoder_manifest_sha256
        result["protocol_sha256"] = sha(here / "PROTOCOL.json")
        models, space, definition = Q.load_muni(ctx["admission"]["paths"], torch.device("cpu"))
        model = models["image_decoder_net"]
        del models
        gc.collect()
        before = Q.module_hashes(model)
        previous = read_json(checked(ctx["prefix"] / "results/MODEL_BINDING.json",
                                     ctx["protocol"]["prior_model_binding_sha256"]))
        if len(before) != 75 or before != previous["before"] or before != previous["after"]:
            raise AssertionError("Exact 75 original frozen decoder tensors required")
        for name in ("definition_ast_sha256", "sampler_ast_sha256"):
            if definition[name] != previous["definition"][name]:
                raise AssertionError("Exact original model and sampler definitions required")
        ctx["space"] = space
        def pre(module, values):
            guard(ctx, started, 600)
            if meter is not None and meter.calls >= 624:
                raise ValueError("No extra physical decoder call is admitted")
        def post(module, values, value):
            completed["calls"] += 1
            guard(ctx, started, 600)
        handles.append(model.register_forward_pre_hook(pre))
        meter = Q.LinearMeter(model, is_flow=True)
        handles.append(model.register_forward_hook(post))
        rng = torch.get_rng_state().clone()
        for row in index:
            for method in ("finish0", "finish1", "finish7", "uniform8_euler", "uniform4_heun"):
                label = row["path_id"] + "__" + method
                result["cases"][label] = {"path_id": row["path_id"], "method": method,
                                            "status": "not_started"}
        for row in index:
            identity = row["path_id"]
            path = encoder_file(row["input_file"])
            checked(path, row["input_file_sha256"])
            with np.load(path, allow_pickle=False) as data:
                if set(data.files) != {"context_c", "initial_noise_z"}:
                    raise AssertionError("Only context/noise may enter generation")
                context, noise = (torch.from_numpy(data[name].copy()) for name in ("context_c", "initial_noise_z"))
            finite(context, (8, 1, 768))
            finite(noise, (8, 1, 768))
            if array_sha(context) != row["context_sha256"] or array_sha(noise) != row["initial_noise_sha256"]:
                raise AssertionError("The exact encoded cohort context/noise is required")
            binding = {
                "schema": "muni-new8-fixed-generation-binding-v1", "path_id": identity,
                "source_git_blobs": ctx["protocol"]["source_git_blobs"],
                "protocol_sha256": result["protocol_sha256"],
                "encoder_manifest_sha256": args.encoder_manifest_sha256,
                "policy_input_file_sha256": row["input_file_sha256"],
                "decoder_state_map_sha256": hashlib.sha256(json.dumps(before, sort_keys=True).encode()).hexdigest(),
                "definition_ast_sha256": definition["definition_ast_sha256"],
                "sampler_ast_sha256": definition["sampler_ast_sha256"], "precision": ctx["precision"],
            }
            first = run_tree(ctx, model, meter, lambda: completed["calls"], context, noise,
                             binding, identity, output, arrays, endpoints, result["cases"], result["prefix_trees"])
            for name, method, steps in (("uniform8_euler", "euler", 8), ("uniform4_heun", "heun", 4)):
                label = identity + "__" + name
                case = result["cases"][label]
                action = FixedIntegrator(model, space, context, noise, binding, meter,
                                         lambda: completed["calls"], method, steps)
                case["status"] = "running"
                try:
                    value = action.run()
                    if action.receipt["fields"][0]["velocity_sha256"] != first:
                        raise AssertionError("Same new context/noise must produce the same first real field")
                    endpoints[label] = value.detach().cpu().numpy().copy()
                    case["status"] = "complete"
                except BaseException:
                    case["status"] = "failed"
                    raise
                finally:
                    case["execution"] = action.receipt
                    arrays.update({label + "__" + name: value for name, value in action.arrays.items()})
            write_json(output / "PROGRESS.json", {"completed_endpoints": len(endpoints),
                       "entered_batch_nfe": meter.calls, "completed_batch_nfe": completed["calls"], "quality_computed": False})
        if (len(endpoints), len(arrays), meter.calls, completed["calls"], meter.macs) != (60, 576, 624, 624, 342532030464):
            raise AssertionError("Every fixed endpoint, trajectory and actual cost must be retained")
        if any(row["status"] != "complete" for row in result["cases"].values()):
            raise AssertionError("All twelve full fixed cohorts must complete")
        decoder = next(row for row in definition["bindings"] if row["model"] == "image_decoder_net")
        shapes = {row["parameter"]: row["shape"] for row in decoder["tensor_bindings"]}
        layer_mac, layer_calls = 0, 0
        for name, layer in meter.by_layer.items():
            out_features, in_features = shapes[name + ".weight"]
            calls = 312 if name.startswith("context_proj.") else 624
            mac = 8 * calls * in_features * out_features
            if (layer["calls"], layer["mac"]) != (calls, mac):
                raise AssertionError("Actual layer counts/MAC differ from frozen parameter geometry")
            layer_mac += mac
            layer_calls += calls
        if (len(meter.trace), len(meter.by_layer), layer_mac, layer_calls) != (624, 37, 342532030464, 22464):
            raise AssertionError("Full executed flow ledger cross-sums differ")
        verify_sources(ctx)
        guard(ctx, started, 600)
        result["complete"] = True
    except BaseException:
        result["failures"].append(traceback.format_exc())
    finally:
        signal.alarm(0)
        for handle in handles:
            handle.remove()
        if model is not None:
            try:
                after = ctx["Q"].module_hashes(model)
                result["decoder_weights_unchanged"] = before == after
                result["generation_rng_unchanged"] = rng is None or ctx["torch"].equal(rng, ctx["torch"].get_rng_state())
                write_json(output / "MODEL_BINDING.json", {"before": before, "after": after, "definition": definition})
                if not result["decoder_weights_unchanged"] or not result["generation_rng_unchanged"]:
                    raise AssertionError("Frozen model state or generation RNG changed")
            except BaseException:
                result["complete"] = False
                result["failures"].append(traceback.format_exc())
        if meter is not None:
            write_json(output / "EXECUTED_LEDGER.json", {"image_flow": meter.report(), "completed_calls": completed["calls"]})
            meter.close()
        if ctx is not None:
            try:
                if arrays:
                    save_npz(ctx, output / "ACQUISITION_AUDIT_TRAJECTORIES.npz", arrays)
                if endpoints:
                    save_npz(ctx, output / "EVALUATION_ONLY_ENDPOINTS.npz", endpoints)
            except BaseException:
                result["complete"] = False
                result["failures"].append(traceback.format_exc())
    result["actual_generation_work"] = {"entered_batch_nfe": 0 if meter is None else meter.calls,
        "completed_batch_nfe": completed["calls"], "sample_nfe": 0 if meter is None else 8 * meter.calls,
        "decoder_linear_mac": 0 if meter is None else meter.macs}
    result.update(cpu_seconds=time.process_time() - cpu, wall_seconds=time.perf_counter() - started,
                  peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024)
    if result["wall_seconds"] > 600 or result["peak_rss_bytes"] > 4294967296:
        result["complete"] = False
        result["failures"].append("Final source resource bound exceeded")
    publish(output, result, started, 600)
    print(json.dumps({"complete": result["complete"], "new_work": result["actual_generation_work"],
                      "quality_computed": False, "manifest_sha256": sha(output / "artifact-manifest.json")}), flush=True)
    return 0 if result["complete"] else 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    common_args(parser)
    parser.add_argument("--encoder-root", required=True, type=Path)
    parser.add_argument("--encoder-manifest-sha256", required=True)
    parser.add_argument("--policy-freeze", required=True, type=Path)
    parser.add_argument("--policy-freeze-sha256", required=True)
    sys.exit(execute(parser.parse_args()))
