"""Recount two pinned public OpenWSP compact sample files, without inference.

Usage:
  python -B replication_counts.py LIVE_SAMPLES.jsonl CALIBRATION_SAMPLES.jsonl
  python -B replication_counts.py LIVE_SAMPLES.jsonl CALIBRATION_SAMPLES.jsonl \
    --output replication_counts.json

Inputs must already exist. This script performs no network access, opens no
generation paths named inside the records, does not regrade the published
correctness flags, and runs no model or optimizer. Output publication is
create-only; omit --output to reproduce the JSON on stdout.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import stat
import sys

COMMIT = "8d09276736034f6874bb40e7019247c9541a5551"
REPOSITORY = "openwsp/openwsp"
PINS = {
    "live": {
        "repository_path": "replications/exp8/results/live-runs/codex-20261103/math500/samples.jsonl",
        "bytes": 647664,
        "sha256": "c63cc8ba765236a85b62ac6b4bd063266a2b89d21d5141c9e49861a9bfb89f7f",
        "git_blob_sha1": "95fb942f5ffb1e2d8c274bae7f614dd86e363d56",
        "problems": 500,
        "samples_per_problem": 4,
    },
    "calibration_p50c": {
        "repository_path": "replications/exp8/results/calibration_p50c/samples.jsonl",
        "bytes": 148762,
        "sha256": "62da68586520c812a86d65f9506751643786a19cd78f4400a23a3060e4307fd2",
        "git_blob_sha1": "98d22768aa6dae11740fa7d1fb49ad6328ad5927",
        "problems": 500,
        "samples_per_problem": 1,
    },
}
FIELDS = {
    "problem_id", "sample_index", "answer", "correct", "token_count",
    "finish_reason", "raw_path", "raw_sha256",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(body):
    return hashlib.sha256(body).hexdigest()


def git_blob_sha1(body):
    return hashlib.sha1(b"blob " + str(len(body)).encode("ascii") + b"\0" + body).hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON object key")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError("non-finite JSON constant: " + value)


def identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def read_pinned(path, pin):
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode), "input must be a regular file")
    require(before.st_size == pin["bytes"], "input byte extent differs")
    body = path.read_bytes()
    after = path.lstat()
    require(identity(before) == identity(after), "input changed while reading")
    actual_sha256, actual_blob = sha256(body), git_blob_sha1(body)
    require(len(body) == pin["bytes"] and actual_sha256 == pin["sha256"],
            "input SHA256 or byte extent differs")
    require(actual_blob == pin["git_blob_sha1"], "input Git blob identity differs")
    return body, {
        **pin,
        "actual_sha256": actual_sha256,
        "actual_git_blob_sha1": actual_blob,
        "bytes_verified": len(body),
        "pinned_identities_match": True,
        "source_url": f"https://github.com/{REPOSITORY}/blob/{COMMIT}/{pin['repository_path']}",
    }


def count_records(body, *, problems, samples_per_problem):
    require(body.endswith(b"\n"), "JSONL must end in a newline")
    lines = body.decode("utf-8").splitlines()
    require(len(lines) == problems * samples_per_problem,
            "answer count differs from the complete fixed design")
    groups = {}
    correct = cut = finished = finished_correct = total_tokens = 0
    pairs = set()
    for line in lines:
        require(bool(line), "empty JSONL record")
        row = json.loads(line, object_pairs_hook=unique_object,
                         parse_constant=reject_constant)
        require(type(row) is dict and set(row) == FIELDS, "compact record fields differ")
        problem, index = row["problem_id"], row["sample_index"]
        require(type(problem) is str and bool(problem), "invalid problem id")
        require(type(index) is int and 0 <= index < samples_per_problem,
                "sample index is outside the fixed design")
        require(type(row["correct"]) is bool, "correct must be a boolean input flag")
        require(type(row["token_count"]) is int and 0 <= row["token_count"] <= 32768,
                "token count is outside the fixed evaluation limit")
        require(row["finish_reason"] in ("stop", "length"), "unknown finish reason")
        pair = (problem, index)
        require(pair not in pairs, "duplicate problem/sample pair")
        pairs.add(pair)
        group = groups.setdefault(problem, {})
        group[index] = int(row["correct"])
        correct += int(row["correct"])
        cut += int(row["finish_reason"] == "length")
        finished += int(row["finish_reason"] == "stop")
        finished_correct += int(row["finish_reason"] == "stop" and row["correct"])
        total_tokens += row["token_count"]
    require(len(groups) == problems, "unique problem count differs")
    expected_indices = set(range(samples_per_problem))
    require(all(set(group) == expected_indices for group in groups.values()),
            "a problem lacks the complete distinct sample-index set")
    answers = len(lines)
    per_problem = [
        sum(groups[problem].values()) / samples_per_problem
        for problem in sorted(groups)
    ]
    mean = math.fsum(per_problem) / problems
    require(math.isclose(mean, correct / answers, rel_tol=0, abs_tol=1e-15),
            "per-problem and per-answer means differ under the fixed design")
    se_problem = math.sqrt(
        math.fsum((value - mean) ** 2 for value in per_problem) /
        (problems * (problems - 1))
    )
    se_answer = math.sqrt(mean * (1 - mean) / answers)
    return {
        "answers": answers,
        "unique_problems": len(groups),
        "unique_problem_sample_pairs": len(pairs),
        "samples_per_problem": samples_per_problem,
        "sample_indices": sorted(expected_indices),
        "correct": correct,
        "accuracy": correct / answers,
        "cut_count": cut,
        "cut_share": cut / answers,
        "finished_n": finished,
        "finished_correct": finished_correct,
        "accuracy_finished": finished_correct / finished if finished else None,
        "total_tokens": total_tokens,
        "mean_tokens": total_tokens / answers,
        "problem_cluster_standard_error": se_problem,
        "problem_cluster_standard_error_percentage_points": 100 * se_problem,
        "binomial_per_answer_standard_error": se_answer,
        "binomial_per_answer_standard_error_percentage_points": 100 * se_answer,
    }


def build_report(live, calibration):
    inputs, results = {}, {}
    for name, path in (("live", live), ("calibration_p50c", calibration)):
        pin = PINS[name]
        body, inputs[name] = read_pinned(path, pin)
        results[name] = count_records(
            body, problems=pin["problems"], samples_per_problem=pin["samples_per_problem"]
        )
    return {
        "schema": "hepta.wsp.r21.external-replication-counts.v1",
        "source_repository": REPOSITORY,
        "source_commit": COMMIT,
        "script": {"file": "replication_counts.py", "sha256": sha256(Path(__file__).read_bytes())},
        "inputs": inputs,
        "results": results,
        "formulas": {
            "q_i": "mean of the published correct flags for one problem",
            "problem_standard_error": "sqrt(sum_i((q_i - mean(q))**2) / (N * (N - 1)))",
            "per_answer_binomial_standard_error": "sqrt(p * (1 - p) / answers)",
            "percentage_points": "100 times the corresponding standard error",
        },
        "scope": {
            "deterministic_recount_of_public_compact_records_only": True,
            "published_correct_flags_treated_as_input": True,
            "correct_flags_regraded": False,
            "full_generation_texts_read": False,
            "paths_inside_records_opened": False,
            "network_requests": 0,
            "model_inference_runs": 0,
            "training_runs": 0,
            "agent_editing_runs": 0,
            "sampling_unit_for_problem_standard_error": "problem",
            "editor_run_variance_estimated": False,
            "new_model_replication_claimed": False,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("live_samples", type=Path)
    parser.add_argument("calibration_samples", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = build_report(args.live_samples, args.calibration_samples)
    text = json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"
    if args.output is not None:
        with args.output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
    sys.stdout.write(text)


if __name__ == "__main__":
    main()
