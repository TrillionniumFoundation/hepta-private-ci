"""Read-only GPU qualification of CPU-authored memory and MEM head edits."""

import argparse
import json
import math
from pathlib import Path
import platform
import time
import traceback

import numpy as np

from . import memory
from .adapter import MemoryStem, load_edited
from .compile_patch import digest


def json_safe(value):
    """Keep a failure report writable while raw NPZ preserves nonfinite values."""
    if isinstance(value, dict):
        return {k: json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if isinstance(value, np.generic):
        return json_safe(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return {"nonfinite": repr(value)}
    return value


def run(parent, prepared, preset, output, device, cold_reference=None):
    started = time.perf_counter()
    root, prepared = Path(output), Path(prepared)
    root.mkdir(parents=True, exist_ok=False)
    report = {
        "schema": "hepta.hcsn.episodic-scale-qualification.v1",
        "preset": preset,
        "status": "running",
        "checks": {},
        "timings": {},
        "optimizer_steps": 0,
        "gradient_steps": 0,
        "gpu_use": "evaluation only",
        "production_admitted": False,
        "semantic_generalization_proved": False,
        "dense_quality_gain_proved": False,
    }
    raw = {}
    events = root / "events"
    events.mkdir()

    def write_json(path, value):
        temporary = path.with_suffix(path.suffix + ".pending")
        temporary.write_text(
            json.dumps(json_safe(value), indent=2, allow_nan=False) + "\n"
        )
        temporary.replace(path)

    def record(name, passed, **details):
        report["checks"][name] = {"passed": bool(passed), **details}
        write_json(root / "report.json", report)
        if not passed:
            raise AssertionError(name)

    write_json(root / "report.json", report)
    try:
        import torch

        torch.set_num_threads(2)
        torch.set_float32_matmul_precision("highest")
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.set_grad_enabled(False)
        protocol_bytes = (prepared / "preparation.json").read_bytes()
        protocol = json.loads(protocol_bytes)
        report["preparation_sha256"] = digest(protocol_bytes)
        report["evaluation_sha256"] = protocol["evaluation_sha256"]
        if (
            digest((prepared / "evaluation.npz").read_bytes())
            != protocol["evaluation_sha256"]
        ):
            raise ValueError("frozen evaluation data changed")
        with np.load(prepared / "evaluation.npz", allow_pickle=False) as f:
            keys, values, edited_values = f["keys"], f["values"], f["edited_values"]
        bank = memory.load(prepared / "bank")
        edited = memory.load(prepared / "edited_bank")
        revoked = memory.load(prepared / "revoked_bank")
        zeroed = memory.load(prepared / "zeroed_bank")
        record(
            "frozen_bank_identities",
            all(
                b.identity == protocol[name]
                for name, b in (
                    ("bank", bank),
                    ("edited_bank", edited),
                    ("revoked_bank", revoked),
                    ("zeroed_bank", zeroed),
                )
            ),
        )
        load_start = time.perf_counter()
        model, loaded = load_edited(
            Path(parent) / preset, prepared / "patches" / preset
        )
        report["timings"]["cpu_full_load_verify_and_assign"] = (
            time.perf_counter() - load_start
        )
        report["load_receipt"] = loaded
        record(
            "frozen_patch_identity",
            loaded["memory_patch"] == protocol["patches"][preset],
        )
        report["profile"] = {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "torch": str(torch.__version__),
            "device": device,
            "gpu": torch.cuda.get_device_name(0) if device == "cuda" else None,
            "cpu_threads": 2,
            "tf32": False,
        }
        report["source_sha256"] = {
            p.name: digest(p.read_bytes())
            for p in sorted(Path(__file__).parent.glob("*.py"))
        }
        base_count = loaded["counts"]["parameter_scalars"]
        actual = sum(p.numel() for p in model.parameters())
        record(
            "actual_parameter_count",
            actual == base_count + 32 * model.config.width,
            base=base_count,
            with_readout=actual,
            with_memory=actual + bank.K.size + bank.V.size,
            changed_parent_scalars=loaded["memory_patch"]["changed_parent_scalars"],
        )
        record(
            "cpu_assignment_before_gpu",
            all(
                p.device.type == "cpu" and not p.requires_grad
                for p in model.parameters()
            ),
        )
        move_start = time.perf_counter()
        model.to(device)
        if device == "cuda":
            torch.cuda.synchronize()
        report["timings"]["gpu_transfer"] = time.perf_counter() - move_start
        consumer = MemoryStem(model, loaded)
        kwargs = dict(
            scope_id="test-a", now=100, source_frontiers=protocol["frontiers"]
        )
        changed_kwargs = dict(kwargs, source_frontiers=protocol["edited_frontiers"])

        def consume(which_bank, which_keys, label, options=kwargs, state=None):
            event = {
                "label": label,
                "status": "pending",
                "bank": which_bank.identity,
                "scope_id": options["scope_id"],
                "now": options["now"],
            }
            write_json(events / (label + ".json"), event)
            t = time.perf_counter()
            result = consumer.consume(which_bank, which_keys, **options, state=state)
            if device == "cuda":
                torch.cuda.synchronize()
            report["timings"][label] = time.perf_counter() - t
            arrays = {
                name: value
                for name, value in result.items()
                if isinstance(value, np.ndarray)
            }
            returned_state = result.get("state")
            if returned_state is not None:
                event["state"] = {
                    "binding": returned_state.binding,
                    "now": returned_state.now,
                    "expires_at": returned_state.expires_at,
                }
                for i, pair in enumerate(returned_state.tensors):
                    for j, tensor in enumerate(pair):
                        arrays[f"state_{i}_{j}"] = tensor.detach().cpu().numpy()
            if arrays:
                np.savez(events / (label + ".npz"), **arrays)
                event["arrays_sha256"] = digest(
                    (events / (label + ".npz")).read_bytes()
                )
            event.update(
                status="completed",
                result_status=result["status"],
                forward_calls=result["forward_calls"],
                lookups=[
                    {k: v for k, v in hit.items() if k != "value32"}
                    for hit in result["lookups"]
                ],
            )
            write_json(events / (label + ".json"), event)
            write_json(root / "report.json", report)
            return result

        calls, hooks = {}, []
        for name, module in model.named_modules():
            if isinstance(module, torch.nn.Linear):

                def hook(_module, _args, _output, site=name):
                    calls[site] = calls.get(site, 0) + 1

                hooks.append(module.register_forward_hook(hook))
        baseline = consume(bank, keys, "full_64_events")
        raw.update(
            baseline=baseline["decoded_value32"],
            MEM4=baseline["MEM4"],
            exact_values=baseline["exact_value32"],
            keys=keys,
        )
        for hook in hooks:
            hook.remove()
        record(
            "all_linear_sites_consumed",
            len(calls) == 4 * model.config.layers + 9
            and all(v == 1 for v in calls.values()),
            sites=calls,
        )
        exact_error = float(np.max(np.abs(baseline["exact_value32"] - values)))
        error = float(np.max(np.abs(baseline["decoded_value32"] - values)))
        record(
            "exact_associative_memory",
            exact_error == 0.0,
            max_abs_error=exact_error,
            pairs=64,
        )
        record(
            "full_stem_numeric_readout",
            error <= protocol["acceptance"]["decoded_max_abs_error"],
            max_abs_error=error,
            mse=float(np.mean((raw["baseline"] - values) ** 2)),
        )
        record(
            "actual_MEM_head_updated",
            np.max(np.abs(baseline["MEM4"] - raw["baseline"][:, :4])) <= 1e-5,
        )
        if cold_reference:
            reference_root = Path(cold_reference)
            previous = json.loads((reference_root / "report.json").read_text())
            identities_match = (
                previous["status"] == "passed"
                and previous["preset"] == preset
                and all(
                    previous[k] == report[k]
                    for k in ("preparation_sha256", "evaluation_sha256")
                )
                and all(
                    previous["load_receipt"][k] == loaded[k]
                    for k in ("manifest_sha256", "patch_manifest_sha256")
                )
                and digest((reference_root / "raw.npz").read_bytes())
                == previous["raw_sha256"]
            )
            record("cold_reference_identity", identities_match)
            with np.load(reference_root / "raw.npz", allow_pickle=False) as reference:
                delta = float(np.max(np.abs(raw["baseline"] - reference["baseline"])))
            record(
                "independent_process_cold_reload",
                delta <= 1e-6,
                max_abs_error=delta,
                bitwise_equal=delta == 0.0,
            )
        else:
            prefix = consume(bank, keys[:31], "stream_prefix_31")
            suffix = consume(bank, keys[31:], "stream_suffix_33", state=prefix["state"])
            streaming = np.concatenate(
                (prefix["decoded_value32"], suffix["decoded_value32"])
            )
            stream_error = float(np.max(np.abs(streaming - raw["baseline"])))
            record(
                "stream_continuation",
                stream_error <= protocol["acceptance"]["streaming_max_abs_error"],
                max_abs_error=stream_error,
            )
            rejected = []
            for b, options in (
                (edited, changed_kwargs),
                (bank, dict(kwargs, scope_id="test-b")),
                (bank, dict(kwargs, source_frontiers={})),
                (bank, dict(kwargs, now=99)),
            ):
                try:
                    consumer.consume(b, keys[:1], **options, state=prefix["state"])
                    rejected.append(False)
                except ValueError:
                    rejected.append(True)
            record("stale_state_requires_explicit_reset", all(rejected), cases=rejected)
            updated = consume(edited, keys, "updated_full_64_events", changed_kwargs)
            raw["updated"] = updated["decoded_value32"]
            update_error = float(np.max(np.abs(raw["updated"] - edited_values)))
            edit_effect = float(
                np.max(np.abs(raw["updated"][:8] - raw["baseline"][:8]))
            )
            record(
                "correction_changes_model_output",
                update_error <= protocol["acceptance"]["decoded_max_abs_error"]
                and edit_effect >= protocol["acceptance"]["edit_effect_min_abs"],
                corrected_pairs=8,
                max_abs_error=update_error,
                max_abs_change=edit_effect,
            )
            record(
                "unmodified_payloads_preserved",
                np.array_equal(updated["exact_value32"][8:], values[8:]),
            )
            old_probe = consume(bank, keys[8:16], "old_unchanged_fresh_context")
            new_probe = consume(
                edited, keys[8:16], "edited_unchanged_fresh_context", changed_kwargs
            )
            locality_error = float(
                np.max(
                    np.abs(old_probe["decoded_value32"] - new_probe["decoded_value32"])
                )
            )
            record(
                "same_history_unchanged_keys_preserved",
                locality_error <= 1e-6,
                max_abs_error=locality_error,
                changed_history_later_output_drift=float(
                    np.max(np.abs(raw["updated"][8:] - raw["baseline"][8:]))
                ),
            )
            rev = consume(revoked, keys[:1], "revoked_rejected", changed_kwargs)
            miss = consume(
                bank, np.zeros((1, 32), dtype=np.float32), "unknown_rejected"
            )
            record(
                "rejected_memory_never_advances_stem",
                rev["forward_calls"] == miss["forward_calls"] == 0,
                revoked_status=rev["lookups"][0]["status"],
                unknown_status=miss["lookups"][0]["status"],
            )
            erased = consume(zeroed, keys, "zero_memory_full_64_events")
            raw["zeroed"] = erased["decoded_value32"]
            ablation_effect = float(np.max(np.abs(raw["zeroed"] - raw["baseline"])))
            record(
                "actual_memory_weight_ablation",
                ablation_effect > 0.5,
                max_abs_output_change=ablation_effect,
                error_against_original_values=float(
                    np.mean((raw["zeroed"] - values) ** 2)
                ),
            )
            scales = [block.residual_scale for block in model.blocks]
            for block in model.blocks:
                block.residual_scale = 0.0
            ablated = consume(bank, keys, "body_residual_zero_64_events")
            for block, scale in zip(model.blocks, scales):
                block.residual_scale = scale
            raw["body_zero"] = ablated["decoded_value32"]
            report["body_ablation"] = {
                "baseline_mse": float(np.mean((raw["baseline"] - values) ** 2)),
                "zero_body_mse": float(np.mean((raw["body_zero"] - values) ** 2)),
                "interpretation": "Exact recall tests memory; dense body is not needed.",
            }
            t = time.perf_counter()
            compact = np.stack(
                [
                    memory.query(bank, "test-a", k, 100, protocol["frontiers"])[
                        "value32"
                    ]
                    for k in keys
                ]
            )
            report["timings"]["compact_memory_64_queries"] = time.perf_counter() - t
            report["compact_memory_baseline"] = {
                "mse": float(np.mean((compact - values) ** 2)),
                "profile": "same source/scope validation, no dense stem",
            }
        np.savez(root / "raw.npz", **raw)
        report["raw_sha256"] = digest((root / "raw.npz").read_bytes())
        report["status"] = "passed"
    except BaseException as exc:
        report["status"] = "failed"
        report["error"] = {
            "type": type(exc).__name__,
            "message": str(exc),
            "traceback": traceback.format_exc(),
        }
        if raw:
            np.savez(root / "partial_raw.npz", **raw)
    report["timings"]["run_wall_seconds"] = time.perf_counter() - started
    write_json(root / "report.json", report)
    print(
        json.dumps(
            {
                "preset": preset,
                "status": report["status"],
                "checks": len(report["checks"]),
                "output": str(root),
            }
        )
    )
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", required=True)
    parser.add_argument("--prepared", required=True)
    parser.add_argument("--preset", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    parser.add_argument("--cold-reference")
    args = parser.parse_args()
    raise SystemExit(
        run(
            args.parent,
            args.prepared,
            args.preset,
            args.output,
            args.device,
            args.cold_reference,
        )
    )
