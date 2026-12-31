"""Finite exact audit of a binary observation-dominance lemma.
No repository module is imported. No model, trajectory generator or optimizer runs.
"""
from pathlib import Path
from fractions import Fraction
import ast
import hashlib
import json
import math
import os
import platform
import resource
import signal
import sys
import time

ROOT = Path(__file__).resolve().parent
MAX_DEPTH = 12
EXPECTED_NODES = (1 << (MAX_DEPTH + 1)) - 2
OUTPUT = ROOT / "EXACT_CHECK_RESULT.json"
FAILURE = ROOT / "EXACT_CHECK_FAILURE.json"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def rational(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def deadline(signum, frame):
    raise TimeoutError("Fixed 20-second wall limit")


def source_guard():
    pins = json.loads((ROOT / "SOURCE_PIN_RECONCILIATION.json").read_text())
    observed = {}
    for pin in pins["sources"]:
        raw = (ROOT / pin["file"]).read_bytes()
        require(len(raw) == pin["bytes"], "Source size changed")
        require(sha(raw) == pin["sha256"], "Source SHA changed")
        oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        require(oid == pin["git_blob"], "Original Git object changed")
        observed[pin["file"]] = sha(raw)
    observed["high_hazard_exact_check.py"] = sha(Path(__file__).read_bytes())
    return observed


def source_scenarios():
    tree = ast.parse((ROOT / "r2_tasks.py").read_text())
    found = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "Scenario":
            if len(node.args) >= 5:
                values = [ast.literal_eval(a) for a in node.args[:5]]
                if values[0] in ("markov_high_hazard", "markov_iid"):
                    require(not node.keywords, "Unexpected switches or scenario options")
                    require(values[1] == "markov" and values[2] == 64, "Scenario changed")
                    found[values[0]] = values
    require(set(found) == {"markov_high_hazard", "markov_iid"}, "Exact two source scenarios required")
    require(found["markov_high_hazard"][3:] == [.8, .25], "High-hazard source constants changed")
    require(found["markov_iid"][3:] == [.8, .125], "Control source constants changed")
    return found


def enumerate_prefixes(name, p, h, dominance_required):
    pn, pd, hn, hd = p.numerator, p.denominator, h.numerator, h.denominator
    lower = (p + h - 1) / (p * h + (1 - p) * (1 - h))
    upper = (p - h) / (p * (1 - h) + (1 - p) * h)
    if dominance_required:
        require(Fraction(1, 2) < p < 1 and 0 < h <= Fraction(1, 2) and p + h > 1,
                "Lemma assumptions")
    stack = [("", 1, 1, 0.0)]
    nodes = opposite = ties = 0
    max_bits = 0
    max_float_error = 0.0
    minimum_oriented = None
    maximum_oriented = None
    first_opposite = None
    named_examples = {}
    transcript = hashlib.sha256()
    log_evidence = math.log(float(p) / (1 - float(p)))
    while stack:
        prefix, a, b, old_odds = stack.pop()
        if len(prefix) == MAX_DEPTH:
            continue
        for observation in (-1, 1):
            # At the first observation the balanced prior receives no transition.
            if prefix:
                aa = (hd - hn) * a + hn * b
                bb = hn * a + (hd - hn) * b
                odds = 2 * math.atanh((1 - 2 * float(h)) * math.tanh(old_odds / 2))
            else:
                aa, bb, odds = a, b, old_odds
            if observation == 1:
                aa, bb = pn * aa, (pd - pn) * bb
            else:
                aa, bb = (pd - pn) * aa, pn * bb
            odds += observation * log_evidence
            word = prefix + ("+" if observation == 1 else "-")
            numerator, denominator = aa - bb, aa + bb
            oriented_numerator = observation * numerator
            oriented = Fraction(oriented_numerator, denominator)
            float_score = math.tanh(odds / 2)
            exact_sign = (numerator > 0) - (numerator < 0)
            float_sign = (float_score > 0) - (float_score < 0)
            require(exact_sign == float_sign, "Exact mass and original-form float decision differ")
            error = abs(float_score - float(Fraction(numerator, denominator)))
            require(error <= 2e-12, "Frozen numerical tolerance exceeded")
            max_float_error = max(max_float_error, error)
            if dominance_required:
                require(oriented_numerator > 0, "Observation dominance failed")
                require(oriented_numerator * lower.denominator >= lower.numerator * denominator,
                        "Universal lower-margin inequality failed")
                require(oriented_numerator * upper.denominator <= upper.numerator * denominator,
                        "Universal upper-margin inequality failed")
            if oriented_numerator < 0:
                opposite += 1
                item = {"word": word, "posterior_margin": rational(Fraction(numerator, denominator)),
                        "last_observation": observation}
                if first_opposite is None or (len(word), word) < (len(first_opposite["word"]), first_opposite["word"]):
                    first_opposite = item
            if numerator == 0:
                ties += 1
            if word in ("++-", "--+"):
                named_examples[word] = rational(Fraction(numerator, denominator))
            minimum_oriented = oriented if minimum_oriented is None else min(minimum_oriented, oriented)
            maximum_oriented = oriented if maximum_oriented is None else max(maximum_oriented, oriented)
            max_bits = max(max_bits, denominator.bit_length())
            transcript.update((word + ":" + hex(aa) + ":" + hex(bb) + "\n").encode())
            stack.append((word, aa, bb, odds))
            nodes += 1
    require(nodes == EXPECTED_NODES, "Incomplete prefix enumeration")
    if dominance_required:
        require(opposite == 0 and ties == 0, "Dominance decision count")
    else:
        require(opposite > 0, "Control must disprove extension to lower hazard")
        require(named_examples["++-"] == rational(Fraction(51, 1595)), "Exact three-step control")
        require(named_examples["--+"] == rational(Fraction(-51, 1595)), "Mirrored exact control")
    return {
        "name": name, "reliability": rational(p), "hazard": rational(h),
        "maximum_prefix_length": MAX_DEPTH, "prefixes_checked": nodes,
        "opposite_to_last": opposite, "exact_zero_margins": ties,
        "universal_oriented_lower_bound": rational(lower),
        "universal_oriented_upper_bound": rational(upper),
        "enumerated_minimum_oriented_margin": rational(minimum_oriented),
        "enumerated_maximum_oriented_margin": rational(maximum_oriented),
        "shortest_opposite_example": first_opposite,
        "named_three_step_examples": named_examples,
        "maximum_integer_bit_length": max_bits,
        "maximum_original_form_float_margin_error": max_float_error,
        "exact_transcript_sha256": transcript.hexdigest(),
    }


def summarized_existing_evidence():
    summary = json.loads((ROOT / "latest_SUMMARY.json").read_text())
    require(summary["source_commit"] == "93a45fc0561cd4c958dfc37cf56e2a69123aa64d", "R4 source identity")
    quality = summary["quality"]
    rows = []
    for scenario, values in quality.items():
        for candidate in ("hcsn", "ewma"):
            c = values["primary_comparisons"][candidate]
            require(c["repairs"] + c["regressions"] + c["both_correct"] + c["both_wrong"] == 256,
                    "Existing finite counts incomplete")
            delta = Fraction(c["repairs"] - c["regressions"], 256)
            require(float(delta) == c["mean_accuracy_change"], "Published change mismatch")
            threshold = Fraction(1, 20) if scenario.startswith("static") else Fraction(-1, 50)
            passed = delta >= threshold
            require(passed == summary["main"]["task_admission"][candidate]["gates"][scenario],
                    "Published task gate mismatch")
            rows.append({"scenario": scenario, "candidate": candidate, "delta": rational(delta),
                         "finite_gate_pass": passed, "repairs": c["repairs"], "regressions": c["regressions"]})
    radius = math.sqrt(2 * math.log(480) / 128)
    for values in quality.values():
        for candidate in ("hcsn", "ewma"):
            c = values["primary_comparisons"][candidate]
            expected = [max(-1., c["mean_accuracy_change"] - radius),
                        min(1., c["mean_accuracy_change"] + radius)]
            require(c["simultaneous_primary_12_hoeffding_95"] == expected, "Declared 12-comparison radius")
    return {
        "source": "Existing R4 summary; zero new samples or field selection",
        "rows": rows,
        "simultaneous_two_sided_12_radius_at_128_pairs": radius,
        "planning_if_fixed_observed_change_zero": {
            "two_sided_12_pairs_for_radius_at_most_0p02": math.ceil(2 * math.log(480) / .02 ** 2),
            "one_sided_12_pairs_for_radius_at_most_0p02": math.ceil(2 * math.log(240) / .02 ** 2),
            "scope": "Conservative sufficient sample scale under independent seed-pair assumption; no experiment authorized or launched"
        },
        "original_both_candidate_task_rejections_preserved": True,
    }


def main():
    require(not OUTPUT.exists() and not FAILURE.exists(), "Result path already exists; never overwrite or repeat")
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(20)
    started = time.perf_counter()
    result = {
        "schema": "a053.high-hazard-observation-dominance.exact-check.v1",
        "status": "started", "provider": "Codex local CPU, bounded exact arithmetic",
        "python": platform.python_version(), "cpu_affinity_count": len(os.sched_getaffinity(0)),
        "new_generated_seed_pairs": 0, "new_neuron_forward_calls": 0, "model_imports": 0,
        "optimizer_calls": 0, "field_edits": 0, "deployment_adoption": False,
        "limits": {"prefix_depth": 12, "profiles": 3, "total_prefixes": 24570,
                   "address_space_bytes": 268435456, "cpu_soft_seconds": 10,
                   "cpu_hard_seconds": 11, "alarm_seconds": 20, "output_bytes_maximum": 65536},
    }
    try:
        before = source_guard()
        scenarios = source_scenarios()
        result["source_before"] = before
        result["profiles"] = [
            enumerate_prefixes("decimal-law-high-hazard", Fraction(4, 5), Fraction(1, 4), True),
            enumerate_prefixes("source-F64-probabilities-high-hazard",
                               Fraction.from_float(scenarios["markov_high_hazard"][3]),
                               Fraction.from_float(scenarios["markov_high_hazard"][4]), True),
            enumerate_prefixes("lower-hazard-negative-control", Fraction(4, 5), Fraction(1, 8), False),
        ]
        require(sum(p["prefixes_checked"] for p in result["profiles"]) == 24570, "Total finite scope")
        result["existing_evidence_reconciliation"] = summarized_existing_evidence()
        result["source_after"] = source_guard()
        require(before == result["source_after"], "Input or checker changed during execution")
        result["status"] = "completed"
    except BaseException as error:
        result["status"] = "failed"
        result["error"] = type(error).__name__ + ": " + str(error)
        raise
    finally:
        result["elapsed_seconds"] = time.perf_counter() - started
        result["maximum_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        raw = (json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
        require(len(raw) <= 65536, "Output budget exceeded")
        path = OUTPUT if result["status"] == "completed" else FAILURE
        with path.open("xb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        print(json.dumps({"status": result["status"], "elapsed_seconds": result["elapsed_seconds"],
                          "output": path.name, "bytes": len(raw), "sha256": sha(raw)}, sort_keys=True))
        signal.alarm(0)


if __name__ == "__main__":
    main()

