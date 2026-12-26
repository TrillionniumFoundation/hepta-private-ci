"""Read-only lossless acceptance of original Owner artifacts; no model, I/O or provider call."""
import json
from pathlib import PurePosixPath
from cloud_bytes import need, pin, unique, canonical, ARTIFACTS, PART_BYTES, PARTS, LOGICAL_BYTES
from cloud_admission import SERIES, IDENTITY, PROCESS_PROFILE, valid_pin, routing_identity
from cloud_work import allowed_outputs

RESOURCE_CONTRACT = {
    "schema": "hepta-colab-resource-private-v1", "name": "private-ml-cpu600-as16g-art96m-v1",
    "limits": {"max_wall_seconds":600, "max_artifact_bytes":100663296,
               "max_output_bytes":8388608, "max_work_file_bytes":4194304},
    "sha256": "5262a4deef15c0351b85daf87ff8afea07fc8582ce7f865f4adcae45cf7bf625"}
RECEIVE_CAP = 100663296


def receive(status_raw, manifest_raw, artifacts, *, expected_source_freeze, expected_entry, auth_raw, inspect_raw):
    """Pass exact raw fetched originals. Returned logical values are byte-for-byte, never reserialized."""
    need(type(status_raw) is bytes and 0 < len(status_raw) <= 65536
         and type(manifest_raw) is bytes and 0 < len(manifest_raw) <= 131072
         and type(artifacts) is dict and set(artifacts) == set(ARTIFACTS) | {"stdout", "stderr"},
         "complete_original_owner_artifacts")
    need(all(type(v) is bytes for v in artifacts.values())
         and sum(map(len, artifacts.values())) <= RECEIVE_CAP
         and len(artifacts["stdout"]) + len(artifacts["stderr"]) <= 2 << 20,
         "whole_actual_aggregate_output_limit")
    status, manifest = unique(status_raw), unique(manifest_raw)
    need(status["state"] == "succeeded" and status["exit_code"] == 0
         and status["cloud_execution_stopped"] is True
         and status["cloud_process_group_alive"] is False
         and status["resource_contract"] == manifest["resource_contract"] == RESOURCE_CONTRACT
         and status["artifact_manifest_sha256"] == pin(manifest_raw)["sha256"]
         and status["artifact_manifest_size"] == len(manifest_raw) and manifest["errors"] == [],
         "original_owner_terminal_success_required")
    identity = {k: status[k] for k in IDENTITY}
    need(type(inspect_raw) is bytes and 0 < len(inspect_raw) <= 262144,
         "bounded_original_submission_key_observation")
    inspected, auth = unique(inspect_raw), unique(auth_raw)
    routing = routing_identity(auth)
    need(inspected["found"] is True and inspected["ledger_present"] is True
         and inspected["absence_verified"] is False
         and inspected["idempotency_key"] == auth["submit_key"]
         and {k: inspected["job"][k] for k in IDENTITY} == identity
         and inspected["job"]["state"] == "succeeded"
         and inspected["job"]["submit_attempts"] == 1
         and inspected["job"]["cloud_receipt"] == status
         and inspected["job"]["artifacts"] == manifest["entries"],
         "same_original_key_one_claim_and_full_terminal_ledger")
    request = inspected["request"]
    need(request["code_sha256"] == expected_entry["sha256"]
         and request["runner_sha256"] == "80b94654b31fb659a1468f4ffa634ce31f99f13308275684da6c0ed74fa37171"
         and request["runner_matches_current"] is True and request["wall_seconds"] == 600
         and request["artifacts"] == sorted(ARTIFACTS)
         and request["resource_contract"] == RESOURCE_CONTRACT
         and request["private_inputs"]["schema"] == "hepta-colab-private-inputs-cpu600-v1"
         and request["private_inputs"]["protocol_sha256"] ==
             "1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9",
         "same_installed_original_runner_private600_request")
    need({k: manifest[k] for k in IDENTITY} == identity and set(manifest["entries"]) == set(artifacts),
         "whole_owner_manifest_identity_inventory")
    work = None
    for name, body in artifacts.items():
        row = manifest["entries"][name]
        need(pin(body) == {"bytes":row["size"], "sha256":row["sha256"]},
             "whole_original_fetched_bytes:" + name)
        path = PurePosixPath(row["remote_path"])
        need(path.is_absolute() and ".." not in path.parts and str(path).startswith("/content/"),
             "original_owned_artifact_path")
        if name not in ("stdout", "stderr"):
            need(path.name == name and path.parent.name == "work", "original_work_artifact_name")
            if work is None:
                work = path.parent
            need(path.parent == work and len(body) < 4 << 20, "same_work_and_strict_physical_file_cap")
    for name in ("stdout", "stderr"):
        need(PurePosixPath(manifest["entries"][name]["remote_path"]) == work.parent/(name+".bin"),
             "original_owner_log_path")
    att, resources = unique(artifacts[ARTIFACTS[-2]]), unique(artifacts[ARTIFACTS[-1]])
    need({k:att[k] for k in IDENTITY} == resources["identity"] == identity
         and att["schema"] == "hepta-colab-private-input-attestation-cpu600-v1"
         and att["all_file_bytes_verified_before_child"] is True
         and att["all_file_bytes_unchanged_after_child"] is True
         and att["input_root"] == str(work.parent/"inputs")
         and request["private_inputs"]["router_binding"] == att["router_binding"]
         and att["router_binding"]["task_id"] == routing["owning_task"]
         and att["router_binding"]["account_identity_sha256"] == auth["account_identity_sha256"]
         and request["private_inputs"]["manifest_sha256"] == att["manifest_sha256"]
         and request["private_inputs"]["files"] == att["files"]
         and resources["schema"] == "hepta-colab-private-process-resource-cpu600-v1"
         and resources["profile"] == PROCESS_PROFILE and resources["cgroup_enforced"] is False
         and resources["code_sha256"] == valid_pin(expected_entry)["sha256"],
         "same_private_inputs_and_actual_child_profile")
    storage = unique(artifacts["STORAGE_MANIFEST.json"])
    need(storage["schema"] == "hepta.usps-cloud.lossless-logical-storage.v1"
         and storage["complete"] is True and storage["first_error"] is None
         and storage["part_bytes"] == PART_BYTES and storage["append_only"] is True,
         "complete_logical_storage_manifest")
    stage, group = storage["stage"], storage["group"]
    allowed = allowed_outputs(stage, group)
    expected_physical = {name:pin(artifacts[name]) for name in ARTIFACTS[:PARTS]}
    expected_physical["STORAGE_JOURNAL.jsonl"] = pin(artifacts["STORAGE_JOURNAL.jsonl"])
    need(storage["physical"] == expected_physical
         and len(artifacts["STORAGE_JOURNAL.jsonl"]) <= 131072,
         "all_physical_stream_and_journal_pins")
    documents = storage["documents"]
    need(type(documents) is list and 1 <= len(documents) <= 48
         and len({r["name"] for r in documents}) == len(documents), "finite_unique_logical_documents")
    lines = artifacts["STORAGE_JOURNAL.jsonl"].splitlines(keepends=True)
    need(len(lines) == 2*len(documents) and all(v.endswith(b"\n") for v in lines),
         "every_START_has_one_COMPLETE")
    logical, total = {}, 0
    used = [0] * PARTS
    for index, row in enumerate(documents):
        name, wanted = row["name"], valid_pin(row["pin"])
        need(name in allowed and 0 < wanted["bytes"] <= allowed[name]
             and row["complete"] is True and row["returned_bytes"] == wanted["bytes"],
             "whole_logical_completion")
        first, last = unique(lines[2*index]), unique(lines[2*index+1])
        need(first == dict(event="START", ordinal=index, name=name, pin=wanted,
                          ranges=row["ranges"], complete=False, returned_bytes=0)
             and last == dict(event="COMPLETE", ordinal=index, name=name, pin=wanted),
             "exact_append_only_transaction_journal")
        left, position, ranges = wanted["bytes"], total, []
        while left:
            part, offset = divmod(position, PART_BYTES)
            need(part < PARTS and used[part] == offset, "contiguous_stream_offset")
            n = min(left, PART_BYTES-offset)
            ranges.append(dict(part=part, offset=offset, bytes=n))
            used[part] += n
            position += n
            left -= n
        need(row["ranges"] == ranges, "canonical_complete_range_map")
        body = b"".join(artifacts[ARTIFACTS[x["part"]]][x["offset"]:x["offset"]+x["bytes"]] for x in ranges)
        need(pin(body) == wanted, "lossless_whole_logical_object")
        logical[name] = body
        total += wanted["bytes"]
        need(total <= LOGICAL_BYTES, "original_group_logical_cap")
    need([len(artifacts[n]) for n in ARTIFACTS[:PARTS]] == used
         and storage["logical_bytes_reserved"] == storage["logical_bytes_returned"] == total,
         "no_extra_or_missing_stream_bytes")
    mandatory = set(allowed) - {"FAILURE.json"}
    need(set(logical) == mandatory, "complete_exact_success_logical_inventory")
    result = unique(logical["RESULT.json"])
    summary = unique(artifacts["stdout"].splitlines()[-1])
    need(result["schema"] == "hepta.usps-cloud.child-result.v1"
         and result["series"] == SERIES and result["stage"] == stage and result["group"] == group
         and result["passed"] is True and result["first_error"] is None and result["final_errors"] == []
         and result["source_freeze_sha256"] == expected_source_freeze
         and result["original_owner"]["entry"]["pin"] == expected_entry
         and result["source_before"] == result["source_after"]
         and result["science_before"] == result["science_after"]
         and result["input_before"] == result["input_after"]
         and result["epoch_equal"] is True and result["epoch_before"] == result["epoch_after"]
         and result["epoch_before"] == pin(logical["EPOCH_BEFORE.json"])
         and logical["EPOCH_BEFORE.json"] == logical["EPOCH_AFTER.json"]
         and summary["schema"] == "hepta.usps-cloud.child-summary.v1" and summary["passed"] is True
         and summary["first_error"] is None and summary["final_errors"] == [],
         "all_source_input_numeric_and_child_success_gates")
    need(result["authorization_pin"] == pin(auth_raw)
         and result["stage_key"] == routing["stage_key"] and result["owning_task"] == routing["owning_task"]
         and result["provider_request_id"] == routing["provider_request_id"]
         and result["expected_submit_key"] == routing["submit_key"]
         and {r["name"]:{"bytes":r["bytes"],"sha256":r["sha256"]} for r in att["files"]} ==
             {name: row["pin"] for name,row in result["input_before"].items()},
         "final_private_attestation_matches_actual_child_inputs")
    receipt = dict(series=SERIES, accepted=True, source_freeze_sha256=expected_source_freeze,
        entry=expected_entry, stage=stage, group=group, identity=identity, routing_identity=routing,
        owner_state=status["state"], exit_code=status["exit_code"],
        cloud_execution_stopped=True, cloud_process_group_alive=False,
        owner_status=pin(status_raw), owner_manifest=pin(manifest_raw), key_observation=pin(inspect_raw),
        storage_manifest=pin(artifacts["STORAGE_MANIFEST.json"]), result=pin(logical["RESULT.json"]),
        profile=result["epoch_before"], data_packet=result["input_before"]["DATA_INPUTS.zip"]["pin"],
        meaning="Root acceptance of these exact original Owner records; not a signature or universal runtime proof",
        owner_status_transport="canonical original terminal object; full inspect-key response retained separately")
    if stage == "qualification":
        q = unique(logical["QUALIFICATION.json"])
        need(q["passed"] is True and q["numeric"]["passed"] is True
             and q["science"]["complete"] is True
             and len(q["numeric"]["cases"]) == len(q["science"]["cases"]) == 16
             and q["outer_bytes"]["complete"] is True and len(q["outer_bytes"]["cases"]) == 8
             and all(c["passed"] for c in q["outer_bytes"]["cases"]), "all_new_cloud_control_cases")
        receipt.update(schema="hepta.usps-cloud.numeric-acceptance.v1",
            qualification=pin(logical["QUALIFICATION.json"]), numeric_cases=16, science_cases=16, outer_byte_cases=8,
            all_new_controls_passed=True)
    elif stage == "group":
        book, scientific = result["book"], result["scientific"]
        need(scientific["complete"] is True and scientific["first_error"] is None
             and book["committed"] == 8*(group+1) and book["active"] is None
             and book["first_error"] is None, "eight_actual_new_contexts_complete")
        for i in range(8*group, 8*(group+1)):
            commit = unique(logical["COMMIT_%04d.json" % i])
            need(commit["audit"] == pin(logical["AUDIT_%04d.json" % i])
                 and commit["score"] == pin(logical["SCORE_%04d.json" % i])
                 and commit["intent"] == pin(logical["INTENT_%04d.json" % i])
                 and book["commits"][i]["commit"] == pin(logical["COMMIT_%04d.json" % i]),
                 "whole_original_context_transaction")
        receipt.update(schema="hepta.usps-cloud.accepted-group.v1", committed=book["committed"],
            commit_last=book["commits"][-1]["commit"])
    else:
        need(result["book"]["fold_complete"] is True and result["scientific"]["complete"] is True,
             "complete_fixed_all512_fold")
        receipt.update(schema="hepta.usps-cloud.accepted-fold.v1",
            comparison=pin(logical["ALL512_COMPARISONS.json"]), favorable_result_required=False)
    canonical(receipt, 16384)
    return receipt, logical


def from_key_observation(inspect_raw, artifacts, *, expected_source_freeze, expected_entry, auth_raw):
    """Use the real inspect-key API; no undocumented fetch of status.json/artifacts.json.

    The original fixed runner writes these exact sorted UTF-8 JSON encodings,
    without LF. Manifest recreation MUST match its original reported bytes/SHA.
    Status is explicitly a canonical reconstruction of the authenticated retained
    object, not a claim to have independently fetched remote status bytes.
    """
    need(type(inspect_raw) is bytes and 0 < len(inspect_raw) <= 262144,
         "bounded_original_key_response")
    value = unique(inspect_raw)
    job = value["job"]
    status = job["cloud_receipt"]
    canonical_owner = lambda x: json.dumps(x, ensure_ascii=False, sort_keys=True,
                            separators=(",", ":"), allow_nan=False).encode("utf-8")
    status_raw = canonical_owner(status)
    manifest = {k:job[k] for k in IDENTITY}
    manifest.update(resource_contract=job["resource_contract"], entries=job["artifacts"], errors=[])
    manifest_raw = canonical_owner(manifest)
    need(pin(manifest_raw) == {"bytes":status["artifact_manifest_size"],
                              "sha256":status["artifact_manifest_sha256"]},
         "source_exact_original_manifest_reconstruction")
    return receive(status_raw, manifest_raw, artifacts,
        expected_source_freeze=expected_source_freeze, expected_entry=expected_entry,
        auth_raw=auth_raw, inspect_raw=inspect_raw)
