"""One prescribed real path: fresh noise -> k1 -> k7 -> paid FINISH."""
import argparse
from dataclasses import asdict
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

sys.dont_write_bytecode = True


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def git(path):
    data = Path(path).read_bytes()
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def load_module(name, path):
    if name in sys.modules:
        raise AssertionError("The registered module must be fresh: " + name)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def execute(args):
    started, cpu = time.perf_counter(), time.process_time()
    here, output = Path(__file__).resolve().parent, args.output.resolve()
    p = json.loads((here / "PROTOCOL.json").read_text())
    if any(output.is_relative_to(path.resolve()) for path in (
            args.asset_root, args.prefix_root, args.finish_root, args.equal_sources,
            args.owner_source.parent, args.adapter_source.parent)):
        raise ValueError("Old assets and all source directories remain read only")
    output.mkdir(parents=True, exist_ok=False)
    result = {
        "schema": "muni-controlled-continuation-v1", "complete": False, "failures": [],
        "stages": [], "boundary_checks": [], "checkpoints": [],
        "inherited_calls": 0, "training_steps": 0, "encoder_calls": 0,
        "clip_calls": 0, "new_noise_draws": 0, "quality_evaluated": False,
        "control_choice": "Native integer gate with fixed pre-observation scores; returned IDs supply the real targets.",
        "source_git_blobs": p["source_git_blobs"],
    }
    ctx = meter = gate = rng = budget = cursor = terminal = hia = None
    hia_rejections = []
    hooks, arrays, completed = [], {}, {"calls": 0}
    def alarm(signum, frame):
        raise TimeoutError("Frozen continuation deadline")
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(p["runtime"]["science_seconds"])
    try:
        for name, digest in p["source_git_blobs"].items():
            if git(here / name) != digest:
                raise AssertionError("New source differs: " + name)
        if git(args.owner_source) != p["owner_source_git_blob"] or git(args.adapter_source) != p["adapter_source_git_blob"]:
            raise AssertionError("Tested owner/decoder adapter differs")
        for name, digest in p["equal_sources_git_blobs"].items():
            if git(args.equal_sources / name) != digest:
                raise AssertionError("Frozen equal-NFE source differs: " + name)
        owner = load_module("owner", args.owner_source)
        admission = load_module("continuation_legacy_admission", args.equal_sources / "admission.py")
        from schema_admission import verify_prefix_data
        write(output / "DATA_ADMISSION.json", verify_prefix_data(args.prefix_root, args.equal_sources, p))
        from hia_choice import HiaChoice
        hia = HiaChoice(here / "muni_gate.so", p)
        write(output / "HIA_ADMISSION.json", hia.binding)
        ctx = admission.prepare(args.asset_root, args.prefix_root, args.finish_root, args.equal_sources)
        np, torch, Q, P = ctx["np"], ctx["torch"], ctx["Q"], ctx["P"]
        sys.path.insert(0, str(args.finish_root / "sources"))
        adapter = load_module("adapter", args.adapter_source)
        from prefix_cursor import PrefixCursor
        from continuation import OwnedContinuation
        model, sha = ctx["model"], adapter.array_sha
        result["runtime"] = {"python": sys.version, "packages": ctx["versions"],
                             "precision": ctx["precision"], "device": "cpu",
                             "threads": torch.get_num_threads(), "interop_threads": torch.get_num_interop_threads()}
        def guard():
            if (time.perf_counter() - started > p["runtime"]["science_seconds"]
                    or resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 > p["runtime"]["memory_max_bytes"]
                    or P.check(torch, "cpu_reference") != ctx["precision"]):
                raise RuntimeError("Registered time, memory or precision changed")
        def pre(module, values):
            guard()
            if meter is not None and meter.calls >= 16:
                raise ValueError("No additional decoder call is admitted")
        def post(module, values, value):
            completed["calls"] += 1
            guard()
        hooks.append(model.register_forward_pre_hook(pre))
        meter = Q.LinearMeter(model, is_flow=True)
        hooks.append(model.register_forward_hook(post))
        gate = adapter.DecoderGate(model, meter, lambda: completed["calls"])
        rng = torch.get_rng_state().clone()
        old = ctx["prefix_result"]["cases"][0]
        if old["key"] != p["cohort_key"]:
            raise AssertionError("The original first cohort is required")
        context = torch.from_numpy(ctx["contexts"][p["context_key"]].copy())
        noise = torch.from_numpy(ctx["noises"][p["noise_key"]].copy())
        if sha(context) != old["context_sha256"] or sha(noise) != old["initial_noise_sha256"]:
            raise AssertionError("Original context/noise changed")
        expected = {row["step"]: row for row in old["checkpoints"]}
        def fresh():
            return PrefixCursor(model, ctx["space"], context, noise, ctx["binding"])
        cursor, alias_cursor = fresh(), fresh()
        binding, initial = adapter.cursor_binding_sha(cursor), adapter.cursor_state_sha(cursor)
        budget = owner.register_path(p["path_id"], cap=16, terminal_reserve=2,
                                     state_sha256=initial, binding_sha256=binding, verified_prefix_calls=0)
        result["initial_owner"] = budget.receipt()
        first = OwnedContinuation(cursor, budget.checkpoint(), meter, lambda: completed["calls"], gate)
        alias = OwnedContinuation(alias_cursor, budget.checkpoint(), meter, lambda: completed["calls"], gate)
        def rejected(name, operation):
            ledger = budget.receipt()
            before = (meter.calls, completed["calls"], meter.macs)
            try:
                operation()
            except (RuntimeError, ValueError) as exc:
                if ledger != budget.receipt() or before != (meter.calls, completed["calls"], meter.macs):
                    raise AssertionError("A rejected control changed shared budget or real work")
                result["boundary_checks"].append({"case": name, "new_calls": 0,
                                                  "exception": type(exc).__name__, "reason": str(exc)})
            else:
                raise AssertionError("A forbidden shared-path operation succeeded")
        def validate_prefix(value):
            reference = expected[value.k]["state_sha256"]
            if sha(value.state) != reference:
                raise AssertionError("Continuation bytes differ from the old master-grid prefix")
        def advance(action, target):
            try:
                token = action.advance_to(target, validate_prefix)
            finally:
                if action.receipt is not None:
                    result["stages"].append(action.receipt)
                    write(output / ("STAGE_continue_" + str(target) + ".json"), action.receipt)
            arrays["prefix" + str(target)] = action.cursor.state.detach().cpu().numpy().copy()
            saved = action.cursor.save(output / ("CHECKPOINT_STEP" + str(target) + ".npz"))
            result["checkpoints"].append(saved)
            write(output / ("OWNER_CHECKPOINT_STEP" + str(target) + ".json"), asdict(token))
            return token, saved
        def choose(value, token, expected_action):
            counts = lambda: (meter.calls, completed["calls"], meter.macs)
            before = counts()
            row = hia.choose(value, token)
            row["meter_before"], row["meter_after"] = before, counts()
            if row["meter_after"] != before or row["action"] != expected_action:
                raise AssertionError("Native choice or zero-model-work selection contract differs")
            return row
        def reject_choice(name, value, token):
            before = (budget.receipt(), meter.calls, completed["calls"], meter.macs,
                      hia.entered, hia.completed, len(hia.records))
            try:
                hia.choose(value, token)
            except (RuntimeError, ValueError) as exc:
                after = (budget.receipt(), meter.calls, completed["calls"], meter.macs,
                         hia.entered, hia.completed, len(hia.records))
                if after != before:
                    raise AssertionError("A rejected choice changed native calls or real work")
                hia_rejections.append({"case": name, "native_calls": 0, "model_calls": 0,
                                       "owner_unchanged": True, "exception": type(exc).__name__})
            else:
                raise AssertionError("Stale or terminal owner reached a native choice")
        choice1 = choose(first.cursor, first.checkpoint, 1)
        token1, saved1 = advance(first, choice1["target_step"])
        rejected("stale_initial_alias", lambda: alias.advance_to(1, validate_prefix))
        reject_choice("stale_before_native", alias.cursor, alias.checkpoint)
        def restore(saved):
            return fresh().restore(output / saved["file"], saved["sha256"])
        cursor = restore(saved1)
        serialized1 = owner.Checkpoint(**json.loads(json.dumps(asdict(token1))))
        second = OwnedContinuation(cursor, serialized1, meter, lambda: completed["calls"], gate)
        if second.owner.receipt() != first.owner.receipt() or cursor is first.cursor:
            raise AssertionError("Restored cursor must share the same live budget owner")
        choice7 = choose(second.cursor, second.checkpoint, 2)
        token7, saved7 = advance(second, choice7["target_step"])
        rejected("stale_first_continuation", lambda: first.advance_to(7, validate_prefix))
        rejected("stale_checkpoint_restore", lambda: OwnedContinuation(
            restore(saved1), serialized1, meter, lambda: completed["calls"], gate))
        rejected("terminal_reserve_cannot_be_spent", lambda: second.advance_to(8, validate_prefix))
        terminal = adapter.OwnedTerminal(cursor, token7, meter, lambda: completed["calls"], gate)
        terminal_alias = adapter.OwnedTerminal(restore(saved7), token7, meter, lambda: completed["calls"], gate)
        def validate_terminal(value):
            if sha(value) != p["terminal_sha256"]:
                raise AssertionError("Paid FINISH endpoint differs from the old k7 FINISH output")
        choose(cursor, token7, 0)
        try:
            terminal.finish(validate_terminal)
        finally:
            if terminal.receipt is not None:
                result["stages"].append(terminal.receipt)
                write(output / "STAGE_finish.json", terminal.receipt)
            if terminal.last_output is not None:
                arrays["terminal"] = terminal.last_output.detach().cpu().numpy().copy()
        rejected("terminal_alias_after_close", lambda: terminal_alias.finish(validate_terminal))
        reject_choice("closed_before_native", cursor, token7)
        rejected("same_path_reallocation", lambda: owner.register_path(
            p["path_id"], cap=16, terminal_reserve=2, state_sha256=initial,
            binding_sha256=binding, verified_prefix_calls=0))
        if sha(cursor.state) != expected[7]["state_sha256"]:
            raise AssertionError("FINISH modified its accepted prefix")
        if (meter.calls, completed["calls"], meter.macs, meter.linear_calls, len(gate.routes),
                len(result["boundary_checks"]), len(arrays)) != (16, 16, 8782872576, 576, 3, 6, 3):
            raise AssertionError("The registered physical accounting contract did not close")
        if not all(row["ledgers_equal"] for row in gate.routes):
            raise AssertionError("Owner and independent entry/completion meters differ")
        result["final_owner"] = budget.receipt()
        if result["final_owner"]["status"] != "closed" or result["final_owner"]["inherited_calls"] != 0:
            raise AssertionError("One newly paid path must end closed")
        if (hia.entered, hia.completed, len(hia.records), len(hia_rejections)) != (3, 3, 3, 2):
            raise AssertionError("The registered three native choices and two rejected tokens differ")
        admission.verify_inputs(ctx)
        guard()
        result["complete"] = True
    except BaseException:
        result["failures"].append(traceback.format_exc())
    finally:
        signal.alarm(0)
        if budget is not None:
            result["final_owner"] = budget.receipt()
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
                write(output / "MODEL_BINDING.json", {"before": ctx["hashes"], "after": after,
                      "definition": ctx["definition"], "binding": ctx["binding"]})
                if not result["weights_unchanged"] or not result["rng_unchanged"]:
                    raise AssertionError("Weights or generation RNG changed")
            except BaseException:
                result["complete"] = False
                result["failures"].append(traceback.format_exc())
        if meter is not None:
            write(output / "EXECUTED_LEDGER.json", {"image_flow": meter.report(), "completed_calls": completed["calls"]})
            meter.close()
        if cursor is not None and not result["complete"]:
            arrays["last_physical_state"] = cursor.state.detach().cpu().numpy().copy()
        if hia is not None:
            write(output / "HIA_CHOICES.json", {"binding": hia.binding, "native_entered": hia.entered,
                  "native_completed": hia.completed, "records": hia.records, "rejections": hia_rejections})
        if arrays:
            with (output / "OUTPUTS.npz").open("xb") as stream:
                ctx["np"].savez_compressed(stream, **arrays)
    result["actual_new_work"] = {"entered_batch_nfe": 0 if meter is None else meter.calls,
                                "completed_batch_nfe": completed["calls"],
                                "sample_nfe": 0 if meter is None else 8 * meter.calls,
                                "linear_mac": 0 if meter is None else meter.macs}
    result["wall_seconds"], result["cpu_seconds"] = time.perf_counter() - started, time.process_time() - cpu
    result["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    if result["wall_seconds"] > p["runtime"]["science_seconds"] or result["peak_rss_bytes"] > p["runtime"]["memory_max_bytes"]:
        result["complete"] = False
        result["failures"].append("Final source resource bound exceeded")
    write(output / "RESULT.json", result)
    print(json.dumps({"complete": result["complete"], "actual_new_work": result["actual_new_work"],
                      "wall_seconds": result["wall_seconds"], "cpu_seconds": result["cpu_seconds"]}), flush=True)
    return 0 if result["complete"] else 4


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("asset-root", "prefix-root", "finish-root", "equal-sources", "owner-source", "adapter-source", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    raise SystemExit(execute(parser.parse_args()))
