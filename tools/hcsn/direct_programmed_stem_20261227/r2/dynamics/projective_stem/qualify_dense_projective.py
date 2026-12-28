"""Forward-only original dense evaluation on the same raw history as the compact stem."""
import argparse
from collections import Counter
import json
from pathlib import Path
import time
import traceback

import numpy as np
import torch

from artifact import Q, canonical, sha
from dense_adapter import load_dense
from qualify_compact import cpu, group_inputs


def qualify(weights, parent, readout, cases, output, source_root):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    data = json.loads(Path(cases).read_text())
    started = time.monotonic()
    torch.set_num_threads(4)
    torch.set_grad_enabled(False)
    torch.backends.cuda.matmul.allow_tf32 = False
    if not torch.cuda.is_available():
        raise RuntimeError("original dense validation requires GPU")
    torch.cuda.reset_peak_memory_stats()
    model = load_dense(weights, parent, readout, source_root, data["model_identity"])
    readout_meta = json.loads(model.readout_metadata)
    protocol = dict(schema="hcsn.projective-dense-protocol.v1", qualifier_sha256=sha(__file__),
        adapter_sha256=sha(Path(__file__).with_name("dense_adapter.py")), model_identity=model.identity,
        core_identity=model.core.identity, parent_identity=model.runtime.identity,
        readout_identity=readout_meta["identity"], cases_sha256=sha(cases), tests=data["tests"],
        raw_inputs_only=True, posterior_input_coordinate=False, device="cuda/ROCm",
        profile="FP64 projective belief and exact int64 budget; unchanged original dense FP32 body and protected-lane readout",
        modes=["compact", "lane", "full"], warmup="one run per mode and group", timing_repetitions=3,
        optimizer_steps=0, gpu_weight_updates=0,
        hypothesis="E^T(I-EE^T)=0, so dense-body task quality gain is not expected from a protected readout.")
    (output / "PROTOCOL.json").write_bytes(canonical(protocol) + b"\n")
    report = dict(schema="hcsn.projective-dense-result.v1", passed=False, protocol=protocol, groups=[])
    arrays = {}
    try:
        for group_index, group in enumerate(g for g in data["groups"] if g["dense_evaluation"]):
            raw, prices, priors, budgets = group_inputs(group)
            state = model.core.start(priors, budgets, "dense:" + group["name"])
            calls = Counter()
            hooks = [module.register_forward_hook(lambda module, args, output, name=name: calls.update([name]))
                     for name, module in model.body.editable_sites().items()]
            full = model(raw, prices, state, mode="full")
            torch.cuda.synchronize()
            for hook in hooks:
                hook.remove()
            compact = model(raw, prices, state, mode="compact")
            lane = model(raw, prices, state, mode="lane")
            torch.cuda.synchronize()
            times = {mode: [] for mode in ("compact", "lane", "full")}
            for _ in range(3):
                for mode in times:
                    torch.cuda.synchronize()
                    clock = time.perf_counter()
                    measured = model(raw, prices, state, mode=mode)
                    torch.cuda.synchronize()
                    times[mode].append(time.perf_counter() - clock)
                    del measured
            full_y, compact_y, lane_y = (cpu(r["semantic"]) for r in (full, compact, lane))
            reference_q = cpu(compact["semantic_q24"])
            full_q, lane_q = cpu(full["semantic_q24"]), cpu(lane["semantic_q24"])
            exact_actions = cpu(compact["selected_action"])
            full_actions, lane_actions = cpu(full["selected_action"]), cpu(lane["selected_action"])
            mismatches = []
            for i, t in np.argwhere((full_actions != exact_actions) | (lane_actions != exact_actions)):
                mismatches.append(dict(episode=int(i), step=int(t), compact=int(exact_actions[i, t]),
                    full=int(full_actions[i, t]), lane=int(lane_actions[i, t]),
                    compact_q24=reference_q[i, t, [8, 3, 4]].tolist(),
                    full_q24=full_q[i, t, [8, 3, 4]].tolist(), lane_q24=lane_q[i, t, [8, 3, 4]].tolist()))
            metric = dict(name=group["name"], episodes=len(priors), events=int(exact_actions.size),
                full_semantic_error=float(np.max(np.abs(full_y - compact_y))),
                lane_semantic_error=float(np.max(np.abs(lane_y - compact_y))),
                full_vs_lane_error=float(np.max(np.abs(full_y - lane_y))),
                full_q24_changed_coordinates=int(np.count_nonzero(full_q != reference_q)),
                full_q24_max_units=int(np.max(np.abs(full_q - reference_q))),
                lane_q24_changed_coordinates=int(np.count_nonzero(lane_q != reference_q)),
                lane_q24_max_units=int(np.max(np.abs(lane_q - reference_q))),
                full_decision_mismatches=int(np.count_nonzero(full_actions != exact_actions)),
                lane_decision_mismatches=int(np.count_nonzero(lane_actions != exact_actions)),
                decision_mismatches=mismatches, full_probe_max=float(np.max(np.abs(cpu(full["body_probe"])))),
                lane_probe_max=float(np.max(np.abs(cpu(lane["body_probe"])))),
                forward_seconds=times, median_forward_seconds={k: float(np.median(v)) for k, v in times.items()},
                original_site_calls=dict(calls), all_original_dense_sites_executed=set(calls) == set(model.body.editable_sites()) and all(v == 1 for v in calls.values()),
                exact_projective_state_equal=np.array_equal(full["core"]["state"].posterior, compact["core"]["state"].posterior),
                exact_budget_state_equal=np.array_equal(full["core"]["state"].spent_units, compact["core"]["state"].spent_units))
            if group_index == 0:
                altered_state = [(torch.zeros((len(priors), model.runtime.config.width), device="cuda"),
                                  torch.zeros((len(priors), model.runtime.config.width), device="cuda")) for _ in model.body.blocks]
                altered = model(raw, prices, state, dense_state=altered_state)
                metric["altered_body_semantic_error"] = float(np.max(np.abs(cpu(altered["semantic"]) - full_y)))
                metric["altered_body_probe_effect"] = float(np.max(np.abs(cpu(altered["body_probe"]) - cpu(full["body_probe"]))))
                stream_state = model.core.start(priors[:2], budgets[:2], "stream-dense")
                dense_state, stream, stream_probe = None, [], []
                for t in range(raw.shape[1]):
                    result = model(raw[:2, t:t + 1], prices[:2, t:t + 1], stream_state, dense_state)
                    stream.append(cpu(result["semantic"]))
                    stream_probe.append(cpu(result["body_probe"]))
                    stream_state, dense_state = result["core"]["state"], result["dense_state"]
                joined = np.concatenate(stream, axis=1)
                metric["stream_semantic_error"] = float(np.max(np.abs(joined - full_y[:2])))
                metric["stream_probe_error"] = float(np.max(np.abs(np.concatenate(stream_probe, axis=1) - cpu(full["body_probe"])[:2])))
                metric["stream_exact_spent_equal"] = np.array_equal(stream_state.spent_units, full["core"]["state"].spent_units[:2])
                arrays["stream_outputs"] = joined
                arrays["altered_body_outputs"] = cpu(altered["semantic"])
            arrays.update({f"g{group_index}_" + key: value for key, value in dict(
                raw_q24=raw, price_profile=prices, compact=compact_y, full=full_y, lane=lane_y,
                compact_q24=reference_q, full_q24=full_q, lane_q24=lane_q,
                compact_action=exact_actions, full_action=full_actions, lane_action=lane_actions,
                posterior=cpu(full["core"]["posterior"]), spent_units=cpu(full["core"]["spent_units"]),
                full_probe=cpu(full["body_probe"]), lane_probe=cpu(lane["body_probe"])).items()})
            report["groups"].append(metric)
        limit = data["tests"]["dense_semantic_atol"]
        checks = dict(raw_endogenous_core_equal=all(g["exact_projective_state_equal"] and g["exact_budget_state_equal"] for g in report["groups"]),
            full_semantic_accuracy=all(g["full_semantic_error"] <= limit for g in report["groups"]),
            protected_lane_ablation=all(g["full_vs_lane_error"] <= limit for g in report["groups"]),
            all_dense_sites=all(g["all_original_dense_sites_executed"] for g in report["groups"]),
            body_probe_changes=report["groups"][0]["altered_body_probe_effect"] > 1e-6,
            stream_match=report["groups"][0]["stream_semantic_error"] <= limit and report["groups"][0]["stream_exact_spent_equal"],
            weights_frozen=all(not p.requires_grad for p in model.parameters()),
            core_weights_unchanged=model.core.verify_weight_identity() == model.core.identity,
            parent_manifest_unchanged=sha(model.runtime.root / "manifest.json") == readout_meta["parent_manifest_sha256"])
        with (output / "FORWARD_ARRAYS.npz").open("xb") as f:
            np.savez_compressed(f, **arrays)
        report.update(passed=all(checks.values()), checks=checks,
            parent_preset=readout_meta["parent_preset"], original_dense_parameters=sum(p.numel() for p in model.body.parameters()),
            verified_original_tensor_hashes=len(model.runtime.manifest["tensors"]),
            core_float64_scalars=model.core.manifest["float64_scalars"], core_int64_scalars=model.core.manifest["int64_scalars"],
            core_identity=model.core.identity, composition_identity=model.identity,
            forward_arrays_sha256=sha(output / "FORWARD_ARRAYS.npz"),
            peak_gpu_allocated_bytes=torch.cuda.max_memory_allocated(), torch=torch.__version__, hip=torch.version.hip,
            gpu=torch.cuda.get_device_name(), optimizer_steps=0, gpu_weight_updates=0, parent_artifact_write_operations=0,
            timing_scope="Three warmed whole-module forward measurements including raw validation, projective inference, and state materialization on this machine; not a kernel-only benchmark.",
            dense_semantic_quality_gain_proved=False, dense_scaling_gain_proved=False,
            canonical_q24_identity_proved=False, broad_foundation_capability_proved=False,
            outcome="Raw histories drive the internal projective belief and decisions. The protected readout makes dense-body task quality contribution zero in exact arithmetic; FP32 reconstruction error is retained.",
            elapsed_seconds=time.monotonic() - started)
    except BaseException:
        report["failure"] = traceback.format_exc()
        raise
    finally:
        (output / "QUALIFICATION.json").write_bytes(canonical(report) + b"\n")
    print(json.dumps(dict(passed=report["passed"], parent_preset=report["parent_preset"],
        original_dense_parameters=report["original_dense_parameters"], groups=[{k: g[k] for k in (
        "name", "events", "full_semantic_error", "full_q24_max_units", "full_decision_mismatches", "median_forward_seconds")} for g in report["groups"]])))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("weights", "parent", "readout", "cases", "output", "source-root"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    qualify(args.weights, args.parent, args.readout, args.cases, args.output, args.source_root)
