"""Declare the exact historical owner used by joint action-table qualification."""

import hashlib
import json


MODULE = "joint_action_table_owner"
ORIGINAL = {
    "revision": "2a7da342bbae88232cc798973aa039947ced5567",
    "tree": "418846b95438c85cd8d2f64d462aec1c42855798",
    "path": "codex-rs/hepta-bellman-operator/src/joint_action_table.rs",
    "bytes": 5404,
    "sha256": "d4fb5c7e78c1680adb80bbde307210c19cb9878a4d0025a222d6d4ed53327c16",
    "git_blob": "17acd6a685cb78b9a304fcee34b5c446b8e9de1c",
}


def historical_inputs(repo):
    """Return the complete owner identity, rejecting partial module admission."""
    source = repo / "hia/joint_action_table_owner.hepta"
    contract = repo / "hia/joint_action_table_owner.buffer_contract.json"
    manifest = repo / "hia/toolchain.json"
    present = any(path.exists() or path.is_symlink() for path in (source, contract))
    if manifest.is_symlink() or (present and not manifest.is_file()):
        raise ValueError("joint action-table requires a regular toolchain manifest")
    if not manifest.is_file():
        return []
    modules = json.loads(manifest.read_bytes()).get("modules", [])
    if not isinstance(modules, list) or any(not isinstance(name, str) for name in modules):
        raise ValueError("joint action-table module selection must be a string list")
    if MODULE not in modules and not present:
        return []
    if modules.count(MODULE) != 1:
        raise ValueError("joint action-table requires exactly one module selection")
    if any(path.is_symlink() or not path.is_file() for path in (source, contract)):
        raise ValueError("joint action-table source and contract must be regular files")
    document = json.loads(contract.read_bytes())
    if document.get("schema") != "codex.hia.joint-action-table-owner-buffer-contract.v1":
        raise ValueError("joint action-table contract schema differs")
    raw = source.read_bytes()
    if (document.get("source_bytes") != len(raw)
            or document.get("source_sha256") != hashlib.sha256(raw).hexdigest()):
        raise ValueError("joint action-table current source identity differs")
    owner = document.get("original_owner", {})
    if (not isinstance(owner, dict)
            or any(owner.get(key) != value for key, value in ORIGINAL.items())
            or owner.get("body_retained_exactly_for_tests") is not True):
        raise ValueError("joint action-table original owner identity differs")
    return [{**ORIGINAL, "ancestor": True}]
