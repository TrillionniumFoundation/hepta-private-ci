"""Reproduce the standalone Core text; does not parse or execute HIA."""

import argparse
import hashlib
import json
from pathlib import Path
import re

import abi
import emit_calculate
import emit_entry
import emit_loops
import emit_validation


def original_functions(text):
    functions = {}
    for match in re.finditer(r"(?m)^fn ([A-Za-z0-9_]+)\(", text):
        end = text.index("\nend\n", match.start()) + 5
        name = match.group(1)
        if name in functions:
            raise ValueError("duplicate original function")
        functions[name] = text[match.start():end]
    return functions


def render(original):
    encoded = original.encode("utf-8")
    if len(encoded) != 68108 or hashlib.sha256(encoded).hexdigest() != abi.ORIGINAL_SHA256:
        raise ValueError("original HIA source mismatch")
    functions = original_functions(original)
    reuse = "".join(functions[name] for name in abi.REUSED_FUNCTIONS)
    result = (
        "hia-asm.v1 hepta.hia.program.v9 gaussian_prior_migration_words_r0\n"
        + emit_entry.emit() + reuse + emit_validation.emit()
        + emit_loops.emit() + emit_calculate.emit()
    )
    return result, {
        "schema": "hepta.prior-migration-helper-reuse.v1",
        "original_blob": abi.ORIGINAL_BLOB,
        "original_sha256": abi.ORIGINAL_SHA256,
        "functions": [
            {
                "name": name,
                "bytes": len(functions[name].encode()),
                "sha256": hashlib.sha256(functions[name].encode()).hexdigest(),
                "candidate_exact_original_body": True,
            }
            for name in abi.REUSED_FUNCTIONS
        ],
        "official_parse_compile_native_calls": 0,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("original", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("reuse_manifest", type=Path)
    args = parser.parse_args()
    source, manifest = render(args.original.read_text())
    with args.output.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(source)
    with args.reuse_manifest.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(manifest, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
