"""Run frozen exact-PSD example inputs and retain independently checked receipts.

Build the repository's example beforehand. This runner never builds or alters it.
Each child process receives exactly the manifest-pinned bytes through stdin.
"""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import time


def save(path, value):
    with path.open("x") as file:
        json.dump(value, file, sort_keys=True, indent=2)
        file.write("\n")


def check_solution(request, result, expected, item, input_sha):
    checks = {
        "explicit_result_profile": result.get("profile") == "hepta.head-exact-psd.row-oracle-result.research.v1",
        "input_digest": result.get("request_sha256") == input_sha,
        "contract_digest": result.get("contract_digest") == item["contract_digest"],
        "objective_digest": result.get("objective_digest") == item["objective_digest"],
        "prior_digest": result.get("prior_digest") == item["prior_digest"],
        "source_head_digest": result.get("source_head_digest") == request["prior"]["head_digest"],
        "independent_candidate_equal": result.get("candidate") == expected,
        "sample_count_equal": result.get("sample_count") == len(request["central_rows"]),
        "sample_coverage_equal": result.get("sample_ids") == sorted(row["sample_id"] for row in request["central_rows"]),
        "original_gram_equal": result.get("gram_q48_decimal") == request["shards"][0]["gram_q48_decimal"],
        "original_rhs_equal": result.get("rhs_q48_decimal") == request["shards"][0]["rhs_q48_decimal"],
        "row_oracle_complete_equal": all(result.get("central_row_oracle", {}).get(key) is True
            for key in ("sample_coverage_equal", "moments_equal", "complete_solution_equal")),
        "candidate_not_installed": result.get("head_installed") is False,
    }
    # This independent exact-arithmetic check re-derives the unchanged ridge
    # residual, outward error bound, and movement from original declared moments.
    d = request["contract"]["feature_width"] + 1
    n = len(request["central_rows"])
    q = 1 << 24
    ridge = n * request["config"]["regularization_q24"] * q
    gram = list(map(int, request["shards"][0]["gram_q48_decimal"]))
    rhs = list(map(int, request["shards"][0]["rhs_q48_decimal"]))
    candidate = result["candidate"]
    prior = request["prior"]
    errors, residuals, delta = [], [], 0
    for action in range(len(request["contract"]["action_ids"])):
        start = action * (d - 1)
        words = candidate["weights_q24"][start:start + d - 1] + [candidate["bias_q24"][action]]
        original = prior["weights_q24"][start:start + d - 1] + [prior["bias_q24"][action]]
        residual = max(abs(sum(gram[i * d + j] * words[j] for j in range(d))
                           + ridge * words[i] - q * rhs[action * d + i] - ridge * original[i])
                       for i in range(d))
        residuals.append(residual)
        errors.append((d * residual + ridge - 1) // ridge)
        delta += sum((new - old) ** 2 for new, old in zip(words, original))
    checks["independent_exact_normal_residual"] = int(result["maximum_normal_residual_q72_decimal"]) == max(residuals)
    checks["independent_exact_error_bound"] = int(result["per_action_error_upper_q24_decimal"]) == max(errors)
    checks["independent_exact_parameter_delta"] = int(result["delta_squared_q48_decimal"]) == delta
    checks["declared_error_budget_satisfied"] = max(errors) <= request["config"]["maximum_per_action_error_q24"]
    checks["declared_movement_budget_satisfied"] = delta <= int(request["config"]["maximum_delta_squared_q48_decimal"])
    return checks


def run(binary, inputs, output, source_commit, timeout):
    binary = binary.resolve(strict=True)
    binary_sha256_before = sha256(binary.read_bytes()).hexdigest()
    manifest_bytes = (inputs / "INPUT_MANIFEST.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    output.mkdir(parents=True, exist_ok=False)
    receipts = []
    for item in manifest["inputs"]:
        raw = (inputs / item["file"]).read_bytes()
        input_sha = sha256(raw).hexdigest()
        if input_sha != item["sha256"]:
            raise ValueError("frozen input digest changed: " + item["file"])
        started = time.perf_counter_ns()
        record = {"input": item["file"], "input_sha256": input_sha, "expected_exit": item["expected_exit"]}
        try:
            process = subprocess.run([str(binary)], input=raw, capture_output=True, timeout=timeout, check=False)
            record["elapsed_ns"] = time.perf_counter_ns() - started
            record["returncode"] = process.returncode
            record["stderr"] = process.stderr.decode(errors="replace")
            record["stdout_sha256"] = sha256(process.stdout).hexdigest()
            (output / (item["file"] + ".stdout")).write_bytes(process.stdout)
            if item["expected_exit"] == 0:
                if process.returncode != 0:
                    record["passed"] = False
                else:
                    candidate_bytes = (inputs / item["expected_candidate"]).read_bytes()
                    if sha256(candidate_bytes).hexdigest() != item["expected_candidate_sha256"]:
                        raise ValueError("frozen expected-candidate bytes changed")
                    checks = check_solution(json.loads(raw), json.loads(process.stdout),
                                            json.loads(candidate_bytes), item, input_sha)
                    record["checks"] = checks
                    record["passed"] = all(checks.values())
            else:
                record["passed"] = process.returncode == item["expected_exit"] and process.stdout == b""
        except (subprocess.TimeoutExpired, ValueError, KeyError, TypeError) as error:
            record.update(passed=False, error=str(error), elapsed_ns=time.perf_counter_ns() - started)
        receipts.append(record)
        save(output / (item["file"] + ".receipt.json"), record)
        print(json.dumps({"input": item["file"], "passed": record["passed"],
                          "returncode": record.get("returncode"), "elapsed_ns": record["elapsed_ns"]}), flush=True)
    binary_sha256_after = sha256(binary.read_bytes()).hexdigest()
    binary_unchanged = binary_sha256_before == binary_sha256_after
    receipt = {"schema": "hepta.pft.exact-psd-native-run.v2", "source_commit_claim": source_commit,
               "binary_path": str(binary), "binary_sha256_before": binary_sha256_before,
               "binary_sha256_after": binary_sha256_after, "binary_unchanged": binary_unchanged,
               "manifest_sha256": sha256(manifest_bytes).hexdigest(),
               "runner_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
               "new_model_forward": False, "task_quality_measured": False,
               "physical_decentralization_measured": False, "receipts": receipts,
               "all_passed": binary_unchanged and all(item["passed"] for item in receipts)}
    save(output / "RUN_RECEIPT.json", receipt)
    return 0 if receipt["all_passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()
    sys.exit(run(args.binary, args.inputs, args.output, args.source_commit, args.timeout))
