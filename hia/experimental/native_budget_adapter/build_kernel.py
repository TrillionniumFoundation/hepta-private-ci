"""Compile the fixed startup-budget object emitter with the exact already qualified HIA B3."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
HIA = HERE.parents[1]
REVISION = "ef784f65c50bcc3c72ffffbb715caadcf0f96b44"
COMPILER_SHA256 = "8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    hepta = args.hepta_root.resolve(strict=True)
    compiler = args.compiler.resolve(strict=True)
    output = args.output.resolve()
    if HIA.parent == output or HIA.parent in output.parents:
        parser.error("output must be outside the source checkout")
    revision = subprocess.check_output(["git", "-C", str(hepta), "rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(["git", "-C", str(hepta), "status", "--porcelain"], text=True)
    compiler_bytes = compiler.read_bytes()
    if revision != REVISION or dirty or sha(compiler_bytes) != COMPILER_SHA256:
        parser.error("clean pinned Hepta checkout and exact qualified B3 are required")
    output.mkdir(parents=True, exist_ok=False)
    sys.path[:0] = [str(HIA), str(hepta)]
    from hepta.hia_agent_assembly import assemble_program
    from tools.qualify_hia_selfhost import compile_stage, inspect_selfhost_object
    import build

    inputs = {path: path.read_bytes() for path in (
        HERE / "emit_adapter.hepta", HERE / "adapter.contract.json", Path(__file__),
        HIA / "native_producer_budget.S", HIA / "build.py")}
    contract = json.loads(inputs[HERE / "adapter.contract.json"])
    if sha(inputs[HIA / "native_producer_budget.S"]) != contract["adapter_source_sha256"]:
        raise ValueError("the fixed assembly source changed; requalify its HIA emitter")
    record = {
        "schema": "codex.hia.native-budget-adapter-kernel-build.v1", "status": "building",
        "revision": revision, "compiler_sha256": sha(compiler_bytes),
        "bootstrap": "reused exact qualified B3; no new bootstrap claimed",
        "source_inputs": {str(path): sha(raw) for path, raw in inputs.items()},
        "production_integrated": False, "whole_native_delivery_qualified": False,
        "host_owner": "Python Core admission, orchestration and receipts; GNU ld for the test library",
        "native_owner": "fixed startup-budget ELF object construction",
    }
    try:
        raw = inputs[HERE / "emit_adapter.hepta"]
        checked = assemble_program(raw)
        prepared = build.selfhost_object_source(raw, checked.as_dict())
        obj, receipt = compile_stage(output, "emit_adapter", compiler, prepared, output_extension=".o")
        library = output / "emit_adapter.so"
        command = ["/usr/bin/ld", "-m", "elf_x86_64", "-shared", "-z", "defs",
                   "-z", "noexecstack", "-z", "relro", "-z", "now", "--build-id=none",
                   str(obj), "-o", str(library)]
        subprocess.run(command, check=True, capture_output=True, timeout=60)
        if compiler.read_bytes() != compiler_bytes or any(path.read_bytes() != raw for path, raw in inputs.items()):
            raise ValueError("compiler or captured source changed")
        record.update(status="built", core_sha256=checked.sha256,
                      prepared_sha256=sha(prepared), compilation=receipt,
                      object_inventory=inspect_selfhost_object(obj.read_bytes()),
                      object_sha256=sha(obj.read_bytes()), library_sha256=sha(library.read_bytes()),
                      library=str(library), link_command=command, source_unchanged=True)
    except BaseException as error:
        record.update(status="failed", error=type(error).__name__ + ": " + str(error))
        raise
    finally:
        (output / "kernel-build.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": record["status"], "receipt": str(output / "kernel-build.json")}))


if __name__ == "__main__":
    main()
