"""Build the unchanged binary64 affine kernel with an actual pinned checkout."""
import argparse
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

from .hia_point import (COMPILER_COMMIT, COMPILER_REPOSITORY, EXTENT, KERNEL_BYTES,
                        KERNEL_SHA256, PROFILE, _host, _read, _sha, recipe)


def _git(root, *arguments):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1",
               GIT_NO_REPLACE_OBJECTS="1", GIT_TERMINAL_PROMPT="0")
    command = ["git", "--no-optional-locks", "-c", "gc.auto=0",
               "-c", "maintenance.auto=false", "-c", "core.fsmonitor=false",
               "-c", "core.hooksPath=/dev/null", "-C", str(root), *arguments]
    return subprocess.check_output(command, env=env, timeout=60)


def _checkout(root):
    head = _git(root, "rev-parse", "HEAD").decode("ascii").strip()
    if head != COMPILER_COMMIT:
        raise ValueError("actual compiler HEAD differs from the fixed commit")
    if (_git(root, "status", "--porcelain", "--untracked-files=all")
            or _git(root, "ls-files", "--others", "--ignored", "--exclude-standard")):
        raise ValueError("fresh compiler checkout must have no changed/extra/cache files")
    return head


def _compiler(root):
    _checkout(root)
    if any(k.startswith("HEPTA_HIA_") for k in os.environ):
        raise ValueError("this recipe requires an unselected compiler process")
    if any(name == "hepta" or name.startswith("hepta.") for name in sys.modules):
        raise ValueError("build must start without an already imported compiler")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(root))
    assembler = importlib.import_module("hepta.hia_agent_assembly")
    backend = importlib.import_module("hepta.hia_program_native")
    return assembler, backend


def _compiler_record(root, backend):
    implementation = backend._implementation_hash()
    loaded = []
    for name, module in sorted(tuple(sys.modules.items())):
        if not (name == "hepta" or name.startswith("hepta.")):
            continue
        filename = getattr(module, "__file__", None)
        if filename is None:
            raise ValueError("compiler module has no source file")
        path = Path(filename).resolve(strict=True)
        relative = path.relative_to(root).as_posix()
        raw = _read(path, 2097152)
        pinned = _git(root, "cat-file", "blob", COMPILER_COMMIT + ":" + relative)
        if raw != pinned:
            raise ValueError("loaded compiler source differs from fixed Git blob: " + relative)
        blob = _git(root, "rev-parse", COMPILER_COMMIT + ":" + relative).decode("ascii").strip()
        loaded.append({"module": name, "path": relative, "git_blob": blob,
                       "bytes": len(raw), "sha256": _sha(raw)})
    required = {"hepta.hia_agent_assembly", "hepta.hia_program_native"}
    if not required <= {row["module"] for row in loaded}:
        raise ValueError("the expected compiler modules were not loaded")
    return {"repository": COMPILER_REPOSITORY, "head": _checkout(root),
            "tree": _git(root, "rev-parse", "HEAD^{tree}").decode("ascii").strip(),
            "tracked_clean": True, "unselected_fresh_process": True,
            "implementation_sha256": implementation, "loaded_sources": loaded}


def _write_json(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as target:
        target.write(raw)
    return raw


def compile_kernel(hepta_root, kernel_source, output_directory):
    """One actual build; no model/native/application invocation is performed."""
    output = Path(output_directory).resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic_ns()
    commands = []
    status = {"schema": PROFILE + ".build-attempt", "status": "running",
              "native_calls": 0, "application_runs": 0}
    try:
        _host()
        initial_recipe = recipe()
        root = Path(hepta_root).resolve(strict=True)
        source = _read(kernel_source, KERNEL_BYTES)
        if len(source) != KERNEL_BYTES or _sha(source) != KERNEL_SHA256:
            raise ValueError("unchanged original binary64 affine source required")
        with (output / "binary64_affine.hepta").open("xb") as target:
            target.write(source)
        assembler, backend = _compiler(root)
        before_implementation = backend._implementation_hash()
        checked = assembler.assemble_program(source)
        document = checked.as_dict()
        if (document["schema"] != "hepta.hia.program.v8"
                or document["module"] != "binary64_affine"):
            raise ValueError("checked source has an unexpected Core/module")
        with (output / "checked_core.json").open("xb") as target:
            target.write(checked.canonical_bytes)
        build = backend.build_program_machine(
            document, output / "binary64_affine.so", linker="ld", command_log=commands,
            foreign_buffer_exports=(("f0", EXTENT),))
        compiler = _compiler_record(root, backend)
        if (compiler["implementation_sha256"] != before_implementation
                or recipe() != initial_recipe):
            raise ValueError("compiler or consumer changed during build")
        image = _read(output / "binary64_affine.so", 67108864)
        if (build["artifact_sha256"] != _sha(image)
                or build["core_sha256"] != checked.sha256
                or build["implementation_sha256"] != before_implementation
                or build["exports"] != ["f0"]):
            raise ValueError("produced artifact identity differs from the checked build")
        receipt = {"schema": PROFILE + ".build", "recipe": initial_recipe,
                   "compiler": compiler, "checked_core_sha256": checked.sha256,
                   "artifact_sha256": _sha(image), "artifact_bytes": len(image),
                   "build": build,
                   "claims": {"native_arithmetic_executed": False,
                              "whole_model_native": False, "selfhost_compiler_used": False,
                              "point_domain_enforced_by_generic_kernel": False,
                              "action_authority_granted": False}}
        manifest = _write_json(output / "build.json", receipt)
        status.update(status="native_emitted_not_executed",
                      build_sha256=_sha(manifest), artifact_sha256=_sha(image),
                      checked_core_sha256=checked.sha256)
        return receipt
    except BaseException as error:
        status.update(status="failed", error_type=type(error).__name__,
                      error=str(error), traceback=traceback.format_exc())
        raise
    finally:
        status["elapsed_ns"] = time.monotonic_ns() - started
        status["python"] = sys.version
        _write_json(output / "COMMANDS.json", commands)
        _write_json(output / "ATTEMPT.json", status)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--kernel", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    compile_kernel(args.compiler, args.kernel, args.output)
    # The orchestrator must independently read/freeze these exact bytes before
    # cold-loader use. Printing a digest is not itself trusted publication.
    print(json.dumps({"build_sha256": _sha(_read(args.output / "build.json", 2097152)),
                      "artifact_sha256": _sha(_read(args.output / "binary64_affine.so", 67108864)),
                      "status": "native_emitted_not_executed"}, sort_keys=True))


if __name__ == "__main__":
    main()
