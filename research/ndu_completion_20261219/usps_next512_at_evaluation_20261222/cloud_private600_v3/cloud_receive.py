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
