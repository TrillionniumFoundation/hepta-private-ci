#!/usr/bin/env python3
"""New finite exact checks for fading recall and endogenous memory gates.

Standard library only. Does not import check_bounds, train a model, call HIA,
or access a network. All probabilities below enumerate a declared finite
space; they are not estimates from Hepta task data.
"""

import argparse
from fractions import Fraction as Q
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import platform
import time
import traceback


def require(value, message):
    if not value:
        raise AssertionError(message)


def encoded(value):
    if isinstance(value, Q):
        return [value.numerator, value.denominator]
    if isinstance(value, dict):
        return {key: encoded(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [encoded(item) for item in value]
    return value


def clip(value, lower, upper):
    return max(lower, min(upper, value))


def nearest(value, spacing):
    shifted = value / spacing + Q(1, 2)
    return spacing * (shifted.numerator // shifted.denominator)


def winner(scores):
    # Insertion order is the frozen tie rule.
    return max(scores, key=scores.__getitem__)


def gap(scores, chosen):
    return scores[chosen] - max(value for name, value in scores.items() if name != chosen)


def check_forgetting(trace):
    thresholds, count = [], 0
    for rho, gain, decoder in itertools.product(
        [Q(0), Q(1, 2), Q(3, 4), Q(7, 8)],
        [Q(1, 2), Q(1), Q(2)],
        [Q(1)],
    ):
        a = Q(1)
        plus, minus = gain * a, -gain * a
        initial_distance = plus - minus
        for delay in range(25):
            outputs = [clip(decoder * plus, -a, a), clip(decoder * minus, -a, a)]
            actual = max(abs(outputs[0] - a), abs(outputs[1] + a))
            lower = max(Q(0), a - decoder * initial_distance * rho**delay / 2)
            require(actual == lower, "fixed clipped decoder must attain recall lower bound")
            require(plus - minus == initial_distance * rho**delay, "actual fading pair")
            trace.append(dict(kind="recall-tightness", rho=rho, encoder=gain,
                              decoder=decoder, delay=delay, states=[plus, minus],
                              outputs=outputs, actual_error=actual, lower_bound=lower))
            plus, minus = rho * plus, rho * minus
            count += 1
        for epsilon in [Q(0), Q(1, 4), Q(1, 2)]:
            delay = 0
            while decoder * initial_distance * rho**delay >= 2 * (a - epsilon):
                delay += 1
                require(delay < 1024, "bounded exact threshold search")
            actual = a - min(a, decoder * gain * rho**delay * a)
            require(actual > epsilon, "strict first impossible delay")
            if delay:
                previous = a - min(a, decoder * gain * rho ** (delay - 1) * a)
                require(previous <= epsilon, "threshold predecessor must remain possible")
            thresholds.append(dict(rho=rho, encoder=gain, epsilon=epsilon,
                                   first_impossible_delay=delay, actual_error=actual))

    # Actual cue-window state, not just evaluating a displayed closed formula.
    window = []
    for rho in [Q(0), Q(1, 2), Q(3, 4)]:
        a, beta, incoming = Q(1), Q(3, 4), Q(2)
        weights = [Q(1), Q(2), Q(1)]
        plus = minus = Q(0)
        for weight in weights:
            plus = rho * plus + beta * incoming * weight * a
            minus = rho * minus - beta * incoming * weight * a
        bound = 2 * a * beta * incoming * sum(
            rho ** (len(weights) - 1 - j) * weight
            for j, weight in enumerate(weights)
        )
        require(plus - minus == bound, "finite cue-window encoding bound is tight")
        window.append(dict(rho=rho, cue_window=weights, states=[plus, minus],
                           encoding_distance=bound))
    trace.extend(dict(kind="cue-window", **row) for row in window)
    trace.extend(dict(kind="recall-threshold", **row) for row in thresholds)
    require(Q(1) - 2 * Q(3, 4)**3 == Q(5, 32), "documented delay three")
    require(Q(1) - 2 * Q(3, 4)**4 == Q(47, 128), "documented delay four")
    return dict(tight_pairs=count, exact_thresholds=len(thresholds), cue_windows=len(window))


def check_quantization_and_noise(trace):
    h = Q(1, 8)
    for k in range(1, 17):
        distance = h / 2 ** (k + 2)
        low, high = h / 2 - distance, h / 2 + distance
        values = [nearest(low, h), nearest(high, h)]
        require(0 < high - low < h and values == [0, h], "near values straddle a cell boundary")
        trace.append(dict(kind="quantizer-boundary", distance=high - low,
                          states=[low, high], quantized=values))
    plus, minus, rho = 3 * h / 4, h / 4, Q(1, 2)
    for step in range(65):
        require(nearest(plus, h) == h and nearest(minus, h) == 0,
                "contracting pair need not enter the same quantization cell")
        trace.append(dict(kind="quantized-observation-only", step=step,
                          states=[plus, minus], distance=plus - minus,
                          quantized=[nearest(plus, h), nearest(minus, h)]))
        plus = rho * plus + (1 - rho) * h / 2
        minus = rho * minus + (1 - rho) * h / 2
    plus, minus, rho = h, -h, Q(3, 4)
    for step in range(1, 33):
        old = [plus, minus]
        plus, minus = nearest(rho * plus, h), nearest(rho * minus, h)
        residual = [plus - rho * old[0], minus - rho * old[1]]
        require([plus, minus] == [h, -h], "quantized map has two persistent fixed points")
        require(residual == [h / 4, -h / 4], "two-sided residual difference cannot be omitted")
        require(plus - minus == rho * (old[0] - old[1]) + h / 2, "residual pair bound tight")
        trace.append(dict(kind="recurrently-quantized-fixed-points", step=step,
                          states=[plus, minus], residual=residual))

    # A sign decoder preserves a noiseless finite-time bit, but its required
    # gain on the shrinking two-point set grows without a uniform bound.
    for delay in range(17):
        z = Q(1, 2)**delay
        outputs = [Q(1) if value > 0 else Q(-1) for value in [z, -z]]
        require(outputs == [1, -1], "non-Lipschitz sign exception")
        trace.append(dict(kind="sign-decoder-exception", delay=delay, state_magnitude=z,
                          pair_lipschitz_lower=1 / z, outputs=outputs))
    observation_noise, rho = Q(1, 16), Q(1, 2)
    plus, minus, delay = Q(1), Q(-1), 0
    while plus - minus > 2 * observation_noise:
        plus, minus, delay = rho * plus, rho * minus, delay + 1
    midpoint = (plus + minus) / 2
    require(delay == 4 and abs(midpoint - plus) <= observation_noise
            and abs(midpoint - minus) <= observation_noise, "observation balls meet at exact threshold")
    # All enumerated outputs have worst cue error >= a at this common observation.
    for result in [Q(k, 4) for k in range(-8, 9)]:
        require(max(abs(result - 1), abs(result + 1)) >= 1, "common observation cannot resolve both cues")
    trace.append(dict(kind="bounded-noise-collision", delay=delay, states=[plus, minus],
                      common_observation=midpoint, allowed_noise=observation_noise))
    return dict(boundary_pairs=16, observation_only_steps=65, quantized_fixed_steps=32,
                sign_exception_steps=17, noise_collision_delay=delay)


def check_pointwise_margins(trace):
    names, delta = ["hold", "write", "reset"], Q(1, 8)
    certified, uncertain, disagreements = 0, 0, 0
    for values in itertools.product([Q(k, 4) for k in range(-2, 3)], repeat=3):
        scores = dict(zip(names, values, strict=True))
        selected = winner(scores)
        margin = gap(scores, selected)
        for errors in itertools.product([-delta, Q(0), delta], repeat=3):
            perturbed = dict(zip(names, [a + b for a, b in zip(values, errors, strict=True)], strict=True))
            changed = winner(perturbed) != selected
            if margin > 2 * delta:
                certified += 1
                require(not changed, "strict margin certificate must preserve the operation")
            else:
                uncertain += 1
                disagreements += int(changed)
    scores = dict(hold=Q(0), write=2 * delta)
    changed = dict(hold=delta, write=delta)
    require(winner(scores) == "write" and winner(changed) == "hold", "margin equality can flip under fixed ties")
    trace.append(dict(kind="margin-equality-counterexample", scores=scores,
                      perturbed=changed, error_budget=delta, top_two_gap=2 * delta))
    require(delta > 0 and not (delta - delta > 0), "threshold equality has a separate one-error boundary")
    trace.append(dict(kind="threshold-equality-counterexample", score=delta,
                      perturbed=Q(0), threshold=Q(0), error_budget=delta))
    require(certified + uncertain == 3375 and disagreements > 0, "exhaustive margin case accounting")
    return dict(enumerated_perturbations=certified + uncertain, certified=certified,
                uncertified=uncertain, actual_disagreements=disagreements)


def gate_scores(x, memory, drive, present, write_bias, reset_bias):
    contribution = x / 8 + memory / 16 + drive / 16
    scores = dict(hold=Q(0))
    if not present:
        scores["write"] = write_bias + contribution
    scores["reset"] = reset_bias + contribution
    return scores


def memory_step(memory, present, epoch, operation, cue):
    if operation == "write":
        require(not present, "write-once memory precondition")
        return cue, True, epoch
    if operation == "reset":
        return Q(0), False, epoch + 1
    return memory, present, epoch


def check_stopped_coupling(trace):
    results = []
    for stop_at in [None, 10]:
        x, xh, m, mh = Q(0), Q(1, 16), Q(0), Q(0)
        present = present_h = False
        epoch = epoch_h = 1
        xb, mb = Q(1, 16), Q(0)
        rho, cm, cu, ue, residual, write_error = Q(3, 4), Q(1, 8), Q(1, 8), Q(1, 64), Q(1, 128), Q(1, 32)
        first_stop, agreed, operations = None, 0, []
        for step in range(24):
            require((present, epoch) == (present_h, epoch_h), "discrete metadata must agree before certificate")
            require(abs(xh - x) <= xb and abs(mh - m) <= mb, "inductive bounds before scoring")
            require(max(abs(x), abs(xh)) <= 2 and max(abs(m), abs(mh)) <= 1, "declared invariant domain")
            drive = Q(1 if step % 2 else -1, 4)
            write_bias, reset_bias = (Q(2), Q(-2)) if step % 8 == 0 else (Q(-2), Q(2)) if step % 8 == 5 else (Q(-2), Q(-2))
            if step == stop_at:
                # One shared boundary input chosen to construct a failure, not
                # an independently sampled task or a claimed population rate.
                require(present, "reset counterexample starts with occupied memory")
                shift = (xh - x) / 8 + (mh - m) / 16 + ue / 16
                require(shift > 0, "actual gate displacement")
                reset_bias = -(x / 8 + m / 16 + drive / 16) - shift / 2
            scores = gate_scores(x, m, drive, present, write_bias, reset_bias)
            scores_h = gate_scores(xh, mh, drive + ue, present_h, write_bias, reset_bias)
            operation, operation_h = winner(scores), winner(scores_h)
            margin, error_budget = gap(scores, operation), xb / 8 + mb / 16 + ue / 16
            require(all(abs(scores_h[name] - value) <= error_budget for name, value in scores.items()),
                    "actual endogenous scores obey the declared increment bound")
            certified = margin > 2 * error_budget
            row = dict(kind="endogenous-stopped-coupling", boundary_at=stop_at, step=step,
                       state=[x, xh], memory=[m, mh], metadata=[present, epoch],
                       bounds=[xb, mb], scores=scores, scores_other=scores_h,
                       margin=margin, gate_error_budget=error_budget,
                       operations=[operation, operation_h], certified=certified)
            cue = Q(3 if (step // 8) % 2 == 0 else -3, 4)
            row["inputs"] = dict(drive=drive, drive_other=drive + ue,
                                 cue=cue, cue_other=cue + write_error,
                                 write_bias=write_bias, reset_bias=reset_bias)
            if not certified:
                first_stop = step
                require(step == stop_at and operation != operation_h, "constructed first uncertified disagreement")
                mnext = memory_step(m, present, epoch, operation, cue)
                mhnext = memory_step(mh, present_h, epoch_h, operation_h, cue + write_error)
                require(abs(mhnext[0] - mnext[0]) > mb, "old common-operation memory bound is invalid after divergence")
                row.update(memory_after_failed_gate=[mnext[0], mhnext[0]],
                           metadata_after_failed_gate=[list(mnext[1:]), list(mhnext[1:])],
                           certificate_continued=False)
                trace.append(row)
                break
            require(operation == operation_h, "certified endogenous operations agree")
            next_x = rho * x + cm * m + cu * drive
            next_xh = rho * xh + cm * mh + cu * (drive + ue) + residual
            next_bound = rho * xb + cm * mb + cu * ue + residual
            m, present, epoch = memory_step(m, present, epoch, operation, cue)
            mh, present_h, epoch_h = memory_step(mh, present_h, epoch_h, operation_h, cue + write_error)
            mb = Q(0) if operation == "reset" else write_error if operation == "write" else mb
            x, xh, xb = next_x, next_xh, next_bound
            require(abs(xh - x) == xb and abs(mh - m) <= mb, "same-sign numerical envelope is attained")
            row.update(state_after=[x, xh], memory_after=[m, mh],
                       next_bounds=[xb, mb], certificate_continued=True)
            trace.append(row)
            agreed += 1
            operations.append(operation)
        require(first_stop == stop_at, "stopping time must match the constructed path")
        if stop_at is None:
            require(agreed == 24 and "write" in operations and "reset" in operations, "nontrivial endogenous prefix")
        else:
            require(agreed == stop_at, "no post-failure certification")
        results.append(dict(boundary_at=stop_at, first_uncertified=first_stop,
                            certified_steps=agreed, operations=operations))
    trace.append(dict(kind="same-operation-different-payload", operations=["write", "write"],
                      chosen_payloads=[Q(1), Q(-1)], memory_error=Q(2),
                      missing_premise="discrete cue selection or corresponding encoded-cue bound"))
    return dict(paths=results, payload_selection_counterexample=True)


def check_dependent_failure_and_loss(trace):
    result = []
    for mode in ["disjoint", "coincident"]:
        failures = {u: [u == t if mode == "disjoint" else u == 0 for t in range(3)] for u in range(4)}
        first = {u: next((t for t, failed in enumerate(events) if failed), None) for u, events in failures.items()}
        marginal = [Q(sum(events[t] for events in failures.values()), 4) for t in range(3)]
        hazards, surviving = [], set(range(4))
        survival_product = Q(1)
        for t in range(3):
            current = {u for u in surviving if first[u] == t}
            hazard = Q(len(current), len(surviving)) if surviving else Q(0)
            hazards.append(hazard)
            survival_product *= 1 - hazard
            surviving -= current
        actual = Q(sum(value is not None for value in first.values()), 4)
        naive_survival = Q(1)
        for p in marginal:
            naive_survival *= 1 - p
        require(actual == 1 - survival_product, "conditional hazards telescope without independence")
        require(actual <= min(Q(1), sum(marginal)), "union bound")
        if mode == "disjoint":
            require(actual == Q(3, 4) and 1 - naive_survival == Q(37, 64)
                    and actual > 1 - naive_survival, "marginals do not justify an independent product")
        else:
            require(actual == Q(1, 4), "identical marginals can have a different horizon probability")
        success_difference, loss_ceiling = Q(1, 8), Q(1)
        losses = {u: loss_ceiling if first[u] is not None else success_difference for u in range(4)}
        expected = sum(losses.values()) / 4
        bound = success_difference + (loss_ceiling - success_difference) * actual
        require(expected == bound, "bounded task-loss coupling bound is tight")
        row = dict(kind="dependent-failure-and-loss", mode=mode,
                   latent_weights={str(u): Q(1, 4) for u in range(4)},
                   boundary_events={str(u): value for u, value in failures.items()},
                   first_failure={str(u): value for u, value in first.items()},
                   marginal_failure=marginal, survival_conditional_hazards=hazards,
                   true_horizon_failure=actual, unjustified_independent_formula=1 - naive_survival,
                   success_loss_difference=success_difference, loss_ceiling=loss_ceiling,
                   candidate_loss={str(u): value for u, value in losses.items()},
                   expected_difference=expected, loss_bound=bound)
        trace.append(row)
        result.append(dict(mode=mode, failure=actual, hazards=hazards, tight_loss_bound=bound))
    return dict(enumerated_probability_spaces=2, outcomes_per_space=4, cases=result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sources = [Path(__file__).resolve(), Path(__file__).resolve().with_name("GATED_MEMORY_ROBUSTNESS_ZH.md")]
    source_hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in sources}
    output = args.output.absolute()
    if output.exists() or output.is_symlink():
        parser.error("output must be a new directory")
    output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    trace, checks = [], {}
    report = dict(schema="hepta.gated-memory-robustness.finite-exact-checks.v1", status="FAIL",
                  source_sha256=source_hashes, python=platform.python_version(),
                  platform=platform.platform(), hepta_model_calls=0, native_calls=0,
                  training_fits=0, network_calls=0,
                  scope="exact finite constructed mathematics; no observed task probabilities or RSI claim")
    try:
        checks["recall"] = check_forgetting(trace)
        checks["quantization_noise"] = check_quantization_and_noise(trace)
        checks["pointwise_margin"] = check_pointwise_margins(trace)
        checks["stopped_coupling"] = check_stopped_coupling(trace)
        checks["dependent_risk"] = check_dependent_failure_and_loss(trace)
        require(source_hashes == {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in sources},
                "frozen mathematical sources changed during execution")
        report["status"] = "PASS"
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        report.update(checks=checks, trace_rows=len(trace),
                      wall_ns=time.perf_counter_ns() - started,
                      process_cpu_ns=time.process_time_ns() - cpu,
                      completed_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        raw = (json.dumps(encoded(trace), separators=(",", ":")) + "\n").encode()
        packed = gzip.compress(raw, mtime=0)
        (output / "TRACE.json.gz").write_bytes(packed)
        report["trace_sha256"] = hashlib.sha256(packed).hexdigest()
        (output / "RESULT.json").write_text(json.dumps(encoded(report), indent=2) + "\n")
        print(json.dumps({key: report[key] for key in ("status", "trace_rows", "wall_ns")}))


if __name__ == "__main__":
    main()
