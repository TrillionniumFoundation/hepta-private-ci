#!/usr/bin/env python3
"""Recheck retained evidence only; never import or execute the scientific sources."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import time
import zipfile

PINS = {
    "stage1-v2": {
        "receipt": "b597a51dd7867723f2550066028ad821681b2b68b354f4def12080f091603bda",
        "archive": "8662e367d3a89df75c072493e7c39b53bee2c32ad087b72b78c7cc1899b72e9b",
        "members": 55,
        "source_files": 25,
        "freeze": "1ff9f0a405acf1a87e30751f18190acfb81bc94e73ad689e6a4a81e37d1b14db",
    },
    "gaussian-first": {
        "receipt": "dc4a0d5930ae9710de39dce9233a050c156feda6601d001a30005fcf81ed40ed",
        "archive": "049db8d675abe596a1f547630e3c443675d091720b5a4a6ca7fedfd167f8920b",
        "members": 12,
        "source_files": 7,
        "freeze": "6523590d827479d611a7a88af7e289413ae06f3d25bc084e859eab9077696cb3",
    },
}
COUNT_KEYS = ("attempts", "original_invocations", "original_returns", "original_raises",
              "wrapper_returns", "blocked_before_original", "evidence_failures")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value, name):
    if not value:
        raise ValueError(name)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def archive_check(receipt, data, pin):
    require(digest(data) == pin["archive"] == receipt["archive"]["sha256"], "archive identity")
    require(len(data) == receipt["archive"]["bytes"], "archive byte length")
    z = zipfile.ZipFile(__import__("io").BytesIO(data))
    names = z.namelist()
    require(len(names) == len(set(names)) == pin["members"], "unique archive members")
    require(z.testzip() is None, "ZIP CRC")
    roster = receipt["archive"]["files"]
    require(set(names) == {x["path"] for x in roster}, "archive roster")
    for row in roster:
        raw = z.read(row["path"])
        require(len(raw) == row["bytes"] and digest(raw) == row["sha256"], "member " + row["path"])
    source = receipt["source_files"]
    require(len(source) == pin["source_files"], "source roster size")
    for row in source:
        raw = z.read("source/" + row["path"])
        require(len(raw) == row["bytes"] and digest(raw) == row["sha256"], "source " + row["path"])
    require(receipt["returncode"] == 0 and receipt["scientific_launches"] == 1, "one successful launch")
    require(receipt["additional_consensus_credit"] == 0 and not receipt["native_adoption"], "scope")
    return z


def balanced(counts):
    for name, c in counts.items():
        require(c["attempts"] == c["original_invocations"], "no blocked original " + name)
        require(c["original_invocations"] == c["original_returns"] + c["original_raises"], "balanced " + name)
        require(c["wrapper_returns"] == c["original_returns"], "return correspondence " + name)
        require(c["blocked_before_original"] == c["evidence_failures"] == 0, "observer fault " + name)
    return {key: sum(c[key] for c in counts.values()) for key in COUNT_KEYS}


def check_stage_trace(z, prefix, audit):
    storage = audit["trace_storage"]
    raw_segments = {s["path"]: z.read(prefix + s["path"]) for s in storage["segments"]}
    all_raw = b"".join(raw_segments.values())
    records, positions, events, captures = [], {}, [], {}
    global_offset = 0
    for path, raw in raw_segments.items():
        offset = 0
        for line in raw.splitlines(keepends=True):
            require(line.endswith(b"\n"), "complete JSONL record")
            r = json.loads(line)
            require(r["trace_sequence"] == len(records) + 1, "ordered trace sequence")
            positions[r["trace_sequence"]] = (path, offset, global_offset, line)
            records.append(r)
            if r["record_type"] == "event":
                events.append(r["event"])
            else:
                require(r["record_type"] == "capture", "known record kind")
                c = r["capture"]
                key = (c["call_id"], c["function"], c["suffix"])
                require(key not in captures, "unique capture")
                captures[key] = (r["trace_sequence"], c)
            offset += len(line)
            global_offset += len(line)
    require(len(records) == storage["records_accepted"], "record count")
    require(len(events) == storage["events_accepted"] and len(captures) == storage["captures_accepted"], "record partition")
    require(len(all_raw) == storage["trace_bytes_written"], "trace bytes")
    staged, calls, returns, raises = set(), {}, Counter(), Counter()
    beginnings, terminals = Counter(), {}
    for e in events:
        kind = e["kind"]
        if kind == "value_staged":
            key = (e["call_id"], e["function"], e["suffix"])
            require(key in captures and key not in staged, "capture staging")
            sequence, c = captures[key]
            payload = canonical(c)
            loc = e["locator"]
            path, offset, whole_offset, line = positions[sequence]
            require(loc["trace_sequence"] == sequence and loc["stream"] == path, "capture address")
            require(loc["offset"] == offset and loc["global_trace_offset"] == whole_offset, "capture offset")
            require(loc["bytes"] == len(line) and loc["sha256"] == digest(line), "capture record identity")
            require(e["bytes"] == len(payload) and e["payload_sha256"] == loc["payload_sha256"] == digest(payload), "capture payload identity")
            staged.add(key)
        elif kind == "call_begin":
            cid = e["call_id"]
            require(cid not in calls, "unique full call")
            calls[cid] = e["function"]
            beginnings[e["function"]] += 1
        elif kind in ("original_returned", "original_raised"):
            cid = e["call_id"]
            require(cid in calls and cid not in terminals and calls[cid] == e["function"], "full completion")
            terminals[cid] = kind
            (returns if kind == "original_returned" else raises)[e["function"]] += 1
    require(staged == set(captures), "all captures staged")
    require(set(calls) == set(terminals), "all full calls completed")
    for cid, name in calls.items():
        require((cid, name, "arguments") in captures, "full input evidence")
        suffix = "return" if terminals[cid] == "original_returned" else "exception"
        require((cid, name, suffix) in captures, "full output evidence")
    for name, c in audit["counts"].items():
        if c["mode"] == "full":
            require((beginnings[name], returns[name], raises[name]) ==
                    (c["attempts"], c["original_returns"], c["original_raises"]), "full count " + name)
    markers = sorted(n for n in z.namelist() if n.startswith(prefix + "checkpoints/") and n.endswith(".json"))
    require(len(markers) == storage["checkpoint_returns"] == storage["checkpoint_attempts"], "checkpoint count")
    last = None
    for index, path in enumerate(markers, 1):
        marker = json.loads(z.read(path))
        require(marker["checkpoint_index"] == index, "checkpoint order")
        parts = []
        for s in marker["segments"]:
            raw = raw_segments[s["path"]][:s["bytes"]]
            require(len(raw) == s["bytes"] and digest(raw) == s["sha256"], "checkpoint segment prefix")
            parts.append(raw)
        raw = b"".join(parts)
        require(len(raw) == marker["trace_bytes"] and digest(raw) == marker["trace_prefix_sha256"], "checkpoint prefix")
        require(raw.count(b"\n") == marker["trace_sequence"], "checkpoint record boundary")
        last_event = records[marker["trace_sequence"] - 1]["event"]
        require(last_event["kind"] == "checkpoint_requested" and last_event["state"] == marker["state_at_checkpoint"], "checkpoint state")
        last = marker
    require(last["trace_sequence"] == len(records) and last["trace_bytes"] == len(all_raw), "terminal coverage")
    require(last["state_at_checkpoint"]["counts"] == audit["counts"], "terminal counts")
    require(not audit["audit_faults"] and not audit["incomplete_calls"], "no retained incomplete calls")
    require(not last["state_at_checkpoint"]["active_calls"], "empty terminal active set")
    require(storage["all_accepted_records_checkpointed"] and storage["normal_terminal_trace_complete"], "normal complete checkpoint")
    require(not storage["partial_append_possible"] and storage["records_after_last_successful_checkpoint"] == 0, "no trace suffix")
    require(storage["terminal_readback"]["sha256"] == digest(all_raw), "terminal trace digest")
    return {"totals": balanced(audit["counts"]), "full_calls": len(calls), "records": len(records),
            "events": len(events), "captures": len(captures), "checkpoint_prefixes": len(markers),
            "trace_bytes": len(all_raw), "trace_sha256": digest(all_raw),
            "aggregate_calls_individually_reconstructed": False}



from fractions import Fraction

BRIDGE_PIN = {
    "receipt": "d2d4f70ada6539f1a99b56ac5996f9dfd483f2312451f81a8f78cad436a1a939",
    "archive": "d59909c3fc956cf025b5189d508c7d1a07d6d31fe894c976a26fecb3aaa621c7",
    "members": 80,
    "source_files": 16,
    "freeze": "1ede0390c3bbaa6c93725b1b0ac56c6fae891a6b7c423dbb85eeecf22340f286",
}


def frac(value):
    require(type(value) is dict and set(value) == {"__fraction__"}, "retained fraction tag")
    pair = value["__fraction__"]
    require(type(pair) is list and len(pair) == 2, "retained fraction shape")
    return Fraction(int(pair[0]), int(pair[1]))


def bridge(z, receipt):
    worker = json.loads(z.read("output/WORKER_RESULT.json"))
    supervisor = json.loads(z.read("output/SUPERVISOR_RESULT.json"))
    require(worker == receipt["worker"] == supervisor["worker"], "worker equality")
    require(supervisor == receipt["supervisor"], "supervisor equality")
    for name, key in (("WORKER_RESULT.json", "worker_file_sha256"),
                      ("SUPERVISOR_RESULT.json", "supervisor_file_sha256")):
        require(digest(z.read("output/" + name)) == receipt[key], "result identity")
    freeze_raw = z.read("source/fixed_gate_bridge_v1/SOURCE_FREEZE.json")
    require(digest(freeze_raw) == BRIDGE_PIN["freeze"] == receipt["runner_freeze_sha256"],
            "frozen source identity")
    freeze = json.loads(freeze_raw)
    require(worker["source_before"] == worker["source_after"] and worker["source_unchanged"],
            "runtime source unchanged")
    for label, row in freeze["files"].items():
        prefix = "source/fixed_gate_bridge_v1/"
        if row["root"] == "dependency":
            prefix += "frozen_dependencies/"
        raw = z.read(prefix + row["file"])
        require(len(raw) == row["bytes"] and digest(raw) == row["sha256"], "frozen file " + label)
        require(worker["source_before"][label] == row["sha256"], "runtime source " + label)
    require(worker["status"] == "functional_plan_passed" and worker["frozen_functional_plan_observed"],
            "frozen functional plan")
    require(worker["successful_training_cases"] == 2 and worker["observed_inconclusive_cases"] == 2
            and worker["zero_weight_noop_cases"] == 1, "outcome partition")
    require(worker["additional_consensus_credit"] == 0 and not worker["native_activation"]
            and worker["independent_model_quality_experiments"] == 0, "scope")
    trace = check_stage_trace(z, "output/", worker["audit"])
    expected = [
        ("one_basis", "gap_passed", 5, 6),
        ("two_basis", "gap_passed", 3, 4),
        ("zero_weight", "zero_weight_noop", 0, 1),
        ("precision_inconclusive", "inconclusive_count_precision", 0, 1),
        ("reference_budget_inconclusive", "inconclusive_reference", 0, 1),
    ]
    require(len(worker["cases"]) == len(worker["frozen_fixtures"]) == len(expected), "five fixed cases")
    summaries, saved_files = [], 0
    for case, fixture, exp in zip(worker["cases"], worker["frozen_fixtures"], expected):
        require((case["name"], case["status"], case["updates_completed"],
                 case["reference_attempts"]) == exp, "case outcome " + exp[0])
        require(case["expected_status_observed"] and case["name"] == fixture["name"], "fixture binding")
        require(json.loads(z.read("output/" + case["name"] + "_RESULT.json")) == case,
                "retained case result")
        delta, retention = frac(fixture["delta"]), frac(fixture["retention"])
        prior = None
        for k in range(case["updates_completed"] + 1):
            name = "output/" + case["name"] + "/candidate_%03d.json" % k
            raw, saved = z.read(name), json.loads(z.read(name))
            require(saved["case"] == case["name"] and saved["updates_completed"] == k,
                    "ordered saved candidate")
            require(saved["basis_identity"] == case["basis_identity"], "saved basis identity")
            coefficients = [[frac(v) for v in row] for row in saved["exact_coefficients"]]
            require(len(coefficients) == len(saved["binary64_hex"]), "saved row dimensions")
            for j, row in enumerate(coefficients):
                require(sum(row, Fraction()) == 1 and all(v >= delta for v in row), "saved simplex")
                require(len(row) == len(saved["binary64_hex"][j]), "saved column dimensions")
                for v, hx in zip(row, saved["binary64_hex"][j]):
                    require(Fraction.from_float(float.fromhex(hx)) == v, "actual binary64 exact value")
                if prior is not None:
                    require(all(v >= retention * old for v, old in zip(row, prior[j])),
                            "saved parent retention")
            prior = coefficients
            saved_files += 1
        current = case["current_candidate"]
        require(current["sha256"] == digest(raw) and current["bytes"] == len(raw),
                "final saved byte identity")
        require(current["candidate_identity"] == saved["candidate_identity"]
                and current["readback_equal"] and current["semantic_readback_verified"],
                "current saved identity")
        last = case["last_fresh_gap"]
        gap_mean = None
        if last is not None:
            require(last["candidate_identity"] == current["candidate_identity"]
                    and last["at_updates_completed"] == case["updates_completed"], "fresh current gap")
            require(not last["local_shard_means_combined"], "global raw statistics")
            stat = last["statistics"]["fields"]
            weight = frac(stat["total_weight"])
            require(weight > 0, "positive gap weight")
            gap_mean = frac(stat["gap_upper_raw"]) / weight
            if case["status"] == "gap_passed":
                require(gap_mean <= frac(fixture["epsilon"]), "retained stopping inequality")
        require(case["no_actual_log_nll_evaluations"] and not case["model_quality_evaluated"]
                and not case["native_pon_eligible"], "case scope")
        summaries.append({"name":case["name"], "status":case["status"],
                          "updates_completed":case["updates_completed"],
                          "reference_attempts":case["reference_attempts"],
                          "saved_coefficients":[[str(v) for v in row] for row in prior],
                          "gap_upper_mean_exact":None if gap_mean is None else str(gap_mean),
                          "gap_upper_mean_approx":None if gap_mean is None else float(gap_mean),
                          "current_gap_identity_verified":last is not None})
    decisions, accepted, progress_details = Counter(), 0, []
    for segment in worker["audit"]["trace_storage"]["segments"]:
        for line in z.read("output/" + segment["path"]).splitlines():
            record = json.loads(line)
            if record["record_type"] != "capture":
                continue
            c = record["capture"]
            if c["suffix"] != "return":
                continue
            if c["function"] == "bounds.current_decision":
                decisions[c["value"]] += 1
            if c["function"] == "bounds.saved_progress":
                value = c["value"]
                require(value["accepted"] and value["requires_current_decision_update_required"],
                        "accepted current update")
                combined = frac(value["combined_raw_error"])
                require(combined == frac(value["inner_gap_raw"])
                        + frac(value["surrogate_error_raw_upper"]), "saved error decomposition")
                require(combined <= frac(value["raw_error_allowance"]), "saved error allowance")
                require(frac(value["mean_descent_lower_if_both_gates_pass"]) == Fraction(1, 37748736),
                        "declared conditional progress bound")
                accepted += 1
                progress_details.append({"call_id":c["call_id"], "combined_raw_error":str(combined),
                                         "raw_error_allowance":str(frac(value["raw_error_allowance"]))})
    require(decisions == Counter(update_required=8, gap_passed=2, inconclusive_count_precision=1),
            "decision partition")
    require(accepted == 8 and saved_files == 13, "accepted update and persisted candidate counts")
    return {"trace":trace, "cases":summaries, "decisions":dict(decisions),
            "accepted_progress_records":progress_details, "saved_candidate_files":saved_files,
            "source_files":len(receipt["source_files"]),
            "reference_or_training_algorithms_reexecuted":False,
            "retained_scalar_inequalities_and_saved_parameter_values_rechecked":True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("receipt", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    start = time.perf_counter_ns(), time.process_time_ns()
    raw, data = args.receipt.read_bytes(), args.archive.read_bytes()
    require(digest(raw) == BRIDGE_PIN["receipt"], "receipt identity")
    receipt = json.loads(raw)
    z = archive_check(receipt, data, BRIDGE_PIN)
    details = bridge(z, receipt)
    result = {"schema":"pft.fixed-gate-bridge-retained-evidence-check.v1", "status":"verified",
              "scientific_functions_executed":0, "source_imports":0,
              "source_files_reexecuted":0, "model_numerics_recomputed":False,
              "scope":"retained bytes, source pins, complete trace and captures, saved binary64 values, recorded gate inequalities",
              "receipt_sha256":digest(raw), "archive_sha256":digest(data), "details":details,
              "checker_sha256":digest(Path(__file__).read_bytes()),
              "checker_cost_before_final_encoding":{"wall_ns":time.perf_counter_ns()-start[0],
                                                      "cpu_ns":time.process_time_ns()-start[1]}}
    with args.output.open("x") as stream:
        json.dump(result, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()

