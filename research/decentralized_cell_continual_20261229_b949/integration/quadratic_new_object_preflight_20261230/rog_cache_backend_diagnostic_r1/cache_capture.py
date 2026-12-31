"""Fresh-process capability preflight or one original 100-batch cache capture."""
import argparse
import dataclasses
import hashlib
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cache_contract as fixed
from cache_compare import retained_raw
from cache_trace import TraceCapture
from rog_runtime_common import cgroup_observation, read_regular, require, require_cgroup
from rog_runtime_common import unique_json, write_json_new

FINGERPRINT_FIELDS = ("python", "torch", "numpy", "torch_git", "torch_config", "blas_pools",
    "threadpools", "torch_threads", "torch_interop_threads", "torch_default_dtype",
    "deterministic", "grad_enabled", "affinity", "python_executable", "platform", "processor",
    "capability", "override")


def runtime(arm):
    require(all(os.environ.get(k) == v for k, v in fixed.environment(arm).items()),
            "fixed child environment differs")
    require(os.environ.get("ATEN_CPU_CAPABILITY") == (None if arm == "A" else "default"),
            "unexpected dispatch override")
    import numpy as np
    import torch
    from threadpoolctl import threadpool_info
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.set_grad_enabled(False)
    pools = sorted(threadpool_info(), key=lambda p: (p.get("filepath", ""), p.get("internal_api", "")))
    blas = [pool for pool in pools if pool.get("user_api") == "blas"]
    result = {
        "arm": arm, "python": platform.python_version(), "python_executable": sys.executable,
        "torch": torch.__version__, "torch_git": torch.version.git_version, "numpy": np.__version__,
        "platform": platform.platform(), "processor": platform.processor(),
        "torch_config": torch.__config__.show(), "threadpools": pools, "blas_pools": blas,
        "torch_threads": torch.get_num_threads(), "torch_interop_threads": torch.get_num_interop_threads(),
        "torch_default_dtype": str(torch.get_default_dtype()),
        "deterministic": torch.are_deterministic_algorithms_enabled(), "grad_enabled": torch.is_grad_enabled(),
        "affinity": sorted(os.sched_getaffinity(0)), "capability": torch.backends.cpu.get_cpu_capability(),
        "override": os.environ.get("ATEN_CPU_CAPABILITY"),
        "model_forward_calls": 0, "fit_calls": 0,
        "observation_phase": "before_model_construction"}
    require(blas and all(p["num_threads"] == 2 for p in blas)
            and result["torch_threads"] == 2 and result["torch_interop_threads"] == 1
            and result["torch_default_dtype"] == "torch.float32"
            and result["affinity"] == [0, 1], "actual thread/dtype/affinity preflight differs")
    if arm == "B":
        require(result["capability"] == "DEFAULT", "default dispatch override is not effective")
    return result, np, torch


def fingerprint(value):
    return {key: value[key] for key in FINGERPRINT_FIELDS}


def scalar_hex(value):
    if isinstance(value, float):
        return {"float_hex": value.hex()}
    if isinstance(value, dict):
        return {key: scalar_hex(v) for key, v in sorted(value.items())}
    if isinstance(value, (tuple, list)):
        return [scalar_hex(v) for v in value]
    return value


def capture(args, run, base, report, np, torch):
    check = lambda: fixed.check_clock(args.started_ns)
    check()
    a, _ = read_regular(base / "preflight-A.json", 256 << 10)
    b, _ = read_regular(base / "preflight-B.json", 256 << 10)
    aa, bb = unique_json(a), unique_json(b)
    for previous in (aa, bb):
        require(previous["status"] == "DEPENDENCY_CAPABILITY_READY"
                and previous["run_sha256"] == args.run_sha256
                and previous["execution_object"] == fixed.OBJECT,
                "complete same-request preflight records required")
    fixed.check_capabilities(aa["runtime"], bb["runtime"])
    own = aa if args.arm == "A" else bb
    require(fingerprint(own["runtime"]) == fingerprint(report["runtime"]),
            "fresh capture process differs from its capability preflight")
    if args.arm == "B":
        a_raw, _ = read_regular(base / "A/RESULT.json", 2 << 20)
        prior = unique_json(a_raw)
        require(prior["run_sha256"] == args.run_sha256, "A request binding differs")
        fixed.permit_b(prior)
        retained_raw(base / "A", prior, check)
    root = base / args.arm
    root.mkdir(mode=0o700, exist_ok=False)
    protocol = fixed.FROZEN / "repo" / fixed.PROTOCOL_REL
    sys.path.insert(0, str(protocol))
    import input_gate
    import replay_identity
    gate = input_gate.inspect_inputs(fixed.FROZEN / "repo", fixed.FROZEN / "inputs",
                                     protocol / "INPUT_REQUIREMENTS.json", protocol / "PROTOCOL.json")
    require(gate["required_files"] == gate["matched_files"] == 28, "original 28 pinned files required")
    report["original_file_gate"] = gate
    requirements = unique_json((protocol / "INPUT_REQUIREMENTS.json").read_bytes())
    pin = requirements["seeds"][0]
    require(pin["seed"] == fixed.SEED and pin["train_cache"]["cache_sha256"] == fixed.OLD_CACHE,
            "original seed/cache reference differs")
    modules = replay_identity.load_original_modules(fixed.FROZEN / "repo")
    runner = modules["runner"]
    chapters, corpus_manifest = modules["corpus"].load_book(
        fixed.FROZEN / "inputs/private_data/pg11.txt", runner.SOURCE_SHA)
    chapters = {i: chapters[i] for i in range(1, 9)}
    x, y, report["windows"] = replay_identity.validate_windows(
        fixed.FROZEN / "inputs", pin, chapters, runner.array_digest, runner.SOURCE_SHA)
    check()
    config = modules["config"](width=32, layers=2, vocab_size=256, scan_mode="parallel")
    model = modules["model_type"](config)
    state = torch.load(fixed.FROZEN / "inputs/run/zero_bp_ridge_2941.pt",
                       map_location="cpu", weights_only=True)
    model.load_state_dict(state, strict=True)
    del state
    for parameter in model.parameters():
        parameter.requires_grad_(False)
    model.eval()
    require(all(not module.training for module in model.modules()), "original evaluation mode required")
    mark = lambda: replay_identity.frozen_state(model, pin, runner, "diagnostic frozen state")
    report["frozen_state_before"] = mark()
    implementation = sys.modules[model.__class__.__module__]
    report["scalar_hex"] = scalar_hex({
        "config": dataclasses.asdict(config), "effective_residual_scale": config.effective_residual_scale,
        "module_constants": {name: getattr(implementation, name) for name in
                             ("CALL_A", "CALL_U", "CALL_W", "CHANNEL_BIAS", "BOUNDARY_RATE")}})
    report["model_parameters"] = [
        {"name": name, "shape": list(parameter.shape), "dtype": str(parameter.dtype),
         "requires_grad": parameter.requires_grad, "elements": parameter.numel()}
        for name, parameter in sorted(model.named_parameters())]
    report["raw_schema"] = {"hidden": {"dtype": "<f4", "shape": [100, 512, 32], "order": "C"},
                            "labels": {"dtype": "<i8", "shape": [100, 512], "order": "C"}}
    trace = TraceCapture(root, x, y, runner, np, args.started_ns)
    error = None
    try:
        trace.attach(model)
        cache, report["cache"] = runner.cache_hidden(
            model, zip(x, y), trace, "seed_2941/train-hidden")
        report["frozen_state_after"] = mark()
        require(trace.attempts == trace.completed == len(cache) == 100, "actual forward count differs")
        require(sum(h.nbytes + labels.nbytes for h, labels in cache) == 6963200,
                "actual original raw cache byte count differs")
        for index, (h, labels) in enumerate(cache):
            require(str(h.dtype) == "float32" and h.shape == (512, 32)
                    and str(labels.dtype) == "int64" and labels.shape == (512,)
                    and runner.array_digest(h, labels) == trace.batches[index]["pair_sha256"],
                    "original returned cache differs from in-call observation")
        chain = hashlib.sha256()
        for row in trace.batches:
            chain.update(bytes.fromhex(row["pair_sha256"]))
        report["raw_cache_sha256"] = chain.hexdigest()
        require(report["raw_cache_sha256"] == report["cache"]["cache_sha256"],
                "original cache digest and observed raw digest differ")
        check()
        report["status"] = "CAPTURE_COMPLETE"
    except BaseException as exc:
        error = exc
    finally:
        try:
            trace.close()
        except BaseException as exc:
            report["trace_cleanup_error"] = repr(exc)
            if error is None:
                error = exc
        report.update(forward_attempts=trace.attempts, forward_completed=trace.completed,
                      batches=trace.batches, partial_traces=trace.partial_traces,
                      accounted_retained_and_copy_peak_bytes=trace.numeric_retained_peak)
        try:
            report["raw_files"] = trace.raw_files()
        except BaseException as exc:
            report["raw_readback_error"] = repr(exc)
            if error is None:
                error = exc
    if error is not None:
        raise error
    retained_raw(root, report, check)
    if args.arm == "A":
        fixed.permit_b(report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("preflight", "capture"))
    parser.add_argument("--scope", choices=("qualify", "execute"), required=True)
    parser.add_argument("--arm", choices=("A", "B"), required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--run-sha256", required=True)
    parser.add_argument("--started-ns", type=int, required=True)
    args = parser.parse_args()
    require(args.stage != "capture" or args.scope == "execute", "qualification cannot capture")
    run, _ = fixed.read_run(args.run, args.run_sha256, admitted=args.scope == "execute")
    base = fixed.ROOT / ("qualification" if args.scope == "qualify" else "run")
    require(base.is_dir() and base.resolve() == base, "owned existing output root required")
    destination = base / ("preflight-" + args.arm + ".json" if args.stage == "preflight"
                          else args.arm + "/RESULT.json")
    report = {"schema": "hepta.cache-backend-worker.v1", "execution_object": fixed.OBJECT,
              "run_sha256": args.run_sha256, "arm": args.arm, "stage": args.stage,
              "status": "FAILED_OR_UNKNOWN", "forward_attempts": 0, "forward_completed": 0,
              "fit_calls": 0, "backward_calls": 0, "validation_forward_calls": 0}
    try:
        seconds = 40 if args.scope == "qualify" else 100
        check = lambda: fixed.check_clock(args.started_ns, seconds)
        check()
        require(Path(sys.executable) == fixed.PYTHON and Path(sys.prefix) == fixed.VENV,
                "actual isolated interpreter binding differs")
        read_regular(fixed.PYTHON, 16 << 20, expected=fixed.INTERPRETER, retain=False)
        report["limits"] = fixed.apply_limits()
        report["h_envelope"] = cgroup_observation()
        require_cgroup(report["h_envelope"], 1 << 30 if args.scope == "qualify" else 16 << 30)
        report["sources"] = fixed.verify_sources(run, check)
        report["input_files"] = fixed.verify_inputs(run, check)
        report["runtime"], np, torch = runtime(args.arm)
        check()
        if args.stage == "preflight":
            report["status"] = "DEPENDENCY_CAPABILITY_READY"
        else:
            capture(args, run, base, report, np, torch)
        report["input_files_after"] = fixed.verify_inputs(run, check)
        report["sources_after"] = fixed.verify_sources(run, check)
        require(report["sources"] == report["sources_after"]
                and report["input_files"] == report["input_files_after"], "post-stage original bytes changed")
        check()
    except BaseException as error:
        report.update(status="FAILED_OR_UNKNOWN", error_type=type(error).__name__,
                      error=str(error), traceback=traceback.format_exc())
    report.update(finished_monotonic_ns=time.monotonic_ns(),
                  process_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024)
    if not destination.parent.exists():
        # A failed binding before capture still gets a record, with zero declared calls.
        destination.parent.mkdir(mode=0o700, exist_ok=False)
    write_json_new(destination, report)
    print({"status": report["status"], "arm": args.arm,
           "forward_attempts": report["forward_attempts"], "forward_completed": report["forward_completed"]})
    return 0 if report["status"] in ("DEPENDENCY_CAPABILITY_READY", "CAPTURE_COMPLETE") else 2


if __name__ == "__main__":
    raise SystemExit(main())
