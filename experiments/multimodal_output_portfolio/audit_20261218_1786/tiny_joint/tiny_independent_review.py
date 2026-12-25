#!/usr/bin/env python3
"""Independently audit archived tiny-model counts; never run its source or RNG.

Only Python's standard library is used. The inputs are the original rounds,
summary and two-parameter model JSON. No media is generated or parsed here;
hashes bind the read files, without proving their remote execution provenance.
"""

import argparse
import hashlib
import itertools
import json
from fractions import Fraction as F
from pathlib import Path


PATTERNS = tuple(itertools.product((0, 1), repeat=3))
LOW, HIGH = (F(5, 8), F(1, 4)), (F(3, 4), F(3, 4))
EPS = (F(1, 8), F(1, 16))
PATHS = 65536
MODES = ("text", "image", "audio", "video")


def require(condition, label):
    if not condition:
        raise ValueError(label)


def fraction(value):
    return F(int(value[0]), int(value[1]))


def fractions(values):
    return tuple(map(fraction, values))


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def weight_and_score(params, pattern):
    w, p = params
    a, b, c = pattern
    weight = F(1, 2 ** (a + int(b == c)))
    score = (F(a + c) / w - F(2 - a - c) / (1 - w),
             F(b) / p - F(1 - b) / (1 - p))
    return weight, score


def exact_law(params):
    """Integrate all eight outcomes instead of using the source's closed form."""
    w, p = params
    partition, gradient = F(0), [F(0), F(0)]
    for a, b, c in PATTERNS:
        mass = (w if a else 1 - w) * (p if b else 1 - p) * (w if c else 1 - w)
        weight, score = weight_and_score(params, (a, b, c))
        partition += mass * weight
        for j in range(2):
            gradient[j] += mass * weight * score[j]
    return partition, tuple(gradient)


def review(originals):
    raw = {name: (originals / name).read_bytes() for name in
           ("rounds.jsonl", "summary.json", "trained_model.json")}
    summary, model = json.loads(raw["summary.json"]), json.loads(raw["trained_model.json"])
    lines = raw["rounds.jsonl"].splitlines(keepends=True)
    require(len(lines) == len(summary["completed_rounds"]) == 4, "four archived rounds")
    params, rows = (F(5, 8), F(1, 2)), []
    initial_z, _ = exact_law(params)
    expected_cells = {(bits, (MODES[m], MODES[(m + 1) % 4]))
                      for bits in itertools.product((0, 1), repeat=4) for m in range(4)}
    for i, line in enumerate(lines):
        row = json.loads(line)
        proposal, audit = row["proposal"], row["audit_after_selection"]
        require(row["round"] == i and row["seed"] == 28001 + i, "frozen round and seed")
        require(row["selection_fixed"] is True and row["incomplete_path"] is None, "completed selection")
        require(row["complete_paths"] == PATHS and row["randrange_calls_returned"] == 3 * PATHS, "round workload")
        require(fractions(row["before"]) == fractions(proposal["before"]) == params, "parameter continuity")
        receipt = summary["completed_rounds"][i]
        require(receipt["bytes"] == len(line) and receipt["sha256"] == identity(line)["sha256"], "original line identity")
        require(receipt["proposal"] == proposal and receipt["audit_after_selection"] == audit, "summary agrees with original round")
        cells = row["cells"]
        require(len(cells) == 64, "64 fixed cells")
        require({(tuple(c["input_bits"]), tuple(c["modal_pair"])) for c in cells} == expected_cells, "frozen stratification")
        for cell in cells:
            counts = cell["counts_m1_b_m2"]
            require(len(counts) == 8 and all(type(n) is int and n >= 0 for n in counts)
                    and sum(counts) == 1024, "complete nonnegative cell counts")
            require(cell["input_bits"] == cell["decoded_bits"], "archived input bit agreement")
            require(cell["command1"] == cell["external_target"] == sum(cell["input_bits"]) % 2, "fixed XOR target")
        counts = [sum(c["counts_m1_b_m2"][k] for c in cells) for k in range(8)]
        require(sum(counts) == PATHS and counts == proposal["total_counts"], "complete aggregate counts")
        estimate = [F(0), F(0)]
        for count, pattern in zip(counts, PATTERNS):
            weight, score = weight_and_score(params, pattern)
            require(abs(weight * score[0]) <= 8 and abs(weight * score[1]) <= 4, "uniform score bounds")
            for j in range(2):
                estimate[j] += F(count, PATHS) * weight * score[j]
        candidate = tuple(min(HIGH[j], max(LOW[j], params[j] - estimate[j])) for j in range(2))
        displacement = tuple(candidate[j] - params[j] for j in range(2))
        margin = -sum(estimate[j] * displacement[j] + EPS[j] * abs(displacement[j])
                      + displacement[j] ** 2 / 2 for j in range(2))
        accepted = margin > 0
        after = candidate if accepted else params
        before_z, truth = exact_law(params)
        after_z, _ = exact_law(after)
        errors = tuple(abs(estimate[j] - truth[j]) for j in range(2))
        require(all(errors[j] <= EPS[j] for j in range(2)), "actual coordinate error event")
        require(fractions(proposal["gradient_estimate"]) == tuple(estimate), "sample score gradient")
        require(fractions(proposal["candidate"]) == candidate and fractions(proposal["displacement"]) == displacement, "projected step")
        require(fractions(proposal["committed"]) == after and proposal["accepted"] is accepted, "commit or hold")
        require(fraction(proposal["margin"]) == margin, "exact acceptance margin")
        gain = before_z - after_z
        require(not accepted or gain >= margin > 0, "positive descent certificate")
        require(fractions(audit["analytic_gradient"]) == truth and fractions(audit["gradient_errors"]) == errors, "independent exact gradient")
        require(fraction(audit["partition_before"]) == before_z and fraction(audit["partition_after"]) == after_z, "independent exact partition")
        require(fraction(audit["actual_gain"]) == gain and audit["used_for_selection"] is False, "postselection audit record")
        rows.append({"round": i, "accepted": accepted, "after": list(map(str, after)),
                     "partition": str(after_z), "gain": str(gain), "error_event": True,
                     "gain_ge_margin": gain >= margin})
        params = after
    require(params == (F(3, 4), F(3, 4)) and fractions(model["omega_p"]) == params
            and model["parameter_count"] == 2, "two-parameter final model")
    require(fractions(summary["committed_parameters"]) == params
            and summary["complete_paths"] == 4 * PATHS, "summary final state")
    require(summary["synthetic_mechanism_accepted"] is True, "finite acceptance record")
    for field in ("learned_encoder", "learned_modality_allocation", "STOP_implemented",
                  "natural_model_accepted", "full_modality_foundation_accepted"):
        require(summary[field] is False, "finite scope: " + field)
    w = params[0]
    static = []
    for command1, command2 in itertools.product((0, 1), repeat=2):
        static.append(sum((w if y1 == command1 else 1 - w) * (w if y2 == command2 else 1 - w)
                          * F(1, 2 ** (int(y1 == 0) + int(y2 != y1)))
                          for y1, y2 in itertools.product((0, 1), repeat=2)))
    best_static, (final_z, _) = min(static), exact_law(params)
    ratio, fee = final_z / best_static, F(1, 64)
    net_lower = (1 - ratio if ratio <= 1 else 2 * (1 - ratio)) - fee
    require(best_static == F(29, 64) and final_z == F(55, 128)
            and net_lower == F(67, 1856) > 0, "same-generator fixed-fee comparison")
    comparator = summary["same_generator_same_two_step_budget"]
    require(fraction(comparator["best_static_z"]) == best_static
            and fraction(comparator["feedback_z"]) == final_z
            and fraction(comparator["feedback_fee"]) == fee
            and fraction(comparator["net_ce_gain_rational_lower_bound"]) == net_lower, "original comparison record")
    return {"schema": "hepta.tiny-independent-count-review.v1", "all_checks_passed": True,
            "method": "exact Fraction integration of eight outcomes and archived count moments",
            "reviewer": identity(Path(__file__).read_bytes()),
            "inputs": {name: identity(value) for name, value in raw.items()},
            "scientific_source_imported": False, "rng_executed": False,
            "scientific_sampling_repeated": False, "media_parser_reexecuted": False,
            "remote_execution_provenance_proven": False, "conditional_independence_proven": False,
            "rounds": rows, "complete_paths": 4 * PATHS,
            "initial_partition": str(initial_z), "final_partition": str(final_z),
            "partition_decrease": str(initial_z - final_z), "best_of_four_static_pairs": str(best_static),
            "fixed_feedback_fee": str(fee), "net_CE_gain_lower_bound": str(net_lower),
            "scope": "fixed two-parameter known finite law; no learned encoder, decoder, allocation or STOP; no natural/foundation acceptance"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--originals", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    text = json.dumps(review(args.originals), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.output is None:
        print(text, end="")
    else:
        with args.output.open("x", encoding="utf-8") as output:
            output.write(text)
        print(json.dumps({"all_checks_passed": True, "output": args.output.name, "bytes": len(text.encode())}))


if __name__ == "__main__":
    main()
