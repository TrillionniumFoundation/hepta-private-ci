"""Compile an FD receipt pin proposal with the original admitted B3 and observer.

This author entry never modifies the canonical selector or grants production
qualification. A proposal still requires the complete FD/ordinary/Cargo gates.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import stat
import subprocess
import sys

import native_source_preparation as preparation
from native_fd_link_receipt_backend import AUXILIARY, IMAGE_FORMAT, INPUTS, LIMITS, MODE
from build import entry_profile, selfhost_object_source, text_section

ROOT = Path(__file__).resolve().parent


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def rendered(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def capture(path, inputs):
    path = Path(path)
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and not path.is_symlink(), "qualification input is not a regular owned file")
    raw = path.read_bytes()
    item = {"bytes": len(raw), "sha256": sha(raw), "mode": stat.S_IMODE(info.st_mode)}
    require(path not in inputs or inputs[path] == item, "qualification input changed during capture")
    inputs[path] = item
    return raw


def compiler_inputs(hepta, inputs):
    raw = subprocess.check_output(["git", "-C", str(hepta), "ls-files", "-z"])
    names = raw.split(b"\0")
    require(names[-1] == b"", "compiler current source inventory is not terminated")
    for name in names[:-1]:
        relative = Path(name.decode("utf-8"))
        require(not relative.is_absolute() and ".." not in relative.parts, "compiler current source path differs")
        capture(hepta / relative, inputs)
    return sha(raw)


def local_python_inputs(inputs):
    names = set()
    for module in tuple(sys.modules.values()):
        location = getattr(module, "__file__", None)
        if not location:
            continue
        path = Path(location).resolve()
        if path.is_relative_to(ROOT) and path.suffix == ".py":
            names.add(str(path.relative_to(ROOT)))
            capture(path, inputs)
    return sorted(names)


def qualify(hepta, prepared, output):
    require(not sys.flags.optimize, "FD receipt qualification requires Python assertions")
    require(platform.system() == "Linux" and platform.machine().lower() in ("x86_64", "amd64"),
            "the original native compiler requires Linux x86-64")
    hepta, lock, compiler_pin = preparation.pinned(hepta)
    prepared = Path(prepared).resolve(strict=True)
    requested = Path(output).absolute()
    require(not any(path.is_symlink() for path in (requested, *requested.parents)),
            "FD qualification output cannot traverse symbolic links")
    output = requested.resolve()
    require(not any(output.is_relative_to(root) for root in (ROOT.parent, hepta, prepared)),
            "FD qualification output must be outside all source and preparation roots")
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    inputs, produced, proposal = {}, {}, None
    report = {"schema": "codex.hia.native-fd-link-receipt-pin-proposal.v1", "status": "running",
              "compiler_pin": compiler_pin, "backend": MODE, "limits": LIMITS,
              "production_selected": False, "whole_native_delivery_qualified": False,
              "native_abi_tests_executed": False, "cargo_tests_executed": False,
              "canonical_selector_changed": False, "inputs_unchanged": False}
    failure = None
    try:
        admitted = preparation.admit(prepared, hepta)
        report["preparation_identity"] = admitted["identity"]
        for path, digest in admitted["inputs"].items():
            require(sha(capture(path, inputs)) == digest, "admitted preparation input changed")
        report["compiler_current_inventory_sha256"] = compiler_inputs(hepta, inputs)
        for name in (*INPUTS.values(), "build.py", "fd_build.py", "native_source_preparation.py",
                     "native_source_producer.py", "toolchain.json", Path(__file__).name):
            capture(ROOT / name, inputs)
        config_raw = capture(ROOT / INPUTS["fd_link_receipt_selection_sha256"], inputs)
        config = preparation.decode(config_raw)
        keys = {"schema", "backend", "revision", "compiler_sha256", "source_sha256", "contract_sha256",
                "kernel_object_sha256", "kernel_image_sha256", "image_format", "observer_sha256",
                "observer_driver_sha256", "qualification_status"}
        require(type(config) is dict and set(config) == keys
                and config["schema"] == "codex.hia.native-fd-link-receipt-selection.v1"
                and config["backend"] == MODE and config["revision"] == lock["revision"]
                and config["compiler_sha256"] == lock["bootstrap_sha256"]
                and config["image_format"] == IMAGE_FORMAT
                and config["qualification_status"] == "pending-native-object-image"
                and config["kernel_object_sha256"] is None and config["kernel_image_sha256"] is None,
                "pin proposal requires the exact pending FD selector, never an enabled replacement")
        require(lock["target"] == "x86_64-unknown-linux-gnu"
                and lock["platform_components"] == ["fd_transfer", "fd_sync"],
                "FD qualification target or platform inventory differs")
        source = capture(ROOT / INPUTS["fd_link_receipt_source_sha256"], inputs)
        require(sha(source) == config["source_sha256"]
                and sha(capture(ROOT / INPUTS["fd_link_receipt_contract_sha256"], inputs)) == config["contract_sha256"],
                "FD qualification source or contract identity differs")
        for field, relative in (("observer_sha256", "tools/hia_selfhost_child.py"),
                                ("observer_driver_sha256", "tools/qualify_hia_selfhost.py")):
            require(sha(capture(hepta / relative, inputs)) == config[field], "original FD observer identity differs")
        assembly = preparation.official(hepta, "hepta.hia_agent_assembly")
        original = preparation.official(hepta, "tools.qualify_hia_selfhost")
        checked = assembly.assemble_program(source)
        report["runtime_python_sources"] = local_python_inputs(inputs)
        entry_profile({"modules": [AUXILIARY]}, AUXILIARY, checked.as_dict())
        captured_source = selfhost_object_source(source, checked.as_dict())
        compiler = prepared / preparation.ROLES["compiler"]
        require(sha(capture(compiler, inputs)) == lock["bootstrap_sha256"], "FD proposal requires actual admitted B3")
        obj, compilation = original.compile_stage(output, AUXILIARY, compiler, captured_source, output_extension=".o")
        object_raw = obj.read_bytes()
        inventory = original.inspect_selfhost_object(object_raw)
        image = text_section(object_raw)
        common = {"case": AUXILIARY, "input_bytes": len(captured_source), "input_sha256": sha(captured_source),
                  "source_unchanged": True, "produced_sha256": sha(object_raw), "produced_bytes": len(object_raw),
                  "status": "returned", "abi_status": 0, "format": IMAGE_FORMAT,
                  "forbidden_compiler_modules_loaded": [], "core_u32": len(object_raw),
                  "artifact_sha256": lock["bootstrap_sha256"], "runner_sha256": config["observer_sha256"],
                  "limits": {"cpu_seconds": 10, "address_bytes": 256 << 20, "stack_bytes": 8 << 20,
                             "core_dumpable": False, "output_capacity": 1 << 20, "workspace_bytes": 1 << 20}}
        require(all(preparation.exact(compilation.get(key), value) for key, value in common.items()),
                "original FD compilation evidence or budgets differ")
        require((output / (AUXILIARY + ".input.bin")).read_bytes() == captured_source
                and image == object_raw[inventory["text_offset"]:inventory["text_offset"] + inventory["text_bytes"]]
                and sha(image) == inventory["text_sha256"] and bool(image),
                "FD object or unchanged text identity differs")
        (output / "kernel.image.bin").write_bytes(image)
        (output / "compilation.json").write_bytes(rendered(compilation))
        proposal = {**config, "kernel_object_sha256": sha(object_raw), "kernel_image_sha256": sha(image),
                    "qualification_status": "pinned-native-object-image"}
        report.update(core_sha256=checked.sha256, prepared_source_sha256=sha(captured_source),
                      object_inventory=inventory, kernel_object_sha256=sha(object_raw),
                      kernel_image_sha256=sha(image), object_bytes=len(object_raw), image_bytes=len(image),
                      original_compilation=compilation)
        for path in sorted(output.rglob("*")):
            if path.is_file():
                capture(path, produced)
    except BaseException as error:
        failure = error
        report.update(status="failed", error=type(error).__name__ + ": " + str(error))
    finally:
        errors = []
        for path, expected in {**inputs, **produced}.items():
            try:
                actual = {}
                capture(path, actual)
                require(actual[path] == expected, "FD qualification input/output custody changed")
            except BaseException as error:
                errors.append({"path": str(path), "error": type(error).__name__ + ": " + str(error)})
        try:
            if "runtime_python_sources" in report:
                require(local_python_inputs({}) == report["runtime_python_sources"],
                        "FD qualification Python source inventory changed")
            require(preparation.pinned(hepta)[2] == compiler_pin, "FD compiler checkout changed")
            require(compiler_inputs(hepta, {}) == report.get("compiler_current_inventory_sha256"),
                    "FD compiler current file inventory changed")
            if "preparation_identity" in report:
                require(preparation.admit(prepared, hepta)["identity"] == report["preparation_identity"],
                        "FD admitted preparation changed")
        except BaseException as error:
            errors.append({"path": str(hepta), "error": type(error).__name__ + ": " + str(error)})
        report["inputs"] = {str(path): value for path, value in inputs.items()}
        report["produced"] = {str(path.relative_to(output)): value for path, value in produced.items()}
        report["finally_errors"] = errors
        report["inputs_unchanged"] = bool(inputs) and not errors
        if errors:
            report["status"] = "failed"
        if failure is not None or errors:
            (output / "receipt.json").write_bytes(rendered(report))
            if failure is not None:
                raise failure
            raise RuntimeError("FD pin proposal finally failed")
    require(proposal is not None and report["inputs_unchanged"], "FD pin proposal is incomplete")
    proposed = output / "proposed-selection.json"
    proposed.write_bytes(rendered(proposal))
    report.update(status="compiled-unqualified", pin_proposal_sha256=sha(proposed.read_bytes()),
                  remaining=["review actual object/image pins", "apply only reviewed canonical selector pins",
                             "complete original FD build and ABI gates", "FD canonical byte/ABI gate",
                             "ordinary receipt gates", "formal producer/validator/Cargo selected path"])
    (output / "receipt.json").write_bytes(rendered(report))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hepta-root", type=Path, required=True)
    parser.add_argument("--preparation", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    value = qualify(args.hepta_root, args.preparation, args.output)
    print(json.dumps({"status": value["status"], "output": str(args.output),
                      "production_selected": False, "whole_native_delivery_qualified": False}))


if __name__ == "__main__":
    main()
