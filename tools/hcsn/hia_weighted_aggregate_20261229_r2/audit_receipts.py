"""Recheck retained bytes and every native observation without native execution."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT = None


def read(name):
    path = ROOT / name
    return path.read_bytes() if path.exists() else gzip.decompress((ROOT / (name + ".gz")).read_bytes())


def load(name):
    return json.loads(read(name))


def response(name):
    value = load(name)["structuredContent"]
    assert value["status"] == "completed"
    return value["result"]


def save(name, value):
    if OUTPUT is not None:
        with (OUTPUT / name).open("x") as handle:
            handle.write(json.dumps(value, sort_keys=True, indent=2) + "\n")


def main():
    global OUTPUT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, help="optional new directory; default is read-only stdout")
    args = parser.parse_args()
    if args.output_dir is not None:
        OUTPUT = args.output_dir.resolve()
        if OUTPUT.exists():
            raise FileExistsError("refusing to overwrite an existing audit directory")
        OUTPUT.mkdir(parents=True)
    emitted, evaluated = response("EMIT.v1.json"), response("EVALUATE.v1.json")
    for key, name in [("source", "mac32.core.json"), ("workload", "WORKLOAD.v1.json"),
                      ("objective", "OBJECTIVE.v1.json"), ("cost", "COST_POLICY.v1.json")]:
        assert hashlib.sha256(read(name)).hexdigest() == response("ARTIFACT_" + key + ".v1.json")["artifact"]["sha256"]
    build, evidence = load("BUILD_RECEIPT.raw.v1.json"), load("NATIVE_EVIDENCE.raw.v1.json")
    candidate = response("CANDIDATE.v1.json")["candidate"]
    bindings = {
        "mac32.canonical.core.json": candidate["sha256"],
        "mac32.native.so": emitted["native_artifact"]["sha256"],
        "mac32.object.o": build["object_artifact"]["sha256"],
        "BUILD_RECEIPT.raw.v1.json": emitted["build_receipt"]["sha256"],
        "MEASUREMENTS.raw.v1.json": evaluated["measurements"]["sha256"],
        "COST_LEDGER.raw.v1.json": evaluated["full_cost_ledger"]["sha256"],
        "EVALUATION_RECEIPT.raw.v1.json": evaluated["evaluation_receipt"]["sha256"],
        "NATIVE_EVIDENCE.raw.v1.json": "967846e74a37477cf26bc9a55807fc8a2fed6c1588aa9f3a4adef87bafd386c8",
        "TOOL_CATALOG.v1.json": "e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9",
        "MANIFEST.v1.json": "e9525cc95adda2b6a3600f56c1f710dad75708733dfd114104622cf754a68e53",
        "WORKLOAD.v1.json": "b1160f1ba2f8fd95b25ccd4240488e485815eef39d6619e1c11572e9249d503e",
        "CONTEXT_MANIFEST.raw.v1.json": response("CONTEXT.v1.json")["context"]["sha256"],
    }
    identities = []
    for name, expected in bindings.items():
        raw = read(name)
        assert hashlib.sha256(raw).hexdigest() == expected, name
        identities.append({"file": name, "bytes": len(raw), "sha256": expected})
    assert load("mac32.core.json") == load("mac32.canonical.core.json")
    image_sha = bindings["mac32.native.so"]
    assert evidence["artifact_binding"]["final_image_sha256"] == image_sha
    assert evidence["artifact_binding"]["object_sha256"] == bindings["mac32.object.o"]
    obligations = evidence["validation"]["obligations"]
    assert [item["result"] for item in obligations] == ["sat"] + ["unsat"] * 4
    assert all(item["result"] == item["expected"] for item in obligations)
    assert evidence["outcome"] == "proved" and evidence["deadline_met"]
    cases = load("WORKLOAD.v1.json")["cases"]
    measurements, ledger = load("MEASUREMENTS.raw.v1.json"), load("COST_LEDGER.raw.v1.json")
    context, request = load("CONTEXT_MANIFEST.raw.v1.json"), load("CONTEXT_REQUEST.v1.json")
    assert context["budget"] == request["budget"]
    assert context["workload"] == request["workload"] == measurements["workload"]
    assert context["objective"] == request["objective"]
    assert context["compiler_profile"] == request["compiler_profile"]
    assert context["target_profile"] == request["target_profile"]
    for name in ["CORE_VERIFY.v1.json", "NATIVE_VERIFY.v1.json"]:
        assert all(check["status"] == "proved" for check in response(name)["checks"])
    observations = measurements["observations"]
    assert len(cases) == len(observations) == measurements["planned_cases"] == 471
    assert len({tuple(case["arguments"]) for case in cases}) == 471
    positive = []
    for index, (case, observed) in enumerate(zip(cases, observations)):
        assert observed["index"] == index and observed["arguments"] == case["arguments"]
        assert observed["function"] == case["function"] == "mac32"
        a, b, c, d = case["arguments"]
        legal = all(type(x) is int and 0 <= x < 1 << 32 for x in (a, b, c, d))
        oracle = {"status": "returned", "values": [a * b + c + d]} if legal else {"status": "trapped"}
        assert case["expected"] == oracle
        for key in ["baseline_native", "candidate_native", "baseline_vm", "candidate_vm"]:
            actual = {"status": observed[key]["status"]}
            if legal:
                actual["values"] = observed[key]["values"]
            assert actual == oracle, (index, key)
        if legal:
            positive.append(observed)
    assert len(positive) == 463
    assert max(row["baseline_native"]["values"][0] for row in positive) == (1 << 64) - 1
    child_wall, timings = 0, {}
    for side in ["baseline", "candidate"]:
        runs = measurements["native_runs"][side]
        normal, traps = runs["normal"], runs["traps"]
        report = normal["report"]
        assert normal["started"] and normal["termination_confirmed"] and normal["returncode"] == 0
        assert report["artifact_sha256"] == image_sha and report["complete"]
        assert report["measured_calls"] == report["completed_cases"] == report["planned_cases"] == 463
        assert report["warmup"] == 0 and report["repetitions"] == 1
        assert report["observations"] == [row[side + "_native"] for row in positive]
        assert all(not row["mismatch"] for row in report["observations"])
        assert [item["index"] for item in traps] == list(range(463, 471))
        assert all(item["started"] and item["termination_confirmed"] and item["returncode"] == -6
                   and item["status"] == "trapped" for item in traps)
        child_wall += int(normal["wall_ns"]) + sum(int(item["wall_ns"]) for item in traps)
        timings[side] = {"calls": 471, "normal_calls": 463, "abort_calls": 8,
                         "normal_call_ns_including_ffi": int(runs["total_native_ns"])}
    assert child_wall == int(ledger["native_child_wall_ns"])
    assert evaluated["report_complete"] and evaluated["planned_workload_complete"] and evaluated["termination_confirmed"]
    assert evaluated["outcome"] == "unchanged" and not evaluated["adopted"]
    assert evaluated["baseline_artifact"] == evaluated["candidate_artifact"]
    context_entries = [entry for entry in ledger["entries"] if entry["context_id"] == ledger["context"]["id"]]
    pre_wall = sum(int(entry["wall_ns"]) for entry in context_entries)
    assert pre_wall == int(ledger["context_tool_wall_ns_before_evaluation"])
    scoped_cost = {key: value for key, value in ledger.items() if key != "entries"}
    scoped_cost.update({"context_entries": context_entries, "historical_entries_in_raw_ledger": len(ledger["entries"]),
                       "historical_entries_not_charged_to_this_context": len(ledger["entries"]) - len(context_entries),
                       "source_artifact": evaluated["full_cost_ledger"]})
    save("COST_SCOPED.v1.json", scoped_cost)
    result = {"schema": "hepta.hcsn.hia-mac32.native-audit.v1", "passed": True,
              "context": ledger["context"], "unique_inputs": 471, "native_calls": 942,
              "normal_native_calls": 926, "confirmed_abort_calls": 16, "native_children": 18,
              "runs": timings, "native_child_wall_ns": child_wall,
              "evaluation_wall_ns_through_report": int(ledger["evaluation_wall_ns_through_report"]),
              "pre_evaluation_context_tool_wall_ns": pre_wall,
              "known_context_tool_plus_evaluation_ns": pre_wall + int(ledger["evaluation_wall_ns_through_report"]),
              "reference_vm_wall_ns": int(measurements["reference_wall_ns"]),
              "proof_elapsed_seconds": evidence["validation"]["elapsed_seconds"],
              "proof_obligation_results": [item["result"] for item in obligations],
              "full_search_cost_complete": ledger["full_search_cost_complete"],
              "net_optimization_benefit_proved": False, "adopted": False,
              "whole_native_151_buffer_aggregate_qualified": False,
              "native_primitive_qualified": True, "executed_locally_by_this_audit": False,
              "identities": identities}
    save("RESULTS.native.v1.json", result)
    for name in ["MEASUREMENTS.raw.v1.json", "COST_LEDGER.raw.v1.json"]:
        if OUTPUT is not None:
            with (OUTPUT / (name + ".gz")).open("xb") as handle:
                handle.write(gzip.compress(read(name), mtime=0))
    print(json.dumps({key: value for key, value in result.items() if key != "identities"}, sort_keys=True))


if __name__ == "__main__":
    main()
