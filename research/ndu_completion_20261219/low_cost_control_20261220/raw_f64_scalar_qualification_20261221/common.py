"""Closed identities and fixed inventory for the separate raw-bits qualification."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import sys
sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
SCALAR = PARENT / "raw_f64_quantization_20261221"
HELPER = PARENT / "quantized_actor_native_20261221/native_identity.py"
OWNER = PARENT / "hia_wrapper_v2_20261221/ownership.py"
HELPER_SHA = "f91b00b1ba4721fb3d8ff319358fc96944ce17b7f366acc4c75a5f1818ef74ad"
OWNER_SHA = "a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372"
ABI_RESULT_SHA = "2889a5df669017f6b2c4d3701827679d4f2d64fc64726ad7948b94e33de8f48f"
ABI_MANIFEST_SHA = "1f43acb8beb1f01629b8c1f5496183184464225ac4ce15e6ed1811cefb6989f7"
HEPTA_TREE = "483bd62aa58ceab2330a82b7c8ecf1a1ebfb511c"
SOURCES = ("common.py", "build_scalar.py", "scalar_buffers.py", "worker.py",
           "run_scalar.py", "outer.py", "EXECUTION_PROTOCOL.md")
SCALAR_FILES = {
    "scalar_codegen.py": "a0e7a2076d598df4ed88eab1197afde0ce18a69248e030bedc632232a5e0c237",
    "scalar_reference.py": "135f119db3ec561c2d3f4e6879bf65bfa17d48654134045e7dc2673e810f8532",
    "scalar_cases.py": "b33e006fa418f6772dc3d6d01e105044c9f7cae67200393bda50e9778f17f900",
    "SCALAR_PROTOCOL.md": "94d009dd34067ac844d9ec190f41b4deba5f0599b9ed716a6ae992000887d115",
    "THEORY_ZH.md": "cb05535f7fe5b672ad6ece7cd87529b8ccc23e192f4b3cbd566327db31e5e33a",
}
PLAN = dict(scales=[12, 16, 20, 24, 28], native_calls=84035,
    groups=dict(exponent_grid=81920, midpoint_neighbor=1860, r54=20, named_edge=140, buffer=95),
    statuses={"0": 43250, "10": 25, "11": 25, "12": 80, "13": 40620,
              str(1 << 32): 10, str(2 << 32): 10, str(4 << 32): 15},
    per_scale_calls={"12": 16711, "16": 16759, "20": 16807, "24": 16855, "28": 16903},
    per_scale_success={"12": 8554, "16": 8602, "20": 8650, "24": 8698, "28": 8746},
    worker_cpu_seconds=60, worker_address_space_bytes=512 * 1024**2, outer_wait_seconds=180)


def load_fixed(path, sha, name):
    if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
        raise ValueError("Fixed helper changed: " + str(path))
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_helper = load_fixed(HELPER, HELPER_SHA, "_raw_scalar_identity")
require, identity, dump = _helper.require, _helper.identity, _helper.dump
bound_json, verify_files, safe_member = _helper.bound_json, _helper.verify_files, _helper.safe_member
HEPTA_COMMIT, HEPTA_FILES, LINKER_SHA = _helper.HEPTA_COMMIT, _helper.HEPTA_FILES, _helper.LINKER_SHA


def members(root):
    root = Path(root).resolve()
    files = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), "Symlink in qualification artifact")
        if path.is_file() and path != root / "MANIFEST.json":
            files[str(path.relative_to(root))] = identity(path)
    return files


def complete_files(root, sha):
    files = bound_json(Path(root) / "MANIFEST.json", sha)
    require(files == members(root), "Incomplete or changed artifact inventory")
    return files


def add_paths(options):
    for name in ("hepta-source", "linker", "abi-root"):
        options.add_argument("--" + name, type=Path, required=True)


def parser(description):
    options = argparse.ArgumentParser(description=description)
    add_paths(options)
    options.add_argument("--freeze", type=Path, required=True)
    options.add_argument("--freeze-sha256", required=True)
    return options


def forwarded(args):
    result = []
    for name in ("hepta_source", "linker", "abi_root", "freeze", "freeze_sha256"):
        result.extend(("--" + name.replace("_", "-"), str(getattr(args, name))))
    return result


def collect(args):
    abi = _helper.abi_gate(args.abi_root / "RESULT.json", ABI_RESULT_SHA, ABI_MANIFEST_SHA)
    require(abi["files"] == members(args.abi_root), "ABI predecessor has extra or missing members")
    paths = {"sources/" + name: HERE / name for name in SOURCES}
    paths.update({"scalar/" + name: SCALAR / name for name in SCALAR_FILES})
    paths.update({"helpers/native_identity.py": HELPER, "helpers/ownership.py": OWNER,
                  "linker": args.linker, "abi/MANIFEST.json": args.abi_root / "MANIFEST.json"})
    paths.update({"compiler/" + name: args.hepta_source / name for name in HEPTA_FILES})
    paths.update({"abi/" + name: safe_member(args.abi_root, name) for name in abi["files"]})
    actual = {name: identity(path) for name, path in paths.items()}
    fixed = {"scalar/" + name: sha for name, sha in SCALAR_FILES.items()}
    fixed.update({"helpers/native_identity.py": HELPER_SHA, "helpers/ownership.py": OWNER_SHA,
                  "linker": LINKER_SHA})
    fixed.update({"compiler/" + name: sha for name, sha in HEPTA_FILES.items()})
    require(all(actual[name]["sha256"] == sha for name, sha in fixed.items()), "Pinned source/tool changed")
    return actual


def verify(args):
    frozen = bound_json(args.freeze, args.freeze_sha256)
    require(frozen["schema"] == "hepta.raw-f64-scalar.source-freeze.v1"
            and frozen["plan"] == PLAN, "Scalar qualification freeze/plan differs")
    actual = collect(args)
    require(actual == frozen["identity"], "Scalar qualification source/input changed")
    return actual


def environment():
    require(sys.version_info[:3] == (3, 12, 16) and platform.python_implementation() == "CPython"
            and sys.platform == "linux" and platform.machine().lower() in ("x86_64", "amd64")
            and sys.byteorder == "little", "Fixed Linux x86_64 CPython 3.12.16 required")
    require(not [key for key in os.environ if key.startswith("HEPTA_HIA_")], "Unselected HIA helper environment required")


def scalar_module(name):
    return load_fixed(SCALAR / (name + ".py"), SCALAR_FILES[name + ".py"], "_raw_scalar_" + name)


def ownership_class():
    return load_fixed(OWNER, OWNER_SHA, "_raw_scalar_owner").Owner


if __name__ == "__main__":
    options = argparse.ArgumentParser(description="Identity-only freeze; no case/Core/model/native execution")
    add_paths(options)
    options.add_argument("--output", type=Path, required=True)
    args = options.parse_args()
    frozen = dict(schema="hepta.raw-f64-scalar.source-freeze.v1", plan=PLAN, identity=collect(args))
    dump(args.output, frozen)
    print(json.dumps(dict(file=identity(args.output), identity_count=len(frozen["identity"]))))
