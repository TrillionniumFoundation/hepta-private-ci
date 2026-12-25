"""Closed identities and a fixed plan; no model import or inference at import time."""
import argparse
import importlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
NATIVE = PARENT / "quantized_actor_native_20261221"
OWNER = PARENT / "hia_wrapper_v2_20261221"
sys.path.insert(0, str(NATIVE))
from native_identity import (HEPTA_FILES, LINKER_SHA, QUANTIZED, SOURCES as NATIVE_NAMES,
                             abi_gate, bound_json, dump, identity, own_freeze, require, safe_member)

SOURCES = ("qualification_common.py", "input_fixtures.py", "stage_receipts.py", "run_all.py",
           "path_worker.py", "outer.py", "PROTOCOL.md")
SEEDS = (1103, 2207, 3301)
IDS = tuple(f"{family}_{seed}_{arm}" for family in ("raw", "pre") for seed in SEEDS
            for arm in ("confidence", "state", "blind"))
BUDGETS = (5791, 5792, 6080, 6367, 6368, 10143, 10144, 11871, 11872,
           14783, 14784, 15071, 15072, 18000, 36000)
PREPARED_SHA = "2f55ad79e5ee1e7c11560d33c258198a2874728923061e29775c745928b20aba"
QUANTIZED_SHA = "f8e58cbabc520449f72fd6a668017a11beb2bb096c6a01310c19623cb6f7b1f6"
ACTIVE_SHA = "7966f6ef71e5835d242f3ac17dee343d5a06af5b3bb3079642641326c6a0f74b"
ABI_RESULT_SHA = "2889a5df669017f6b2c4d3701827679d4f2d64fc64726ad7948b94e33de8f48f"
ABI_MANIFEST_SHA = "1f43acb8beb1f01629b8c1f5496183184464225ac4ce15e6ed1811cefb6989f7"
OWNER_SHA = "a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372"
TRAIN_INPUT_SHA = "ee2b209ec2df9e8580d9cfee52003ad20843b772d4767b28db8f940cb29626af"
THREAD_ENV = {name: "1" for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS",
                                   "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")}
PLAN = dict(profile_ids=list(IDS), budgets=list(BUDGETS), coordinates=["physical", "virtual18k"],
            retained_input_ids=[1059, 205], integer_calls_per_profile=228, integer_calls=4104,
            requests=1080, admission_refusals=288, actual_paths=792, training=False,
            targets_read=False, validation_read=False, test_read=False, external_read=False,
            path_arithmetic="F64 generator; checked signed-i64 actor with charged F64 fallback",
            deadlines_seconds=dict(build=90, integer=90, fixtures=60, paths=180, overall=7200),
            child_thread_environment=THREAD_ENV, automatic_retry=False)


def parser(description):
    result = argparse.ArgumentParser(description=description)
    for name in ("profiles", "abi-output", "prepared", "bundle", "hepta-source", "native-freeze", "freeze"):
        result.add_argument("--" + name, type=Path, required=True)
    result.add_argument("--linker", type=Path, default=Path("/usr/bin/x86_64-linux-gnu-ld.bfd"))
    result.add_argument("--freeze-sha256")
    return result


def forwarded(args):
    result = []
    for name in ("profiles", "abi_output", "prepared", "bundle", "hepta_source", "native_freeze", "freeze", "linker"):
        result += ["--" + name.replace("_", "-"), str(getattr(args, name).resolve())]
    result += ["--freeze-sha256", args.freeze_sha256]
    return result


def collect(args):
    """Hash only the listed inputs; never open targets or decode parameter arrays."""
    paths = {"source/" + name: HERE / name for name in SOURCES}
    paths.update({"native/" + name: NATIVE / name for name in NATIVE_NAMES})
    native_sha = identity(args.native_freeze)["sha256"]
    own_freeze(args.native_freeze, native_sha)
    paths["native/SOURCE_FREEZE.json"] = args.native_freeze
    quantized = bound_json(QUANTIZED / "SOURCE_FREEZE.json", QUANTIZED_SHA)
    paths["quantized/SOURCE_FREEZE.json"] = QUANTIZED / "SOURCE_FREEZE.json"
    for group, base in (("sources", QUANTIZED), ("parents", PARENT)):
        for name, digest in quantized["identity"][group].items():
            path = safe_member(base, name)
            require(identity(path)["sha256"] == digest, "Frozen quantized dependency changed")
            paths["quantized/" + group + "/" + name] = path
    prepared = bound_json(args.profiles / "MANIFEST.json", PREPARED_SHA)
    require(prepared["passed"] is True and prepared["source_freeze_sha256"] == QUANTIZED_SHA
            and prepared["source_freeze_sha256_after"] == QUANTIZED_SHA
            and prepared["identity_before"] == prepared["identity_after"] == quantized["identity"],
            "Profile preparation custody mismatch")
    require(set(prepared["profiles"]) == {name + ".json" for name in IDS}, "All 18 retained profiles required")
    paths["profiles/MANIFEST.json"] = args.profiles / "MANIFEST.json"
    for name, expected in prepared["profiles"].items():
        path = safe_member(args.profiles, name)
        require(identity(path) == expected, "Prepared profile changed")
        paths["profiles/" + name] = path
    gate = abi_gate(args.abi_output / "RESULT.json", ABI_RESULT_SHA, ABI_MANIFEST_SHA)
    paths["abi/MANIFEST.json"] = args.abi_output / "MANIFEST.json"
    paths.update({"abi/" + name: safe_member(args.abi_output, name) for name in gate["files"]})
    outer = bound_json(args.abi_output / "RESULT.json", ABI_RESULT_SHA)
    require(identity(OWNER / "ownership.py")["sha256"] == OWNER_SHA
            and identity(OWNER / "ownership.py") == outer["new_before"]["ownership.py"]
            == outer["new_after"]["ownership.py"], "Owned-process implementation changed")
    paths["owner/ownership.py"] = OWNER / "ownership.py"
    active = bound_json(PARENT / "active_budget_20261220/SOURCE_FREEZE.json", ACTIVE_SHA)
    data = json.loads((args.prepared / "manifest.json").read_bytes())
    require(data["schema"] == "hepta.active-budget.artifacts.v1" and data["stage"] == "prepare"
            and data["source_freeze_sha256"] == ACTIVE_SHA
            and data["files"]["train_inputs.npz"] == TRAIN_INPUT_SHA, "Retained training-input provenance changed")
    require(identity(args.prepared / "train_inputs.npz")["sha256"] == TRAIN_INPUT_SHA, "Wrong reused input bytes")
    paths["development/train_inputs.npz"] = args.prepared / "train_inputs.npz"
    paths["development/manifest.json"] = args.prepared / "manifest.json"
    for seed in SEEDS:
        name = f"run/training/seed_{seed}/joint.npz"
        path = safe_member(args.bundle, name)
        require(identity(path)["sha256"] == active["identity"]["assets"]["bundle/" + name], "Generator identity changed")
        paths[f"generator/seed_{seed}/joint.npz"] = path
    for name, digest in HEPTA_FILES.items():
        path = safe_member(args.hepta_source, name)
        require(identity(path)["sha256"] == digest, "Fixed compiler source changed")
        paths["compiler/" + name] = path
    require(identity(args.linker)["sha256"] == LINKER_SHA, "Fixed linker changed")
    paths["tool/linker"] = args.linker
    return {name: identity(path) for name, path in sorted(paths.items())}


def verify(args):
    require(sys.version_info[:3] == (3, 12, 16) and not sys.flags.optimize, "Fixed Python with assertions required")
    frozen = bound_json(args.freeze, args.freeze_sha256)
    actual = collect(args)
    require(frozen == dict(schema="hepta.quantized-native.qualification-freeze.v1", plan=PLAN, identity=actual),
            "Qualification source or input identity changed")
    return dict(source_freeze_sha256=args.freeze_sha256, identity=actual)


def ownership_class():
    require(identity(OWNER / "ownership.py")["sha256"] == OWNER_SHA, "Owner implementation changed")
    sys.path.insert(0, str(OWNER))
    module = importlib.import_module("ownership")
    require(Path(module.__file__).resolve() == OWNER / "ownership.py", "Wrong ownership module")
    return module.Owner


if __name__ == "__main__":
    args = parser("Identity-only source/input freeze; no model/native/compilation").parse_args()
    require(not args.freeze.exists(), "Freeze destination must not exist")
    before = collect(args)
    require(before == collect(args), "Freeze input changed during collection")
    dump(args.freeze, dict(schema="hepta.quantized-native.qualification-freeze.v1", plan=PLAN, identity=before))
    print(json.dumps(dict(freeze=identity(args.freeze), identities=len(before), identity_only=True,
                         parameter_arrays_decoded=False, model_or_native_executed=False), sort_keys=True))
