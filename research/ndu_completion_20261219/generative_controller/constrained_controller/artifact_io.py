"""Lossless bounded constrained-record transport and target-free source binding."""
import gzip
import io
import json
from pathlib import Path
import re

from freeze_decisions import HERE, need, read, sha

PART_BYTES, MAX_PARTS, MAX_DECODED = 4*1024*1024, 8, 512*1024*1024
METADATA = ("INPUTS.json", "PLAN.json", "MODEL_MANIFEST.json", "OUTPUTS.json", "RUN_MANIFEST.json",
            "PREDICTIONS_FIXED_BEFORE_SCORING.json", "TOKEN_BYTES.json", "TOKENIZER_ADMISSION.json",
            "PROCESSOR_PREFLIGHT.json", "DECODER_SOURCE_MANIFEST.json")
TOKENIZER_NAMES = ("TOKENIZER_ORIGINAL.json", "TOKENIZER_CONFIG_ORIGINAL.json")
BUNDLE_NAMES = ("PLAN.json", "INPUTS.json", "run_cloud.py", "bundle.py", "cloud_task.py")
MODULE_NAMES = ("mask_fsa.py", "tokenizer_admission.py", "transformers_adapter.py", "processor_preflight.py",
                "token_evidence.py", "artifact_store.py", "uncertainty_observation.py")


def identity(path):
    raw = Path(path).read_bytes()
    return {"path": str(Path(path).resolve()), "bytes": len(raw), "sha256": sha(raw)}


def same_identity(actual, expected, label):
    need(all(actual[key] == expected[key] for key in ("bytes", "sha256")), label + " identity")


def original_path(root, name):
    need(type(name) is str and Path(name).name == name and name not in ("", ".", ".."), "flat original artifact name")
    path = root / name
    need(path.resolve().parent == root.resolve() and not path.is_symlink(), "artifact path stays inside originals")
    return path


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate JSON record key")
        result[key] = value
    return result


def load_record(root, entry, manifest_files):
    artifact = entry["record_artifact"]
    need(artifact["schema"] == "hepta.ndu.gzip-json-record-parts.v1" and artifact["compression"] == "gzip", "record transport schema")
    need(type(entry["packet_index"]) is int and 0 <= entry["packet_index"] < 96 and entry["action"] in ("initial", "refine"), "record ordinal inputs")
    ordinal = 2*entry["packet_index"] + (entry["action"] == "refine")
    parts = artifact["parts"]
    need(1 <= len(parts) <= MAX_PARTS, "bounded record parts")
    buffers = []
    for index, part in enumerate(parts):
        name = f"RECORD_{ordinal:03d}.json.gz.part{index:03d}"
        need(part["name"] == name and name in manifest_files and type(part["bytes"]) is int
             and 0 < part["bytes"] <= PART_BYTES, "ordered bounded record part")
        path = original_path(root, name)
        need(path.stat().st_size == part["bytes"], "part length before read")
        raw = path.read_bytes()
        observed = {"bytes": len(raw), "sha256": sha(raw)}
        same_identity(observed, part, "part")
        same_identity(observed, manifest_files[name], "part versus original manifest")
        buffers.append(raw)
    compressed = b"".join(buffers)
    need(len(compressed) == artifact["compressed_bytes"] and sha(compressed) == artifact["compressed_sha256"], "complete compressed record")
    limit = artifact["decoded_bytes"]
    need(type(limit) is int and 0 < limit <= MAX_DECODED, "bounded decoded record")
    with gzip.GzipFile(fileobj=io.BytesIO(compressed), mode="rb") as handle:
        decoded = handle.read(limit+1)
    need(len(decoded) == limit and sha(decoded) == artifact["decoded_sha256"], "complete decoded record")
    def invalid_constant(value):
        raise ValueError("non-JSON constant " + value)
    row = json.loads(decoded, object_pairs_hook=unique_object, parse_constant=invalid_constant)
    need(type(row) is dict and all(row[key] == entry[key] for key in ("packet_index", "experimental_split", "action")), "record/index binding")
    return row


def load_originals(root):
    original, manifest_id = read(root / "ORIGINAL_ARTIFACT_MANIFEST.json")
    files = {entry["name"]: entry for entry in original["files"]}
    need(len(files) == len(original["files"]), "unique original members")
    fixed = {*METADATA, *TOKENIZER_NAMES, "dependencies.log"}
    need(fixed <= set(files) and all(name in fixed or re.fullmatch(r"RECORD_\d{3}\.json\.gz\.part\d{3}", name)
                                  for name in files), "declared original member roles")
    values, identities = {}, {"original_manifest": manifest_id}
    for name in sorted(fixed):
        path = original_path(root, name)
        identities[name] = identity(path)
        same_identity(identities[name], files[name], "original " + name)
        if name in METADATA:
            values[name], _ = read(path)
    return values, identities, files


def bind_bundle(bundle, values, identities):
    source, identities["source_manifest"] = read(bundle / "SOURCE_MANIFEST.json")
    need(source["schema"] == "hepta.ndu.constrained-actor-source.v1", "constrained source schema")
    files = {entry["path"]: entry for entry in source["files"]}
    need(set(files) == set(BUNDLE_NAMES) and len(source["files"]) == len(files), "source file roles")
    for name in BUNDLE_NAMES:
        same_identity(identity(original_path(bundle, name)), files[name], "frozen source " + name)
    for name in ("PLAN.json", "INPUTS.json"):
        same_identity(identities[name], files[name], "original frozen " + name)
        expected, _ = read(bundle / name)
        need(expected == values[name], "source/runtime value " + name)
    dependencies = source["bundled_dependencies"]
    need(len(dependencies) == len(MODULE_NAMES) and {row["name"] for row in dependencies} == set(MODULE_NAMES), "complete bundled modules")
    need(values["DECODER_SOURCE_MANIFEST.json"]["files"] == dependencies, "runtime/source module identities")
    for entry in dependencies:
        directory = "constrained_controller" if entry["name"] == "uncertainty_observation.py" else "ascii_mask_decoder"
        path = HERE / directory / entry["name"]
        need(entry["source_path"] == str(path.relative_to(HERE.parents[2])), "module source role")
        same_identity(identity(path), entry, "bundled module " + entry["name"])
    need(values["RUN_MANIFEST.json"]["source_sha256"] == files["run_cloud.py"]["sha256"], "executed actor source")
    return source
