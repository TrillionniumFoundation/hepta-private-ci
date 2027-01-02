"""Build one research Q61 log-tau response slice with the pinned original HIA bootstrap APIs."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--source-export", type=Path, required=True)
    parser.add_argument("--toolchain", type=Path, required=True)
    parser.add_argument("--kernel", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--execution-id", required=True)
    parser.add_argument("--execution-site", required=True)
    parser.add_argument("--remote-execution", action="store_true")
    args = parser.parse_args()
    root, output = args.hepta_root.resolve(), args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic_ns()
    pins = {}
    record = {"schema": "hepta.research.temporal-logtau-q61.native-build.v1",
              "status": "running", "source_tree_complete": False,
              "product_module_inventory_build": False,
              "cargo_native_link_receipt": False, "remote_execution": args.remote_execution,
              "execution_id": args.execution_id, "execution_site": args.execution_site}
    try:
        lock_bytes = args.toolchain.read_bytes()
        lock = json.loads(lock_bytes)
        export_bytes = args.source_export.read_bytes()
        exported = json.loads(export_bytes)
        if (lock["revision"] != "dc7c2d68440cc030426054e19665b6f20a85290a"
                or exported["commit"] != lock["revision"]
                or lock["target"] != "x86_64-unknown-linux-gnu"
                or platform.system() != "Linux"
                or platform.machine().lower() not in {"x86_64", "amd64"}):
            raise ValueError("Pinned compiler revision and Linux x86-64 are required")
        pins = {entry["path"]: entry for entry in exported["files"]}
        for relative, pin in pins.items():
            content = (root / relative).read_bytes()
            blob = hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest()
            if len(content) != pin["bytes"] or digest(content) != pin["sha256"] or blob != pin["git_blob"]:
                raise ValueError("Compiler source mismatch: " + relative)
        sys.path.insert(0, str(root))
        from hepta.hia_agent_assembly import assemble_program
        from tools.qualify_hia_selfhost import build_seed, compile_stage, inspect_selfhost_object
        source = args.kernel.read_bytes()
        checked = assemble_program(source)
        program = checked.as_dict()
        if program["schema"] != "hepta.hia.program.v9":
            raise ValueError("The Q61 slice requires the locked v9 word memory profile")
        header, body = source.split(b"\n", 1)
        expected = f"hia-asm.v1 {program['schema']} {program['module']}".encode("ascii")
        if header != expected:
            raise ValueError("The source header differs from its checked Core")
        # Exact header projection used by hia/build.py::selfhost_object_source.
        prepared = f"hia-asm.v1 {program['schema']} selfhost_elf\n".encode("ascii") + body
        (output / "prepared_kernel.hepta").write_bytes(prepared)
        (output / "checked_core.json").write_bytes(checked.canonical_bytes)
        bootstrap = output / "bootstrap"
        bootstrap.mkdir()
        own_source = (root / "examples/hia_bootstrap/selfhost.hepta").read_bytes()
        record.update(compiler_revision=lock["revision"], target=lock["target"],
                      source_export_sha256=digest(export_bytes), toolchain_sha256=digest(lock_bytes),
                      kernel_source_sha256=digest(source), prepared_source_sha256=digest(prepared),
                      checked_core_sha256=checked.sha256,
                      kernel_functions=len(program["functions"]),
                      compiler_selfhost_source_sha256=digest(own_source))
        compiler, seed = build_seed(bootstrap, own_source)
        record["seed"] = seed
        record["generations"] = []
        for generation in ("B1", "B2", "B3"):
            compiler, receipt = compile_stage(
                bootstrap, generation, compiler, own_source,
                image_format="seed-shared" if generation == "B1" else "flat-x86-64",
                workspace_fill=0x5A if generation == "B3" else 0)
            record["generations"].append(receipt)
        if {entry["produced_sha256"] for entry in record["generations"]} != {lock["bootstrap_sha256"]}:
            raise ValueError("Actual B1/B2/B3 did not reproduce the original locked compiler bytes")
        record["fresh_B1_B2_B3_match_locked_bytes"] = True
        obj, compilation = compile_stage(output, "temporal_logtau_q61", compiler, prepared,
                                         output_extension=".o")
        record["compilation"] = compilation
        object_bytes = obj.read_bytes()
        inventory = inspect_selfhost_object(object_bytes)
        image = object_bytes[inventory["text_offset"]:inventory["text_offset"] + inventory["text_bytes"]]
        if digest(image) != inventory["text_sha256"]:
            raise ValueError("Admitted object text changed")
        image_path = output / "temporal_logtau_q61.image.bin"
        image_path.write_bytes(image)
        record.update(object_inventory=inventory, image_file=image_path.name,
                      image_sha256=digest(image), image_bytes=len(image),
                      runtime_image_format="flat-x86-64", status="passed")
    except Exception as error:
        record.update(status="failed", exception=repr(error), traceback=traceback.format_exc())
    finally:
        loaded = []
        for name, module in tuple(sys.modules.items()):
            if (name == "hepta" or name.startswith("hepta.") or name.startswith("tools.")):
                file = getattr(module, "__file__", None)
                if file:
                    path = Path(file).resolve()
                    relative = path.relative_to(root).as_posix()
                    content = path.read_bytes()
                    pin = pins.get(relative)
                    exact = pin is not None and digest(content) == pin["sha256"]
                    loaded.append({"module": name, "path": relative,
                                   "sha256": digest(content), "matches_fixed_source": exact})
                    if not exact:
                        record.update(status="failed", source_failure=relative)
        record["loaded_source_files"] = loaded
        record["elapsed_ns"] = time.monotonic_ns() - started
        record["python"] = {"version": platform.python_version(), "path": sys.executable}
        record["build_driver_sha256"] = digest(Path(__file__).read_bytes())
        (output / "BUILD_RESULT.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: record.get(key) for key in
                      ("status", "elapsed_ns", "image_bytes", "image_sha256", "exception")}, sort_keys=True))
    raise SystemExit(0 if record["status"] == "passed" else 1)


if __name__ == "__main__":
    main()
