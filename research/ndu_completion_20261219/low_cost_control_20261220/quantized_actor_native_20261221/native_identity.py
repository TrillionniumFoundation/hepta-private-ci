"""Closed input identities for prepared profiles and the real native candidates."""
import hashlib
import importlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
QUANTIZED = PARENT / "quantized_actor_20261221"
SOURCES = ("PROTOCOL.md", "native_identity.py", "kernel_codegen.py", "build_native.py",
           "native_loader.py", "qualify_native.py", "quantized_path.py")
HEPTA_COMMIT = "a2bc7dd6d479ca667098b83bc4c9fcce87e92580"
LINKER_SHA = "d2766988b6a1b1d1518cdc09242e726d1f24e151e16410ada3092b11ffd9081b"
HEPTA_FILES = {
    "pyproject.toml": "97b48ef4d10f96bab48f1149d8f4093e4080c4bfb9cb361a9e4951bbbf54eb0e",
    "hepta/hia_core_api.py": "8ed677411a57203ae5bc6d65d68d5cb78bec72cb7c2f2bf7328e2e6db8c4d5a1",
    "hepta/hia_program.py": "45a0ede7d466d1459b38e40d7dd6366a70021f83b68bce16ec8e2afb48d2e13d",
    "hepta/hia_program_native.py": "5bac6e889e87b82a1b5169908357e4fe582b3bdd76e8cae0f6bde70db3211066",
    "hepta/hia_native_byte_abi.py": "65393efd9d0fee950b45e06976f07c917e77843ad6ba151e39f20c763e54be39",
    "hepta/hia_opcodes.py": "89b65445d62f2b2c1476a8b70bb7dddf432aedba9bc021793c66cdcb5e705a75",
    "hepta/hia_machine_x64.py": "545b1f8a1a302cb70d30e6432af2b565c9a787454f5286c467fe1a7f0bbaa121",
    "hepta/hia_byte_wrapper_selection.py": "b126f85c0d8ffd05fd10754c502efdf341a2f4235754fdc6f1536bd98bdcd29f",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def dump(path, value):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")


def bound_json(path, expected_sha256):
    raw = Path(path).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected_sha256, "JSON identity mismatch: " + str(path))
    return json.loads(raw)


def own_freeze(path, expected_sha256):
    frozen = bound_json(path, expected_sha256)
    require(frozen["schema"] == "hepta.quantized-native.sources.v1", "Native source-freeze schema")
    actual = {name: identity(HERE / name) for name in SOURCES}
    require(frozen["files"] == actual, "Native candidate source changed")
    return actual


def safe_member(root, name):
    path = Path(name)
    require(not path.is_absolute() and ".." not in path.parts, "Nonrelative manifest member")
    result = (Path(root) / path).resolve()
    require(result.is_relative_to(Path(root).resolve()) and result.is_file(), "Member escaped its artifact directory")
    return result


def verify_files(root, files):
    actual = {name: identity(safe_member(root, name)) for name in files}
    require(actual == files, "Artifact membership or byte identity changed")
    return actual


def profile_input(profile_path, prepared_path, prepared_sha, freeze_path, format_check):
    require(format_check in ("identity", "recompute"), "Unknown format validation mode")
    prepared = bound_json(prepared_path, prepared_sha)
    require(prepared["schema"] == "hepta.quantized-actor.profiles.v1" and prepared["passed"] is True,
            "Profiles were not successfully prepared")
    frozen = bound_json(freeze_path, prepared["source_freeze_sha256"])
    require(frozen["schema"] == "hepta.quantized-actor.source-freeze.v1", "Quantized source-freeze schema")
    require(prepared["identity_before"] == prepared["identity_after"] == frozen["identity"], "Prepared identity drift")
    require(prepared["source_freeze_sha256_after"] == prepared["source_freeze_sha256"], "Prepared freeze drift")
    for name, digest in frozen["identity"]["sources"].items():
        require(identity(safe_member(QUANTIZED, name))["sha256"] == digest, "Parent quantization source changed")
    for name, digest in frozen["identity"]["parents"].items():
        require(identity(safe_member(PARENT, name))["sha256"] == digest, "Frozen deployment source changed")
    profile = json.loads(Path(profile_path).read_bytes())
    family, seed, arm = profile["actor_id"].split("_")
    require(family in ("raw", "pre") and seed in ("1103", "2207", "3301")
            and arm in ("confidence", "state", "blind") and profile["arm"] == arm, "Retained actor identifier")
    require(identity(profile_path) == prepared["profiles"][profile["actor_id"] + ".json"], "Prepared profile bytes changed")
    asset = f"{family}/{seed}_{arm}.npz"
    require(profile["weight_file_sha256"] == frozen["identity"]["assets"][asset], "Profile lost retained-weight binding")
    if format_check == "recompute":
        sys.path.insert(0, str(QUANTIZED))
        module = importlib.import_module("quantization")
        require(Path(module.__file__).resolve() == QUANTIZED / "quantization.py", "Wrong quantization module")
        weight = [[float.fromhex(v) for v in row] for row in profile["raw_weight_hex"]]
        bias = [float.fromhex(v) for v in profile["raw_bias_hex"]]
        expected = module.build_profile(weight, bias, arm, profile["actor_id"], profile["weight_file_sha256"])
        require(profile == expected, "Prepared format or strict action conditions do not reproduce")
    return profile


def abi_gate(outer_path, outer_sha, manifest_sha):
    root = Path(outer_path).resolve().parent
    outer = bound_json(outer_path, outer_sha)
    require(outer.get("schema") == "hepta.ndu.qualification-outer.v2"
            and outer.get("output_complete") is True and outer.get("passed") is True and outer.get("exit_code") == 0
            and outer.get("driver_exit_code") == 0 and outer.get("timed_out") is False,
            "Overall ABI qualification is not passed; an inner pass is insufficient")
    require(outer.get("descendant_cleanup", {}).get("complete") is True
            and outer["descendant_cleanup"].get("final_waitid") == "ECHILD"
            and outer["descendant_cleanup"]["observed"] == [], "ABI lifecycle did not close cleanly")
    manifest = bound_json(root / "MANIFEST.json", manifest_sha)
    require(manifest["output_complete"] is True, "ABI manifest is incomplete")
    files = manifest["files"]
    verify_files(root, files)
    require(files[Path(outer_path).name] == identity(outer_path), "Outer result is outside the bound manifest")
    inner_path = safe_member(root, "qualification/RESULT.json")
    inner = json.loads(inner_path.read_bytes())
    require(inner.get("passed") is True and inner.get("exit_code") == 0
            and inner.get("counts", {}).get("native_calls") == 437, "Inner ABI functional qualification is incomplete")
    require(inner["hepta_before"] == inner["hepta_after"] and inner["hepta_before"]["head"] == HEPTA_COMMIT,
            "ABI compiler source identity differs")
    return dict(outer_sha256=outer_sha, manifest_sha256=manifest_sha,
                inner_sha256=identity(inner_path)["sha256"], files=files)
