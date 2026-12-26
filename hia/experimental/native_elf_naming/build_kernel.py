"""Compile the experimental HIA ELF naming normalizer with the pinned native producer.

This entry reuses an explicitly selected, hash-bound B3 image. It does not claim
a new B0/B1/B2/B3 bootstrap, change the locked module inventory, or invoke ar.
Python owns Core admission, orchestration and receipts; GNU ld links the kernel.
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


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--producer-selection", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    hepta = args.hepta_root.resolve(strict=True)
    compiler = args.compiler.resolve(strict=True)
    output = args.output.resolve()
    if HIA.parent == output or HIA.parent in output.parents:
        parser.error("output must be outside this source checkout")
    revision = subprocess.check_output(["git", "-C", str(hepta), "rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(["git", "-C", str(hepta), "status", "--porcelain"], text=True)
    compiler_bytes = compiler.read_bytes()
    if revision != REVISION or dirty or sha(compiler_bytes) != COMPILER_SHA256:
        parser.error("clean pinned Hepta checkout and exact qualified B3 are required")
    output.mkdir(parents=True, exist_ok=False)
    sys.path[:0] = [str(HIA), str(hepta)]
    from hepta.hia_agent_assembly import assemble_program
    from tools.qualify_hia_selfhost import inspect_selfhost_object
    import build
    import native_source_producer

    raw = (HERE / "normalize.hepta").read_bytes()
    receipt = {
        "schema": "codex.hia.experimental-native-elf-naming-kernel.v1",
        "status": "running",
        "revision": revision,
        "compiler_path": str(compiler),
        "compiler_sha256": sha(compiler_bytes),
        "bootstrap": "reused exact qualified B3; no new bootstrap claimed",
        "source_sha256": sha(raw),
        "contract_sha256": sha((HERE / "contract.json").read_bytes()),
        "build_driver_sha256": sha(Path(__file__).read_bytes()),
        "whole_native_delivery_qualified": False,
        "host_owner": "Python Core admission, source framing, custody and receipts; GNU as/objcopy startup adapter; GNU ld linking",
        "native_owner": "pinned HIA source compilation; closed ELF admission, symbol naming and normalized ELF bytes",
    }
    try:
        checked = assemble_program(raw)
        program = checked.as_dict()
        profile = build.entry_profile({"modules": ["native_elf_naming"]}, "native_elf_naming", program)
        prepared = build.selfhost_object_source(raw, program)
        receipt.update(core_sha256=checked.sha256, entry_profile=profile, prepared_sha256=sha(prepared))
        stage, producer_sha, captured = native_source_producer.compile_components(
            args.producer_selection, compiler, {"native_elf_naming": prepared}, output)
        obj, compilation = stage(output, "native_elf_naming", compiler, prepared, output_extension=".o")
        receipt.update(producer_receipt_sha256=producer_sha, compilation=compilation,
                       object_inventory=inspect_selfhost_object(obj.read_bytes()))
        library = output / "native_elf_naming.so"
        command = ["/usr/bin/ld", "-m", "elf_x86_64", "-shared", "-z", "defs", "-z", "noexecstack",
                   "-z", "relro", "-z", "now", "--build-id=none", str(obj), "-o", str(library)]
        subprocess.run(command, check=True, capture_output=True, timeout=60)
        if (HERE / "normalize.hepta").read_bytes() != raw or compiler.read_bytes() != compiler_bytes:
            raise ValueError("source or compiler changed")
        if any(path.read_bytes() != data for path, data in captured.items()):
            raise ValueError("producer input changed")
        receipt.update(status="built", link_command=command, object_sha256=sha(obj.read_bytes()),
                       library_sha256=sha(library.read_bytes()), source_unchanged=True)
    except BaseException as error:
        receipt.update(status="failed", error=type(error).__name__ + ": " + str(error))
        raise
    finally:
        (output / "kernel-build.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": "built", "library": str(library), "receipt": str(output / "kernel-build.json")}))


if __name__ == "__main__":
    main()
