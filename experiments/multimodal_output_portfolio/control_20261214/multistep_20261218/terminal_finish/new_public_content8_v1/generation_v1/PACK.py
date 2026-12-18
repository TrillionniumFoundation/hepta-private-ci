"""Byte-only packaging of completed new8 generation and a policy-only transport."""
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-new8-generate-7581f7a7-81f0-v1")
ENC = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-new8-encode-7581f7a7-81f0-v2")
GEN_MANIFEST_SHA = "72d48fc3030910de26862c607da3a8a78fca15885de25a1197024178067aec0a"
ENC_MANIFEST_SHA = "052af1f12872732622ba2c975949cb15029303b728988c1dad3c6c811cfe94c2"
POLICY_SHA = "fabca726ff6ebeec06a38b5260e038e107d0e8d9c3640bf27f1f8bc74c7ac274"
SOURCE_COMMIT = "7581f7a786372f26543de45f2ebab39d6fad2f9b"
def sha(data):
    return hashlib.sha256(data).hexdigest()
def git(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
def read(root, relative):
    rel = Path(relative)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError("Strict relative original path required")
    path = root / rel
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 33554432:
        raise ValueError("Bounded regular original file required")
    return path.read_bytes()
def inventory(payloads):
    return {name: {"bytes": len(data), "sha256": sha(data)} for name, data in sorted(payloads.items())}
def package(name, payloads, originals):
    if len(payloads) > 160 or sum(map(len, payloads.values())) > 33554432:
        raise ValueError("Bounded complete archive")
    output = ROOT / name
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_STORED) as archive:
        for member, data in sorted(payloads.items()):
            entry = zipfile.ZipInfo(member, (1980, 1, 1, 0, 0, 0))
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data)
    with zipfile.ZipFile(output) as archive:
        if archive.testzip() is not None or set(archive.namelist()) != set(payloads):
            raise ValueError("Complete member and CRC coverage")
        for member, data in payloads.items():
            if archive.read(member) != data:
                raise ValueError("Archive member bytes changed")
        for member, (root, relative) in originals.items():
            if read(root, relative) != payloads[member]:
                raise ValueError("Original artifact changed during packaging")
    raw = output.read_bytes()
    report = {
        "archive": str(output), "archive_bytes": len(raw), "archive_sha256": sha(raw),
        "archive_git_blob": git(raw), "members": len(payloads), "files": inventory(payloads),
        "all_member_crc_and_bytes_verified": True, "all_original_members_unchanged": True,
        "array_interpretation": False, "model_or_quality_execution": False,
        "original_encoder_v1_history_remains_unknown": True,
    }
    with output.with_suffix(".manifest.json").open("xb") as handle:
        handle.write(encoded(report))
    return report

gen_raw = read(ROOT, "results/artifact-manifest.json")
if sha(gen_raw) != GEN_MANIFEST_SHA:
    raise ValueError("Frozen actual generation manifest differs")
gen = json.loads(gen_raw)
if gen["complete"] is not True or len(gen["files"]) != 115:
    raise ValueError("All 115 actual result members required")
full = {"results/artifact-manifest.json": gen_raw}
full_originals = {"results/artifact-manifest.json": (ROOT, "results/artifact-manifest.json")}
for row in gen["files"]:
    rel = "results/" + row["path"]
    data = read(ROOT, rel)
    if len(data) != row["bytes"] or sha(data) != row["sha256"]:
        raise ValueError("Original generation member identity differs")
    full[rel] = data
    full_originals[rel] = (ROOT, rel)
for rel in ("LAUNCH.executed.py", "RUNTIME_LIMITS.json", "SOURCE_BINDING.json", "POLICY_FROZEN.original.json"):
    full[rel] = read(ROOT, rel)
    full_originals[rel] = (ROOT, rel)
binding = json.loads(full["SOURCE_BINDING.json"])
if binding["source_commit"] != SOURCE_COMMIT or sha(full["POLICY_FROZEN.original.json"]) != POLICY_SHA:
    raise ValueError("Original scientific source and trained policy bindings required")
for name, expected in binding["source_git_blobs"].items():
    rel = "sources/" + name
    data = read(ROOT, rel)
    if git(data) != expected:
        raise ValueError("Actual science source differs from binding")
    full[rel] = data
    full_originals[rel] = (ROOT, rel)
if len(full) != 127:
    raise ValueError("Every original generation artifact required")

enc_raw = read(ENC, "results/artifact-manifest.json")
if sha(enc_raw) != ENC_MANIFEST_SHA:
    raise ValueError("Frozen actual encoder manifest differs")
enc = json.loads(enc_raw)
enc_rows = {row["path"]: row for row in enc["files"]}
policy = {}
policy_originals = {}
allowed_encoder = ["POLICY_INPUT_INDEX.json"] + ["policy_inputs/cohort_" + str(i).zfill(3) + ".npz" for i in range(12)]
for rel in allowed_encoder:
    data = read(ENC, "results/" + rel)
    if len(data) != enc_rows[rel]["bytes"] or sha(data) != enc_rows[rel]["sha256"]:
        raise ValueError("Original observable input identity differs")
    policy["encoder/" + rel] = data
    policy_originals["encoder/" + rel] = (ENC, "results/" + rel)
for i in range(12):
    for node in (0, 1, 7):
        for ext in ("json", "npz"):
            rel = "policy_observations/cohort_" + str(i).zfill(3) + "/node" + str(node) + "." + ext
            policy["generation/" + rel] = full["results/" + rel]
            policy_originals["generation/" + rel] = (ROOT, "results/" + rel)
policy["POLICY_FROZEN.original.json"] = full["POLICY_FROZEN.original.json"]
policy_originals["POLICY_FROZEN.original.json"] = (ROOT, "POLICY_FROZEN.original.json")
if len(policy) != 86 or any("EVALUATION" in name or "TRAJECTOR" in name for name in policy):
    raise ValueError("Only inputs and separately addressed current-node observations")
policy["PACKAGE_BINDING.json"] = encoded({
    "source_commit": SOURCE_COMMIT, "encoder_manifest_sha256": ENC_MANIFEST_SHA,
    "generation_manifest_sha256": GEN_MANIFEST_SHA, "policy_file_sha256": POLICY_SHA,
    "policy_freeze_commit": binding["policy_freeze_commit"],
    "coefficient_sha256": binding["actual_head0_head1_float64_sha256"],
    "contains_targets_endpoints_quality_seed_condition_labels": False,
    "decision_reader_must_open_only_current_observation_along_selected_path": True,
    "all_144_decisions_must_be_persistently_frozen_before_evaluation": True,
    "generation_actual_batch_nfe": 624, "generation_actual_sample_nfe": 4992,
    "counterfactual_selected_path_cost_does_not_refund_collection": True,
})
policy["PACKAGE_MANIFEST.json"] = encoded({"files": inventory(policy)})
full_report = package("ORIGINAL_GENERATION_RESULTS.zip", full, full_originals)
policy_report = package("POLICY_ONLY_INPUTS.zip", policy, policy_originals)
print(json.dumps({
    "complete": True, "model_or_quality_execution": False, "array_interpretation": False,
    "full": {k: full_report[k] for k in ("archive", "archive_bytes", "archive_sha256", "archive_git_blob", "members")},
    "policy_only": {k: policy_report[k] for k in ("archive", "archive_bytes", "archive_sha256", "archive_git_blob", "members")},
}, sort_keys=True), flush=True)
