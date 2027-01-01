"""Same-input scan timings with retained failures, samples and numerical gates."""
import argparse
import gc
import hashlib
import json
import time
import traceback
from pathlib import Path
import torch
from tools.hcsn.direct_stem_20261227.upstream.model import affine_coefficients
from .evidence import PROTOCOL, identities, profile
from .qualify import dispatch
from .scan import composition_count


def synchronize(device):
    if str(device).startswith("cuda"):
        torch.cuda.synchronize(device)


def measure(values, weights, mode, backward, device):
    gc.collect()
    synchronize(device)
    baseline = None
    if str(device).startswith("cuda"):
        baseline = torch.cuda.memory_allocated(device)
        torch.cuda.reset_peak_memory_stats(device)
    begin = time.perf_counter()
    with torch.set_grad_enabled(backward):
        outputs = dispatch(values, mode)
        gradients = torch.autograd.grad(outputs, values, grad_outputs=weights) if backward else ()
    synchronize(device)
    elapsed = time.perf_counter() - begin
    peak = torch.cuda.max_memory_allocated(device) - baseline if baseline is not None else None
    return {"seconds": elapsed, "cuda_peak_allocated_bytes_above_inputs": peak}, \
        tuple(x.detach() for x in (*outputs, *gradients))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--development-smoke", action="store_true")
    args = parser.parse_args()
    destination = Path(args.output).resolve()
    destination.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(2)
    torch.backends.cuda.matmul.allow_tf32 = False
    p = json.loads(PROTOCOL.read_text())
    limit_path = PROTOCOL.with_name("BENCHMARK_LIMITS.json")
    limits = json.loads(limit_path.read_text())
    report = {"schema": "hepta.hcsn.scan.benchmark.v1", "source": identities(),
              "limits_sha256": hashlib.sha256(limit_path.read_bytes()).hexdigest(),
              "protocol": p, "limits": limits, "profile": profile(args.device),
              "development_smoke": args.development_smoke, "cases": [], "status": "running"}

    def flush():
        (destination / "BENCHMARK.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")

    flush()
    generator = torch.Generator().manual_seed(p["seed"])
    shapes = p["benchmark_shapes"][:1] if args.development_smoke else p["benchmark_shapes"]
    repeats = 1 if args.development_smoke else p["benchmark_repeats"]
    warmups = 1 if args.development_smoke else p["benchmark_warmups"]
    begin_all = time.perf_counter()
    try:
        for shape in shapes:
            drive, duration = [torch.randn(shape, generator=generator).to(args.device) for _ in range(2)]
            q = affine_coefficients(drive, duration, .05, 1.)
            values = [q[k].detach().requires_grad_() for k in ("db", "g", "rb", "da", "ra")]
            values += [torch.full((shape[0], shape[2]), .5, device=args.device, requires_grad=True) for _ in range(2)]
            weights = tuple(torch.randn(shape, generator=generator).to(args.device) for _ in range(2))
            del q, drive, duration
            count = shape[1]
            case = {"shape": shape, "tree_compositions_per_coordinate": composition_count(count),
                    "previous_parallel_compositions_per_coordinate": sum(count - 2 ** k for k in range((count - 1).bit_length())),
                    "arms": {m: {"samples": [], "warmups": [], "measured_seconds": 0., "status": "running"}
                             for m in p["benchmark_modes"]}}
            report["cases"].append(case)
            flush()
            # One complete original-parallel derivative reference, outside timers.
            reference_begin = time.perf_counter()
            _, reference = measure(values, weights, "parallel", True, args.device)
            case["numerical_reference_wall_seconds"] = time.perf_counter() - reference_begin
            for repeat in range(warmups + repeats):
                modes = p["benchmark_modes"]
                order = modes[repeat % len(modes):] + modes[:repeat % len(modes)]
                for mode in order:
                    arm = case["arms"][mode]
                    if arm["status"] != "running":
                        continue
                    if arm["measured_seconds"] >= limits["benchmark_per_mode_seconds_cap"]:
                        arm["status"] = "capped_after_completed_sample"
                        flush()
                        continue
                    item = {"round": repeat, "warmup": repeat < warmups}
                    try:
                        for backward, key in ((False, "forward"), (True, "forward_backward")):
                            measured, actual = measure(values, weights, mode, backward, args.device)
                            expected = reference if backward else reference[:2]
                            measured["finite"] = all(bool(torch.isfinite(v).all()) for v in actual)
                            measured["maximum_absolute_error"] = max(float((x - y).abs().max()) for x, y in zip(actual, expected))
                            measured["numerical_gate"] = measured["finite"] and all(
                                torch.allclose(x, y, atol=p["absolute_tolerance"]["float32"],
                                               rtol=p["relative_tolerance"]["float32"])
                                for x, y in zip(actual, expected))
                            if not measured["finite"]:
                                measured["maximum_absolute_error"] = None
                            item[key] = measured
                            arm["measured_seconds"] += measured["seconds"]
                            del actual
                            if not measured["numerical_gate"]:
                                arm["status"] = "failed_numerical_gate"
                                break
                    except Exception:
                        item["exception"] = traceback.format_exc()
                        arm["status"] = "failed_execution"
                    arm["warmups" if item["warmup"] else "samples"].append(item)
                    flush()
                print(json.dumps({"shape": shape, "round": repeat,
                                  "status": {m: a["status"] for m, a in case["arms"].items()}}), flush=True)
            for arm in case["arms"].values():
                if arm["status"] == "running":
                    arm["status"] = "complete"
            del reference, values, weights
            flush()
        report["status"] = "complete" if all(a["status"] == "complete" for c in report["cases"] for a in c["arms"].values()) else "complete_with_capped_or_failed_arms"
    except Exception:
        report["exception"] = traceback.format_exc()
        report["status"] = "failed"
    report["source_unchanged"] = report["source"] == identities()
    report["total_wall_seconds"] = time.perf_counter() - begin_all
    flush()
    print(json.dumps({"status": report["status"], "wall_seconds": report["total_wall_seconds"],
                      "source_unchanged": report["source_unchanged"]}), flush=True)
    raise SystemExit(0 if report["status"] == "complete" and report["source_unchanged"] else 1)


if __name__ == "__main__":
    main()
