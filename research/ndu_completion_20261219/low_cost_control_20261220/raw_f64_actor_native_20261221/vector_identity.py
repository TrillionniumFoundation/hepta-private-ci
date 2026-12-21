"""Complete source/predecessor identities; the freeze command only reads bytes."""
import argparse
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import shutil
import sys

sys.dont_write_bytecode = True
HERE, PARENT = Path(__file__).resolve().parent, Path(__file__).resolve().parent.parent
HELPER = PARENT / "quantized_actor_native_20261221/native_identity.py"
OWNER = PARENT / "hia_wrapper_v2_20261221/ownership.py"
HELPER_SHA = "f91b00b1ba4721fb3d8ff319358fc96944ce17b7f366acc4c75a5f1818ef74ad"
OWNER_SHA = "a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372"
PREPARED_SHA = "2f55ad79e5ee1e7c11560d33c258198a2874728923061e29775c745928b20aba"
HEPTA_COMMIT, HEPTA_TREE = "a2bc7dd6d479ca667098b83bc4c9fcce87e92580", "483bd62aa58ceab2330a82b7c8ecf1a1ebfb511c"
ABI_RESULT_SHA = "2889a5df669017f6b2c4d3701827679d4f2d64fc64726ad7948b94e33de8f48f"
RUNTIME = dict(schema="hepta.raw96.runtime.rog-c2.v1", host="rog",
    python=dict(path="/usr/bin/python3.12", version=[3, 12, 3], bytes=8020928,
        sha256="e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f"),
    linker=dict(path="/usr/bin/x86_64-linux-gnu-ld.bfd", version="GNU ld (GNU Binutils for Ubuntu) 2.46",
        bytes=1890472, sha256="0dcc0b9181fe2263dc83173d516728c3894eab796e32c498539dcb778ecfe6ad"),
    platform=dict(system="Linux", node="qian-qi-ROG-Flow-Z13-GZ302EA-GZ302EA", release="7.0.0-44-generic",
        version="#44-Ubuntu SMP PREEMPT_DYNAMIC Fri Nov  6 02:38:04 UTC 2026", machine="x86_64"),
    preflight_job="1a298540590-d253-344e", prior_machine_code_compatibility_inherited=False)
SAVED = {
    "abi_root": "1f43acb8beb1f01629b8c1f5496183184464225ac4ce15e6ed1811cefb6989f7",
    "scalar_root": "fd5c5b2918b6fffab0d8f9378274bbd2192c3e26e4db99d6db5d0d4c5204e1c9",
    "scalar_execution": "e2ae1181840ab9ada0636d90cf601683339a00c3d9d636341a0da1fbfebaa501",
    "integer_root": "c1689a6d26cc8fb101eb26399990774c1e9c4554d5930812825a0a161f9a5568",
    "integer_execution": "659d5a4e8e3dcb8efd4ee13bd9cb944f43504593f6e6033062cb6230c71ec21f",
    "scalar_audit": "5b3e18617bfdc3da876215741b712304f5bf4d662ef2d41cd7cd587288aa64dd",
    "integer_audit": "9a03c33decfac55d400c6132886abb85e4f82a22ef67beeef5bee5a007b84c2f",
    "runtime_preflight": "ca1d0a12f34ebf621a5513bbd2ba19a18e6aef353a82bc41ebd1542320d016c5",
}
SOURCES = ("core_templates.py", "rne_codegen.py", "actor_codegen.py", "CODEGEN_PROTOCOL.md",
    "vector_cases.py", "vector_reference.py", "FIXTURE_PROTOCOL.md", "vector_identity.py",
    "build_vector.py", "BUILD_PROTOCOL.md", "owned_vectors.py", "worker_vector.py", "WORKER_PROTOCOL.md",
    "stage_vector.py", "run_vectors.py", "STAGES_PROTOCOL.md", "outer_vectors.py", "EXECUTION_PROTOCOL.md")
ARMS, SCALES, SEEDS = ("confidence", "state", "blind"), (20, 24), (1103, 2207, 3301)
PLAN = dict(diagnostics=6, actors=18, targets=24, build_api_calls_per_target=2,
    execution_environment=RUNTIME,
    diagnostic_calls=8050, actor_calls=24186, native_calls=32236, successes=8496, declared_refusals=23740,
    status_counts={"0": 8496, "10": 96, "11": 156, "12": 9328, "13": 13000,
        "14": 208, "15": 544, "16": 144, "4294967296": 96, "8589934592": 72, "17179869184": 96},
    actor_successes=6372, actor_linear_macs=1835136, automatic_retry=False,
    build_wait_seconds=180, worker_wait_seconds=180, driver_wait_seconds=3600,
    worker_cpu_seconds=120, worker_address_space_bytes=768 * 1024**2,
    initial_free_bytes=512 * 1024**2, running_free_bytes=128 * 1024**2,
    artifact_checkpoint_bytes=256 * 1024**2, space_check_every_calls=64,
    traces="direct gzip JSONL, complete attempted/returned owned allocations",
    training=False, model_inference=False, development_data_read=False, targets_read=False)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    digest, size = hashlib.sha256(), 0
    with Path(path).open("rb") as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b""):
            size += len(data)
            digest.update(data)
    return dict(bytes=size, sha256=digest.hexdigest())


def dump(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def bound_json(path, expected):
    raw = Path(path).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected, "JSON identity: " + str(path))
    return json.loads(raw)


def members(root):
    root, result = Path(root).resolve(), {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), "Symlink in closed artifact")
        if path.is_file() and path != root / "MANIFEST.json":
            result[str(path.relative_to(root))] = identity(path)
        elif not path.is_file():
            require(path.is_dir(), "Nonregular artifact")
    return result


def closed_bundle(root, expected):
    root = Path(root).resolve()
    saved = bound_json(root / "MANIFEST.json", expected)
    files = saved.get("files", saved)
    require(files == members(root), "Saved bundle is incomplete or changed: " + str(root))
    return {**files, "MANIFEST.json": identity(root / "MANIFEST.json")}


def load_fixed(path, digest, name):
    require(identity(path)["sha256"] == digest, "Fixed helper changed")
    if name in sys.modules:
        require(Path(sys.modules[name].__file__).resolve() == path.resolve(), "Wrong cached helper")
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def helper():
    return load_fixed(HELPER, HELPER_SHA, "_raw96_identity_helper")


def local_module(name):
    require(name + ".py" in SOURCES, "Unlisted local module")
    module = importlib.import_module(name)
    require(Path(module.__file__).resolve() == HERE / (name + ".py"), "Wrong local source module")
    return module


def environment():
    observed = dict(zip(("system", "node", "release", "version", "machine"), os.uname()))
    require(list(sys.version_info[:3]) == RUNTIME["python"]["version"] and not sys.flags.optimize
            and platform.python_implementation() == "CPython" and sys.platform == "linux"
            and observed == RUNTIME["platform"] and sys.byteorder == "little", "Fixed ROG C2 runtime required")
    tool_identity(sys.executable, "python")
    require(not [key for key in os.environ if key.startswith("HEPTA_HIA_")], "No selected HIA environment")
    return dict(python_version=sys.version, python_executable=str(Path(sys.executable).resolve()),
                uname=observed, libc=list(platform.libc_ver()), declared=RUNTIME)


def tool_identity(path, kind):
    expected, path = RUNTIME[kind], Path(path).resolve()
    actual = identity(path)
    require(str(path) == expected["path"] and actual == {key: expected[key] for key in ("bytes", "sha256")},
            "ROG C2 tool path or byte identity differs: " + kind)
    return actual


def parser(description):
    result = argparse.ArgumentParser(description=description)
    for name in ("profiles", "hepta_source", "linker", *SAVED, "freeze"):
        result.add_argument("--" + name.replace("_", "-"), type=Path, required=True)
    result.add_argument("--freeze-sha256")
    return result


def forwarded(args):
    values = []
    for name in ("profiles", "hepta_source", "linker", *SAVED, "freeze"):
        values.extend(("--" + name.replace("_", "-"), str(getattr(args, name).resolve())))
    return values + ["--freeze-sha256", args.freeze_sha256]


def profile_ids():
    return tuple(f"{family}_{seed}_{arm}" for family in ("raw", "pre") for seed in SEEDS for arm in ARMS)


def target_ids():
    return tuple(f"diag_{arm}_s{scale}" for arm in ARMS for scale in SCALES) + tuple("actor_" + i for i in profile_ids())


def target_spec(args, target):
    require(target in target_ids(), "Unplanned target")
    if target.startswith("diag_"):
        _, arm, scale = target.split("_")
        return dict(id=target, kind="diagnostic", arm=arm, scale=int(scale[1:]),
                    export="ndu_raw_f64_quantize96", output_bytes=768)
    name = target[len("actor_"):]
    catalog = bound_json(args.profiles / "MANIFEST.json", PREPARED_SHA)
    raw = (args.profiles / (name + ".json")).read_bytes()
    require(dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()) == catalog["profiles"][name + ".json"],
            "Target profile identity")
    profile = json.loads(raw)
    require(profile["actor_id"] == name and profile["arm"] in ARMS
            and type(profile["input_exponent"]) is int and profile["input_exponent"] in SCALES, "Target profile metadata")
    return dict(id=target, kind="actor", arm=profile["arm"], scale=profile["input_exponent"],
        profile_name=name + ".json", profile_identity=catalog["profiles"][name + ".json"],
        export="ndu_raw_f64_actor96x3", output_bytes=24)


def overall_passed(result, schema):
    require(result["schema"] == schema and result["passed"] is True and result["output_complete"] is True
            and result["exit_code"] == result["driver_exit_code"] == 0 and result["timed_out"] is False,
            "A predecessor outer did not pass")
    cleanup = result["descendant_cleanup"]
    require(cleanup["complete"] is True and cleanup["final_waitid"] == "ECHILD" and cleanup["observed"] == []
            and result["identity_before"] == result["identity_after"], "Predecessor lifecycle/identity mismatch")


def collect(args):
    fixed = helper()
    paths = {"source/" + name: HERE / name for name in SOURCES}
    paths.update({"helper/native_identity.py": HELPER, "helper/ownership.py": OWNER,
                  "tool/linker": args.linker, "tool/python": Path(sys.executable).resolve()})
    require(identity(OWNER)["sha256"] == OWNER_SHA, "Owner changed")
    tool_identity(args.linker, "linker")
    tool_identity(sys.executable, "python")
    for key, digest in SAVED.items():
        root = getattr(args, key)
        for relative in closed_bundle(root, digest):
            paths[key + "/" + relative] = root / relative
    fixed.abi_gate(args.abi_root / "RESULT.json", ABI_RESULT_SHA, SAVED["abi_root"])
    scalar = json.loads((args.scalar_root / "RESULT.json").read_bytes())
    integer = json.loads((args.integer_root / "RESULT.json").read_bytes())
    overall_passed(scalar, "hepta.raw-f64-scalar.outer.v1")
    overall_passed(integer, "hepta.quantized-native.overall.v1")
    require(scalar["counts"]["calls_verified"] == 84035 and integer["scientific_counts"]["integer_calls"] == 4104
            and integer["scientific_counts"]["actual_paths"] == 792, "Predecessor count boundary")
    scalar_wait = json.loads((args.scalar_execution / "OUTER_WAIT.json").read_bytes())
    scalar_tool = json.loads((args.scalar_execution / "TOOL_WAIT_02.json").read_bytes())
    integer_wait = json.loads((args.integer_execution / "OUTER_TERMINAL.json").read_bytes())
    require(scalar_wait["actual_exit_code"] == scalar_tool["exit_code"] == 0
            and integer_wait["exit_code"] == integer_wait["outer_process_exit_code"] == 0
            and integer_wait["passed"] is True, "Actual predecessor caller exit missing")
    catalog = bound_json(args.profiles / "MANIFEST.json", PREPARED_SHA)
    require(catalog["passed"] is True and set(catalog["profiles"]) == {i + ".json" for i in profile_ids()},
            "All 18 original profiles required")
    for name, expected in catalog["profiles"].items():
        require(identity(args.profiles / name) == expected, "Profile bytes changed")
        paths["profiles/" + name] = args.profiles / name
    for name in ("MANIFEST.json", "STARTED.json"):
        paths["profiles/" + name] = args.profiles / name
    require(set(members(args.profiles)) == set(catalog["profiles"]) | {"STARTED.json"}, "Profile directory closure")
    for name, digest in fixed.HEPTA_FILES.items():
        require(identity(args.hepta_source / name)["sha256"] == digest, "Fixed compiler file changed")
        paths["compiler/" + name] = args.hepta_source / name
    return {name: identity(path) for name, path in sorted(paths.items())}


def verify(args):
    frozen = bound_json(args.freeze, args.freeze_sha256)
    actual = collect(args)
    require(frozen == dict(schema="hepta.raw-f64-actor-native.source-freeze.v1", plan=PLAN, identity=actual),
            "Source/predecessor/profile closure differs from the published freeze")
    return actual


def space_guard(run_root, initial=False):
    root = Path(run_root).resolve()
    observed = dict(free_bytes=shutil.disk_usage(root).free,
                    artifact_bytes=sum(p.stat().st_size for p in root.rglob("*") if p.is_file()))
    minimum = PLAN["initial_free_bytes" if initial else "running_free_bytes"]
    require(observed["free_bytes"] >= minimum and observed["artifact_bytes"] <= PLAN["artifact_checkpoint_bytes"],
            "Insufficient observed disk reserve or artifact checkpoint limit")
    return observed


def ownership_class():
    return load_fixed(OWNER, OWNER_SHA, "_raw96_owned_processes").Owner


if __name__ == "__main__":
    args = parser("Identity-only complete freeze; no fixture/Core/native/model execution").parse_args()
    require(not args.freeze.exists(), "Create-only freeze destination")
    environment()
    before = collect(args)
    require(before == collect(args), "Freeze inputs changed during collection")
    dump(args.freeze, dict(schema="hepta.raw-f64-actor-native.source-freeze.v1", plan=PLAN, identity=before))
    print(json.dumps(dict(file=identity(args.freeze), identities=len(before), identity_only=True)))
