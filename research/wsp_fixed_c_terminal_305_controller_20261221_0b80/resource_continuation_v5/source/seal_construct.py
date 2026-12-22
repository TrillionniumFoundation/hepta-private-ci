"""Seal only complete, known-success formal construction jobs. No provider mutation."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import time

import colab_private_protocol as official
import controller_common as c

IDENTITY = ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")
ROLES = {"router_record", "dispatch_payload", "remote_status", "artifact_manifest",
         "input_attestation", "resources", "result", "stdout", "stderr"}
OUTCOMES = {"OPTIMAL", "INFEASIBLE", "INCOMPLETE", "FAILED_RESOURCE",
            "FAILED_CONTRACT_OR_ARITHMETIC", "FAILED_OUTPUT_CAP", "NOT_ATTEMPTED_RESOURCE"}


def artifact_matches(entries, name, raw):
    v = entries[name]
    c.need(v["sha256"] == c.pin(raw)["sha256"] and v["size"] == len(raw),
           "formal artifact entry bytes: " + name)


def verify_job(item, prepared, source_manifest, phase):
    from resource_continuation import validate_prepared, validate_reused_receipts
    validate_prepared(prepared, phase)
    c.need(set(item["files"]) == ROLES, "complete original formal receipt files")
    raw = {k: c.read(Path(v["path"]), c.OUTPUT_CAP if k == "result" else 4 << 20, v)
           for k, v in item["files"].items()}
    if phase == "construct":
        validate_reused_receipts(prepared, raw)
    docs = {k: c.unique(v) for k, v in raw.items() if k not in ("result", "stdout", "stderr")}
    record, payload, status = (docs[k] for k in ("router_record", "dispatch_payload", "remote_status"))
    request = prepared["request_id"]
    c.need(request == c.task_id(phase, prepared["batch_index"]) != c.OLD_TASK and
           record["request_id"] == request, "new original router task")
    expected = official.router_contract(record)
    c.need(expected["protocol_sha256"] == c.OFFICIAL_SHA and
           expected["process_profile"] == official.PROCESS_PROFILE and
           expected["manifest_sha256"] == prepared["declaration"]["sha256"] and
           expected["files"] == prepared["private_inventory"] and
           expected["total_bytes"] == sum(x["bytes"] for x in prepared["private_inventory"]) and
           {k: expected[k] for k in ("schema", "archive", "process_profile", "protocol_sha256")} ==
           prepared["private_protocol"], "plan/private input binding")
    c.need(payload["private_inputs"] == expected and payload["wall_seconds"] == 60 and
           payload["code_sha256"] == source_manifest["entry"]["sha256"] and
           c.pin(payload["code"].encode()) == source_manifest["entry"],
           "same formal frozen child payload")
    c.need(set(payload["artifacts"]) ==
           {"FIXED_C_RESULT.zip", official.ATTESTATION, official.RESOURCE_ATTESTATION},
           "fixed artifact contract")
    identity = {k: payload[k] for k in IDENTITY}
    c.need(identity["job_id"] != c.OLD_JOB and all(type(identity[k]) is str and identity[k]
                                                for k in IDENTITY), "new owned runtime identity")
    c.need(all(status[k] == identity[k] for k in IDENTITY) and
           status["state"] == "succeeded" and status["exit_code"] == 0 and
           status["reason"] is None and status["execution_started"] is True and
           status["cloud_execution_stopped"] is True and
           status["cloud_process_group_alive"] is False,
           "known formal success and confirmed stopped process group")
    c.need(all(type(status[k]) in (float, int) and math.isfinite(status[k])
               for k in ("started_at", "finished_at")) and
           status["finished_at"] >= status["started_at"], "formal timestamp domain")
    artifact = docs["artifact_manifest"]
    c.need(all(artifact[k] == identity[k] for k in IDENTITY) and artifact["errors"] == [] and
           status["artifact_manifest_sha256"] == c.pin(raw["artifact_manifest"])["sha256"] and
           status["artifact_manifest_size"] == len(raw["artifact_manifest"]),
           "authoritative final artifact manifest identity")
    c.need(set(artifact["entries"]) ==
           {"stdout", "stderr", "FIXED_C_RESULT.zip", official.ATTESTATION,
            official.RESOURCE_ATTESTATION}, "complete formal artifact namespace")
    for name, key in (("stdout", "stdout"), ("stderr", "stderr"), ("FIXED_C_RESULT.zip", "result"),
                      (official.ATTESTATION, "input_attestation"),
                      (official.RESOURCE_ATTESTATION, "resources")):
        artifact_matches(artifact["entries"], name, raw[key])
    att = docs["input_attestation"]
    c.need(all(att[k] == identity[k] for k in IDENTITY) and
           att["schema"] == "hepta-colab-private-input-attestation-v1" and
           att["manifest_sha256"] == expected["manifest_sha256"] and
           att["files"] == expected["files"] and att["total_bytes"] == expected["total_bytes"] and
           att["router_binding"] == expected["router_binding"] and
           att["all_file_bytes_verified_before_child"] is True and
           att["all_file_bytes_unchanged_after_child"] is True,
           "unchanged full input attestation after the child")
    resources = docs["resources"]
    official.verify_resource_receipt(resources, payload)
    c.need(resources["source_imports_before_limits"] is False and
           type(resources["pid"]) is int and resources["pid"] > 0,
           "real limited scientific-child receipt")
    before = dict(att)
    before["all_file_bytes_unchanged_after_child"] = None
    return raw, docs, dict(
        job_id=identity["job_id"], request_id=request, intent_sha256=record["digest"],
        account_identity_sha256=record["account_identity_sha256"],
        runtime_identity_sha256=c.pin(c.jb(identity))["sha256"],
        formal_full_elapsed_seconds=status["finished_at"]-status["started_at"],
        private_inputs_after_unchanged=True, process_group_stopped=True,
        before_attestation_sha256=c.pin(official.canonical(before))["sha256"],
        resources_sha256=c.pin(raw["resources"])["sha256"],
        raw_receipt_pins={k: c.pin(v) for k, v in raw.items()},
        official_cpu_limits=resources["actual_rlimits"]["CPU"],
        limits_are_not_measured_total_cpu=True)


def main(args):
    start, cpu = time.monotonic(), time.process_time()
    root = Path(__file__).resolve().parent
    c.need(c.pin(c.read(root / "colab_private_protocol.py", 65536))["sha256"] == c.OFFICIAL_SHA,
           "unchanged official verifier source")
    source_raw = c.read(root / "SOURCE_MANIFEST_FROZEN.json", 1 << 20)
    source_manifest = c.unique(source_raw)
    for row in source_manifest["files"]:
        c.read(root / row["name"], 1 << 20, row)
    _meta, cases = c.load_master(Path(args.master))
    prepared_raw = c.read(Path(args.prepared), 1 << 20)
    prepared = c.unique(prepared_raw)
    c.need(prepared["schema"] == "fixed-c-prepared-batches-v2" and
           prepared["event"] == c.EVENT and prepared["phase"] == "construct" and
           prepared["source_manifest"] == c.pin(source_raw) and
           prepared["master_metadata_sha256"] == c.MASTER_SHA and
           prepared["exact_case_count"] == 305 and len(prepared["batches"]) == 20,
           "frozen complete construction preparation")
    receipt_raw = c.read(Path(args.receipts), 1 << 20)
    receipt_index = c.unique(receipt_raw)
    c.need(receipt_index["schema"] == "fixed-c-formal-receipt-index-v2" and
           receipt_index["event"] == c.EVENT and receipt_index["phase"] == "construct" and
           receipt_index["prepared_index"] == c.pin(prepared_raw) and
           [x["batch_index"] for x in receipt_index["batches"]] == list(range(20)),
           "all original formal job receipts; no missing/unknown substitution")
    batches, frozen_cases, paths = [], [], []
    jobs, intents = set(), set()
    totals = Counter()
    for index, (item, batch) in enumerate(zip(receipt_index["batches"], prepared["batches"])):
        c.need(time.monotonic()-start <= 90 and time.process_time()-cpu <= 60,
               "controller receipt-validation budget")
        c.need(batch["batch_index"] == index and item["batch_index"] == index, "batch order")
        raw, docs, binding = verify_job(item, batch, source_manifest, "construct")
        c.need(binding["job_id"] not in jobs and binding["intent_sha256"] not in intents,
               "unique original dispatches")
        jobs.add(binding["job_id"])
        intents.add(binding["intent_sha256"])
        axis = cases[index * 16:min(305, (index + 1) * 16)]
        report, decoded = c.read_case_archive(raw["result"], index, axis)
        c.need(report["phase"] == "construct" and report["request_id"] == batch["request_id"] and
               report["batch_input"] == batch["batch"] and
               report["entry_sha256"] == source_manifest["entry"]["sha256"] and
               report["modules"] == source_manifest["modules"],
               "child source and exact batch identity")
        inventory = {r["name"]: r for r in batch["private_inventory"]}
        c.need(report["payload_input"] == {k: inventory["PAYLOAD.zip"][k] for k in ("bytes", "sha256")} and
               report["runtime_identity_sha256"] == binding["runtime_identity_sha256"] and
               report["input_attestation_sha256"] == binding["before_attestation_sha256"] and
               report["resources_sha256"] == binding["resources_sha256"] and
               report["global_release"] is None, "private child receipt chain")
        c.need(all(r["permitted"] is True for r in report["source_open_audit"]) and
               all(report["counts"][k] == 0 for k in ("Actor", "Bellman_max_DP", "new_worlds")),
               "own-only audited execution scope")
        for (record, candidate, expanded_pin), case in zip(decoded, axis):
            c.need(candidate["outcome"] in OUTCOMES, "closed construction outcome")
            scientific = candidate["outcome"] in ("OPTIMAL", "INFEASIBLE", "INCOMPLETE")
            if scientific:
                c.need(candidate["schema"] == "fixed-c-candidate-v2" and
                       candidate["inputs"] == case["candidate_files"] and
                       candidate["zero_own_mass_default"] == "STOP" and
                       candidate["alpha"] == "19/20" and candidate["extra_price"] == "0" and
                       candidate["production_NDU"] is False and
                       candidate["original_196_weight_equivalence"] is False,
                       "fixed candidate information domain and scope")
                c.need(candidate["solution"]["status"] == candidate["outcome"] and
                       candidate["solution"]["information_collection_or_stopping_changes"] == 0,
                       "immutable fixed-C outcome")
                policy = {k: candidate[k] for k in ("C_actions", "C_actions_hex",
                            "own_risk_cap", "zero_own_mass_default", "alpha")}
                policy["terminal_cells"] = [r["key"] for r in candidate["collection"]["rows"]]
                policy["retention"] = (None if candidate["solution"]["best"] is None else
                                       candidate["solution"]["best"]["decisions"])
                policy_pin = c.pin(c.jb(policy))
            else:
                c.need(candidate["phase"] == "construct", "administrative child outcome phase")
                policy_pin = None
            totals[candidate["outcome"]] += 1
            frozen_cases.append(dict(index=case["index"], case_id=case["case_id"],
                                     batch_index=index, record=record,
                                     expanded_json=expanded_pin, frozen_policy=policy_pin))
        batches.append(dict(batch_index=index, request_id=batch["request_id"],
                            artifact=c.pin(raw["result"]), binding=binding,
                            original_report=c.pin(c.jb(report))))
        paths.append(dict(batch_index=index, path=item["files"]["result"]["path"],
                          **c.pin(raw["result"])))
    c.need([r["index"] for r in frozen_cases] == list(range(305)), "complete global frozen axis")
    output = Path(args.output)
    c.need(output.is_absolute() and not output.exists(), "new seal directory")
    output.mkdir(mode=0o700)
    seal = dict(schema="fixed-c-global-candidate-seal-v2", event=c.EVENT,
                master_metadata_sha256=c.MASTER_SHA, source_manifest=c.pin(source_raw),
                prepared_index=c.pin(prepared_raw), receipt_index=c.pin(receipt_raw),
                all_305_cases_sealed=True, unknown_jobs=[], batches=batches, cases=frozen_cases,
                construction_outcomes=dict(totals), all_305_optimal=totals["OPTIMAL"] == 305,
                independent_law_released_before_seal=False,
                old_unknown_job_untouched=True, new_scientific_calls=0,
                CPU_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-start)
    from resource_continuation import mapping
    resource_map = mapping()
    seal["resource_continuation"] = dict(
        schema="fixed-c-resource-history-v5",
        mapping=c.pin(c.read(root / "RESOURCE_BATCH_MAP.json", 1 << 20)),
        retired_original_request=resource_map["retired_request_id"],
        retired_original_receipt=resource_map["c10_retirement"],
        retired_historical_allocation_outcome="unknown",
        retired_original_request_must_not_be_replayed=True,
        second_retired_request=resource_map["second_retired_request_id"],
        second_retired_receipt=resource_map["c17_retirement"],
        second_retired_historical_allocation_outcome="unknown",
        second_retired_request_must_not_be_replayed=True,
        prefix_reuse_manifest=resource_map["prefix_reuse_manifest"],
        reused_worlds=272, newly_constructed_worlds=33,
        unknown_jobs_scope="the 20 selected successful scientific dispatches; retired history retained separately")
    body = c.jb(seal)
    c.need(len(body) <= 4 << 20, "global seal private-file cap")
    c.create(output / "GLOBAL_SEAL.json", body)
    artifact_index = c.jb(dict(schema="fixed-c-candidate-artifact-paths-v2",
                              global_seal=c.pin(body), files=paths))
    c.create(output / "CANDIDATE_ARTIFACT_PATHS.json", artifact_index)
    print(json.dumps({"global_seal": c.pin(body), "cases": 305,
                      "all_305_optimal": totals["OPTIMAL"] == 305,
                      "independent_evaluation_not_yet_run": True}))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--master", required=True)
    p.add_argument("--prepared", required=True)
    p.add_argument("--receipts", required=True)
    p.add_argument("--output", required=True)
    main(p.parse_args())
