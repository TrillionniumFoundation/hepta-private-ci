"""Byte closure and actual-exit gate for already saved qualification evidence."""
import hashlib
import json
from pathlib import Path, PurePosixPath

SEEDS = (1103, 2207, 3301)
PROFILES = {
    1103: {"bytes": 18758, "sha256": "e1818f94ffee3d10179f99b29b5196d91786de89339181f0db5b9a0b1993666e"},
    2207: {"bytes": 18737, "sha256": "3c01acbdecd77605c398de4aa6d2640c53f267b25d7bd312af1441db4488d05f"},
    3301: {"bytes": 18761, "sha256": "61cd7683728599657aac47a81b0edd4fbd30d570026a5c184e1ce9ab0f2a56d7"},
}
PINS = {
    "MANIFEST.json": (3262, "0195fe6f3b4022e78706a71ebe050a4336564d5b9eae9db350d8c6ef0349c169"),
    "run/MANIFEST.json": (1264, "4f2c12943f21c2a7e61054120d3c88d713c507d8e460e996d55f735ba83f3e95"),
    "run/RESULT.json": (176075, "9da632d31d0369b400f7c2b5bcaa94fa0a612cde5ebc790b48403954a8635e77"),
    "run/inner/MANIFEST.json": (449, "27b8efa396bed444f67f8339ae811cb09afab4005f8f7d86d96f9d8593f36b10"),
    "run/inner/RESULT.json": (185338, "124c87096b75edef62a48888a5c681d852b6046f9764da29611587645f8640d4"),
    "run/inner/records.jsonl.gz": (98918, "aaf18cc7f71c52a9952d8117ebcce17439b1c02708bfc4984df575771e771dee"),
    "execution/TOOL_TERMINAL.json": (950, "c047988957adf9e4802a4da89cabf30ebe8c13cb42b81cb5b8e4c4363960cba5"),
    "execution/QUALIFICATION_COMPLETED_JOB.json": (4657, "163ffb70a3c13c6d741821559c94cd970608ade04a0484c26d06fa33fc265a03"),
}
OLD_PUBLICATION = "7034e6aed60215b5518f4124dc3a64d41805dce5"
OLD_FREEZE = "239a7e65e4eedc3b510ade7977278b1cdfbfc0bde02ab4e722528b29bc4794c5"
OLD_COUNTS = {
    "abi_cases": 18, "admission_refusals": 15, "fixed_component_native_calls": 261,
    "menu_cases": 100, "native_component_macs": 53568, "numpy_component_macs": 53568,
    "real_path_macs": 213824, "real_path_native_calls": 7, "real_paths": 30,
    "reference_path_macs": 413984, "reference_paths": 42, "remaining_decisions": 6,
    "remaining_f64_macs": 1728, "route_override_path_macs": 335616,
    "route_override_paths": 30, "strict_cases": 42, "trace_rows": 820, "vector_cases": 240,
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(path):
    path = Path(path)
    require(all(not p.is_symlink() for p in (path, *path.parents)) and path.is_file(),
            "Only an ordinary retained file and nonlinked path components")
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read_json(path):
    return json.loads(Path(path).read_bytes())


def closure(root, count, complete):
    root = Path(root)
    require(root.is_dir() and all(not p.is_symlink() for p in (root, *root.parents)),
            "Ordinary retained directory")
    value = read_json(root / "MANIFEST.json")
    listed = value["files"]
    require(type(listed) is dict and len(listed) == count and "MANIFEST.json" not in listed,
            "Exact fixed closed-member inventory")
    for name in listed:
        p = PurePosixPath(name)
        require(str(p) == name and not p.is_absolute() and ".." not in p.parts,
                "Manifest relative paths cannot escape their root")
    observed = {}
    for p in sorted(root.rglob("*")):
        require(not p.is_symlink() and (p.is_file() or p.is_dir()), "No linked or special members")
        if p.is_file() and p != root / "MANIFEST.json":
            observed[p.relative_to(root).as_posix()] = identity(p)
    require(observed == listed, "Every retained member has its original bytes, without extras")
    if complete:
        require(value["output_complete"] is True, "Original completed stage manifest")
    return identity(root / "MANIFEST.json")


def verify(root, profile_paths):
    """No model/NumPy/native loading; authenticate old outputs before decoding records."""
    root = Path(root)
    require(set(profile_paths) == set(SEEDS), "Exactly the three fixed profiles")
    for name, (size, digest) in PINS.items():
        require(identity(root / name) == {"bytes": size, "sha256": digest},
                "Fixed retained evidence: " + name)
    manifests = [closure(root, 21, False), closure(root / "run", 9, True),
                 closure(root / "run/inner", 3, True)]
    top = read_json(root / "MANIFEST.json")
    require(top["original_run_unchanged"] is True and top["scientific_rerun"] is False,
            "The retained collection contains the original qualification")
    envelope = read_json(root / "execution/TOOL_TERMINAL.json")
    require(envelope["isError"] is False and len(envelope["content"]) == 1
            and envelope["content"][0]["type"] == "text", "Original actual tool terminal")
    terminal = json.loads(envelope["content"][0]["text"])
    require(terminal["job_id"] == "1a29981fd89-d253-48ac" and terminal["state"] == "succeeded"
            and terminal["exit_code"] == 0 and terminal["cancelled"] is False
            and terminal["timed_out"] is False and terminal["output_complete"] is True
            and terminal["output_durable"] is True and terminal["terminal_publication_confirmed"] is True,
            "Completed original H job, rather than a proposed or internal success")
    outer, inner = read_json(root / "run/RESULT.json"), read_json(root / "run/inner/RESULT.json")
    require(outer["schema"] == "hepta.raw96.wholepath.owned-stage.v1"
            and outer["kind"] == "qualification" and outer["source_publication"] == OLD_PUBLICATION
            and outer["actual_popen_wait_return"] == outer["kernel_expected_returncode"] == 0
            and outer["wait_confirmed"] is True and outer["output_complete"] is True
            and outer["process_outputs_closed"] is True and outer["timed_out"] is False
            and outer["journal_errors"] == [] and outer["journal_close_confirmed"] is True,
            "Actual old Popen wait and durable journal completed")
    cleanup = outer["descendant_cleanup"]
    require(cleanup["complete"] is True and cleanup["final_waitid"] == "ECHILD"
            and cleanup["observed"] == [], "Original owned-child closure")
    require(inner["schema"] == "hepta.raw96.wholepath.qualification.v1"
            and inner["counts"] == OLD_COUNTS and inner["targets_read"] is False
            and inner["external_inputs_read"] is False and inner["model_training"] is False,
            "Fixed original qualification scope/counts")
    for value in (outer, inner):
        require(value["passed"] is True and value["exit_code"] == 0
                and value["source_freeze_sha256"] == OLD_FREEZE
                and value["identity_before"] == value["identity_after"], "Old unchanged successful stage")
    require(outer["child_manifest"] == manifests[2]
            and outer["child_result"] == identity(root / "run/inner/RESULT.json")
            and identity(root / "publication/SOURCE_FREEZE.json")["sha256"] == OLD_FREEZE,
            "Outer result binds the inner bytes and fixed old freeze")
    profiles = {str(seed): identity(profile_paths[seed]) for seed in SEEDS}
    require(profiles == {str(seed): PROFILES[seed] for seed in SEEDS}, "All three original profile JSON bytes")
    # Deliberately omit private nonce, absolute paths and complete original tool envelopes.
    return dict(manifests=manifests, profile_identities=profiles, original_counts=OLD_COUNTS,
                original_publication=OLD_PUBLICATION, original_freeze=OLD_FREEZE,
                original_actual_tool_exit=0, original_actual_popen_wait=0, original_echild=True)

