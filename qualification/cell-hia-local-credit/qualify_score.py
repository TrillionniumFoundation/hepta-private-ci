"""Fresh native-score qualification and exact two-action expectation checks."""

import argparse
from fractions import Fraction as F
import gzip
import importlib.util
import json
import os
from pathlib import Path
import platform
import random
import struct
import subprocess
import sys

from native_score import COMPILER_COMMIT, H, MAX_BYTES, NativeScore, Q, frame, reference, sha

HERE = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def rational(value):
    value = F(value)
    return [str(value.numerator), str(value.denominator)]


def git(root, *arguments):
    return subprocess.run(["git", "-C", str(root), *arguments], check=True, capture_output=True,
                          env=dict(os.environ, GIT_NO_LAZY_FETCH="1"), timeout=30).stdout


class Checks:
    def __init__(self, kernel):
        self.kernel = kernel
        self.cases, self.widths = [], set()
        self.valid, self.refused = 0, 0

    def check(self, raw, label, valid=True):
        expected = reference(raw)
        require((expected is not None) == valid, "invalid test fixture: " + label)
        results = [self.kernel.invoke(raw) for _ in range(2)]
        status, observed = results[0]
        self.cases.append([label, raw.hex(), status, observed.hex()])
        require(results[0] == results[1], "nondeterministic native result: " + label)
        require((status == 0) == valid, "native status differs: " + label)
        require(observed == (expected if valid else raw), "native bytes differ: " + label)
        if not valid:
            self.refused += 1
            return None
        self.valid += 1
        width = struct.unpack_from("<Q", raw, 16)[0]
        self.widths.add(width)
        return [struct.unpack_from("<q", observed, 72 + 16 * i)[0] for i in range(width)]

    def numeric(self):
        rng = random.Random(2026121503)
        for width in range(1, 257):
            probability = rng.randint(1, Q - 1)
            self.check(frame([rng.randint(-H, H) for _ in range(width)], probability, width % 2), f"width:{width}")
        templates = ([H, -H, 0, 1, -1], [Q, -Q, 3, -3, Q // 2], [H] * 5,
                     [1, 3, -1, -3, 5], [0] * 5)
        for probability in (0, 1, Q // 16, Q // 4, Q // 2 - 1, Q // 2, Q // 2 + 1, 3 * Q // 4, Q - 1, Q):
            for action in (0, 1):
                for index, features in enumerate(templates):
                    self.check(frame(features, probability, action), f"signed-ties:{probability}:{action}:{index}",
                               bool(probability if action else Q - probability))
        for index in range(64):
            width = rng.randint(1, 256)
            self.check(frame([rng.randint(-H, H) for _ in range(width)], rng.randint(1, Q - 1), rng.randint(0, 1)),
                       f"random:{index}")
        raw = frame([0] * 5, Q // 2, 0)
        for index, bad in enumerate((b"", raw[:63], raw[:-1], raw + b"x", b"x" * (MAX_BYTES + 1))):
            self.check(bad, "invalid-length:" + str(index), False)
        for offset, value in ((0, 0), (8, 0), (8, 2), (16, 0), (16, 257), (16, (1 << 64) - 1),
                              (24, Q + 1), (24, (1 << 64) - 1), (32, 2), (40, 1)):
            changed = bytearray(raw)
            struct.pack_into("<Q", changed, offset, value)
            self.check(bytes(changed), f"invalid-header:{offset}:{value}", False)
        for value in (-H - 1, H + 1, -(1 << 63), (1 << 63) - 1):
            self.check(frame([0] * 255 + [value], Q // 2, 1), "last-feature:" + str(value), False)

    def expectations(self):
        probabilities = (F(0), F(1, 2 * Q), F(1, 10), F(1, 3), F(1, 2), F(7, 11), F(2 * Q - 1, 2 * Q), F(1))
        templates = ([Q, -Q, Q // 2, -Q // 2, 0], [H, 0, 0, 0, 0],
                     [1, 3, -1, -3, 5], [-H, H, 1, -1, 0])
        records, max_rounding_error, max_true_error = [], F(0), F(0)
        for true_p in probabilities:
            p_q = round(true_p * Q)
            represented = F(p_q, Q)
            for template, features in enumerate(templates):
                scores = {}
                for action in (0, 1):
                    sampled = represented if action else 1 - represented
                    if sampled:
                        values = self.check(frame(features, p_q, action), f"expectation:{true_p}:{template}:{action}")
                        scores[action] = [F(value, Q) for value in values]
                for reward0, reward1 in ((0, 1), (1, 1), (-3, 7)):
                    for baseline in (0, 2):
                        rewards = (reward0 - baseline, reward1 - baseline)
                        weights = (1 - represented, represented)
                        true_weights = (1 - true_p, true_p)
                        rounding_bound = sum(weights[a] * abs(rewards[a]) for a in (0, 1)) / (2 * Q)
                        support_matches = all(not true_weights[a] or a in scores for a in (0, 1))
                        observed, smooth, target, true_sampler = [], [], [], []
                        for index, feature in enumerate(features):
                            x = F(feature, Q)
                            expectation = sum(weights[a] * scores[a][index] * rewards[a] for a in scores)
                            analytic = represented * (1 - represented) * (reward1 - reward0) * x
                            target_gradient = true_p * (1 - true_p) * (reward1 - reward0) * x
                            error = abs(expectation - analytic)
                            require(error <= rounding_bound, "represented-policy gradient bound failed")
                            true_bound = rounding_bound + abs(x * (reward1 - reward0) * (true_p - represented))
                            require(abs(expectation - target_gradient) <= true_bound, "target-probability bound failed")
                            max_rounding_error = max(max_rounding_error, error)
                            max_true_error = max(max_true_error, abs(expectation - target_gradient))
                            observed.append(rational(expectation)); smooth.append(rational(analytic)); target.append(rational(target_gradient))
                            if support_matches:
                                actual = sum(true_weights[a] * scores[a][index] * rewards[a] for a in scores)
                                mismatch = (true_p - represented) * sum(true_weights[a] * rewards[a] for a in (0, 1)) * x
                                residual_bound = sum(true_weights[a] * abs(rewards[a]) for a in (0, 1)) / (2 * Q)
                                require(abs(actual - target_gradient - mismatch) <= residual_bound,
                                        "behavior-probability mismatch decomposition failed")
                                true_sampler.append({"observed": rational(actual), "mismatch_term": rational(mismatch),
                                                     "residual_bound": rational(residual_bound)})
                        records.append({"true_probability": rational(true_p), "represented_probability_q24": p_q,
                                        "features_q24": list(features), "rewards": [reward0, reward1], "baseline": baseline,
                                        "actual_sampler": "represented_probability", "native_expectation": observed,
                                        "smooth_logit_gradient_at_represented_probability": smooth,
                                        "smooth_logit_gradient_at_true_probability": target,
                                        "rounding_bound_per_coordinate": rational(rounding_bound),
                                        "alternate_true_sampler": true_sampler if support_matches else "support_mismatch_refused"})
        return {"records": records, "comparisons": len(records),
                "max_abs_rounding_error": rational(max_rounding_error),
                "max_abs_true_probability_gradient_error": rational(max_true_error)}

    def clipping(self, output):
        adapter_path = HERE.parent / "cell-hia-state-integration/hia_state.py"
        require(sha(adapter_path.read_bytes()) == "68c0f172ddeed079e85003b188e94e484b65ce36ee5b22b43f43b520739e5123",
                "retained state adapter source differs")
        spec = importlib.util.spec_from_file_location("retained_hia_state", adapter_path)
        state = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(state)
        trace = state.NativeKernel(HERE.parent.parent, output / "trace-cache")
        records = []
        for label, features in (("asymmetric_projection", [8 * Q, 0, 0, 0, 0]),
                                ("unsaturated_control", [Q, -Q, 0, 0, 0])):
            rows = []
            for action in (0, 1):
                raw = self.kernel.score(features, Q // 4, action)
                bounded = trace.transition([0] * 5, raw["scores"], [Q] * 5, 0)
                rows.append({"action": action, "raw": raw, "trace": bounded})
            raw_mean = [F(3, 4) * F(rows[0]["raw"]["scores"][i], Q)
                        + F(1, 4) * F(rows[1]["raw"]["scores"][i], Q) for i in range(5)]
            bounded_mean = [F(3, 4) * F(rows[0]["trace"]["eligibility"][i], Q)
                            + F(1, 4) * F(rows[1]["trace"]["eligibility"][i], Q) for i in range(5)]
            require(raw_mean == [F(0)] * 5, "raw centered-score counterexample differs")
            expected = [F(-1, 2), F(0), F(0), F(0), F(0)] if label == "asymmetric_projection" else [F(0)] * 5
            require(bounded_mean == expected, "trace projection effect differs")
            reward_one_raw = [F(1, 4) * F(rows[1]["raw"]["scores"][i], Q) for i in range(5)]
            reward_one_bounded = [F(1, 4) * F(rows[1]["trace"]["eligibility"][i], Q) for i in range(5)]
            records.append({"label": label, "features_q24": features, "probability_q24": Q // 4,
                            "prior_trace": [0] * 5, "decay_q24": 0, "outcomes": rows,
                            "raw_constant_reward_expectation": list(map(rational, raw_mean)),
                            "bounded_constant_reward_expectation": list(map(rational, bounded_mean)),
                            "raw_action_reward_expectation": list(map(rational, reward_one_raw)),
                            "bounded_action_reward_expectation": list(map(rational, reward_one_bounded)),
                            "uncorrected_action_dependent_baseline_a_cancels_reward_a": [rational(0)] * 5})
        return {"records": records, "trace_native_calls": trace.native_calls, "trace_native_identity": trace.identity,
                "conclusion": "projection and uncorrected action-dependent baselines can bias otherwise correct raw scores"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root, output = args.hepta_root.resolve(), args.output.resolve()
    require(platform.system() == "Linux" and platform.machine() == "x86_64", "Linux x86-64 required")
    require(git(root, "rev-parse", "HEAD").decode().strip() == COMPILER_COMMIT, "compiler revision differs")
    require(not git(root, "status", "--porcelain", "--untracked-files=no"), "compiler checkout is dirty")
    require(not any(k.startswith("HEPTA_HIA_") for k in os.environ), "inherited HIA helper selection")
    output.mkdir(parents=True, exist_ok=False)
    source = (HERE / "score_q24.hepta").read_bytes()
    report = {"schema": "hepta.cell.native-logit-score-qualification.v1", "status": "STARTED",
              "compiler_commit": COMPILER_COMMIT, "seed": 2026121503,
              "host": {"system": platform.system(), "machine": platform.machine(), "python": platform.python_version()},
              "source_sha256": {p.name: sha(p.read_bytes()) for p in
                                (HERE / "score_q24.hepta", HERE / "native_score.py", Path(__file__))},
              "claims": {"fresh_direct_native_build": False, "native_score_arithmetic": False,
                         "exact_two_action_enumeration": False, "probability_quantizer_gradient": False,
                         "whole_recurrent_credit": False, "unbiased_projected_trace": False,
                         "learning_gain": False, "production_adoption": False, "RSI": False}}
    write_json(output / "REPORT.json", report)
    checks = None
    try:
        sys.path.insert(0, str(root))
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        from hepta.hia_program import verify_program
        program = assemble_program(source)
        report["builds"] = {}
        for kind, suffix in (("object", "o"), ("shared", "so")):
            report["builds"][kind] = build_core(program, output / ("score." + suffix), backend="native", kind=kind,
                                               foreign_buffer_exports=(("cell_logit_score", MAX_BYTES),))
        shared = report["builds"]["shared"]
        kernel = NativeScore(output / "score.so", artifact_sha256=shared["artifact_sha256"],
                             source_sha256=sha(source), core_sha256=shared["core_sha256"])
        report["claims"]["fresh_direct_native_build"] = True
        report["native_identity"] = kernel.identity
        write_json(output / "REPORT.json", report)
        checks = Checks(kernel)
        checks.numeric()
        expectations = checks.expectations()
        write_json(output / "EXPECTATIONS.json", expectations)
        clipped = checks.clipping(output)
        write_json(output / "CLIPPING.json", clipped)
        refused = 0
        for changed in (source.replace(b"int.mul.checked", b"int.unregistered", 1),
                        source.replace(b"score8:i64 = call", b"score8:bool = call", 1)):
            try:
                assemble_program(changed)
            except ValueError:
                refused += 1
            else:
                raise ValueError("malformed source accepted")
        require(verify_program(program).canonical_bytes == program.canonical_bytes, "Core changed")
        require(git(root, "rev-parse", "HEAD").decode().strip() == COMPILER_COMMIT, "compiler HEAD changed")
        require(not git(root, "status", "--porcelain", "--untracked-files=no"), "compiler changed during run")
        for item in report["builds"].values():
            require(sha(Path(item["output"]).read_bytes()) == item["artifact_sha256"], "compiled artifact changed")
        for name in ("score_q24.hepta", "native_score.py", "qualify_score.py", "README.md"):
            (output / name).write_bytes((HERE / name).read_bytes())
        report.update(status="PASS_NATIVE_LOGIT_SCORE_AND_EXACT_EXPECTATIONS", valid_cases=checks.valid,
                      rejected_cases=checks.refused, tested_widths=sorted(checks.widths), source_refusals=refused,
                      expectation_comparisons=expectations["comparisons"], max_absolute_integer_error=0,
                      max_abs_rounding_error=expectations["max_abs_rounding_error"],
                      max_abs_true_probability_gradient_error=expectations["max_abs_true_probability_gradient_error"],
                      score_native_calls=kernel.native_calls, trace_native_calls=clipped["trace_native_calls"])
        report["claims"].update(native_score_arithmetic=True, exact_two_action_enumeration=True)
    except Exception as error:
        report.update(status="FAILED", error=repr(error))
        if checks is not None:
            report.update(valid_cases=checks.valid, rejected_cases=checks.refused,
                          score_native_calls=checks.kernel.native_calls)
        raise
    finally:
        if checks is not None:
            corpus = ("\n".join(json.dumps(record, separators=(",", ":")) for record in checks.cases) + "\n").encode()
            (output / "CASES.jsonl.gz").write_bytes(gzip.compress(corpus, mtime=0))
            report["cases_sha256"] = sha(corpus)
        write_json(output / "REPORT.json", report)
    print(json.dumps({key: report[key] for key in ("status", "valid_cases", "rejected_cases", "score_native_calls", "trace_native_calls")}))


if __name__ == "__main__":
    main()
