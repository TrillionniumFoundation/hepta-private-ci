"""Fixed original-private600 and Root-approved history joins; no cloud/provider operation."""
import os
from pathlib import Path
import re
import resource
from cloud_bytes import need, pin, canonical, unique, ARTIFACTS, OUTPUT_NAMESPACE
from cloud_packet import INPUT_NAMES, PREFIX_NAMES, FILE_CAP, PRIVATE_CAP, provider_key

SERIES = "ndu-usps-next512-at-cloud-282018167c22-v1"
SCIENCE_BUNDLE = dict(bytes=316832, sha256="f2ae560b2600dce08ab074010699667d58ac2f45850ff7488b0bde5cdbb4ef81")
PROCESS_PROFILE = {
    "name": "private-cpu-process-600-as16g-v1", "wall_seconds": 600,
    "cpu_soft_seconds": 550, "cpu_hard_seconds": 560,
    "address_space_bytes": 16 << 30, "file_bytes": 4 << 20,
    "nofile": 64, "core_bytes": 0, "nice": 15, "affinity_count": 1,
    "scope": "scientific-child-process", "cgroup_enforced": False,
    "aggregate_memory_or_CPU_quota_claimed": False,
}
IDENTITY = ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")
PIN_KEYS = {"bytes", "sha256"}


def valid_pin(value):
    need(type(value) is dict and set(value) == PIN_KEYS and type(value["bytes"]) is int
         and value["bytes"] >= 0 and type(value["sha256"]) is str
         and re.fullmatch("[a-f0-9]{64}", value["sha256"]), "complete_byte_identity")
    return value


def stage_key(stage, group):
    need(stage in ("qualification", "group", "fold")
         and ((stage == "qualification" and group is None)
              or (stage == "group" and type(group) is int and 0 <= group < 64)
              or (stage == "fold" and group == 64)), "fixed_scientific_stage")
    return SERIES + ("-qualification-v1" if stage == "qualification" else
                     "-g%02d-v1" % group if stage == "group" else "-fold-v1")


def owner_inputs(io, work, entry_path):
    """Consume only the two files written by the unchanged original child bootstrap."""
    work, entry_path = Path(work), Path(entry_path)
    need(work.is_absolute() and work.name == "work" and str(work).startswith("/content/")
         and entry_path == work.parent / "code.py", "original_private600_work_and_code_paths")
    att_path, res_path = work / ARTIFACTS[-2], work / ARTIFACTS[-1]
    need(os.environ.get("HEPTA_PRIVATE_INPUT_ATTESTATION") == str(att_path)
         and os.environ.get("HEPTA_PRIVATE_INPUT_ROOT") == str(work.parent / "inputs"),
         "original_private600_environment_paths")
    att_raw, att_id = io.read(att_path, 65536, private=True)
    res_raw, res_id = io.read(res_path, 65536, private=True)
    att, res = unique(att_raw), unique(res_raw)
    need(att["schema"] == "hepta-colab-private-input-attestation-cpu600-v1"
         and att["all_file_bytes_verified_before_child"] is True
         and att["all_file_bytes_unchanged_after_child"] is None
         and att["input_root"] == str(work.parent / "inputs"), "original_private_input_attestation")
    need(res["schema"] == "hepta-colab-private-process-resource-cpu600-v1"
         and res["profile"] == PROCESS_PROFILE and res["cgroup_enforced"] is False
         and res["identity"] == {k: att[k] for k in IDENTITY}
         and res["pid"] == os.getpid() and res["affinity"] == sorted(os.sched_getaffinity(0))
         and len(res["affinity"]) == 1 and res["nice"] == os.nice(0) >= 15,
         "same_original_scientific_child_resource_receipt")
    for name, kind, bounds in (("CPU", resource.RLIMIT_CPU, (550, 560)),
                              ("AS", resource.RLIMIT_AS, (16 << 30, 16 << 30)),
                              ("FSIZE", resource.RLIMIT_FSIZE, (FILE_CAP, FILE_CAP)),
                              ("NOFILE", resource.RLIMIT_NOFILE, (64, 64)),
                              ("CORE", resource.RLIMIT_CORE, (0, 0))):
        current = list(resource.getrlimit(kind))
        need(current == res["actual_rlimits"][name] and all(type(v) is int and 0 <= v <= m
             for v, m in zip(current, bounds)), "actual_original_rlimit:" + name)
    entry_raw, entry_id = io.read(entry_path, 262144, private=True)
    need(pin(entry_raw)["sha256"] == res["code_sha256"], "original_owner_bound_entry_bytes")
    declared = att["files"]
    need(type(declared) is list and 1 <= len(declared) <= 16
         and all(set(row) == {"name", "bytes", "sha256"} for row in declared),
         "private_input_inventory_shape")
    rows = {r["name"]: {k: r[k] for k in PIN_KEYS} for r in declared}
    need(len(rows) == len(declared) and set(rows) <= set(INPUT_NAMES)
         and {"SCIENCE_SOURCES.json", "DATA_INPUTS.zip", "CLOUD_AUTH.json"} <= set(rows)
         and all(0 < valid_pin(p)["bytes"] < FILE_CAP for p in rows.values())
         and sum(p["bytes"] for p in rows.values()) == att["total_bytes"] <= PRIVATE_CAP,
         "fixed_complete_private_inventory")
    root = work.parent / "inputs"
    need({p.name for p in root.iterdir()} == set(rows), "private_input_set_before")
    bodies, before = {}, {}
    for name, expected in rows.items():
        bodies[name], before[name] = io.read(root / name, FILE_CAP, expected, private=True)
    need(pin(bodies["SCIENCE_SOURCES.json"]) == SCIENCE_BUNDLE, "fixed_original_32_source_bundle")
    return bodies, before, dict(attestation=att, resource=res, entry=entry_id,
        attestation_before=att_id, resource_before=res_id)


def input_after(io, work, before, owner):
    root = Path(work).parent / "inputs"
    need({p.name for p in root.iterdir()} == set(before), "private_input_set_after")
    result = {}
    for name, row in before.items():
        _, result[name] = io.read(root / name, FILE_CAP, row["pin"], private=True)
    need(result == before, "all_private_input_bytes_and_metadata_unchanged")
    for key, name in (("attestation_before", ARTIFACTS[-2]), ("resource_before", ARTIFACTS[-1])):
        _, row = io.read(Path(work) / name, 65536, owner[key]["pin"], private=True)
        need(row == owner[key], "original_owner_attestation_unchanged_during_child")
    _, row = io.read(Path(work).parent / "code.py", 262144, owner["entry"]["pin"], private=True)
    need(row == owner["entry"], "entry_source_before_after_equal")
    return result


def routing_identity(auth):
    """Expected original-router identity; an AUTH is not an observed router record."""
    need(type(auth) is dict and auth.get("schema") == "hepta.usps-cloud.authorization.v2"
         and auth.get("approved") is True and auth.get("series") == SERIES,
         "explicit_Root_cloud_authorization")
    expected_stage = stage_key(auth["stage"], auth["group"])
    need(auth["stage_key"] == auth["owning_task"] == expected_stage
         and auth["provider_request_id"] == provider_key(expected_stage)
         and auth["submit_key"] == auth["provider_request_id"]
         and re.fullmatch("[a-f0-9]{64}", auth["account_identity_sha256"])
         and auth["fresh_stage_claim_verified"] is True
         and auth["no_unresolved_prior_attempts"] is True,
         "Root_stage_and_original_provider_key_binding")
    return {key: auth[key] for key in
            ("stage_key", "owning_task", "provider_request_id", "submit_key")}


def authorization(raw, bodies, owner, source_freeze):
    auth = unique(raw)
    fields = {"schema", "approved", "series", "stage", "group", "owning_task",
              "account_identity_sha256", "stage_key", "provider_request_id", "submit_key", "input_pins", "data_members",
              "source_freeze_sha256", "numeric_acceptance_pin", "prefix",
              "prior_groups", "fresh_stage_claim_verified", "no_unresolved_prior_attempts"}
    need(type(auth) is dict and set(auth) == fields, "exact_Root_authorization_fields")
    routing_identity(auth)
    stage, group = auth["stage"], auth["group"]
    binding = owner["attestation"]["router_binding"]
    need(auth["owning_task"] == binding["task_id"]
         and auth["account_identity_sha256"] == binding["account_identity_sha256"]
         and re.fullmatch("[a-f0-9]{64}", binding["intent_sha256"]),
         "original_router_task_account_binding")
    need(auth["source_freeze_sha256"] == source_freeze
         and auth["input_pins"] == {k: pin(v) for k, v in bodies.items() if k != "CLOUD_AUTH.json"},
         "complete_source_and_private_byte_authorization")
    wanted = {"SCIENCE_SOURCES.json", "DATA_INPUTS.zip", "CLOUD_AUTH.json"}
    if stage == "qualification":
        need(auth["numeric_acceptance_pin"] is None and auth["prefix"] is None
             and auth["prior_groups"] == [], "new_qualification_has_no_claimed_prior_success")
    else:
        wanted.update(("NUMERIC_QUALIFICATION.json", PREFIX_NAMES[0]))
        if PREFIX_NAMES[1] in bodies:
            wanted.add(PREFIX_NAMES[1])
        need(pin(bodies["NUMERIC_QUALIFICATION.json"]) == valid_pin(auth["numeric_acceptance_pin"]),
             "actual_accepted_cloud_qualification_input")
        history = auth["prior_groups"]
        need(type(history) is list and len(history) == group, "complete_prior_eight_context_groups")
        for i, row in enumerate(history):
            need(type(row) is dict and row["schema"] == "hepta.usps-cloud.accepted-group.v1"
                 and row["series"] == SERIES and row["group"] == i and row["committed"] == 8*(i+1)
                 and row["source_freeze_sha256"] == source_freeze and row["accepted"] is True
                 and row["owner_state"] == "succeeded" and row["exit_code"] == 0
                 and row["cloud_execution_stopped"] is True and row["cloud_process_group_alive"] is False,
                 "Root_accepted_original_owner_complete_prefix")
            for k in ("owner_status", "owner_manifest", "key_observation", "storage_manifest", "result", "commit_last"):
                valid_pin(row[k])
    need(set(bodies) == wanted, "exact_stage_private_file_inventory")
    return auth


def accepted_numeric(raw, auth, profile_pin, input_data_pin):
    value = unique(raw)
    need(value["schema"] == "hepta.usps-cloud.numeric-acceptance.v1" and value["accepted"] is True
         and value["source_freeze_sha256"] == auth["source_freeze_sha256"]
         and value["data_packet"] == input_data_pin and value["profile"] == profile_pin
         and value["numeric_cases"] == 16 and value["science_cases"] == 16 and value["outer_byte_cases"] == 8
         and value["all_new_controls_passed"] is True
         and value["owner_state"] == "succeeded" and value["exit_code"] == 0
         and value["cloud_execution_stopped"] is True and value["cloud_process_group_alive"] is False,
         "same_current_qualified_cloud_epoch")
    for key in ("owner_status", "owner_manifest", "key_observation", "storage_manifest", "result", "qualification"):
        valid_pin(value[key])
    for row in auth["prior_groups"]:
        need(row["profile"] == profile_pin and row["data_packet"] == input_data_pin,
             "complete_prefix_same_numeric_epoch_and_input_bytes")
    return value
