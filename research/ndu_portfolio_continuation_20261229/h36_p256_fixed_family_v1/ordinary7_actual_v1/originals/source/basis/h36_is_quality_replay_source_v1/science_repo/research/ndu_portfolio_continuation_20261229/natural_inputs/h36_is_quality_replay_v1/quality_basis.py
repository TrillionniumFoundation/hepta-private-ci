"""Bound the original imported implementation and this separate source version."""
import importlib
from pathlib import Path
import stat

from .quality_contract import canonical, digest, need, take

SOURCE_FILES = ("__init__.py",
                "quality_contract.py",
                "quality_basis.py",
                "quality_capture.py",
                "quality_graph.py",
                "quality_adapter.py",
                "quality_audit.py",
                "quality_controller.py")
BASIS_PINS = {
    "four_modal_ndu_joint_v1": "8574f5964b9f3321f3e4a83a514df141a808c82f8c406908b4dd2e3a87f0df3f",
    "four_modal_joint_v1": "70d34594bd08ab529a9209a9c913caf00908605a63ad6d656569e5e877ce96f4",
    "four_modal_joint_v1.functional_joint": "1e3cb9922790c03b6b5cf9a94adfd15e6fc69308d1a561526106986411414ca6",
    "joint_real_forward_v1": "fc7cdb233fe838b25f245ad30608498637c03d2c0d2da0c592d85b22547bdd07",
    "joint_state_v1": "ed00a6b9dd0b99426df90baca0a07ae901f8fea342a8eccc3884e0afef4bd61f",
    "durable_state_v1": "e6baab3f3d1c4f81c84daa2ae5b39136cb56914791c16d66d0226e0ca561bf3a",
    "durable_real_forward_v1": "61325b077afc75d21aef1d48180f1b555133c530470b28d5efa94afaba01a969",
    "four_modal_ndu_joint_v1.controller": "9b28e3e710a62ba313007b8d8c2c1e8f743b3e552d4b27c99c14aed1f0d38d8d",
    "four_modal_ndu_joint_v1.controller_state": "1729a137899b6c276d06737d087a4b131223585efd9adc174fa5ea601c20b164",
    "four_modal_ndu_joint_v1.portfolio": "049e600c072846fac46103a41ebf78024b43f7faf3efb4e760aec75613efa39f",
    "four_modal_ndu_joint_v1.qualified_tail_codec": "0217ca6517df7004b62c6edc40d19a72ff2092b3172a476cf815147f3316a0b3",
    "four_modal_ndu_joint_v1.native": "bd4df130a299349cacd6ca3a3f825e0f23b78315c21a9c63a441e046b8324e21",
    "four_modal_joint_v1.four_contract": "accc5801a29e62fbad4872a0b00fbe11d7dcb797063f52e23a0370c17902361f",
    "four_modal_joint_v1.four_registry": "999402eeb24e14317a46ed2dc7cef8111ff060be448e31e27e9bb68489bacecc",
    "joint_real_forward_v1.joint_bridge": "fd5521cbe54d61a39e71b2fd38f7c7dfa068aa1bba7efdb0c02df45f4d6cd734",
    "joint_state_v1.joint_owner": "1e329e0813a0fc386aa61137c19d32e666e6b4093fe31d393c3786317a86e35d",
    "real_adapters": "1e1bfd763ff259093c9e8bccf50230dfa4c53706335c526059afb7b35fe4000f",
    "model_store": "35f88418ea27ba8dfe3c3ebb325616ca5f0f8427a1428ad69acefc348aa47825",
    "video_adapter": "6e00ef92abd2de9d0e09691febfa9e52441ff5fa5e56e078068eb45029f50edf",
    "video_store": "073c396f79b4f1b79f684685959c5a35a2d0af8275ccaedf25ec805d2afeef2f",
    "state_codec": "41ddfda5397c239081b800cba5bd2fe51b69182c04ae72e1f287504c180d70e4",
    "owner_bridge": "7dc9ae8bb9a034ced032e28e1964036f005beec9d467bdfe2389b6db0cffd516",
    "durable_state_v1.budget_types": "4a308ee94b3f395b576034cca064064761da908b0d647395ea62b7cb96ea94fc",
    "durable_state_v1.durable_owner": "b37199036511b3d6975214ae8a8d62b40592ed051cdf6473e5e78201116c2220",
    "durable_state_v1.shared_budget": "1790bc3823c742271185bf0277940d4b0d97d0e95173771143d63ea35e24a9bb",
    "durable_real_forward_v1.durable_bridge": "2cf30594196dd9ed62cd88af617e28698662923f5189182f54a7f5c069fc4bbd"
}


def _read(path):
    path = Path(path)
    need(not path.is_symlink(), "SOURCE_SYMLINK")
    first = path.stat()
    need(stat.S_ISREG(first.st_mode) and 0 < first.st_size <= 65536, "SOURCE_SIZE")
    with path.open("rb") as handle:
        raw = handle.read(65537)
    last = path.stat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(len(raw) == first.st_size and all(getattr(first, k) == getattr(last, k)
         for k in fields), "SOURCE_CHANGED")
    return raw


def source_generation(work, trace):
    rows = []
    passes = trace.setdefault("source_read_passes", [])
    need(len(passes) < 2, "SOURCE_READ_PASS_CAP")
    passes.append(rows)
    for name in SOURCE_FILES:
        take(work, trace, "source_file")
        raw = _read(Path(__file__).with_name(name))
        rows.append(dict(path=name, bytes=len(raw), sha256=digest(raw)))
    need(sum(row["bytes"] for row in rows) <= 1048576, "SOURCE_TOTAL")
    trace["source_files"] = rows
    return digest(canonical(dict(schema="hepta.h36-is-quality-source.v1", files=rows)))


def verify_basis(work, trace):
    rows = []
    passes = trace.setdefault("basis_read_passes", [])
    need(len(passes) < 2, "BASIS_READ_PASS_CAP")
    passes.append(rows)
    for name, expected in BASIS_PINS.items():
        take(work, trace, "basis_module")
        module = importlib.import_module(name)
        raw = _read(module.__file__)
        need(digest(raw) == expected, "FROZEN_BASIS_" + name)
        rows.append(dict(module=name, bytes=len(raw), sha256=expected))
    trace["basis_files"] = rows
    return digest(canonical(rows))
