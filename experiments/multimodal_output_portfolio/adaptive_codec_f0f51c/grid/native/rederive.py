"""Rebuild from commit-addressed source files, then test from another process."""

import argparse
import hashlib
import json
import os
import platform
import sys
from pathlib import Path

import executable as ex


INPUTS = ex.HERE / "compiler_inputs.json"


def verify(compiler, files):
    root = compiler.resolve(strict=True)
    for name, sha in files.items():
        path = root / name
        if path.resolve(strict=True) != path or not path.is_relative_to(root):
            raise ValueError("compiler path")
        body = path.read_bytes()
        git = b"blob %d\0" % len(body) + body
        if hashlib.sha1(git).hexdigest() != sha:
            raise ValueError(("different compiler source", name))


def build(compiler, dest):
    inputs = json.loads(INPUTS.read_text())
    if inputs["commit"] != ex.PIN:
        raise ValueError("compiler version")
    files = inputs["files"]
    root = compiler.resolve(strict=True)
    verify(root, files)
    sys.path.insert(0, str(root))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import compile_program_machine, emit_program_machine

    lock = json.loads(ex.LOCK.read_text())
    if lock["compiler"] != ex.PIN or lock["sources"] != ex.files():
        raise ValueError("HIA source")
    dest.mkdir(mode=0o700)
    details = {}
    for name in ex.NAMES:
        obj = assemble_program((ex.HERE / (name + ".hia")).read_bytes())
        buffers = ((name, 72),) if name == "admit" else ()
        image = emit_program_machine(obj, foreign_buffer_exports=buffers)
        expect = lock["images"][name]
        if (
            image.exports != (name,)
            or image.sha256 != expect["machine"]
            or image.profile != expect["profile"]
            or len(image.text_bytes) != expect["bytes"]
        ):
            raise ValueError("unexpected machine code")
        lib = dest / (name + ".so")
        log = compile_program_machine(image, program=obj, output=lib, linker="ld")
        if not log["ok"] or ex.sha(lib) != expect["library"]:
            raise ValueError("different library")
        details[name] = {
            k: log[k]
            for k in (
                "core_sha256",
                "machine_text_sha256",
                "object_sha256",
                "artifact_sha256",
                "artifact_bytes",
            )
        }
        details[name]["linker"] = log["toolchain"]["version"]
    imported = []
    for key, module in tuple(sys.modules.items()):
        if key == "hepta" or key.startswith("hepta."):
            rel = str(Path(module.__file__).resolve(strict=True).relative_to(root))
            if rel not in files:
                raise ValueError(("unlisted import", key))
            imported.append(rel)
    verify(root, files)
    return {
        "compiler": ex.PIN,
        "inputs": ex.sha(INPUTS),
        "file_count": len(files),
        "loaded": sorted(imported),
        "build_python": platform.python_version(),
        "images": details,
    }


def cold(dest):
    import check_native

    host = ex.Native(dest)
    history, paths = check_native.validate_history(host)
    assignments, digest = check_native.validate_admission(host)
    spec = ex.HERE / "checked_v1.json"
    expected = json.loads(spec.read_text())
    for source in (ex.LOCK, Path(check_native.__file__), Path(check_native.contracts.__file__)):
        if expected["sources"][source.name] != ex.sha(source):
            raise ValueError("test source")
    out = {
        "history": history,
        "outcomes": paths,
        "assignments": assignments,
        "digest": digest,
    }
    if any(value != expected[k] for k, value in out.items()):
        raise ArithmeticError("external regression")
    out["checked"] = ex.sha(spec)
    out["cold_python"] = platform.python_version()
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("dest", type=Path)
    p.add_argument("--compiler", type=Path)
    args = p.parse_args()
    os.umask(0o077)
    result = build(args.compiler, args.dest) if args.compiler else cold(args.dest)
    print(json.dumps(result, sort_keys=True, indent=2))
