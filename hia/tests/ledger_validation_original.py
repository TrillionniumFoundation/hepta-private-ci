"""Rebuild the frozen original Ledger predicates at O0 and O3 for every raw gate."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

FIXTURE_SHA256 = "2034d0dac434eb99f14a891c3d311a7fc305b492446b822e3910400158a80eed"
ORIGINAL_LEDGER_SHA256 = "391374c52e45a583347225ac2aa690d4a6f99f90e158f7c71a0f2e0b0c13410f"


def prepare_reference(args, prepare):
    supplied = [args.cases, args.reference_O0, args.reference_O3, args.reference_receipt]
    if all(value is not None for value in supplied):
        return
    if any(value is not None for value in supplied):
        raise ValueError("supply the complete retained reference or generate a fresh reference")
    work = args.report.parent / (args.report.stem + "-oracle")
    work.mkdir(parents=True, exist_ok=False)
    args.cases = work / "cases"
    prepare(args.cases)
    inputs = gzip.decompress((args.cases / "original-reference-input.txt.gz").read_bytes())
    fixture = Path(__file__).parent / "fixtures/ledger_validation_original_predicates.rs.txt"
    original = fixture.read_bytes()
    if hashlib.sha256(original).hexdigest() != FIXTURE_SHA256:
        raise ValueError("frozen original Ledger predicate fixture changed")
    selected = args.rustc or os.environ.get("HIA_ORACLE_RUSTC") or os.environ.get("RUSTC") or shutil.which("rustc")
    if selected is None:
        raise ValueError("an actual Rust compiler is required for the original predicate oracle")
    compiler = Path(selected).resolve(strict=True)
    compiler_bytes = compiler.read_bytes()
    source = work / "original.rs"
    source.write_bytes(original)
    report = {
        "schema": "hepta.ledger.original-projection-rust-run.v1",
        "passed": False,
        "source_commit": "a2d84a2d4cb3a6fdff163596deeb2b73ac7a8ea9",
        "original_ledger_sha256": ORIGINAL_LEDGER_SHA256,
        "exact_predicate_bodies": True,
        "original_reference_fixture_sha256": FIXTURE_SHA256,
        "input_sha256": hashlib.sha256(inputs).hexdigest(),
        "executions": {},
        "postflight_errors": [],
        "compiler": {"path": str(compiler), "sha256": hashlib.sha256(compiler_bytes).hexdigest()},
        "whole_product_qualified": False,
    }
    args.reference_receipt = work / "receipt.json"
    try:
        for level in (0, 3):
            binary = work / f"original-O{level}"
            command = [str(compiler), "--edition=2021", "-C", f"opt-level={level}",
                       "-C", "overflow-checks=on", str(source), "-o", str(binary)]
            compiled = subprocess.run(command, capture_output=True, timeout=300, check=False)
            (work / f"compile-O{level}.stdout").write_bytes(compiled.stdout)
            (work / f"compile-O{level}.stderr").write_bytes(compiled.stderr)
            result = {"command": command, "compiled_exit_code": compiled.returncode}
            report["executions"][str(level)] = result
            if compiled.returncode != 0:
                raise ValueError(f"original Rust O{level} compilation failed")
            result["binary_sha256"] = hashlib.sha256(binary.read_bytes()).hexdigest()
            executed = subprocess.run([str(binary)], input=inputs, capture_output=True, timeout=120, check=False)
            output = work / f"O{level}.stdout"
            output.write_bytes(executed.stdout)
            (work / f"O{level}.stderr").write_bytes(executed.stderr)
            result.update(exit_code=executed.returncode, output_bytes=len(executed.stdout),
                          output_sha256=hashlib.sha256(executed.stdout).hexdigest())
            if executed.returncode != 0:
                raise ValueError(f"original Rust O{level} execution failed")
            if hashlib.sha256(binary.read_bytes()).hexdigest() != result["binary_sha256"]:
                raise ValueError("original oracle executable changed")
            setattr(args, f"reference_O{level}", output)
        if args.reference_O0.read_bytes() != args.reference_O3.read_bytes():
            raise ValueError("original Rust O0/O3 disagree")
        if (source.read_bytes() != original or fixture.read_bytes() != original
                or compiler.read_bytes() != compiler_bytes):
            raise ValueError("original reference inputs changed")
        report["passed"] = True
    finally:
        args.reference_receipt.write_text(json.dumps(report, indent=2) + "\n")
