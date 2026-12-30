"""Bounded GPU capability and analytic-gradient check; no model-quality claim."""

import hashlib
import json
import math
import pathlib
import platform
import time
import traceback


REQUEST_ID = "hcsn-colab-gpu-smoke-20261213-v1"


def main():
    started = time.time()
    result = {
        "schema": "hcsn-colab-gpu-smoke-v1",
        "request_id": REQUEST_ID,
        "purpose": "actual CUDA device and independently checked matrix/CDF gradients",
        "source_sha256": hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),
        "started_unix_seconds": started,
        "python": platform.python_version(),
        "model_quality_claim": False,
        "training_speedup_claim": False,
        "checks": [],
    }
    try:
        import torch

        result.update(torch_version=torch.__version__, cuda_runtime=torch.version.cuda)
        result["cuda_available"] = bool(torch.cuda.is_available())
        if not result["cuda_available"]:
            raise RuntimeError("CUDA_DEVICE_NOT_AVAILABLE")
        device = torch.device("cuda:0")
        prop = torch.cuda.get_device_properties(device)
        result["device"] = {
            "name": prop.name,
            "compute_capability": [prop.major, prop.minor],
            "total_memory_bytes": prop.total_memory,
            "multiprocessor_count": prop.multi_processor_count,
        }
        if "T4" not in prop.name:
            raise RuntimeError("REQUESTED_T4_NOT_OBSERVED")
        torch.backends.cuda.matmul.allow_tf32 = False
        gen = torch.Generator(device="cpu").manual_seed(20261213)
        for dtype, tolerance in [(torch.float64, 1e-11), (torch.float32, 3e-5)]:
            a = torch.randn((48, 64), dtype=dtype, generator=gen).to(device).requires_grad_()
            b = torch.randn((64, 32), dtype=dtype, generator=gen).to(device).requires_grad_()
            y = a @ b
            loss = y.square().mean()
            ga, gb = torch.autograd.grad(loss, (a, b))
            gy = 2 * y.detach() / y.numel()
            ref_a = gy @ b.detach().T
            ref_b = a.detach().T @ gy
            err_a = float((ga - ref_a).abs().max().cpu())
            err_b = float((gb - ref_b).abs().max().cpu())
            finite = bool(torch.isfinite(ga).all() and torch.isfinite(gb).all())
            result["checks"].append({
                "name": "matrix_square_loss_gradient",
                "dtype": str(dtype),
                "shapes": [[48, 64], [64, 32]],
                "loss": float(loss.detach().cpu()),
                "max_abs_error_a": err_a,
                "max_abs_error_b": err_b,
                "tolerance": tolerance,
                "finite": finite,
                "passed": finite and max(err_a, err_b) <= tolerance,
            })
        x = torch.linspace(-8, 8, 257, device=device, dtype=torch.float64).requires_grad_()
        cdf = torch.special.ndtr(x)
        grad = torch.autograd.grad(cdf.sum(), x)[0]
        expected = torch.exp(-0.5 * x.detach().square()) / math.sqrt(2 * math.pi)
        error = float((grad - expected).abs().max().cpu())
        result["checks"].append({
            "name": "normal_cdf_gradient",
            "dtype": "torch.float64",
            "domain": [-8, 8],
            "points": 257,
            "max_abs_error": error,
            "tolerance": 1e-12,
            "passed": bool(torch.isfinite(grad).all()) and error <= 1e-12,
        })
        torch.cuda.synchronize()
        result["passed"] = all(check["passed"] for check in result["checks"])
    except Exception as exc:
        result.update(passed=False, error_type=type(exc).__name__, error=str(exc))
        result["traceback"] = traceback.format_exc()
    result["elapsed_seconds"] = time.time() - started
    output = pathlib.Path("gpu_smoke_result.json")
    output.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"request_id": REQUEST_ID, "passed": result["passed"],
                      "artifact": output.name,
                      "artifact_sha256": hashlib.sha256(output.read_bytes()).hexdigest()}))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
