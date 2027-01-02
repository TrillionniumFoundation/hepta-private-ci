"""Finite, deterministic checks against rational closed-form and integer oracles."""

import argparse
from dataclasses import asdict, replace
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform
import random
import time

import credit_identity_tests
import temporal_v2_credit as tc


def encode(value):
    if isinstance(value, Fraction):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {k: encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(v) for v in value]
    return value


def label(value):
    return hashlib.sha256(str(value).encode()).hexdigest()


def make_run(drives, gaps, tau, tag):
    config = tc.TraceConfig(label("model"), label("normalization"), 1, len(drives[0]), tau)
    binding = tc.RunBinding(*(label((tag, key)) for key in
                            ("header", "scope", "objective", "body", "runtime", "clock", "run")),
                            writer_epoch=1)
    ticks, now = [], 1
    for index, drive in enumerate(drives):
        if index:
            now += gaps[index - 1]
        ticks.append(tc.Tick(index + 1, now, label((tag, index)), label("ndu"),
                             tuple(drive), (0,) * config.width))
    return tc.FrozenRun(config, binding, tuple(ticks))


def closed_form(run, tau, sequence):
    """Independent full-history product formula, not the eligibility recurrence."""
    ticks = run.ticks[:sequence]
    pairs = [(Fraction(tau, tau + b.monotonic_micros - a.monotonic_micros),
              Fraction(b.monotonic_micros - a.monotonic_micros,
                       (tau + b.monotonic_micros - a.monotonic_micros) ** 2))
             for a, b in zip(ticks, ticks[1:])]
    weights, derivatives = [], []
    for j in range(sequence):
        if j == 0:
            weight, log_derivative = Fraction(1), Fraction(0)
        else:
            a, da = pairs[j - 1]
            weight, log_derivative = 1 - a, -da / (1 - a)
        for a, da in pairs[j:]:
            weight *= a
            log_derivative += da / a
        weights.append(weight)
        derivatives.append(weight * log_derivative)
    output = tuple(sum(w * t.drive_q24[k] for w, t in zip(weights, ticks))
                   for k in range(run.config.width))
    derivative = tuple(sum(w * t.drive_q24[k] for w, t in zip(derivatives, ticks))
                       for k in range(run.config.width))
    return output, derivative


def verify(args, result):
    counts = result["checks"] = {}

    def check(condition, category):
        counts[category] = counts.get(category, 0) + 1
        if not condition:
            raise AssertionError(category)

    def refuses(call):
        try:
            call()
        except ValueError:
            check(True, "binding_and_input_refusals")
        else:
            check(False, "binding_and_input_refusals")

    here = Path(__file__).resolve().parent
    pins = json.loads((here / "SOURCE_BINDING.json").read_text())
    result["source_base"] = pins["commit"]
    result["source_files"] = pins["sources"]
    for pin in pins["sources"]:
        path = ((Path(args.source_snapshot) / Path(pin["path"]).name)
                if args.source_snapshot else (Path(args.repository_root) / pin["path"]))
        content = path.read_bytes()
        check(hashlib.sha256(content).hexdigest() == pin["sha256"], "original_source_sha256")
        check(hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()
              == pin["git_blob"], "original_source_git_blob")

    rng = random.Random(20270101)
    limits = [-tc.H * tc.F, -1, 0, 1, tc.H * tc.F]
    arithmetic = [(old, drive, tau, dt) for old in limits for drive in limits
                  for tau in (1, 2, 7, tc.MAX_TAU)
                  for dt in (1, 2, 31, tc.U64_MAX - 1)]
    arithmetic += [(rng.randint(-tc.H * tc.F, tc.H * tc.F),
                    rng.randint(-tc.H, tc.H) * tc.F,
                    rng.randint(1, tc.MAX_TAU), rng.randint(1, tc.U64_MAX - 1))
                   for _ in range(512)]
    for old, drive, tau, dt in arithmetic:
        # Fraction/int performs complete rational truncation, independently of
        # the safe quotient/remainder/correction algorithm under test.
        expected = int(Fraction(tau * old + dt * drive, tau + dt))
        check(tc.integrate_q61(old, drive, tau, dt) == expected, "integer_transition_oracle")

    comparisons = []
    result["synthetic_panel"] = []
    for case in range(16):
        width = (1, 3, 7)[case % 3]
        tau = (1, 7, 1000, 1_000_000, tc.MAX_TAU)[case % 5]
        drives = [[rng.randint(-tc.H, tc.H) for _ in range(width)] for _ in range(8)]
        gaps = [rng.choice((1, 2, 17, 1000, 1_000_000_000)) for _ in range(7)]
        run = make_run(drives, gaps, tau, case)
        result["synthetic_panel"].append(asdict(run))
        points = tc.replay(run)
        for point in points:
            values, derivative = closed_form(run, tau, point.sequence)
            check(point.shadow_q24 == values, "closed_form_shadow")
            check(point.tangent_q24_per_micro == derivative, "closed_form_tangent")
            for actual, shadow in zip(point.state_q61, values):
                check(abs(Fraction(actual, tc.F) - shadow) <= point.state_error_bound_q24,
                      "q61_error_enclosure")
            check(point.state_error_bound_q24 <= Fraction(tau + 1, tc.F), "global_error_bound")

        lower, upper = max(1, tau // 2), min(tc.MAX_TAU, tau * 2 + 1)
        bound = tc.curvature_bounds(run, lower, upper, len(points))
        for probe in sorted({lower, upper, (lower + upper) // 2, tau}):
            for derivative, radius in zip(tc.replay(run, probe)[-1].second_q24_per_micro2, bound):
                check(abs(derivative) <= radius, "interval_curvature_samples")

        h = Fraction(1, 16)
        if tau == 1:
            left, right, lo, hi = Fraction(tau), tau + h, tau, tau + 1
        elif tau == tc.MAX_TAU:
            left, right, lo, hi = tau - h, Fraction(tau), tau - 1, tau
        else:
            left, right, lo, hi = tau - h, tau + h, tau - 1, tau + 1
        left_y = closed_form(run, left, len(points))[0]
        right_y = closed_form(run, right, len(points))[0]
        finite_difference = tuple((b - a) / (right - left) for a, b in zip(left_y, right_y))
        for estimate, exact, radius in zip(finite_difference, points[-1].tangent_q24_per_micro,
                                          tc.curvature_bounds(run, lo, hi, len(points))):
            check(abs(estimate - exact) <= h * radius / 2, "independent_finite_difference")

        credit = tc.action_credit(run, len(points))
        feedback = tc.Feedback(credit.subject_digest(), credit.monotonic_micros + 5, 5,
                               tuple(rng.randint(-tc.H, tc.H) for _ in range(width)))
        for candidate in sorted({1, max(1, tau - 1), min(tc.MAX_TAU, tau + 1),
                                 max(1, tau // 2), min(tc.MAX_TAU, tau * 2), tc.MAX_TAU}):
            compared = tc.compare_tau_edit(run, credit, feedback, candidate)
            check(all(abs(a - p) <= b for a, p, b in
                      zip(compared["actual_response_q24"], compared["shadow_response_hint_q24"],
                          compared["response_error_bound_q24"])), "finite_edit_response_enclosure")
            for candidate_point in tc.replay(run, candidate):
                exact, _ = closed_form(run, candidate, candidate_point.sequence)
                check(all(abs(q - y) <= candidate_point.state_error_bound_q24 + 1
                          for q, y in zip(candidate_point.output_q24, exact)),
                      "candidate_output_enclosure")
            comparisons.append({"case": case, **compared})
    result["edit_comparisons"] = comparisons

    run = make_run([[0], [tc.Q], [-tc.Q]], [1, 100], 100, "binding")
    credit = tc.action_credit(run, 2)
    feedback = tc.Feedback(credit.subject_digest(), credit.monotonic_micros + 3, 3, (tc.Q // 2,))
    prefix = replace(run, ticks=run.ticks[:2])
    check(tc.action_credit(prefix, 2) == credit, "future_append_does_not_change_old_credit")
    check(tc.compare_tau_edit(run, credit, feedback, 1) ==
          tc.compare_tau_edit(prefix, credit, feedback, 1), "future_append_does_not_change_old_edit")
    for modified in (
        replace(run, config=replace(run.config, generation=2)),
        replace(run, config=replace(run.config, model_digest=label("different model"))),
        replace(run, binding=replace(run.binding, clock_epoch_digest=label("different clock"))),
        replace(run, binding=replace(run.binding, objective_digest=label("different objective"))),
        replace(run, binding=replace(run.binding, writer_epoch=2)),
        replace(run, ticks=(replace(run.ticks[0], drive_q24=(1,)),) + run.ticks[1:]),
    ):
        refuses(lambda modified=modified: tc.compare_tau_edit(modified, credit, feedback, 1))
    refuses(lambda: tc.compare_tau_edit(run, replace(credit, output_q24=(0,)), feedback, 1))
    refuses(lambda: tc.compare_tau_edit(run, credit, replace(feedback, action_subject_digest=label("other")), 1))
    refuses(lambda: tc.compare_tau_edit(run, credit, replace(feedback, available_monotonic_micros=1), 1))
    refuses(lambda: tc.compare_tau_edit(run, credit, replace(feedback, max_delay_micros=2), 1))
    refuses(lambda: tc.compare_tau_edit(run, credit, feedback, 0))
    refuses(lambda: tc.replay(replace(run, config=replace(run.config, generation=0))))
    refuses(lambda: tc.replay(replace(run, ticks=(replace(run.ticks[0], drive_q24=(True,)),) + run.ticks[1:])))
    refuses(lambda: tc.replay(replace(run, ticks=(run.ticks[0], replace(run.ticks[1], sequence=3)))))

    extreme = make_run([[-tc.H], [tc.H]], [tc.U64_MAX - 1], tc.MAX_TAU, "extreme")
    check(tc.replay(extreme)[-1].state_q61[0] == int(Fraction(
        -tc.MAX_TAU * tc.H * tc.F + (tc.U64_MAX - 1) * tc.H * tc.F,
        tc.MAX_TAU + tc.U64_MAX - 1)), "maximum_clock_gap")

    plateau = make_run([[0], [1]], [1], 1000, "plateau")
    c = tc.action_credit(plateau, 2)
    f = tc.Feedback(c.subject_digest(), c.monotonic_micros, 0, (1,))
    p = tc.compare_tau_edit(plateau, c, f, 999)
    check(c.tangent_q24_per_micro != (0,) and p["actual_response_q24"] == (0,)
          and not p["improves_observed_squared_error"], "nonzero_tangent_zero_quantized_edit")
    result["quantization_plateau"] = p

    improved = tc.compare_tau_edit(run, credit, feedback, 1)
    worsened = tc.compare_tau_edit(run, credit, feedback, 1000)
    check(improved["improves_observed_squared_error"], "improving_observed_edit")
    check(worsened["observed_loss_reduction"] < 0, "worsening_observed_edit_retained")
    check(improved["observed_loss_reduction"] < 1, "added_cost_counterexample")
    result["explicit_examples"] = {"improved": improved, "worsened": worsened,
                                   "added_action_cost": 1,
                                   "net_reduction_with_cost": improved["observed_loss_reduction"] - 1}
    result["identity_regression"] = credit_identity_tests.verify_identity(check)


def main():
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--source-snapshot")
    source.add_argument("--repository-root")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    if output.exists():
        raise SystemExit("Refusing to overwrite an execution record")
    start = time.perf_counter()
    result = {"schema": "hepta.research.temporal-v2.credit-verification.v1",
              "python": platform.python_version(), "status": "running",
              "new_real_owner_adoptions": 0, "real_future_task_utility": None}
    try:
        verify(args, result)
        result["status"] = "passed"
    except Exception as exc:
        result["status"] = "failed"
        result["exception"] = repr(exc)
    result["elapsed_seconds"] = time.perf_counter() - start
    result["code_sha256"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                             for p in (Path(__file__), Path(tc.__file__),
                                       Path(credit_identity_tests.__file__))}
    output.write_text(json.dumps(encode(result), indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: result[key] for key in ("status", "elapsed_seconds", "checks")}, sort_keys=True))
    if result["status"] != "passed":
        print(result["exception"])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
