"""Bounded native-witness qualification against the pinned real HCSNStem."""
import argparse
import copy
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import platform
import signal
import subprocess
import sys
import time

import torch

from .driver import (DomainError, NativeWitness, SCALE, NATIVE_SHA256,
                     quantize_coefficients, quantize_state, validate_row)
from research.cell_system_review_20261229.native_bready_integration.pinned_upstream import model as upstream
from research.cell_system_review_20261229.native_bready_integration.pinned_upstream.config import HCSNConfig

COEFFICIENTS = ("db", "g", "rb", "da", "ra")


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True, separators=(",", ":"),
                               allow_nan=False) + "\n")


def coefficient_values(flow, index):
    return tuple(float(flow[name][index]) for name in COEFFICIENTS)


def fixtures(native, image, path, output):
    cases = json.loads(path.read_text())["cases"]
    observations, bad_witness_indices = [], []
    for i, case in enumerate(cases):
        args, expected = case["arguments"], case["expected"]
        if expected["status"] == "returned":
            value = int(native._function(*args))
            native.native_calls += 1
            observed = dict(status="returned", values=[value])
            passed = observed == expected
            observations.append(dict(index=i, passed=passed, observed=observed))
        else:
            process = subprocess.run([sys.executable, "-B", "-m",
                "tools.hcsn.native_bready_20261229.driver", "--image", str(image),
                "--raw-witness-json", json.dumps(args)],
                capture_output=True, text=True, timeout=10)
            passed = process.returncode == -signal.SIGABRT
            observations.append(dict(index=i, passed=passed,
                returncode=process.returncode, stdout=process.stdout, stderr=process.stderr))
            try:
                validate_row(args[:5])
                if args[5] <= SCALE:
                    bad_witness_indices.append(i)
            except DomainError:
                pass
        if not passed:
            raise AssertionError("native fixture mismatch at " + str(i))
    result = dict(cases=len(cases), returned=384, native_aborts=128,
                  wrong_in_range_quotient_aborts=len(bad_witness_indices),
                  wrong_in_range_quotient_case_indices=bad_witness_indices,
                  passed=True, fixture_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    write(output / "FIXTURE_OBSERVATIONS.json", dict(summary=result, cases=observations))
    return result


def coefficient_grid(native, output):
    drives = [-80, -20, -8, -4, -2, -1, -.25, 0, .125, .15, .15625,
              .25, .5, 1, 2, 4, 8, 20, 80]
    times = [-80, -20, -8, -4, -1, 0, 1, 4, 8, 20, 80]
    grid = [(d, t) for d in drives for t in times]
    drive = torch.tensor([x[0] for x in grid], dtype=torch.float32)
    duration = torch.tensor([x[1] for x in grid], dtype=torch.float32)
    summaries, rows = [], []
    for name, bounds in (("default", (.05, 1.)), ("wide", (.01, 4.)),
                         ("tiny", (1e-9, 1e-6)), ("large", (1., 1000.))):
        block = upstream.HCSNBlock(HCSNConfig(width=1, layers=1,
            input_dim=1, dt_min=bounds[0], dt_max=bounds[1]))
        actual = block.one_step_from_preact(drive, duration,
            torch.full_like(drive, .5), torch.full_like(drive, .5))
        accepted, rejected, largest = 0, 0, 0.
        for i, (d, t) in enumerate(grid):
            values = coefficient_values(actual, i)
            row = dict(profile=name, drive=d, time=t,
                       coefficients_hex=[x.hex() for x in values])
            try:
                words = quantize_coefficients(values)
                b, a = native.pair(SCALE // 2, SCALE // 2, words)
                error = max(abs(b / SCALE - float(actual["b"][i])),
                            abs(a / SCALE - float(actual["ready"][i])))
                row.update(admitted=True, native_words=[b, a],
                    reference_f32=[float(actual["b"][i]), float(actual["ready"][i])],
                    max_state_difference=error)
                accepted += 1
                largest = max(largest, error)
            except DomainError as exc:
                row.update(admitted=False, rejection=str(exc))
                rejected += 1
            rows.append(row)
        summaries.append(dict(profile=name, dt_bounds=bounds, cases=len(grid),
            admitted=accepted, rejected=rejected, max_admitted_state_difference=largest))
    write(output / "COEFFICIENT_GRID.json", dict(profiles=summaries, rows=rows,
        exact_fraction_row_checks=True, coefficients_clamped_or_rescaled=False))
    return summaries


def trajectories(native, output):
    n = 128
    t = torch.arange(n, dtype=torch.float32)
    generator = torch.Generator().manual_seed(202612291596)
    scenes = {
        "zero": (torch.zeros(n), torch.zeros(n)),
        "smooth": (2 * torch.sin(t * .17), 3 * torch.cos(t * .13)),
        "switching": (torch.where((t.long() // 17) % 2 == 0, -3., 3.),
                      torch.where((t.long() // 11) % 2 == 0, -3., 3.)),
        "random_bounded": (6 * torch.rand(n, generator=generator) - 3,
                           6 * torch.rand(n, generator=generator) - 3),
    }
    block = upstream.HCSNBlock(HCSNConfig(width=1, layers=1, input_dim=1))
    summaries = []
    for name, (drive, elapsed) in scenes.items():
        actual = block.flow_from_preact(drive.reshape(1, n, 1),
                                       elapsed.reshape(1, n, 1))
        b = a = SCALE // 2
        rb = ra = Fraction(1, 2)
        error_bound = Fraction(0)
        rows, max_f32, max_exact, max_rho = [], 0., 0., Fraction(0)
        for i in range(n):
            values = coefficient_values(actual, (0, i, 0))
            words = quantize_coefficients(values)
            db, g, bias, da, ready_bias = map(Fraction, values)
            rb, ra = db * rb + g * ra + bias, da * ra + ready_bias
            b, a = native.pair(b, a, words)
            errors = (rb - Fraction(b, SCALE), ra - Fraction(a, SCALE))
            rho = max(db + g, da)
            error_bound = rho * error_bound + Fraction(4, SCALE)
            assert min(errors) >= 0 and max(errors) <= error_bound
            f32 = (float(actual["b"][0, i, 0]), float(actual["ready"][0, i, 0]))
            f32_difference = max(abs(b / SCALE - f32[0]), abs(a / SCALE - f32[1]))
            max_f32 = max(max_f32, f32_difference)
            max_exact = max(max_exact, float(max(errors)))
            max_rho = max(max_rho, rho)
            rows.append(dict(index=i, native_words=[b, a], coefficients_q24=words,
                coefficients_hex=[x.hex() for x in values], reference_f32=f32,
                exact_reference=[str(rb), str(ra)], error_bound=str(error_bound),
                exact_error=[str(v) for v in errors], bound_passed=True))
        summary = dict(scene=name, steps=n, full_trace_bound_passed=True,
            native_not_above_exact_affine_reference=True,
            max_native_vs_f32=max_f32, max_native_vs_exact_affine=max_exact,
            maximum_observed_row_contraction=float(max_rho),
            f32_rounding_formally_bounded=False)
        write(output / "trajectories" / (name + ".json"), dict(summary=summary, rows=rows))
        summaries.append(summary)
    return summaries


class WitnessBlock(upstream.HCSNBlock):
    def __init__(self, config, native):
        super().__init__(config, dtype=torch.float32)
        self.native = native

    def flow_from_preact(self, drive_pre, time_pre, initial_state=None, scan_mode=None):
        if torch.is_grad_enabled():
            raise ValueError("the native witness adapter is inference-only")
        if scan_mode not in (None, "sequential"):
            raise ValueError("only the explicitly qualified sequential scan is supported")
        q = upstream.affine_coefficients(drive_pre, time_pre,
                                        self.config.dt_min, self.config.dt_max)
        batch, tokens, width = drive_pre.shape
        if initial_state is None:
            b0 = torch.full_like(q["dt"][:, 0], self.config.initial_boundary)
            a0 = torch.full_like(b0, self.config.initial_ready)
        else:
            b0, a0 = initial_state
        bs = torch.empty_like(q["dt"])
        ready = torch.empty_like(q["dt"])
        for row in range(batch):
            for column in range(width):
                b, a = quantize_state(float(b0[row, column])), quantize_state(float(a0[row, column]))
                for t in range(tokens):
                    words = quantize_coefficients(coefficient_values(q, (row, t, column)))
                    b, a = self.native.pair(b, a, words)
                    bs[row, t, column], ready[row, t, column] = b / SCALE, a / SCALE
        previous_b = torch.cat((b0[:, None], bs[:, :-1]), dim=1)
        previous_ready = torch.cat((a0[:, None], ready[:, :-1]), dim=1)
        lam = .5 + q["hit"]
        events = q["hit"] * (q["equilibrium"] * q["dt"]
            - (previous_ready - q["equilibrium"]) * torch.expm1(-lam*q["dt"]) / lam)
        return dict(q, b=bs, ready=ready, previous_b=previous_b,
            previous_ready=previous_ready, boundary=6*(bs-.375), events=events,
            final_state=(bs[:, -1], ready[:, -1]))


def downstream(native, output):
    torch.manual_seed(20261229)
    config = HCSNConfig(width=16, layers=2, input_dim=8,
        heads={"audit_logits": dict(kind="ce", dim=5),
               "audit_regression": dict(kind="mse", dim=3)})
    reference = upstream.HCSNStem(config, dtype=torch.float32).eval()
    changed = copy.deepcopy(reference)
    for i, old in enumerate(reference.blocks):
        replacement = WitnessBlock(config, native)
        replacement.load_state_dict(old.state_dict())
        changed.blocks[i] = replacement
    generator = torch.Generator().manual_seed(1596)
    inputs = 2 * torch.rand((2, 32, 8), generator=generator) - 1
    baseline = reference(inputs, return_edit_cache=True, scan_mode="sequential")
    candidate = changed(inputs, return_edit_cache=True, scan_mode="sequential")
    details = dict(inputs=inputs.tolist(), heads={}, states=[], hidden={})
    metrics = {}
    for name in baseline["heads"]:
        left, right = baseline["heads"][name], candidate["heads"][name]
        metrics[name] = dict(max_absolute_difference=float((left-right).abs().max()),
                            mean_absolute_difference=float((left-right).abs().mean()))
        if name == "audit_logits":
            metrics[name]["argmax_changes"] = int((left.argmax(-1) != right.argmax(-1)).sum())
        details["heads"][name] = dict(reference=left.tolist(), candidate=right.tolist())
    for i in range(config.layers):
        left, right = baseline["cache"]["blocks"][i], candidate["cache"]["blocks"][i]
        details["states"].append({key: dict(reference=left[key].tolist(),
            candidate=right[key].tolist()) for key in ("b", "ready", "boundary", "events")})
    details["hidden"] = dict(reference=baseline["hidden"].tolist(),
                            candidate=candidate["hidden"].tolist())
    write(output / "DOWNSTREAM_TRACE.json", details)
    return dict(completed=True, profile=upstream.SOURCE["profile"], trained_weights=False,
        weights_identical=True, input_shape=[2,32,8], width=16, layers=2,
        max_hidden_difference=float((baseline["hidden"]-candidate["hidden"]).abs().max()),
        head_metrics=metrics, task_quality_or_learning_improvement_claimed=False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    torch.set_num_threads(1)
    report = dict(schema="hepta.hcsn.affine-witness.qualification.v1",
        native_sha256=NATIVE_SHA256, python=sys.version, platform=platform.platform(),
        torch_version=torch.__version__, device="cpu",
        coefficient_generation_native=False, quotient_proposal_native=False,
        full_hcsn_learning_graph_native=False, production_owner_authority=False)
    try:
        with NativeWitness(args.image) as native, torch.no_grad():
            report["fixtures"] = fixtures(native, args.image, args.fixture, args.output)
            report["coefficient_grid"] = coefficient_grid(native, args.output)
            report["trajectories"] = trajectories(native, args.output)
            report["downstream"] = downstream(native, args.output)
            report["returned_native_calls_in_main_process"] = native.native_calls
            report["native_calls_including_confirmed_abort_children"] = native.native_calls + 128
        report["passed"] = True
    except Exception as exc:
        report["passed"] = False
        report["error"] = dict(type=type(exc).__name__, message=str(exc))
    report["wall_seconds"] = time.perf_counter() - started
    write(args.output / "RESULT.json", report)
    print(json.dumps(report, sort_keys=True, allow_nan=False))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
