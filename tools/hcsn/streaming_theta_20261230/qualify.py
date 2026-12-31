"""Bounded CPU comparison against the unchanged upstream matrix and autograd."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import time
import traceback
from types import SimpleNamespace

import torch

from memory import streaming_memory

ROOT = Path(__file__).resolve().parents[3]
UPSTREAM = ROOT / "tools/hcsn/integrated_operator_20261229_r2/model.py"
UPSTREAM_SHA256 = "ea541d6f86582b2484487cbc3326b5262bb4c95228a4d1313e95214715c9d239"
F64 = torch.float64
GENERATOR = torch.Generator().manual_seed(20261230)
TOLERANCES = {"value": (2e-11, 2e-11), "gradient": (2e-10, 3e-9)}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_upstream():
    if digest(UPSTREAM) != UPSTREAM_SHA256:
        raise ValueError("frozen upstream bytes changed")
    spec = importlib.util.spec_from_file_location("streaming_theta_legacy", UPSTREAM)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def expanded_matrix(drive, initial, rates, weights, dt):
    """Independent all-history expansion for nonuniform interval endpoints."""
    endpoints = dt.cumsum(dim=0)
    lag = endpoints[:, None] - endpoints[None, :]
    gain = -torch.expm1(-dt[:, None] * rates) / rates
    response = (torch.exp(-lag.clamp_min(0)[..., None] * rates)
                * gain[None, :, :] * weights).sum(dim=-1) * (lag >= 0)
    output = torch.einsum("ts,bsw->btw", response, drive)
    output = output + torch.einsum(
        "bwm,tm->btw", initial, torch.exp(-endpoints[:, None] * rates) * weights)
    final = initial * torch.exp(-endpoints[-1] * rates)
    final = final + torch.einsum(
        "btw,tm->bwm", drive, torch.exp(-(endpoints[-1] - endpoints)[:, None] * rates) * gain)
    return output, final


def comparison(actual, expected, kind):
    atol, rtol = TOLERANCES[kind]
    if actual.shape != expected.shape or not bool(torch.isfinite(actual).all()):
        raise AssertionError("shape or finite-value mismatch")
    error = (actual - expected).abs()
    budget = atol + rtol * expected.abs()
    maximum = float((error / budget).max().detach())
    if maximum > 1:
        raise AssertionError(f"{kind} error/budget {maximum}")
    return {"maximum_absolute_error": float(error.max().detach()),
            "maximum_error_over_budget": maximum}


def sample(batch, length, width, modes, irregular=False):
    random = lambda shape: torch.rand(shape, dtype=F64, generator=GENERATOR) * 2 - 1
    drive, initial = random((batch, length, width)), random((batch, width, modes))
    rates = torch.logspace(-1, 1, modes, dtype=F64)
    weights = torch.rand(modes, dtype=F64, generator=GENERATOR) + .1
    weights = weights / weights.sum()
    dt = torch.exp(random((length,)) * 2 - 2) if irregular else torch.tensor(.125, dtype=F64)
    return drive, initial, rates, weights, dt


def compare_case(oracle, values, *, gradients=True, split=None):
    def candidate(*args):
        if split is None:
            return streaming_memory(*args)
        drive, state, rates, weights, dt = args
        left_dt = dt if dt.ndim == 0 else dt[:split]
        right_dt = dt if dt.ndim == 0 else dt[split:]
        left, state = streaming_memory(drive[:, :split], state, rates, weights, left_dt)
        right, state = streaming_memory(drive[:, split:], state, rates, weights, right_dt)
        return torch.cat((left, right), dim=1), state

    candidate_inputs = tuple(value.clone().requires_grad_(gradients) for value in values)
    oracle_inputs = tuple(value.clone().requires_grad_(gradients) for value in values)
    actual, expected = candidate(*candidate_inputs), oracle(*oracle_inputs)
    checked = {name: comparison(a, b, "value")
               for name, a, b in zip(("output", "final_state"), actual, expected)}
    if gradients:
        cotangents = [torch.rand(x.shape, dtype=F64, generator=GENERATOR) * 2 - 1 for x in actual]
        left = torch.autograd.grad(sum((x * c).sum() for x, c in zip(actual, cotangents)), candidate_inputs)
        right = torch.autograd.grad(sum((x * c).sum() for x, c in zip(expected, cotangents)), oracle_inputs)
        checked["gradients"] = {name: comparison(a, b, "gradient") for name, a, b in zip(
            ("drive", "initial", "rates", "weights", "dt"), left, right)}
    for original, used in zip(values, candidate_inputs):
        if not torch.equal(original, used.detach()):
            raise AssertionError("candidate mutated an input")
    return checked


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(1)
    started = time.monotonic()
    sources = {path.name: digest(path) for path in Path(__file__).parent.glob("*.py")}
    (args.output / "sources").mkdir()
    for path in Path(__file__).parent.glob("*.py"):
        (args.output / "sources" / path.name).write_bytes(path.read_bytes())
    result = {"schema": "hepta.streaming-theta.qualification.v1", "python": platform.python_version(),
              "torch": torch.__version__, "device": "cpu", "seed": 20261230,
              "upstream_sha256": digest(UPSTREAM), "sources": sources,
              "tolerances_atol_rtol": TOLERANCES, "checks": []}

    def record(name, action):
        entry = {"name": name}
        try:
            entry.update(passed=True, details=action())
        except Exception as exc:
            entry.update(passed=False, error=str(exc), traceback=traceback.format_exc())
        result["checks"].append(entry)
        (args.output / "RESULT.partial.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")

    upstream = load_upstream()
    def legacy(drive, initial, rates, weights, dt):
        holder = SimpleNamespace(rates=rates, weights=weights, dt=dt)
        return upstream.IntegratedHX.memory(holder, drive, initial)

    for length in (1, 2, 7, 31, 127):
        for dt in (1e-6, .125, 2.75):
            values = (*sample(2, length, 3, 5)[:4], torch.tensor(dt, dtype=F64))
            record(f"legacy_values_and_all_gradients_T{length}_dt{dt}",
                   lambda v=values: compare_case(legacy, v))
    for length in (1, 7, 31):
        values = sample(2, length, 3, 5, irregular=True)
        record(f"nonuniform_matrix_and_all_gradients_T{length}",
               lambda v=values: compare_case(expanded_matrix, v))
    for irregular in (False, True):
        values = sample(2, 31, 3, 5, irregular=irregular)
        oracle = expanded_matrix if irregular else legacy
        for split in (1, 7, 30):
            record(f"chunk_gradients_irregular{irregular}_split{split}",
                   lambda v=values, o=oracle, s=split: compare_case(o, v, split=s))
        small = tuple(x.clone().requires_grad_(True) for x in sample(1, 3, 2, 3, irregular))
        record(f"independent_finite_difference_gradcheck_irregular{irregular}", lambda v=small: {
            "passed": torch.autograd.gradcheck(streaming_memory, v, eps=1e-6, atol=5e-7, rtol=5e-5)})

    bank = upstream.load_source("memory").from_tolerance(1e-5)
    result["theta_bank_modes"] = bank.size
    for length in (1, 32, 129):
        for dt in (1e-6, .125, 10.):
            values = sample(2, length, 3, bank.size)
            values = (*values[:2], torch.tensor(bank.rates.copy()),
                      torch.tensor(bank.weights.copy()), torch.tensor(dt, dtype=F64))
            record(f"actual_theta_bank_T{length}_dt{dt}", lambda v=values: compare_case(legacy, v, gradients=False))
            if length > 1:
                record(f"actual_theta_bank_chunk_T{length}_dt{dt}",
                       lambda v=values: compare_case(legacy, v, gradients=False, split=length // 2))

    def rejection(index, replacement):
        values = list(sample(1, 3, 2, 3))
        values[index] = replacement
        try:
            streaming_memory(*values)
        except (ValueError, TypeError):
            return {"rejected": True}
        raise AssertionError("invalid input accepted")

    for name, index, replacement in (
        ("zero_rate", 2, torch.zeros(3, dtype=F64)), ("negative_dt", 4, -1.),
        ("bool_dt", 4, True), ("nonfinite_dt", 4, float("nan")),
        ("wrong_initial_shape", 1, torch.zeros(1, 2, 2, dtype=F64)),
        ("wrong_dt_length", 4, torch.ones(2, dtype=F64)),
        ("empty_drive", 0, torch.empty(1, 0, 2, dtype=F64)),
        ("nonfinite_drive", 0, torch.full((1, 3, 2), float("inf"), dtype=F64)),
    ):
        record("reject_" + name, lambda i=index, r=replacement: rejection(i, r))

    result["source_bytes_unchanged"] = sources == {
        path.name: digest(path) for path in Path(__file__).parent.glob("*.py")}
    result["upstream_bytes_unchanged"] = digest(UPSTREAM) == UPSTREAM_SHA256
    result["wall_seconds_including_oracles_and_gradients"] = time.monotonic() - started
    result["passed"] = all(c["passed"] for c in result["checks"]) and result["source_bytes_unchanged"] and result["upstream_bytes_unchanged"]
    (args.output / "RESULT.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"passed": result["passed"], "checks": len(result["checks"]),
                      "failures": [c["name"] for c in result["checks"] if not c["passed"]]}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
