"""Fixed-physics inference: FP64 prepares coefficients, FP32 evaluates them.

This diagnostic preserves margin directly and centers Risk algebraically.
It does not qualify FP32 physical-parameter training or a moving boundary.
"""
import argparse
import hashlib
import json
from pathlib import Path

import torch
from torch.nn import functional as functional

import polynomial_contact as kernel
import programmed_memory as program

HERE = Path(__file__).resolve().parent


def signals(prepared, x, centered):
    if x.dtype not in (torch.float32, torch.float64) or not bool(torch.isfinite(x).all()):
        raise ValueError("finite FP32/FP64 direct margin required")
    if not bool(((x >= -.08) & (x <= .08)).all()):
        raise ValueError("fixed degree16 profile")
    a, m = (v.to(x.dtype) for v in prepared[-3:-1])
    recovery, infinity = (v.to(x.dtype) for v in prepared[2:4])
    positive = x.clamp_min(0)
    call = torch.zeros_like(x)+a[-1]
    for coefficient in a[2:-1].flip(0):
        call = call*positive+coefficient
    call = call*positive.square()
    if centered:
        delta = torch.zeros_like(x)+m[-1]
        for coefficient in m[1:-1].flip(0):
            delta = delta*positive+coefficient
        risk_delta = torch.where(x <= 0, -(recovery/infinity)*torch.expm1(x),
                                 -positive*delta/infinity)
    else:
        debt = torch.zeros_like(x)+m[-1]
        for coefficient in m[:-1].flip(0):
            debt = debt*positive+coefficient
        debt = torch.where(x <= 0, recovery*torch.exp(x), debt)
        risk_delta = (1-debt/infinity)-(1-recovery/infinity)
    return torch.stack((call/.02, risk_delta/.06), -1)


def evaluate(model, inputs, prepared, centered):
    h = inputs.new_zeros(inputs.shape[0], model.units)
    for sample in inputs.unbind(1):
        context = torch.cat((sample[:, :2], h), -1)
        x = .07*torch.tanh(model.drive(context))
        candidate = torch.tanh((signals(prepared, x, centered)*model.channel_weights).sum(-1))
        mark, elapsed = sample[:, 1:2], sample[:, 2:3]
        clock = (1-mark)*elapsed+mark
        fraction = -torch.expm1(-clock*functional.softplus(model.rate(context)))
        h = h+fraction*(candidate-h)
    return torch.cat((h, torch.ones_like(h[:, :1])), -1)@model.readout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("new output required")
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    config_path = HERE/"centered_memory_protocol.json"
    config = json.loads(config_path.read_text())
    prior_path = HERE/"programmed_memory_v1.json"
    prior = json.loads(prior_path.read_text())
    saved = prior["states"]["programmed_weights"]
    record = {"final_state": saved["state"], "final_state_sha256": saved["sha256"]}
    model64 = program.restore_without_grad(record)
    physical = (torch.tensor(kernel.LOWER)+torch.tensor(kernel.UPPER))/2
    assert torch.equal(model64.base_physical, physical)
    assert torch.equal(model64.physical_q, torch.zeros_like(model64.physical_q))
    prepared = kernel.prepare(physical, 16)
    model32 = program.restore_without_grad(record).float()
    rows = []
    with torch.inference_mode():
        for index, condition in enumerate(config["conditions"]):
            for seed in config["seeds"]:
                x, y, oracle = program.dataset(seed+10000*index, condition, config["rows"])
                reference = evaluate(model64, x, prepared, True)
                for dtype, centered, model in [(torch.float64, False, model64),
                                                (torch.float32, False, model32),
                                                (torch.float32, True, model32)]:
                    prediction = evaluate(model, x.to(dtype), prepared, centered).double()
                    rows.append({"condition": condition["name"], "data_seed": seed,
                        "dtype": str(dtype), "centered": centered,
                        "mse": float((prediction-y).square().mean()),
                        "reference_mse": float((reference-y).square().mean()),
                        "oracle_mse": float((oracle-y).square().mean()),
                        "max_error_vs_centered_fp64": float((prediction-reference).abs().max()),
                        "max_error_vs_marked_observation": float((prediction-oracle).abs().max())})
    checks = {"fp64_centering_preserves_frozen_network": max(r["max_error_vs_centered_fp64"] for r in rows if r["dtype"] == "torch.float64") < config["fp64_equivalence_tolerance"],
        "centered_fp32_within_declared_tolerance": max(r["max_error_vs_centered_fp64"] for r in rows if r["centered"]) < config["fp32_tolerance"],
        "uncentered_fp32_negative_control_exceeds_tolerance": max(r["max_error_vs_centered_fp64"] for r in rows if r["dtype"] == "torch.float32" and not r["centered"]) > config["fp32_tolerance"]}
    sources = [Path(__file__), config_path, prior_path, Path(program.__file__), Path(kernel.__file__), kernel.KERNEL]
    report = {"schema": "hcsn-centered-memory-v1", "scope": __doc__, "protocol": config,
        "status": "pass" if all(checks.values()) else "fail", "checks": checks, "completed": len(rows) == 36,
        "gradient_updates": 0, "frozen_fp64_weights": saved["sha256"], "physical_coefficients_dtype": "float64",
        "direct_margin_protocol": True, "learned_boundary_offset": False, "torch": torch.__version__, "results": rows,
        "sources": {str(p.relative_to(HERE.parents[1])): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}}
    temporary = args.output.with_suffix(args.output.suffix+".tmp")
    temporary.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    temporary.replace(args.output)
    print(json.dumps({"status": report["status"], "completed": report["completed"], "checks": checks}))
    if report["status"] != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
