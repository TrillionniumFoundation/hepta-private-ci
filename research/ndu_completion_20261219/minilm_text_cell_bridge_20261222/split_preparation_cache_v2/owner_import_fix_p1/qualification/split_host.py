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
