"""Audit retained HIA receipts/pages without any remote execution or JavaScript integers."""
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(name):
    return json.loads((HERE/name).read_text())


def reference(arguments):
    packed, floors, cost, budget = arguments
    assert all(type(value) is int and 0 <= value < 2**64 for value in arguments)
    q = [(packed // 2**(16*i)) % 65536 for i in range(4)]
    f = [(floors // 2**(16*i)) % 65536 for i in range(4)]
    utility = sum(q)+4*min(q)
    flags = sum(2**i for i in range(4) if q[i] < f[i]) + (16 if cost > budget else 0)
    return 32*utility+flags


def _prefix_details(text):
    """Return only complete top-level JSON values; never repair a truncated value."""
    if not text:
        return {}, False, None
    decoder, values, pos = json.JSONDecoder(), {}, 0
    assert text.startswith("{")
    pos = 1
    while True:
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if pos == len(text):
            return values, False, None
        if text[pos] == "}":
            assert not text[pos+1:].strip()
            return values, True, None
        pending = None
        try:
            key, end = decoder.raw_decode(text, pos)
            assert isinstance(key, str) and key not in values
            pos = end
            while pos < len(text) and text[pos].isspace():
                pos += 1
            if pos == len(text):
                return values, False, None
            assert text[pos] == ":"
            pos += 1
            while pos < len(text) and text[pos].isspace():
                pos += 1
            pending = (key, pos)
            value, end = decoder.raw_decode(text, pos)
        except json.JSONDecodeError:
            return values, False, pending
        pos = end
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if pos == len(text):
            return values, False, pending
        values[key] = value
        if text[pos] == ",":
            pos += 1
        elif text[pos] != "}":
            raise AssertionError("invalid JSON separator")


def prefix_fields(text):
    fields, complete, _ = _prefix_details(text)
    if complete:
        assert json.loads(text) == fields
    return fields, complete


def prefix_array_items(text, key):
    """Inspect complete array elements without inventing a closing delimiter."""
    fields, _, pending = _prefix_details(text)
    if key in fields:
        assert isinstance(fields[key], list)
        return fields[key], True
    if pending is None or pending[0] != key:
        return [], False
    decoder, items, pos = json.JSONDecoder(), [], pending[1]
    if pos == len(text):
        return items, False
    assert text[pos] == "["
    pos += 1
    while True:
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if pos == len(text):
            return items, False
        if text[pos] == "]":
            assert not items
            return items, True
        try:
            value, end = decoder.raw_decode(text, pos)
        except json.JSONDecodeError:
            return items, False
        # A scalar at the transport boundary may still be only a numeric prefix.
        while end < len(text) and text[end].isspace():
            end += 1
        if end == len(text):
            return items, False
        assert text[end] in ",]"
        items.append(value)
        if text[end] == "]":
            return items, True
        pos = end+1


def unsigned_decimal(value):
    assert isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]*", value)
    return int(value)


def pages(part, artifact, kind="measurements"):
    assert kind in ("measurements", "cost_ledger")
    found = {}
    for path in sorted(HERE.glob(f"{kind}_part{part}_page*.json")):
        envelope = json.loads(path.read_text())
        result = envelope.get("result", {})
        if envelope.get("status") != "completed" or "content" not in result:
            continue
        assert result["artifact"] == artifact and result["encoding"] == "utf8"
        index = int(re.fullmatch(rf"{kind}_part\d+_page(\d+).*\.json", path.name).group(1))
        if index in found:
            previous = found[index][1]
            assert previous["content"] == result["content"]
            assert previous["next_cursor"] == result["next_cursor"]
        else:
            found[index] = (path, result)
    selected, index = [], 0
    while index in found:
        selected.append(found[index])
        if found[index][1]["next_cursor"] is None:
            break
        index += 1
    text = "".join(result["content"] for _, result in selected)
    complete = bool(selected) and selected[-1][1]["next_cursor"] is None
    if complete:
        assert max(found) == len(selected)-1
        assert digest(text.encode()) == artifact["sha256"]
    fields, json_complete = prefix_fields(text)
    if complete:
        assert json_complete
    return fields, {"retained_artifact": artifact, "available_prefix_bytes": len(text.encode()),
                    "available_prefix_sha256": digest(text.encode()),
                    "whole_artifact_sha256_verified": complete,
                    "complete_top_level_fields": list(fields),
                    "missing_page_index": None if complete else len(selected),
                    "orphaned_completed_page_indices": sorted(set(found)-set(range(len(selected)))),
                    "next_cursor": selected[-1][1]["next_cursor"] if selected else None,
                    "pages": [{"path": path.name, "bytes": path.stat().st_size,
                               "sha256": digest(path.read_bytes())} for path, _ in selected]}, text


def inspect_cost_prefix(part, artifact, context):
    fields, recovery, text = pages(part, artifact, "cost_ledger")
    if "context" in fields:
        assert fields["context"] == context
    reported = fields.get("context_tool_wall_ns_before_evaluation")
    if reported is not None:
        unsigned_decimal(reported)
    if fields.get("adoption_wall_ns") is not None:
        unsigned_decimal(fields["adoption_wall_ns"])
    entries, entries_complete = prefix_array_items(text, "entries")
    previous_sequence, global_prefix_ns, context_prefix_ns = 0, 0, 0
    context_counts = {}
    for row in entries:
        sequence = row["sequence"]
        assert type(sequence) is int and sequence > previous_sequence
        previous_sequence = sequence
        assert isinstance(row["request_id"], str) and row["request_id"]
        assert isinstance(row["tool"], str) and row["tool"]
        assert isinstance(row["status"], str) and row["status"]
        assert row["context_id"] is None or isinstance(row["context_id"], str)
        assert isinstance(row["details"], dict)
        duration = unsigned_decimal(row["wall_ns"])
        global_prefix_ns += duration
        if row["context_id"] == context["id"]:
            context_prefix_ns += duration
            key = row["tool"]+":"+row["status"]
            context_counts[key] = context_counts.get(key, 0)+1
    return {"recovery": recovery, "complete_entries_array_recovered": entries_complete,
            "complete_prefix_entries_checked": len(entries),
            "prefix_entry_wall_ns_all_contexts": str(global_prefix_ns),
            "prefix_entry_wall_ns_exact_context": str(context_prefix_ns),
            "prefix_exact_context_tool_counts": context_counts,
            "context_tool_wall_ns_reported_before_evaluation": reported,
            "context_cost_reconciled": False,
            "reconciliation_status": ("full_bytes_recovered_schema_reconciliation_pending"
                                      if recovery["whole_artifact_sha256_verified"]
                                      else "awaiting_full_ledger"),
            "external_costs_known": False}


def read_observations():
    observations = []
    for request in read("READ_REQUESTS.json")["requests"]:
        path = HERE/request["latest_local_response"]
        envelope = json.loads(path.read_text())
        if request["status"].startswith("completed"):
            assert envelope["status"] == "completed"
        else:
            assert envelope["status"] == request["status"]
            assert envelope["operation"] == request["operation"]
        observations.append({"part": request["part"], "purpose": request["purpose"],
                             "status": envelope["status"], "operation": request.get("operation"),
                             "latest_response": path.name, "sha256": digest(path.read_bytes())})
    return observations


def main():
    manifest, partition = read("MANIFEST.json"), read("PARTITION_MANIFEST.json")
    for row in manifest["files"]:
        raw = (HERE/row["path"]).read_bytes()
        assert len(raw) == row["bytes"] and digest(raw) == row["sha256"]
    original = read("workload.json")
    workloads = [read(f"workload.part{part}.json") for part in range(2)]
    combined = dict(workloads[0]); combined["cases"] = sum((w["cases"] for w in workloads), [])
    assert (json.dumps(combined, indent=2, sort_keys=True)+"\n").encode() == (HERE/"workload.json").read_bytes()
    assert len(original["cases"]) == 512
    for row, workload in zip(partition["partitions"], workloads):
        raw = (HERE/row["path"]).read_bytes()
        assert len(raw) == row["bytes"] and digest(raw) == row["sha256"]
        assert len(workload["cases"]) == 256
    flags = set()
    for case in original["cases"]:
        value = reference(case["arguments"])
        assert case["expected"] == {"status": "returned", "values": [value]}
        assert value < 2**24
        flags.add(value % 32)
    assert flags == set(range(32))
    parts = []
    for part, workload in enumerate(workloads):
        context = read(f"context_part{part}_response.json")["result"]["context"]
        emit = read(f"emit_part{part}_observed.json")
        evaluation = read(f"evaluate_part{part}_observed.json")
        assert emit["status"] == evaluation["status"] == "completed"
        er = evaluation["result"]
        assert all(er[key] is True for key in ("planned_workload_complete", "report_complete", "termination_confirmed"))
        assert er["adopted"] is False and er["outcome"] == "unchanged"
        assert er["baseline_artifact"] == er["candidate_artifact"] == emit["result"]["native_artifact"]
        checks = {}
        for phase, claim in (("admission", "core_admission"), ("encoding", "encoding_check")):
            name = f"{phase}_part{part}_response.json"
            if phase == "encoding" and part == 1:
                name = "encoding_part1_observed.json"
            receipt = read(name)
            assert receipt["status"] == "completed"
            check = receipt["result"]["checks"][0]
            assert check["claim"] == claim and check["status"] == "proved"
            assert check["subject"]["context"] == context
            assert check["global_safety_proved"] is False
            checks[claim] = {"receipt": receipt["result"]["verification_receipt"], "domain": check["domain"]}
        fields, recovery, _ = pages(part, er["measurements"])
        native = {}
        if "native_runs" in fields:
            assert fields["context"] == context
            assert fields["baseline_artifact"] == er["baseline_artifact"]
            assert fields["candidate_artifact"] == er["candidate_artifact"]
            for name in ("baseline", "candidate"):
                runs = fields["native_runs"][name]
                normal = runs["normal"]
                assert normal["started"] is normal["termination_confirmed"] is True
                assert normal["status"] == "returned" and normal["returncode"] == 0
                assert runs["traps"] == []
                unsigned_decimal(normal["wall_ns"])
                run = normal["report"]
                assert run["schema"] == "hepta.hia.agent.native-observation.v1"
                assert run["complete"] is True
                assert run["completed_cases"] == run["planned_cases"] == run["measured_calls"] == 256
                assert run["repetitions"] == 1 and run["warmup"] == 0
                assert run["artifact_sha256"] == emit["result"]["native_artifact"]["sha256"]
                assert len(run["observations"]) == 256
                for case, actual in zip(workload["cases"], run["observations"]):
                    assert actual["mismatch"] is False
                    assert {k: actual[k] for k in ("status", "values")} == case["expected"]
                total_ns = sum(unsigned_decimal(row["elapsed_ns"]) for row in run["observations"])
                assert total_ns == unsigned_decimal(run["total_native_ns"])
                assert total_ns == unsigned_decimal(runs["total_native_ns"])
                native[name] = {"cases_independently_compared": 256, "mismatches": 0,
                                "native_ns_including_ffi": total_ns, "timing_scope": run["timing_scope"]}
        vm_cases = 0
        if recovery["whole_artifact_sha256_verified"]:
            assert len(fields["observations"]) == 256
            for index, (case, actual) in enumerate(zip(workload["cases"], fields["observations"])):
                assert actual["index"] == index and actual["function"] == case["function"]
                assert actual["arguments"] == case["arguments"]
                for name in ("baseline_vm", "candidate_vm", "baseline_native", "candidate_native"):
                    assert {k: actual[name][k] for k in ("status", "values")} == case["expected"]
                    if name.endswith("_native"):
                        assert actual[name]["mismatch"] is False
                        unsigned_decimal(actual[name]["elapsed_ns"])
                        continue
                    ledger = actual[name]["ledger"]
                    assert ledger["schema"] == "hepta.hia.program-execution.v1"
                    assert ledger["function"] == case["function"] and ledger["word_bits"] == 64
                    assert ledger["program_sha256"] == emit["result"]["candidate"]["sha256"]
                    assert ledger["input_sha256"] == ledger["program_sha256"]
                    assert {k: ledger[k] for k in ("status", "values")} == case["expected"]
                    assert ledger["claims"]["finite_core_execution"] is True
                    assert ledger["claims"]["backend_refinement_proved"] is False
                    assert ledger["claims"]["whole_language_soundness_proved"] is False
                    assert all(type(value) is int and value >= 0 for value in ledger["resources"].values())
                vm_cases += 1
        cost = inspect_cost_prefix(part, er["full_cost_ledger"], context)
        parts.append({"part": part, "context": context, "native_artifact": emit["result"]["native_artifact"],
                      "build_receipt": emit["result"]["build_receipt"], "proof_checks": checks,
                      "evaluation_receipt": er["evaluation_receipt"], "evaluation_terminal": True,
                      "evaluation_outcome": er["outcome"], "adopted": False, "planned_cases": 256,
                      "measurement_recovery": recovery, "native_checks": native,
                      "vm_cases_independently_compared": vm_cases,
                      "full_cost_ledger": er["full_cost_ledger"], "full_cost_ledger_locally_verified": False,
                      "cost_ledger_inspection": cost,
                      "external_costs_known": False})
    assert parts[0]["native_artifact"]["sha256"] == parts[1]["native_artifact"]["sha256"]
    result = {"schema": "hepta.ndu.hia-retained-evidence-audit.v2",
              "auditor_sha256": digest(Path(__file__).read_bytes()),
              "local_expected_reference_checks": 512, "unique_argument_tuples": len({tuple(c["arguments"]) for c in original["cases"]}),
              "all_32_failure_bit_patterns_covered": True,
              "partition_reconstructs_original_bytes": True, "parts": parts,
              "full_evidence_closed": all(p["measurement_recovery"]["whole_artifact_sha256_verified"] and p["full_cost_ledger_locally_verified"] for p in parts),
              "native_semantic_proof_claimed": False, "performance_improvement_claimed": False,
              "latest_retained_read_observations": read_observations(),
              "new_remote_calls_by_auditor": 0}
    (HERE/"EVIDENCE_AUDIT.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    print(json.dumps({"full_evidence_closed": result["full_evidence_closed"],
                      "native_case_counts": [p["native_checks"].get("candidate", {}).get("cases_independently_compared", 0) for p in parts],
                      "vm_case_counts": [p["vm_cases_independently_compared"] for p in parts]}, sort_keys=True))


if __name__ == "__main__":
    main()
