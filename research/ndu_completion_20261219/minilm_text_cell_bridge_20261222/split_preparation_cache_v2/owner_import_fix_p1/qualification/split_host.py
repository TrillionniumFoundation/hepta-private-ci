"""One shared source namespace; different explicitly observed host identities.
Only build runs on desktop. Original numeric/Cell operations remain on ROG.
No discovery, process start, transfer or profile synthesis occurs here.
"""
from pathlib import Path
import os
import sys
import byte_inputs as bio
from minilm_guards import ROOT, SOURCE, BUILD, read_json, completed_H
from minilm_disk import WorkerDisk, AGGREGATE_LIMIT, NEW_ROOT_LIMIT

need = bio.require
SPLIT_ROOT = Path("/home/qian-qi/.cache/ndu-mm384-split-282018-v2")
ORIGINAL_ROOT = Path("/home/qian-qi/.cache/ndu-mm384-282018-v2")
RECEIVED = SPLIT_ROOT / "received_build_v1"
OWNER_PIN = {"bytes": 18154,
    "sha256": "e4c1b17976b1079e768fc92ebabad290b52dbdbbeb918ee3e5f345f911ccda16"}
ROLE_NAMES = (
    "python", "ctypes_init_py", "ctypes_init_pyc", "ctypes_endian_pyc",
    "ctypes_endian_py", "ctypes_extension", "hashlib_extension", "loader",
    "libc", "libcrypto", "libexpat", "libffi", "libm", "libz", "libzstd",
)
NAMES = {
    "build": ("desktop", "/usr/bin/python3.12", [3, 12],
              "TOOL_PLAN.desktop.json", "OWNER_RUNTIME.desktop.json",
              "COMPILER_PROFILE.desktop.actual.json"),
    "integration": ("rog", "/usr/bin/python3.14", [3, 14],
                    "TOOL_PLAN.json", "OWNER_RUNTIME.json",
                    "COMPILER_PROFILE.rog.actual.json"),
}


def pin(value, cap=4 << 20):
    need(type(value) is dict and set(value) == {"bytes", "sha256"}
         and type(value["bytes"]) is int and 0 < value["bytes"] <= cap
         and type(value["sha256"]) is str and len(value["sha256"]) == 64
         and all(c in "0123456789abcdef" for c in value["sha256"])
         and value["sha256"] != "0" * 64, "split_actual_pin")


def load_host(mode, deadline, freeze):
    need(mode in NAMES and ROOT == SPLIT_ROOT, "fixed_split_stage")
    selected, row = read_json(SOURCE / "HOST_EPOCHS.json", deadline, cap=65536)
    need(type(selected) is dict and set(selected) == {
        "schema", "qualification_root", "hosts"}
        and selected["schema"] == "hepta.minilm.split-host-epochs.v1"
        and selected["qualification_root"] == str(SPLIT_ROOT)
        and type(selected["hosts"]) is dict
        and set(selected["hosts"]) == set(NAMES), "two_explicit_host_epochs")
    value = selected["hosts"][mode]
    need(type(value) is dict and set(value) == {
        "ready", "host_alias", "hostname", "machine", "control_version",
        "tool_plan_pin", "compiler_profile_pin", "owner_runtime_pin",
        "owner_roles", "observation_H", "observation_result_pin"},
        "split_host_fields")
    alias, executable, minor, tool, owner, profile = NAMES[mode]
    need(value["ready"] is True and value["host_alias"] == alias
         and type(value["hostname"]) is str and value["hostname"]
         and value["hostname"] == os.uname().nodename
         and value["machine"] == os.uname().machine == "x86_64"
         and sys.executable == executable
         and list(sys.version_info[:2]) == minor
         and type(value["control_version"]) is str
         and sys.version == value["control_version"], "actual_selected_host_control")
    for key in ("tool_plan_pin", "compiler_profile_pin",
                "owner_runtime_pin", "observation_result_pin"):
        pin(value[key])
    completed_H(value["observation_H"])
    need(freeze["files"][tool] == value["tool_plan_pin"]
         and freeze["files"][owner] == value["owner_runtime_pin"]
         and freeze["files"]["owned_command.py"] == OWNER_PIN,
         "frozen_selected_host_profiles_and_same_Owner")
    roles = value["owner_roles"]
    need(type(roles) is dict and set(roles) == set(ROLE_NAMES)
         and len(set(roles.values())) == 15
         and roles["python"] == executable
         and all(type(p) is str and p.startswith("/")
                 and str(Path(p)) == p and ".." not in Path(p).parts
                 for p in roles.values()), "explicit_fifteen_owner_roles")
    return dict(value, tool_plan_file=tool, owner_runtime_file=owner,
                compiler_profile_file=profile), row


def runtime_snapshot(host, deadline, result):
    need(type(host) is dict, "host_epoch_precedes_runtime_snapshot")
    expected, _ = read_json(SOURCE / host["owner_runtime_file"], deadline,
                            host["owner_runtime_pin"], 65536)
    need(type(expected) is dict and type(expected.get("files")) is dict
         and len(expected["files"]) == 15
         and set(expected["files"]) == set(host["owner_roles"].values()),
         "same_Owner_fifteen_current_host_objects")
    for path, wanted in expected["files"].items():
        pin(wanted, 32 << 20)
        actual, _, metadata = bio.read_file(path, deadline, 32 << 20)
        result[path] = {"pin": actual, "metadata": metadata}
        need(actual == wanted, "split_current_owner_object:" + path)


def accepted_build(auth, deadline, record, pure_names):
    """Join remote originals to a distinct, fully re-read local retained ELF."""
    selected = auth["accepted_build"]
    need(type(selected) is dict and set(selected) == {
        "schema", "source_host", "destination_host", "H", "source_publication",
        "source_freeze", "result", "manifest", "artifact", "transfer_receipt"},
        "selected_transferred_build_fields")
    need(selected["schema"] == "hepta.minilm.accepted-desktop-build.v1"
         and selected["source_host"] == "desktop"
         and selected["destination_host"] == "rog"
         and selected["source_freeze"] == auth["source_freeze"]
         and type(selected["source_publication"]) is str
         and len(selected["source_publication"]) == 40
         and all(c in "0123456789abcdef" for c in selected["source_publication"])
         and selected["source_publication"] != "0" * 40,
         "accepted_same_source_desktop_build")
    completed_H(selected["H"])
    for field, cap in (("result", 16 << 20), ("manifest", 1 << 20),
                       ("transfer_receipt", 65536)):
        pin(selected[field], cap)
    saved, result_row = read_json(RECEIVED / "desktop_RESULT.json",
                                 deadline, selected["result"], 16 << 20)
    manifest, manifest_row = read_json(RECEIVED / "desktop_MANIFEST.json",
                                      deadline, selected["manifest"], 1 << 20)
    receipt, receipt_row = read_json(RECEIVED / "TRANSFER_RECEIPT.json",
                                    deadline, selected["transfer_receipt"], 65536)
    need(saved["schema"] == "hepta.minilm.qualification-result.v1"
         and saved["stage"] == "build" and saved["passed"] is True
         and saved["first_error"] is None and not saved["cleanup_errors"]
         and saved["source_freeze"] == auth["source_freeze"]
         and manifest["RESULT.json"]["pin"] == result_row["pin"]
         and [r["name"] for r in saved["tests"]] == list(pure_names)
         and len(saved["commands"]) == 11
         and all(r["complete"] is True for r in saved["commands"]),
         "same_original_build_eight_cases_eleven_Owners")
    artifact = saved["artifact"]["retained"]
    need(artifact == selected["artifact"]
         and artifact["path"] == str(BUILD / "execution_artifacts/worker_host_lib_test")
         and manifest["execution_artifacts/worker_host_lib_test"] == {
             "pin": artifact["pin"], "metadata": artifact["metadata"]},
         "original_desktop_retained_binary_and_manifest")
    pin(artifact["pin"], 512 << 20)
    need(type(receipt) is dict and set(receipt) == {
        "schema", "accepted_by_Root", "source_host", "destination_host",
        "source_H", "source_publication", "source_freeze", "source_result",
        "source_manifest", "source_artifact", "destination", "transport_evidence",
        "source_unchanged_at_transport", "destination_full_readback",
        "destination_directory_fsync", "complete", "first_error", "cleanup_errors"},
         "split_transfer_receipt_fields")
    need(receipt["schema"] == "hepta.minilm.split-build-transfer.v1"
         and receipt["accepted_by_Root"] is True
         and receipt["source_host"] == "desktop"
         and receipt["destination_host"] == "rog"
         and receipt["source_H"] == selected["H"]
         and receipt["source_publication"] == selected["source_publication"]
         and receipt["source_freeze"] == auth["source_freeze"]
         and receipt["source_result"] == selected["result"]
         and receipt["source_manifest"] == selected["manifest"]
         and receipt["source_artifact"] == artifact
         and receipt["source_unchanged_at_transport"] is True
         and receipt["destination_full_readback"] is True
         and receipt["destination_directory_fsync"] is True
         and receipt["complete"] is True and receipt["first_error"] is None
         and receipt["cleanup_errors"] == []
         and type(receipt["transport_evidence"]) is list
         and 1 <= len(receipt["transport_evidence"]) <= 4096,
         "Root_accepted_complete_transfer_not_source_metadata_reuse")
    for evidence in receipt["transport_evidence"]:
        pin(evidence, 64 << 20)
    destination = receipt["destination"]
    need(type(destination) is dict and set(destination) == {"path", "pin", "metadata"}
         and destination["path"] == str(RECEIVED / "worker_host_lib_test")
         and destination["pin"] == artifact["pin"], "fixed_ROG_retained_artifact")
    actual, _, metadata = bio.read_file(destination["path"], deadline, 512 << 20)
    need(actual == artifact["pin"] and metadata == destination["metadata"]
         and metadata[5] == 1 and metadata[2] & 0o7777 == 0o755,
         "fresh_ROG_whole_binary_identity_and_mode")
    # dev/ino are host-local. They are neither copied nor compared across hosts.
    record["accepted_build"] = selected
    record["retained_artifact"] = destination
    record["build_transfer_inputs"] = {
        "desktop_RESULT.json": result_row,
        "desktop_MANIFEST.json": manifest_row,
        "TRANSFER_RECEIPT.json": receipt_row}
    record["cross_host_ELF_loading"] = {
        "source": "desktop", "destination": "rog",
        "byte_identity_checked": True, "metadata_identity_shared": False,
        "ROG_original_Cell_executed": False}
    return destination


def transfer_after(record, deadline):
    if not record.get("build_transfer_inputs"):
        return
    for name, before in record["build_transfer_inputs"].items():
        actual, _, metadata = bio.read_file(RECEIVED / name, deadline, 16 << 20)
        need(actual == before["pin"] and metadata == before["metadata"],
             "transferred_build_evidence_unchanged:" + name)


class SplitDisk(WorkerDisk):
    """Reserve the entire remote desktop root's original 12 GiB upper bound."""
    def __init__(self, deadline, mode):
        super().__init__(deadline)
        need(mode in NAMES, "split_disk_stage")
        self.remote_upper = NEW_ROOT_LIMIT if mode == "integration" else 0

    def sample(self, root, deadline=None, strict=False):
        local = super().sample(root, deadline, strict)
        need(local + self.remote_upper <= AGGREGATE_LIMIT,
             "two_host_owned_root_20GiB_upper")
        return local

    def report(self):
        row = super().report()
        row["remote_desktop_root_upper_bytes"] = self.remote_upper
        row["combined_owned_root_upper_bytes"] = self.peak + self.remote_upper
        row["remote_current_storage_observed_by_this_process"] = False
        return row
