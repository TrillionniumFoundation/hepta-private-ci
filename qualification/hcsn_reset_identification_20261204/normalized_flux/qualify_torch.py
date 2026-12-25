"""Check the originally specified Torch gates against fixed kernel arrays."""
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import time

import numpy as np
import torch


HERE = Path(__file__).resolve().parent


def main():
    started = time.perf_counter()
    if (HERE / "torch_results.json").exists():
        raise FileExistsError("Use a fresh copy; do not replace archived results")
    input_seal = json.loads((HERE / "TORCH_INPUT_SEAL.json").read_text())
    for name, digest in input_seal["files"].items():
        if hashlib.sha256((HERE / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Input mismatch: {name}")
    arrays = np.load(HERE / "arrays.npz", allow_pickle=False)
    spec = importlib.util.spec_from_file_location("flux_torch_adapter", HERE / "torch_adapter.py")
    adapter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(adapter)
    kernel = {name: arrays["fine_"+name] for name in ["log_weights", "slopes", "features"]}
    coefficients = torch.tensor([.3, -.4, .5], dtype=torch.float64)
    module64 = adapter.NormalizedFlux(kernel)
    u64 = torch.tensor(arrays["excitation"], dtype=torch.float64, requires_grad=True)
    value64, derivative64 = module64.value_and_input_derivative(u64)
    automatic64 = torch.autograd.grad((module64(u64)*coefficients).sum(), u64)[0]
    analytic64 = derivative64@coefficients
    automatic_difference = float(abs(automatic64-analytic64).max().detach())
    numpy_difference = float(max(abs(value64.detach().numpy()-arrays["fine_grid_value"]).max(),
                                 abs(derivative64.detach().numpy()-arrays["fine_grid_derivative"]).max()))
    module32 = adapter.NormalizedFlux(kernel, dtype=torch.float32)
    u32 = torch.tensor(arrays["excitation"], dtype=torch.float32, requires_grad=True)
    value32, derivative32 = module32.value_and_input_derivative(u32)
    automatic32 = torch.autograd.grad((module32(u32)*coefficients.to(torch.float32)).sum(), u32)[0]
    float32_difference = float(max(abs(value32.detach().numpy()-arrays["fine_grid_value"]).max(),
        abs(derivative32.detach().numpy()-arrays["fine_grid_derivative"]).max(),
        abs(automatic32.detach().numpy()-analytic64.detach().numpy()).max()))
    retained = {"torch64_grid_value": value64.detach().numpy(), "torch64_grid_derivative": derivative64.detach().numpy(),
                "torch64_weighted_autograd": automatic64.detach().numpy(), "torch32_grid_value": value32.detach().numpy(),
                "torch32_grid_derivative": derivative32.detach().numpy(), "torch32_weighted_autograd": automatic32.detach().numpy()}
    np.savez_compressed(HERE / "torch_arrays.npz", **retained)
    report = {"input_seal": input_seal, "environment": {"python": platform.python_version(),
              "numpy": np.__version__, "torch": torch.__version__, "device": str(u64.device)},
              "autograd64_maximum_absolute_difference": automatic_difference,
              "autograd64_gate_pass": automatic_difference <= 1e-11,
              "torch_numpy64_maximum_absolute_difference": numpy_difference,
              "float32_maximum_absolute_difference": float32_difference,
              "float32_gate_pass": float32_difference <= 2e-5,
              "arrays_sha256": hashlib.sha256((HERE / "torch_arrays.npz").read_bytes()).hexdigest(),
              "training_steps": 0, "wall_seconds_before_result_serialization": time.perf_counter()-started}
    (HERE / "torch_results.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
