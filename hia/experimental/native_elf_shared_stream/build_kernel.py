"""Build the closed shared linker through a fresh pinned B1/B2/B3 chain.

Python owns authoring admission, bootstrap orchestration, custody and receipts.
The flat HIA linker image requires no GNU ld. The existing B0 seed still does.
This development build does not claim a new complete cold qualification.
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


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    hepta = args.hepta_root.resolve(strict=True)
    output = args.output.resolve()
    if output == HIA.parent or HIA.parent in output.parents or output == hepta or hepta in output.parents:
        parser.error("output must be outside both source checkouts")
    if git(hepta, "rev-parse", "HEAD") != REVISION or git(hepta, "status", "--porcelain", "--untracked-files=normal"):
        parser.error("clean exact pinned Hepta source is required")
    output.mkdir(parents=True, exist_ok=False)
    sys.path[:0] = [str(HIA), str(hepta)]
    from hepta.hia_agent_assembly import assemble_program
    from tools.qualify_hia_selfhost import build_seed, compile_stage, inspect_selfhost_object
    import build as repository_build

    captured = {path: path.read_bytes() for path in
                (HERE / "link_shared_stream.hepta", HERE / "contract.json", Path(__file__), HIA / "build.py",
                 HIA / "toolchain.json", hepta / "examples/hia_bootstrap/selfhost.hepta")}
    raw = captured[HERE / "link_shared_stream.hepta"]
    own = captured[hepta / "examples/hia_bootstrap/selfhost.hepta"]
    report = {"schema": "codex.hia.experimental-native-elf-shared-stream-kernel.v1",
              "status": "building", "revision": REVISION, "source_sha256": sha(raw),
              "contract_sha256": sha(captured[HERE / "contract.json"]),
              "build_driver_sha256": sha(captured[Path(__file__)]),
              "toolchain_lock_sha256": sha(captured[HIA / "toolchain.json"]),
              "bootstrap_generations": [], "cold_qualification_claimed": False,
              "production_integrated": False, "whole_native_delivery_qualified": False,
              "host_owner": "Python Core admission, original B0 bootstrap, process custody and receipts; GNU ld remains in original B0",
              "native_owner": "fresh pinned B1/B2/B3; closed ELF admission and exact shared-object bytes"}
    try:
        bootstrap = output / "bootstrap"
        bootstrap.mkdir()
        compiler, report["bootstrap_seed"] = build_seed(bootstrap, own)
        for generation in ("B1", "B2", "B3"):
            compiler, receipt = compile_stage(
                bootstrap, generation, compiler, own,
                image_format="seed-shared" if generation == "B1" else "flat-x86-64",
                workspace_fill=0x5A if generation == "B3" else 0)
            report["bootstrap_generations"].append(receipt)
        hashes = {row["produced_sha256"] for row in report["bootstrap_generations"]}
        if hashes != {COMPILER_SHA256} or sha(compiler.read_bytes()) != COMPILER_SHA256:
            raise ValueError("fresh native generations do not match the exact pin")
        report.update(compiler_sha256=COMPILER_SHA256, compiler_path=str(compiler),
                      compiler_fixed_point=True)
        checked = assemble_program(raw)
        program = checked.as_dict()
        profile = repository_build.entry_profile({"modules": ["native_elf_shared_stream"]}, "native_elf_shared_stream", program)
        image, compilation = compile_stage(output, "native_elf_shared_stream", compiler, raw)
        prepared = repository_build.selfhost_object_source(raw, program)
        obj, object_compilation = compile_stage(output, "native_elf_shared_stream_object", compiler, prepared, output_extension=".o")
        inventory = inspect_selfhost_object(obj.read_bytes())
        if repository_build.text_section(obj.read_bytes()) != image.read_bytes():
            raise ValueError("flat image differs from the object text")
        if any(path.read_bytes() != before for path, before in captured.items()):
            raise ValueError("captured source changed during build")
        if git(hepta, "rev-parse", "HEAD") != REVISION or git(hepta, "status", "--porcelain"):
            raise ValueError("pinned source checkout changed")
        report.update(status="built", source_unchanged=True, core_sha256=checked.sha256,
                      entry_profile=profile, prepared_sha256=sha(prepared),
                      compilation=compilation, object_compilation=object_compilation,
                      object_inventory=inventory, image_path=image.name, object_path=obj.name,
                      image_sha256=sha(image.read_bytes()), object_sha256=sha(obj.read_bytes()),
                      image_object_text_equal=True)
    except BaseException as error:
        report.update(status="failed", error=type(error).__name__ + ": " + str(error))
        raise
    finally:
        (output / "kernel-build.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": report["status"], "report": str(output / "kernel-build.json"),
                      "image_sha256": report["image_sha256"]}))


if __name__ == "__main__":
    main()
