"""Four frozen partition-gradient rounds; synthetic law, no production authority."""

import argparse
import hashlib
import json
import platform
import random
import sys
import _random
from fractions import Fraction as F
from pathlib import Path

N = 65536
SEEDS = (17001, 17002, 17003, 17004)
EPS = F(1, 8)
LOW, HIGH = F(1, 4), F(3, 4)
MAX_DEN_BITS = 900
ROUND_CAP, SUMMARY_CAP = 196608, 65536


def need(condition, message):
    if not condition:
        raise ValueError(message)


def fraction(x):
    return [str(x.numerator), str(x.denominator)]


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(module):
    name = getattr(module, "__file__", None)
    if name is None:
        return {"file": None, "sha256": None, "kind": "builtin_or_unknown"}
    raw = Path(name).read_bytes()
    return {"file": str(Path(name).resolve()), "bytes": len(raw),
            "sha256": sha(raw), "kind": "actual_file"}


def rng_record(rng):
    state = rng.getstate()
    return {"state": state, "state_sha256": sha(encoded(state)),
            "public_api": "random.Random.randrange",
            "internal_base_word_count": None}


def propose(p, counts):
    need(type(p) is F and LOW <= p <= HIGH, "policy interval")
    need(type(counts) is tuple and len(counts) == 4, "four path counts")
    need(all(type(c) is int and c >= 0 for c in counts) and sum(counts) == N,
         "fixed complete path count")
    a, b = p.numerator, p.denominator
    c00, c01, c10, c11 = counts
    score = (-2 / (1 - p), 1 / p - 1 / (1 - p),
             1 / p - 1 / (1 - p), 2 / p)
    weighted = (score[0], score[1] / 4, score[2] / 4, score[3])
    need(all(abs(x) <= 8 for x in weighted), "weighted score range")
    gradient = sum((c * x for c, x in zip(counts, weighted)), F(0)) / N
    formula = F(b * (-8 * a * c00 + 8 * (b - a) * c11
                     + (b - 2 * a) * (c01 + c10)),
                4 * N * a * (b - a))
    need(gradient == formula, "four-count gradient identity")
    candidate = min(HIGH, max(LOW, p - gradient / 3))
    displacement = candidate - p
    margin = -gradient * displacement - EPS * abs(displacement) - F(3, 2) * displacement**2
    accepted = margin > 0
    committed = candidate if accepted else p
    need(committed.denominator.bit_length() <= MAX_DEN_BITS, "policy denominator cap")
    record = {"p": fraction(p), "counts_00_01_10_11": list(counts),
              "scores": [fraction(x) for x in score],
              "weighted_scores": [fraction(x) for x in weighted],
              "gradient_estimate": fraction(gradient), "epsilon": fraction(EPS),
              "candidate": fraction(candidate), "displacement": fraction(displacement),
              "descent_margin": fraction(margin), "update_accepted": accepted,
              "committed": fraction(committed)}
    return committed, record


def audit(p, committed, record):
    # Called only after propose has irrevocably fixed this round's decision.
    gradient = F(*map(int, record["gradient_estimate"]))
    z_before = 1 - F(3, 2) * p * (1 - p)
    z_after = 1 - F(3, 2) * committed * (1 - committed)
    true_gradient = 3 * p - F(3, 2)
    event = abs(gradient - true_gradient) <= EPS
    margin = F(*map(int, record["descent_margin"]))
    gain = z_before - z_after
    return {"used_for_selection": False, "true_gradient": fraction(true_gradient),
            "gradient_error": fraction(abs(gradient - true_gradient)),
            "gradient_error_event": event, "partition_before": fraction(z_before),
            "partition_after": fraction(z_after), "actual_partition_decrease": fraction(gain),
            "event_implies_margin": (not event or not record["update_accepted"]
                                     or gain >= margin),
            "accepted_step_actual_improvement": (not record["update_accepted"] or gain > 0)}


def negative_case():
    p = F(1, 2)
    counts = (15872, 16384, 16384, 16896)
    committed, rec = propose(p, counts)
    candidate = F(*map(int, rec["candidate"]))
    naive_increase = F(3, 2) * (candidate - p)**2
    need(rec["gradient_estimate"] == fraction(F(1, 16)), "negative gradient")
    need(rec["descent_margin"] == fraction(F(-1, 512)), "negative margin")
    need(committed == p and naive_increase == F(1, 1536), "negative hold")
    return {"kind": "predeclared_synthetic_count_table_not_an_extra_sampled_round",
            "proposal": rec, "true_gradient": fraction(F(0)),
            "error_within_epsilon": True, "naive_partition_increase": fraction(naive_increase),
            "committed_partition_increase": fraction(F(0))}


def sample_round(rng, p, pending):
    a, b = p.numerator, p.denominator
    counts = [0, 0, 0, 0]
    pending["counts_00_01_10_11"] = counts
    pending["completed_paths"] = 0
    pending["randrange_calls_returned"] = 0
    pending["unfinished_path_first_action"] = None
    for _ in range(N):
        first = int(rng.randrange(b) < a)
        pending["randrange_calls_returned"] += 1
        pending["unfinished_path_first_action"] = first
        second = int(rng.randrange(b) < a)
        pending["randrange_calls_returned"] += 1
        counts[2 * first + second] += 1
        pending["completed_paths"] += 1
        pending["unfinished_path_first_action"] = None
    return tuple(counts)


def run(out, report):
    p = LOW
    output_bytes = 0
    outputs = []
    live_rng = None
    pending = None
    path = out / "rounds.jsonl"
    with path.open("xb") as stream:
        try:
            for round_index, seed in enumerate(SEEDS):
                live_rng = random.Random(seed)
                pending = {"round": round_index, "seed": seed, "p": fraction(p),
                           "rng_before": rng_record(live_rng), "selection_fixed": False}
                report["pending_round"] = pending
                counts = sample_round(live_rng, p, pending)
                pending["rng_after"] = rng_record(live_rng)
                committed, proposal = propose(p, counts)
                pending["proposal"] = proposal
                pending["selection_fixed"] = True
                # The committed p never depends on the following exact-law diagnostic.
                diagnostic = audit(p, committed, proposal)
                row = {"round": round_index, "seed": seed, "proposal": proposal,
                       "audit_after_selection": diagnostic,
                       "rng_before": pending["rng_before"], "rng_after": pending["rng_after"],
                       "completed_paths": N, "randrange_calls_returned": 2 * N}
                raw = encoded(row)
                need(output_bytes + len(raw) <= ROUND_CAP, "round output byte cap")
                stream.write(raw)
                stream.flush()
                output_bytes += len(raw)
                outputs.append({"round": round_index, "seed": seed, "row_bytes": len(raw),
                                "row_sha256": sha(raw), "proposal": proposal,
                                "audit_after_selection": diagnostic})
                report["completed_rounds"] = outputs
                p = committed
                report["committed_policy"] = fraction(p)
                report["pending_round"] = None
                pending = None
                live_rng = None
        finally:
            if pending is not None and live_rng is not None:
                pending["rng_at_exception"] = rng_record(live_rng)
            report["round_log"] = {"file": path.name, "completed_bytes": output_bytes,
                                   "actual_bytes": path.stat().st_size,
                                   "actual_sha256": sha(path.read_bytes())}
    need(len(outputs) == 4, "all four frozen rounds")
    report["negative_case"] = negative_case()
    need(all(x["audit_after_selection"]["event_implies_margin"] for x in outputs),
         "descent implication")
    report["all_four_simulated_error_events"] = all(
        x["audit_after_selection"]["gradient_error_event"] for x in outputs)
    report["all_accepted_steps_actual_improvement"] = all(
        x["audit_after_selection"]["accepted_step_actual_improvement"] for x in outputs)
    report["sampled_paths"] = 4 * N
    report["randrange_calls_returned"] = 8 * N
    report["internal_random_base_word_count"] = None
    report["family_failure_upper_bound_under_conditional_iid"] = {
        "exact_expression": "8*exp(-8)",
        "strict_rational_upper": ["800000000", "282429536481"],
        "less_than": ["3", "1000"]}
    report["class_optimum"] = {"p": fraction(F(1, 2)), "partition": fraction(F(5, 8))}
    report["history_feedback_comparator_partition"] = fraction(F(1, 4))
    report["final_gap_to_shared_class_optimum"] = fraction(
        1 - F(3, 2) * p * (1 - p) - F(5, 8))


def main():
    import resource
    import time

    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--expected-source-sha256", required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve()
    original = source.read_bytes()
    need(len(original) <= 65536 and len(args.expected_source_sha256) == 64,
         "source admission")
    need(sha(original) == args.expected_source_sha256, "source SHA256")
    out = Path(args.out)
    out.mkdir(parents=False, exist_ok=False)
    start_wall, start_cpu = time.monotonic(), time.process_time()
    report = {
        "schema": "synthetic-partition-gradient-gate-v1",
        "complete": False, "production_authority": False, "candidate_accepted": False,
        "natural_model_training": False, "prng_establishes_conditional_iid": False,
        "source_sha256_before": sha(original), "source_bytes": len(original),
        "interpreter": {"implementation": platform.python_implementation(),
                        "version": sys.version, "executable": sys.executable},
        "eta": "ln(2)", "initial_p": fraction(LOW), "rounds_frozen": 4,
        "paths_per_round": N, "fixed_seeds": list(SEEDS), "epsilon": fraction(EPS),
        "lipschitz_gradient_constant": fraction(F(3)),
        "random_law": "two independent Bernoulli(p) conditional on past: ideal premise",
        "simulation": "two public randrange(denominator)<numerator calls per path",
        "decision_uses_analytic_gradient_or_value": False,
        "completed_rounds": [], "pending_round": None,
        "committed_policy": fraction(LOW),
        "limits": {"required_cpus": 1, "cpu_soft_seconds": 8, "cpu_hard_seconds": 9,
                   "parent_whole_wall_seconds": 12, "address_space_bytes": 134217728,
                   "rounds_bytes": ROUND_CAP, "summary_bytes": SUMMARY_CAP,
                   "policy_denominator_bits": MAX_DEN_BITS,
                   "limits_must_be_imposed_by_parent": True},
        "failure": None}
    try:
        report["random_module"] = identity(random)
        report["random_extension"] = identity(_random)
        run(out, report)
        report["complete"] = True
    except Exception as exc:
        report["failure"] = {"type": type(exc).__name__, "message": str(exc)[:1024]}
    finally:
        try:
            after = source.read_bytes()
            report["source_sha256_after"] = sha(after)
            report["source_unchanged"] = after == original
            if after != original:
                report["complete"] = False
                report["source_failure"] = "source bytes changed"
        except Exception as exc:
            report["complete"] = False
            report["source_failure"] = {"type": type(exc).__name__,
                                        "message": str(exc)[:512]}
        usage = resource.getrusage(resource.RUSAGE_SELF)
        report["observed_cost"] = {
            "wall_seconds_since_admission": time.monotonic() - start_wall,
            "process_cpu_seconds_since_admission": time.process_time() - start_cpu,
            "ru_utime": usage.ru_utime, "ru_stime": usage.ru_stime,
            "ru_maxrss_raw": usage.ru_maxrss,
            "ru_maxrss_bytes": usage.ru_maxrss * (1 if sys.platform == "darwin" else 1024),
            "platform": sys.platform, "no_hard_rss_claim": True}
        raw = encoded(report)
        need(len(raw) <= SUMMARY_CAP, "summary byte cap")
        (out / "summary.json").write_bytes(raw)
    print(json.dumps({"complete": report["complete"],
                      "completed_rounds": len(report["completed_rounds"]),
                      "candidate_accepted": False}, separators=(",", ":")))
    return 0 if report["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
