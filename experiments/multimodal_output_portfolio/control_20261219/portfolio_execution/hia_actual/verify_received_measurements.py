"""Verify retained original HIA observations; never load or execute native code."""

from collections import Counter
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent
MEASUREMENTS_SHA = "f0ba8c8105f1beed0a15c90fda6a2f3a7e49a9a5517a52260dfc7660be3ff34e"
CORE_SHA = "0ce79ee7f448db9511d3962fa05e7d5c83a69efa9fddbbff177dcd86fbdf3647"
NATIVE_SHA = "61f682cd4c76af7ee14bb3c9934f0687014ae5cd1186e96f28845a7df35079af"
DENOMINATOR = 1 << 40
REJECT = (1 << 32) - 1


def need(value, message):
    if not value:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def check():
    raw = (ROOT / "measurements.json").read_bytes()
    need(digest(raw) == MEASUREMENTS_SHA, "complete service artifact identity")
    pages = [(ROOT / f"measurements.page{i}.txt").read_bytes() for i in range(3)]
    need([len(x) for x in pages] == [65536, 65536, 62914], "original page lengths")
    need(b"".join(pages) == raw, "lossless complete measurement pagination")

    stdout = bytearray()
    for offset in (0, 16384, 32768, 49152, 65536):
        page = json.loads((ROOT / f"measurements_page2_process_{offset}.json").read_bytes())
        need(page["job_id"] == "1a2910263f5-774e-a6d2", "same original page-read process")
        out, err = page["stdout"], page["stderr"]
        part = bytes.fromhex(out["bytes_hex"])
        need(out["offset"] == offset == len(stdout), "contiguous original stdout cursor")
        need(out["next_offset"] == offset + len(part), "exact byte cursor advance")
        need(out["size"] == 70216 and out["eof"] == (offset + len(part) == 70216), "complete original stdout")
        need(err["bytes_hex"] == "" and err["eof"] and err["size"] == 0, "empty original stderr")
        stdout.extend(part)
    need(stdout == (ROOT / "measurements_page2_process.stdout").read_bytes(), "retained raw worker stdout")
    worker = json.loads(stdout)
    need(worker["complete"] is True and worker["tool"] == "hia_read", "original completed read report")
    response = worker["response"]
    need(response["status"] == "completed", "original read response terminal")
    result = response["result"]
    need(result["artifact"]["sha256"] == MEASUREMENTS_SHA, "read report artifact binding")
    need(result["encoding"] == "utf8" and result["next_cursor"] is None, "terminal UTF8 page")
    need(result["content"].encode("utf-8") == pages[2], "original final page content")

    data = json.loads(raw)  # Python preserves the exact unsigned 64-bit integer cases.
    log = json.loads((ROOT.parent / "HIA_OPERATION_LOG.json").read_bytes())
    workload_source = next(x for x in log["operations"] if x["name"] == "artifact_workload")["args"]["source"]["text"]
    need(digest(workload_source.encode()) == data["workload"]["sha256"], "frozen workload source identity")
    workload = json.loads(workload_source)
    observations = data["observations"]
    need(len(workload["cases"]) == len(observations) == data["planned_cases"] == 60, "all frozen cases present")
    need(data["planned_workload_complete"] is True, "original evaluator completeness")
    need(digest((ROOT / "core.json").read_bytes()) == CORE_SHA, "received admitted Core")
    native = (ROOT / "root_lottery.so").read_bytes()
    need(len(native) == 13712 and digest(native) == NATIVE_SHA, "received native image")
    need(data["baseline_artifact"] == data["candidate_artifact"], "same baseline and candidate artifact")
    need(data["baseline_artifact"]["sha256"] == NATIVE_SHA, "evaluated native image identity")

    counts = Counter()
    for index, (case, observation) in enumerate(zip(workload["cases"], observations, strict=True)):
        need(observation["index"] == index, "original workload ordering")
        need(case["function"] == observation["function"] == "choose", "frozen exported function")
        need(case["arguments"] == observation["arguments"], "frozen original arguments")
        draw, count, first, second = case["arguments"]
        need(all(type(x) is int for x in case["arguments"]), "integer arguments without binary64 conversion")
        need(0 <= draw < 1 << 64 and 0 <= count < 1 << 64, "u64 argument domain")
        need(0 <= first < 1 << 32 and 0 <= second < 1 << 32, "u32 identifier domain")
        valid = draw < DENOMINATOR and count <= DENOMINATOR and first < 3 and second < 3
        expected = first if valid and draw < count else second if valid else REJECT
        need(case["expected"] == {"status": "returned", "values": [expected]}, "independent integer threshold semantics")
        counts["valid" if valid else "rejected"] += 1
        for side in ("baseline", "candidate"):
            vm, native_observation = observation[f"{side}_vm"], observation[f"{side}_native"]
            for actual in (vm, native_observation):
                need(actual["status"] == "returned" and actual["values"] == [expected], "actual retained return agrees")
            need(native_observation["mismatch"] is False, "no original native mismatch")
            ledger = vm["ledger"]
            need(ledger["program_sha256"] == ledger["input_sha256"] == CORE_SHA, "reference program binding")
            need(ledger["result"] == expected and ledger["values"] == [expected], "VM ledger agrees")
            need(ledger["source_used"] is False and ledger["word_bits"] == 64, "Core word model")
            need(all(value == 0 for value in ledger["resources"].values()), "no allocation/owner/loan resources used")
            need(ledger["steps"] == (14 if valid else 13), "observed finite Core instruction counts")

    native_totals = {}
    for side in ("baseline", "candidate"):
        native_run = data["native_runs"][side]
        wrapper, reference = native_run["normal"], data["reference_runs"][side]
        for run in (wrapper, reference):
            need(run["started"] and run["returncode"] == 0 and run["termination_confirmed"], "original terminated execution")
            report = run["report"]
            need(report["complete"] and report["planned_cases"] == report["completed_cases"] == 60, "complete original run")
            need(report["warmup"] == 0 and report["repetitions"] == 1, "single original workload pass")
        need(reference["report"]["artifact_sha256"] == CORE_SHA, "reference artifact identity")
        need(reference["report"]["native_code_executed"] is False, "reference is VM execution")
        need(wrapper["report"]["artifact_sha256"] == NATIVE_SHA, "native run identity")
        need(wrapper["report"]["measured_calls"] == 60 and native_run["traps"] == [], "actual native calls")
        need(reference["report"]["observations"] == [o[f"{side}_vm"] for o in observations], "unabridged VM rows")
        need(wrapper["report"]["observations"] == [o[f"{side}_native"] for o in observations], "unabridged native rows")
        total = sum(int(o[f"{side}_native"]["elapsed_ns"]) for o in observations)
        need(total == int(native_run["total_native_ns"]) == int(wrapper["report"]["total_native_ns"]), "retained timing totals")
        native_totals[side] = total
    need(data["metric"] == "artifact_bytes" and data["baseline_value"] == data["candidate_value"] == "13712", "actual fixed objective")
    need(data["outcome"] == "unchanged" and data["improvement_ratio"] == 0, "unchanged same-image outcome")

    return {
        "schema": "hepta.ndu.hia-measurement-reception.v1", "complete": True,
        "measurements_bytes": len(raw), "measurements_sha256": digest(raw),
        "source_sha256": digest(Path(__file__).read_bytes()),
        "original_page_read_job": "x230/1a2910263f5-774e-a6d2",
        "original_page_stdout_sha256": digest(stdout),
        "unique_frozen_cases": 60, "case_categories": dict(counts),
        "retained_native_observations": 120, "retained_VM_observations": 120,
        "return_mismatches": 0, "native_elapsed_ns": native_totals,
        "objective": "artifact_bytes", "baseline_and_candidate_bytes": 13712,
        "outcome": "unchanged", "new_native_executions": 0,
        "new_VM_executions": 0, "adoption_executed": False,
        "performance_improvement_claimed": False,
        "scope": "independent replay of original saved return records and source contract; no whole-language or all-input native proof",
        "remaining_artifact_gaps": ["full_cost_ledger after first page", "native_proof_receipt"],
    }


if __name__ == "__main__":
    print(json.dumps(check(), sort_keys=True, indent=2))
