"""Freeze source, then bind actual compiler outputs. This never loads an ELF."""

import argparse
import ast
import base64
import json
from pathlib import Path

from .core_source import source_bytes
from .journal import require
from .native import BINDING, BUILD_PATHS, EXPORTS, FREEZE, RESEARCH, SOURCE_PATHS, TOOLS, digest, retained


def item(root, path):
    raw = (root / path).read_bytes()
    return {"path": path, "bytes": len(raw), "sha256": digest(raw)}


def write_new(root, path, document):
    raw = (json.dumps(document, indent=2, sort_keys=True) + "\n").encode()
    with (root / path).open("xb") as output:
        output.write(raw)
    return {"path": path, "bytes": len(raw), "sha256": digest(raw)}


def freeze_source(root):
    require((root / (TOOLS + "joint9.core.json")).read_bytes() == source_bytes(), "Core generator differs")
    for path in SOURCE_PATHS:
        if path.endswith(".py"):
            tree = ast.parse((root / path).read_text(), filename=path)
            require(not any(isinstance(node, ast.ImportFrom) and node.module == "__future__"
                            for node in ast.walk(tree)), "__future__ is forbidden")
    return write_new(root, RESEARCH + "SOURCE_FREEZE.json", {
        "schema": "hepta.hcsn.hia-joint9-source-freeze.v1", "status": "SOURCE_FROZEN_BUILD_PENDING",
        "files": [item(root, path) for path in sorted(SOURCE_PATHS)],
        "checks": ["Python AST parse", "no __future__", "exact deterministic Core source bytes"],
        "not_performed": ["HIA admission", "native emission", "VM execution", "native execution", "scientific qualification"]})


def freeze_native(root, source_freeze_sha256):
    frozen_path = RESEARCH + "SOURCE_FREEZE.json"
    raw = (root / frozen_path).read_bytes()
    require(digest(raw) == source_freeze_sha256, "external source-freeze identity differs")
    source = json.loads(raw)
    require(source["status"] == "SOURCE_FROZEN_BUILD_PENDING", "source freeze status differs")
    paths = [row["path"] for row in source["files"]]
    require(len(paths) == len(set(paths)) and set(paths) == set(SOURCE_PATHS), "source closure differs")
    for row in source["files"]:
        retained(root, row)
    core_source = item(root, TOOLS + "joint9.core.json")
    admitted, build_file, encoded_file = [item(root, path) for path in BUILD_PATHS]
    require(json.loads(retained(root, core_source)) == json.loads(retained(root, admitted)),
            "admitted Core graph differs")
    build = json.loads(retained(root, build_file))["native_build"]
    require(build["core_sha256"] == admitted["sha256"], "build admitted Core identity differs")
    elf = base64.b64decode(retained(root, encoded_file).decode("ascii").strip(), validate=True)
    require(digest(elf) == build["artifact_sha256"] and len(elf) == build["artifact_bytes"],
            "actual encoded ELF and build evidence differ")
    require(sorted(build["foreign_buffer_exports"]) == [[name, 1024] for name in EXPORTS],
            "actual export extent differs")
    require(build["profile"] == "hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1"
            and build["kind"] == "shared" and build["ok"] is True, "actual build profile differs")
    claims = build["claims"]
    require(claims["direct_machine_code"] is True and claims["standalone_core_reverified"] is True,
            "direct HIA verification required")
    require(all(claims[key] is False for key in ("c_codegen_used", "rust_codegen_used", "llvm_ir_used",
                "llvm_codegen_used", "assembler_used", "fallback_used")), "alternative code generation rejected")
    write_new(root, BINDING, {"schema": "hepta.hcsn.hia-joint9-native-binding.v1",
        "core_source": core_source, "admitted_core": admitted, "build_evidence": build_file,
        "encoded_elf": encoded_file, "native": {"bytes": len(elf), "sha256": digest(elf)},
        "max_buffer_bytes": 1024, "exports": list(EXPORTS),
        "native_execution_qualified": False, "installed_runtime_adopted": False})
    paths = sorted(set(SOURCE_PATHS + BUILD_PATHS + (BINDING, frozen_path)))
    return write_new(root, FREEZE, {"schema": "hepta.hcsn.hia-joint9-run-freeze.v1",
        "status": "NATIVE_RUN_FROZEN", "files": [item(root, path) for path in paths],
        "source_freeze_sha256": source_freeze_sha256,
        "native_execution_qualified": False, "installed_runtime_adopted": False})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("source", "native"))
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--source-freeze-sha256")
    args = parser.parse_args()
    result = (freeze_source(args.root) if args.phase == "source"
              else freeze_native(args.root, args.source_freeze_sha256))
    print(json.dumps(result, sort_keys=True))
