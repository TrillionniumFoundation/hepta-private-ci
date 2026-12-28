"""Reproduce the installed Safe Core/Bayes arithmetic support audit.

This reads exact source and artifact bytes. It neither patches the checker nor
claims to prove native refinement. The decoder is imported unchanged, with its
source identity checked before execution; no emitter is imported.
"""
import argparse
import ast
from collections import Counter
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import re
import struct
import subprocess
import sys


SOURCE_SHA256 = {
    "hepta/hia_safe_core.py": "fbe0eaafdbfb7a7e17d0460105d8db07f55dbeb7d594a320dcb6b824f9e51b78",
    "hepta/hia_safe_core_x64.py": "dc28de7fed8e351147e6d976f93faebb14ac105b585b81ee96094a907a0058d9",
    "hepta/hia_program_native.py": "6af8724c9127b1357ec1d3906f5d5e0a732736fb8f5361b0237c82612dfc592c",
    "hepta/hia_machine_x64.py": "545b1f8a1a302cb70d30e6432af2b565c9a787454f5286c467fe1a7f0bbaa121",
    "hepta/hia_machine_elf.py": "c577ec1ef6cb1fb1e0bf58db2df66ae1b29c0685d40477c7d6d1a0ff37b09e31",
    "docs/HIA_SAFE_CORE_MACHINE_VALIDATION.md": "a3907ed1290fdea13e9803514d74617a68d7732671406029c4a87b9e81236d7e",
}
ARTIFACT_SHA256 = {
    "bayes_core.json": "7f4cd2b9fb57529da00f201e8cd84fe67c121fefd4d28868f14f525c0efaeb5e",
    "bayes_build.json": "4f25fe9b074b4382e31846aa87de6dc75d2321fc428725e4c0d550e1c4a6073d",
    "bayes.o": "49aa67c5cedad26a104f0930b88e86b57d0328333a6aebcc703f49d2c0e5510b",
    "bayes.so": "a8a351deb6c9116848c781fc03bf3a92cde5bdb9eb624e9cfc91495450035d67",
    "installed_manifest.json": "e9525cc95adda2b6a3600f56c1f710dad75708733dfd114104622cf754a68e53",
}


def checked_bytes(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError("identity mismatch: " + str(path))
    return data


def virtual_bytes(elf, address, count):
    if elf[:6] != b"\x7fELF\x02\x01":
        raise ValueError("ELF64 little-endian required")
    phoff = struct.unpack_from("<Q", elf, 32)[0]
    entsize, entries = struct.unpack_from("<HH", elf, 54)
    matches = []
    for i in range(entries):
        typ, _, offset, vaddr, _, filesz, _, _ = struct.unpack_from("<IIQQQQQQ", elf, phoff + i * entsize)
        if typ == 1 and vaddr <= address and address + count <= vaddr + filesz:
            matches.append(elf[offset + address - vaddr:offset + address - vaddr + count])
    if len(matches) != 1:
        raise ValueError("instruction is not uniquely file-backed")
    return matches[0]


def run(source_root, evidence, output):
    sys.dont_write_bytecode = True
    sources = {name: checked_bytes(source_root / name, digest) for name, digest in SOURCE_SHA256.items()}
    artifacts = {name: checked_bytes(evidence / name, digest) for name, digest in ARTIFACT_SHA256.items()}
    manifest = json.loads(artifacts["installed_manifest.json"])
    installed = json.loads((evidence / "installed_refinement_evidence.json").read_text())
    build = json.loads(artifacts["bayes_build.json"])
    core = json.loads(artifacts["bayes_core.json"])
    for name in ("hia_safe_core.py", "hia_safe_core_x64.py"):
        if installed["source_identity"][name] != SOURCE_SHA256["hepta/" + name]:
            raise ValueError("read source differs from installed checker: " + name)
    if installed["proof_binding"]["checker"]["installation"] != manifest["installation"]:
        raise ValueError("installed service identity changed")
    if build["installation"] != manifest["installation"]:
        raise ValueError("build does not belong to this installation")

    tree = ast.parse(sources["hepta/hia_safe_core.py"])
    assignment = next(n for n in tree.body if isinstance(n, ast.Assign)
                      and any(isinstance(t, ast.Name) and t.id == "OPERATIONS" for t in n.targets))
    # Evaluate only the pinned literal/comprehension assignment, with no imports
    # or general builtins. This is an inventory read, not a substituted checker.
    allowed = eval(compile(ast.Expression(assignment.value), "pinned-operation-inventory", "eval"),
                   {"__builtins__": {}, "frozenset": frozenset})
    op_counts = Counter(op["op"] for f in core["functions"] for b in f["blocks"] for op in b["ops"])
    unsupported = {op: n for op, n in sorted(op_counts.items()) if op not in allowed}
    if unsupported != {"int.div.checked": 3, "int.mul.checked": 7}:
        raise ValueError("unexpected Bayes operation inventory")

    spec = importlib.util.spec_from_file_location("hcsn_pinned_safe_core_x64", source_root / "hepta/hia_safe_core_x64.py")
    decoder = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = decoder
    spec.loader.exec_module(decoder)
    probes = []
    cases = [
        ("unsigned_add", "4801c8", "add"), ("unsigned_subtract", "4829c8", "sub"),
        ("register_wrap_imul", "480fafc1", "imul"), ("bit_not", "48f7d0", "not"),
        ("unsigned_full_mul", "48f7e1", None), ("unsigned_div", "48f7f1", None),
        ("signed_full_imul", "48f7e9", None), ("signed_div", "48f7f9", None),
        ("narrow_div", "f7f1", None), ("memory_div", "48f7b100000000", None),
    ]
    for name, encoded, expected in cases:
        row = {"case": name, "bytes_hex": encoded}
        try:
            parsed = decoder.decode(bytes.fromhex(encoded))
            row.update(status="accepted", operations=[v.op for v in parsed.values()])
            if row["operations"] != [expected]:
                raise ValueError("unexpected decoded operation")
        except decoder.SafeCoreMachineRejected as exc:
            row.update(status="rejected", reason=str(exc))
            if expected is not None:
                raise
        probes.append(row)

    disassembly = subprocess.run(["objdump", "-d", str(evidence / "bayes.so")],
                                check=True, capture_output=True, text=True).stdout
    (output / "bayes.objdump.txt").write_text(disassembly)
    sites = []
    pattern = re.compile(r"^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2}\s+)+)\s*(mul|div)\s+(.*)$")
    for line in disassembly.splitlines():
        match = pattern.match(line)
        if match is None:
            continue
        address, encoded, instruction, operands = match.groups()
        data = bytes.fromhex(encoded)
        if virtual_bytes(artifacts["bayes.so"], int(address, 16), len(data)) != data:
            raise ValueError("disassembly bytes do not match the retained final image")
        try:
            decoder.decode(data)
        except decoder.SafeCoreMachineRejected as exc:
            sites.append({"virtual_address": int(address, 16), "bytes_hex": data.hex(),
                          "instruction": instruction, "operands": operands,
                          "status": "rejected", "reason": str(exc)})
        else:
            raise ValueError("installed decoder unexpectedly supports the actual arithmetic")
    if Counter(s["instruction"] for s in sites) != {"mul": 7, "div": 3}:
        raise ValueError("unexpected actual machine inventory")
    report = {
        "schema": "hcsn.hia.safe-core-lowering-audit.v1",
        "scope": "source and instruction-support audit; no new native refinement proof",
        "source_commit": "e8e4620c38ddad64a57a8fc54aed027fb85b82b7",
        "source_sha256": SOURCE_SHA256, "artifact_sha256": ARTIFACT_SHA256,
        "installation": manifest["installation"],
        "installed_refinement": {key: installed[key] for key in ("outcome", "reason", "queries", "solver")},
        "core": {"functions": len(core["functions"]),
                 "blocks": sum(len(f["blocks"]) for f in core["functions"]),
                 "operations": sum(op_counts.values()), "operation_counts": dict(sorted(op_counts.items())),
                 "outside_safe_core": unsupported},
        "supported_core_operations": sorted(allowed), "decoder_probes": probes,
        "actual_machine_arithmetic_sites": sites,
        "production_backend_declares_checked_mul_div": all(x in build["native_build"]["supported_opcodes"]
                                                           for x in unsupported),
        "safe_core_shape_limits_exceeded": False,
        "source_identity_matches_installed_checker": True,
        "installed_independent_refinement_supported": False,
        "all_input_native_refinement_proved": False,
        "checker_or_service_mutated": False,
        "audit_reproduced": True,
    }
    (output / "AUDIT.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"audit_reproduced": True, "unsupported_core": unsupported,
                      "actual_machine_sites": len(sites), "decoder_probes": len(probes),
                      "all_input_native_refinement_proved": False}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    run(args.source_root, args.evidence, args.output)
