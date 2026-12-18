"""Draft four-forward real-owner bridge validation; no quality selection or new model path."""
import argparse
from dataclasses import asdict
import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

sys.dont_write_bytecode = True


class ExpectedValidationFailure(Exception):
    pass


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def git(path):
    data = Path(path).read_bytes()
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def execute(args):
    started, cpu = time.perf_counter(), time.process_time()
    here, output = Path(__file__).resolve().parent, args.output.resolve()
    p = json.loads((here / "PROTOCOL.json").read_text())
    if any(output.is_relative_to(path.resolve()) for path in (args.asset_root, args.prefix_root, args.finish_root, args.equal_sources, args.owner_source.parent)):
        raise ValueError("Existing asset and source namespaces remain read only")
    output.mkdir(parents=True, exist_ok=False)
    result = {"schema": "muni-shared-owner-real-adapter-v1", "complete": False, "failures": [], "cases": [{**row, "status": "not_started"} for row in p["cases"]], "boundary_checks": [], "training_steps": 0, "encoder_calls": 0, "clip_calls": 0, "new_noise_draws": 0, "quality_evaluated": False, "source_git_blobs": p["source_git_blobs"], "owner_source_git_blob": p["owner_source_git_blob"]}
    ctx, meter, gate, rng = None, None, None, None
    hooks, arrays, completed = [], {}, {"calls": 0}
    def alarm(signum, frame):
        raise TimeoutError("Frozen real-owner adapter deadline")
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(p["runtime"]["science_seconds"])
    try:
        for name, expected in p["source_git_blobs"].items():
            if git(here / name) != expected:
                raise AssertionError("New adapter source differs: " + name)
        if git(args.owner_source) != p["owner_source_git_blob"] or "owner" in sys.modules:
            raise AssertionError("Exact independently tested owner in a fresh process required")
        for name, expected in p["equal_sources_git_blobs"].items():
            if git(args.equal_sources / name) != expected:
                raise AssertionError("Pinned legacy admission source differs: " + name)
        spec = importlib.util.spec_from_file_location("owner", args.owner_source)
        owner = importlib.util.module_from_spec(spec)
        sys.modules["owner"] = owner
        spec.loader.exec_module(owner)
        spec = importlib.util.spec_from_file_location("adapter_legacy_admission", args.equal_sources / "admission.py")
        admission = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(admission)
        ctx = admission.prepare(args.asset_root, args.prefix_root, args.finish_root, args.equal_sources)
        np, torch, Q, P = ctx["np"], ctx["torch"], ctx["Q"], ctx["P"]
        sys.path.insert(0, str(args.finish_root / "sources"))
        from prefix_cursor import PrefixCursor
        from adapter import DecoderGate, OwnedTerminal, array_sha, cursor_binding_sha, cursor_state_sha
        model = ctx["model"]
        result["runtime"] = {"python": sys.version, "packages": ctx["versions"], "precision": ctx["precision"], "device": "cpu", "threads": torch.get_num_threads(), "interop_threads": torch.get_num_interop_threads()}
        def guard():
            if time.perf_counter() - started > p["runtime"]["science_seconds"] or resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 > p["runtime"]["memory_max_bytes"] or P.check(torch, "cpu_reference") != ctx["precision"]:
                raise RuntimeError("Frozen time, memory, or precision condition failed")
        def pre(module, values):
            guard()
            if meter is not None and meter.calls >= p["acceptance"]["new_batch_nfe"]:
                raise ValueError("No extra decoder forward is admitted")
        def post(module, values, value):
            completed["calls"] += 1
            guard()
        hooks.append(model.register_forward_pre_hook(pre))
        meter = Q.LinearMeter(model, is_flow=True)
        hooks.append(model.register_forward_hook(post))
        gate = DecoderGate(model, meter, lambda: completed["calls"])
        rng = torch.get_rng_state().clone()
        old = next(row for row in ctx["prefix_result"]["cases"] if row["key"] == p["cohort_key"])
        if old != ctx["prefix_result"]["cases"][0]:
            raise AssertionError("Protocol selects the original first cohort")
        context = torch.from_numpy(ctx["contexts"][p["context_key"]].copy())
        noise = torch.from_numpy(ctx["noises"][p["noise_key"]].copy())
        if array_sha(context) != old["context_sha256"] or array_sha(noise) != old["initial_noise_sha256"]:
            raise AssertionError("Exact old context and noise required")
        checkpoints = {row["step"]: row for row in old["checkpoints"]}
        old_trace = admission.read_json(args.prefix_root / "results/EXECUTED_LEDGER.json")["image_flow"]["trace"]
        trace_fields = ctx["prefix_protocol"]["trace_fields"]
        def restored(step):
            cursor = PrefixCursor(model, ctx["space"], context, noise, ctx["binding"])
            saved = checkpoints[step]
            cursor.restore(args.prefix_root / "results" / saved["file"], saved["sha256"])
            return cursor
        def rejected(name, function):
            before = (meter.calls, completed["calls"], meter.macs)
            try:
                function()
            except (RuntimeError, ValueError) as exc:
                if before != (meter.calls, completed["calls"], meter.macs):
                    raise AssertionError("A rejected alias or reservation entered the decoder")
                result["boundary_checks"].append({"case": name, "new_calls": 0, "exception": type(exc).__name__, "reason": str(exc)})
            else:
                raise AssertionError("An invalid shared-path operation was accepted")
        for row in result["cases"]:
            cursor, cloned_cursor = restored(row["prefix_step"]), restored(row["prefix_step"])
            identity, binding = cursor_state_sha(cursor), cursor_binding_sha(cursor)
            path_id = "muni-real-owner-v1/" + row["id"]
            if row["id"] == "paid_terminal":
                rejected("reserve_before_decoder", lambda: owner.register_path(path_id + "/unfunded", cap=15, terminal_reserve=2, state_sha256=identity, binding_sha256=binding, verified_prefix_calls=14))
            budget = owner.register_path(path_id, cap=row["path_cap"], terminal_reserve=row["new_calls"], state_sha256=identity, binding_sha256=binding, verified_prefix_calls=2 * row["prefix_step"])
            token = budget.checkpoint()
            serialized = owner.Checkpoint(**json.loads(json.dumps(asdict(token))))
            action = OwnedTerminal(cursor, token, meter, lambda: completed["calls"], gate)
            alias = OwnedTerminal(cloned_cursor, serialized, meter, lambda: completed["calls"], gate)
            if action.owner.receipt() != alias.owner.receipt() or cursor is cloned_cursor:
                raise AssertionError("Two distinct restored wrappers must attach to one shared path")
            before = meter.calls
            row.update(status="running", checkpoint=asdict(token), prefix_array_sha256=array_sha(cursor.state))
            def validate(value):
                if array_sha(value) != row["expected_terminal_sha256"]:
                    raise AssertionError("Original terminal output bytes changed")
                if row["outcome"] == "expected_validation_failure":
                    raise ExpectedValidationFailure("Registered failure after valid copied real output")
            try:
                action.finish(validate)
                if row["outcome"] != "closed":
                    raise AssertionError("Registered validation failure did not occur")
                row["status"] = "complete"
            except ExpectedValidationFailure:
                if row["outcome"] != "expected_validation_failure":
                    raise
                row["status"] = "expected_validation_failure"
                row["expected_failure_traceback"] = traceback.format_exc()
            finally:
                row["execution"] = action.receipt
                if action.last_output is not None:
                    arrays[row["id"]] = action.last_output.detach().cpu().numpy().copy()
            receipt = budget.receipt()
            expected_status = "failed" if row["outcome"] == "expected_validation_failure" else "closed"
            if receipt["status"] != expected_status or (receipt["entered"], receipt["completed"], receipt["new_entered_calls"], receipt["new_completed_calls"]) != (row["path_cap"], row["path_cap"], row["new_calls"], row["new_calls"]):
                raise AssertionError("Shared path state or charged real work differs")
            if array_sha(cursor.state) != row["prefix_array_sha256"] or array_sha(cloned_cursor.state) != row["prefix_array_sha256"]:
                raise AssertionError("An original restored prefix was modified")
            events = meter.trace[before:meter.calls]
            expected_trace = old_trace[2 * row["prefix_step"]:2 * row["prefix_step"] + row["new_calls"]]
            if len(events) != row["new_calls"] or any(a[field] != b[field] for a, b in zip(events, expected_trace, strict=True) for field in trace_fields):
                raise AssertionError("Real decoder branch inputs differ from the original prefix")
            rejected(row["id"] + "/alias_finish", lambda: alias.finish(validate))
            rejected(row["id"] + "/restore_again", lambda: OwnedTerminal(restored(row["prefix_step"]), token, meter, lambda: completed["calls"], gate))
            rejected(row["id"] + "/new_owner_same_path", lambda: owner.register_path(path_id, cap=row["path_cap"], terminal_reserve=row["new_calls"], state_sha256=identity, binding_sha256=binding, verified_prefix_calls=2 * row["prefix_step"]))
            if budget.receipt() != receipt:
                raise AssertionError("Rejected wrappers changed the shared ledger")
            write(output / "PROGRESS.json", {"case": row["id"], "status": row["status"], "entered": meter.calls, "completed": completed["calls"]})
        if (meter.calls, completed["calls"], meter.macs, meter.linear_calls, len(gate.routes), len(result["boundary_checks"]), len(arrays)) != (4, 4, 2195718144, 144, 3, 10, 3) or not all(r["ledgers_equal"] for r in gate.routes):
            raise AssertionError("The full registered adapter accounting contract did not close")
        admission.verify_inputs(ctx)
        guard()
        result["complete"] = True
    except BaseException:
        result["failures"].append(traceback.format_exc())
    finally:
        signal.alarm(0)
        if gate is not None:
            result["routes"] = gate.routes
            try:
                gate.close()
                result["original_forward_restored"] = True
            except BaseException:
                result["complete"] = False
                result["failures"].append(traceback.format_exc())
        for hook in hooks:
            hook.remove()
        if ctx is not None:
            try:
                after = ctx["Q"].module_hashes(ctx["model"])
                result["weights_unchanged"] = after == ctx["hashes"]
                result["rng_unchanged"] = rng is None or ctx["torch"].equal(rng, ctx["torch"].get_rng_state())
                write(output / "MODEL_BINDING.json", {"before": ctx["hashes"], "after": after, "definition": ctx["definition"], "binding": ctx["binding"]})
                if not result["weights_unchanged"] or not result["rng_unchanged"]:
                    raise AssertionError("Weights or generation RNG changed")
            except BaseException:
                result["complete"] = False
                result["failures"].append(traceback.format_exc())
        if meter is not None:
            write(output / "EXECUTED_LEDGER.json", {"image_flow": meter.report(), "completed_calls": completed["calls"]})
            meter.close()
        if arrays:
            with (output / "OUTPUTS.npz").open("xb") as stream:
                ctx["np"].savez_compressed(stream, **arrays)
    result["actual_new_work"] = {"entered_batch_nfe": 0 if meter is None else meter.calls, "completed_batch_nfe": completed["calls"], "sample_nfe": 0 if meter is None else 8 * meter.calls, "linear_mac": 0 if meter is None else meter.macs}
    result["wall_seconds"], result["cpu_seconds"] = time.perf_counter() - started, time.process_time() - cpu
    result["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    if result["wall_seconds"] > p["runtime"]["science_seconds"] or result["peak_rss_bytes"] > p["runtime"]["memory_max_bytes"]:
        result["complete"] = False
        result["failures"].append("Final source time or memory bound exceeded")
    write(output / "RESULT.json", result)
    print(json.dumps({"complete": result["complete"], "actual_new_work": result["actual_new_work"], "wall_seconds": result["wall_seconds"], "cpu_seconds": result["cpu_seconds"]}), flush=True)
    return 0 if result["complete"] else 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("asset-root", "prefix-root", "finish-root", "equal-sources", "owner-source", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    raise SystemExit(execute(parser.parse_args()))
