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


def prefix_fields(text):
    """Return only complete top-level JSON values; never repair a truncated value."""
    if not text:
        return {}, False
    decoder, values, pos = json.JSONDecoder(), {}, 0
    assert text.startswith("{")
    pos = 1
    while True:
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if pos == len(text):
            return values, False
        if text[pos] == "}":
            assert not text[pos+1:].strip()
            return values, True
        try:
            key, end = decoder.raw_decode(text, pos)
            assert isinstance(key, str) and key not in values
            pos = end
            while pos < len(text) and text[pos].isspace():
                pos += 1
            if pos == len(text):
                return values, False
            assert text[pos] == ":"
            pos += 1
            while pos < len(text) and text[pos].isspace():
                pos += 1
            value, end = decoder.raw_decode(text, pos)
        except json.JSONDecodeError:
            return values, False
        values[key], pos = value, end
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if pos == len(text):
            return values, False
        if text[pos] == ",":
            pos += 1
        elif text[pos] != "}":
            raise AssertionError("invalid JSON separator")


def pages(part, artifact):
    found = {}
    for path in sorted(HERE.glob(f"measurements_part{part}_page*.json")):
        envelope = json.loads(path.read_text())
        result = envelope.get("result", {})
        if envelope.get("status") != "completed" or "content" not in result:
            continue
        assert result["artifact"] == artifact and result["encoding"] == "utf8"
        index = int(re.fullmatch(r"measurements_part\d+_page(\d+).*\.json", path.name).group(1))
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
        assert digest(text.encode()) == artifact["sha256"]
    fields, json_complete = prefix_fields(text)
    if complete:
        assert json_complete
    return fields, {"retained_artifact": artifact, "available_prefix_bytes": len(text.encode()),
                    "whole_artifact_sha256_verified": complete,
                    "complete_top_level_fields": list(fields),
                    "next_cursor": selected[-1][1]["next_cursor"] if selected else None,
                    "pages": [{"path": path.name, "bytes": path.stat().st_size,
                               "sha256": digest(path.read_bytes())} for path, _ in selected]}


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
        fields, recovery = pages(part, er["measurements"])
        native = {}
        if "native_runs" in fields:
            assert fields["context"] == context
            for name in ("baseline", "candidate"):
                run = fields["native_runs"][name]["normal"]["report"]
                assert run["complete"] is True
                assert run["completed_cases"] == run["planned_cases"] == run["measured_calls"] == 256
                assert run["artifact_sha256"] == emit["result"]["native_artifact"]["sha256"]
                assert len(run["observations"]) == 256
                for case, actual in zip(workload["cases"], run["observations"]):
                    assert actual["mismatch"] is False
                    assert {k: actual[k] for k in ("status", "values")} == case["expected"]
                total_ns = sum(int(row["elapsed_ns"]) for row in run["observations"])
                assert total_ns == int(run["total_native_ns"])
                native[name] = {"cases_independently_compared": 256, "mismatches": 0,
                                "native_ns_including_ffi": total_ns, "timing_scope": run["timing_scope"]}
        vm_cases = 0
        if recovery["whole_artifact_sha256_verified"]:
            assert len(fields["observations"]) == 256
            for case, actual in zip(workload["cases"], fields["observations"]):
                assert actual["arguments"] == case["arguments"]
                for name in ("baseline_vm", "candidate_vm", "baseline_native", "candidate_native"):
                    assert {k: actual[name][k] for k in ("status", "values")} == case["expected"]
                vm_cases += 1
        parts.append({"part": part, "context": context, "native_artifact": emit["result"]["native_artifact"],
                      "build_receipt": emit["result"]["build_receipt"], "proof_checks": checks,
                      "evaluation_receipt": er["evaluation_receipt"], "evaluation_terminal": True,
                      "evaluation_outcome": er["outcome"], "adopted": False, "planned_cases": 256,
                      "measurement_recovery": recovery, "native_checks": native,
                      "vm_cases_independently_compared": vm_cases,
                      "full_cost_ledger": er["full_cost_ledger"], "full_cost_ledger_locally_verified": False,
                      "external_costs_known": False})
    assert parts[0]["native_artifact"]["sha256"] == parts[1]["native_artifact"]["sha256"]
    result = {"schema": "hepta.ndu.hia-retained-evidence-audit.v1",
              "auditor_sha256": digest(Path(__file__).read_bytes()),
              "local_expected_reference_checks": 512, "unique_argument_tuples": len({tuple(c["arguments"]) for c in original["cases"]}),
              "all_32_failure_bit_patterns_covered": True,
              "partition_reconstructs_original_bytes": True, "parts": parts,
              "full_evidence_closed": all(p["measurement_recovery"]["whole_artifact_sha256_verified"] and p["full_cost_ledger_locally_verified"] for p in parts),
              "native_semantic_proof_claimed": False, "performance_improvement_claimed": False,
              "new_remote_calls_by_auditor": 0}
    (HERE/"EVIDENCE_AUDIT.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    print(json.dumps({"full_evidence_closed": result["full_evidence_closed"],
                      "native_case_counts": [p["native_checks"].get("candidate", {}).get("cases_independently_compared", 0) for p in parts],
                      "vm_case_counts": [p["vm_cases_independently_compared"] for p in parts]}, sort_keys=True))


if __name__ == "__main__":
    main()
