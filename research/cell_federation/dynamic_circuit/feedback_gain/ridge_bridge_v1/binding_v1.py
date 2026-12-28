"""Frozen bridge inputs and the unchanged exact optional-import fence."""
import json
from pathlib import Path

from ..online_head_owner.control_binding_v1 import (
    fence_snapshot, frozen, install_fence, loaded, record, require, require_fence)

PROTOCOL_SHA = "85b2c0e1858c0c7341ff709436a7c1cf7acc1f760ce26f6f2acd179c23b41c39"


def manifest(path, expected):
    path = Path(path)
    binding = record(path, 1048576)
    require(binding["sha256"] == expected, "frozen_bridge_manifest")
    raw = path.read_bytes()
    import hashlib
    require(len(raw) == binding["bytes"] and hashlib.sha256(raw).hexdigest() == expected,
            "bridge_manifest_changed_on_parse")
    value = json.loads(raw)
    require(value["schema"] == "hepta.ridge-feedback.bridge-sources.v1"
        and value["optimize"] == 0 and value["registered_controls"] == ["B01"]
        and value["protocol_sha256"] == PROTOCOL_SHA
        and value["unknown_dynamic_imports"] == [], "finite_one_bridge_scope")
    optional = value["excluded_optional_imports"]
    require(len(optional) == 2
        and {row["line"]:row["module"] for row in optional} == {
            556:"torch", 557:"tools.hcsn.direct_stem_20261227.upstream.model"}
        and all(row["path"] == "tools/hcsn/direct_stem_20261227/hia_renewal/native_renewal.py"
            and row["source_sha256"] == "43355c46a635dce0973c44000d853f2c19cd19ac0340e17600bb2866aade3963"
            and row["function"] == "compare_upstream" for row in optional),
        "unchanged_exact_forbidden_optional_imports")
    require(len(value["bound_files"]) <= 1024
        and len({row["path"] for row in value["bound_files"]}) == len(value["bound_files"]),
        "unique_bounded_actual_bridge_closure")
    require(value["owner_build"]["receipt_sha256"]
            == "22cb62369238145c621eb08971ba2ed40d5041ef3e4a0a35cc3a4118cbd3b272"
        and value["producer_build"]["receipt_sha256"]
            == "6d767888e008ca70a226329e2ca346416c1c040454c01b9ed2829db10d7c2912",
        "actual_two_separately_compiled_builds")
    return value
