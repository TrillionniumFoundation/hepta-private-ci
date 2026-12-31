"""Build the two experimental ELF remainder kernels with the locked compiler.

An explicitly supplied qualified B3 is reused, with no new bootstrap claim.
The ordinary path is needed to construct the launcher before selecting the
native source CLI; selecting the CLI here never falls back to the ordinary path.
Python still owns Core admission, orchestration and receipts. GNU ld links the
kernels. The existing CLI wrapper in this isolated experiment still uses GNU
as/objcopy and is recorded as a separate transitional host boundary.
"""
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
NAMES = ("fd_rename", "launcher_text")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--producer-selection", type=Path)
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

    inputs = {HERE / (name + extension): (HERE / (name + extension)).read_bytes()
              for name in NAMES for extension in (".hepta", ".contract.json")}
    inputs[Path(__file__)] = Path(__file__).read_bytes()
    record = {
        "schema": "codex.hia.experimental-native-elf-remainders-kernels.v1",
        "status": "building",
        "revision": revision,
        "compiler_path": str(compiler),
        "compiler_sha256": sha(compiler_bytes),
        "bootstrap": "reused exact qualified B3; no new bootstrap claimed",
        "build_mode": "native-source-cli" if args.producer_selection else "ordinary-native",
        "source_inputs": {str(path): sha(raw) for path, raw in inputs.items()},
        "whole_native_delivery_qualified": False,
        "production_integrated": False,
        "host_owner": "Python Core admission, source framing, custody and receipts; GNU ld; existing CLI startup as/objcopy",
        "native_owner": "locked HIA compilation; admitted fixed ELF metadata and copied or renamed output",
        "kernels": {},
    }
    try:
        prepared = {}
        for name in NAMES:
            raw = inputs[HERE / (name + ".hepta")]
            checked = assemble_program(raw)
            program = checked.as_dict()
            prepared[name] = build.selfhost_object_source(raw, program)
            record["kernels"][name] = {
                "core_sha256": checked.sha256,
                "entry_profile": build.entry_profile({"modules": [name]}, name, program),
                "prepared_sha256": sha(prepared[name]),
            }
        stage = compile_stage
        if args.producer_selection:
            import native_source_producer

            stage, producer_sha, captured = native_source_producer.compile_components(
                args.producer_selection, compiler, prepared, output)
            record["producer_receipt_sha256"] = producer_sha
            inputs.update(captured)
        for name in NAMES:
            obj, receipt = stage(output, name, compiler, prepared[name], output_extension=".o")
            library = output / (name + ".so")
            command = ["/usr/bin/ld", "-m", "elf_x86_64", "-shared",
                       "-z", "defs", "-z", "noexecstack", "-z", "relro",
                       "-z", "now", "--build-id=none", str(obj), "-o", str(library)]
            subprocess.run(command, check=True, capture_output=True, timeout=60)
            record["kernels"][name].update(
                compilation=receipt, object_inventory=inspect_selfhost_object(obj.read_bytes()),
                object_sha256=sha(obj.read_bytes()), library_sha256=sha(library.read_bytes()),
                library=str(library), link_command=command)
        if compiler.read_bytes() != compiler_bytes or any(path.read_bytes() != raw for path, raw in inputs.items()):
            raise ValueError("compiler or captured source changed")
        record.update(status="built", source_unchanged=True)
    except BaseException as error:
        record.update(status="failed", error=type(error).__name__ + ": " + str(error))
        raise
    finally:
        (output / "kernels-build.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": record["status"], "mode": record["build_mode"],
                      "receipt": str(output / "kernels-build.json")}))


if __name__ == "__main__":
    main()
