"""Run a separately pinned proofless PSD ingress and retain exact receipts.

The unchanged original runner supplies shared ridge/candidate checks. Its
legacy profile check is explicitly replaced with a stricter check of this
profile and its characteristic-polynomial admission metadata; no result
object or candidate is normalized or altered before checking.
"""

import argparse
from hashlib import sha1, sha256
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import time


INPUT_SHA256 = "3219153d3d943cf874c36109950007470c72bd3c59cc6f1abfc119d608e51bf9"
REFERENCE_BLOB_SHA1 = "df20240e3319de4e388280f6cb5013b056258ecd"
RESULT_PROFILE = "hepta.head-charpoly-psd.row-oracle-result.research.v1"


def save(path, value):
    with path.open("x", encoding="utf-8") as file:
        json.dump(value, file, sort_keys=True, indent=2)
        file.write("\n")


def load_reference(path):
    raw = path.read_bytes()
    actual = sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if actual != REFERENCE_BLOB_SHA1:
        raise ValueError("original exact-ridge checker source has changed")
    spec = importlib.util.spec_from_file_location("pft_original_exact_receipt_checks", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.check_solution, sha256(raw).hexdigest()


def check_solution(common, request, result, expected, item, input_sha):
    old = common(request, result, expected, item, input_sha)
    # Every numerical, contract, candidate and budget check remains in force.
    # This is an explicitly different protocol, so bind its own exact profile.
    checks = {key: value for key, value in old.items() if key != "explicit_result_profile"}
    checks["explicit_charpoly_result_profile"] = result.get("profile") == RESULT_PROFILE
    shards = result.get("shards", [])
    checks["one_checked_source_per_input_shard"] = len(shards) == len(request["shards"])
    checks["characteristic_polynomial_admission"] = bool(shards) and all(
        shard.get("admission") == "characteristic_polynomial" for shard in shards)
    checks["exact_psd_rank"] = bool(shards) and all(
        shard.get("psd_rank") == item["expected_rank"] for shard in shards)
    checks["proved_prime_count"] = bool(shards) and all(
        shard.get("verification_primes") == item["expected_verification_primes"] for shard in shards)
    checks["no_transmitted_psd_witness"] = all(
        "exact_psd" not in shard and "transform" not in shard for shard in request["shards"])
    return checks


def run(binary, inputs, output, source_commit, timeout, reference):
    common, reference_sha256 = load_reference(reference)
    binary = binary.resolve(strict=True)
    binary_before = sha256(binary.read_bytes()).hexdigest()
    raw_manifest = (inputs / "INPUT_MANIFEST.json").read_bytes()
    if sha256(raw_manifest).hexdigest() != INPUT_SHA256:
        raise ValueError("proofless input manifest identity differs")
    manifest = json.loads(raw_manifest)
    if (manifest["schema"] != "hepta.pft.charpoly-native-inputs.v1"
            or len(manifest["inputs"]) != 13
            or sum(item["expected_exit"] == 0 for item in manifest["inputs"]) != 5):
        raise ValueError("unexpected proofless fixture set")
    output.mkdir(parents=True, exist_ok=False)
    receipts = []
    for item in manifest["inputs"]:
        raw = (inputs / item["file"]).read_bytes()
        input_sha = sha256(raw).hexdigest()
        if input_sha != item["sha256"]:
            raise ValueError("frozen proofless input bytes differ")
        started = time.perf_counter_ns()
        record = {"input": item["file"], "input_sha256": input_sha,
                  "expected_exit": item["expected_exit"]}
        try:
            process = subprocess.run([str(binary)], input=raw, capture_output=True,
                                     timeout=timeout, check=False)
            record.update(elapsed_ns=time.perf_counter_ns() - started,
                          returncode=process.returncode, stderr=process.stderr.decode(errors="replace"),
                          stdout_sha256=sha256(process.stdout).hexdigest())
            (output / (item["file"] + ".stdout")).write_bytes(process.stdout)
            if item["expected_exit"] == 0:
                record["passed"] = False
                if process.returncode == 0:
                    candidate_raw = (inputs / item["expected_candidate"]).read_bytes()
                    if sha256(candidate_raw).hexdigest() != item["expected_candidate_sha256"]:
                        raise ValueError("independently derived original candidate changed")
                    checks = check_solution(common, json.loads(raw), json.loads(process.stdout),
                                            json.loads(candidate_raw), item, input_sha)
                    record.update(checks=checks, passed=all(checks.values()))
            else:
                checks = {"expected_failure_exit": process.returncode == item["expected_exit"],
                          "no_candidate_stdout": process.stdout == b""}
                rejection_stage = item.get("stderr_contains")
                if item.get("purpose") in {"forbidden_exact_witness", "forbidden_null_transform"}:
                    rejection_stage = "charpoly profile does not accept PSD witness fields"
                if rejection_stage:
                    checks["expected_rejection_stage"] = rejection_stage in record["stderr"]
                record.update(checks=checks, passed=all(checks.values()))
        except (subprocess.TimeoutExpired, ValueError, KeyError, TypeError, IndexError) as error:
            record.update(passed=False, error=str(error), elapsed_ns=time.perf_counter_ns() - started)
        receipts.append(record)
        save(output / (item["file"] + ".receipt.json"), record)
        print(json.dumps({"input": item["file"], "passed": record["passed"],
                          "returncode": record.get("returncode"), "elapsed_ns": record["elapsed_ns"]}), flush=True)
    binary_after = sha256(binary.read_bytes()).hexdigest()
    receipt = {"schema": "hepta.pft.charpoly-native-run.v1", "source_commit_claim": source_commit,
               "binary_sha256_before": binary_before, "binary_sha256_after": binary_after,
               "binary_unchanged": binary_before == binary_after,
               "manifest_sha256": INPUT_SHA256, "reference_checker_git_blob_sha1": REFERENCE_BLOB_SHA1,
               "reference_checker_sha256": reference_sha256,
               "runner_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
               "new_model_forward": False, "task_quality_measured": False,
               "physical_decentralization_measured": False, "candidate_installed": False,
               "receipts": receipts,
               "all_passed": binary_before == binary_after and all(x["passed"] for x in receipts)}
    save(output / "RUN_RECEIPT.json", receipt)
    return 0 if receipt["all_passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--reference-checker", type=Path,
                        default=Path(__file__).resolve().parent.parent / "automatic_congruence/run_native_fixtures.py")
    args = parser.parse_args()
    sys.exit(run(args.binary, args.inputs, args.output, args.source_commit, args.timeout,
                 args.reference_checker))
