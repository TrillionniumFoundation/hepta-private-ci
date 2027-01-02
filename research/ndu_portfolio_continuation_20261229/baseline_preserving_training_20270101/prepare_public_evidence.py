"""Publish inspected scientific originals plus an explicitly labelled environment projection."""
import argparse
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
PATTERNS = {
    "absolute_device_path": re.compile(r"(?<![A-Za-z0-9])/(?:home|tmp|workspace|root|opt|usr|etc|sys|proc|var|mnt|media)/"),
    "credential_marker": re.compile(r"(?i)(?:gh[pousr]_[a-z0-9_]{16,}|github_pat_[a-z0-9_]+|authorization:\s*bearer|BEGIN (?:RSA |OPENSSH )?PRIVATE KEY)"),
}


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def strings(value, pointer=""):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from strings(key, pointer + "/[key]")
            yield from strings(child, pointer + "/" + key)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from strings(child, pointer + "/" + str(index))
    elif isinstance(value, str):
        yield pointer, value


def findings(value):
    return [dict(field=pointer, category=name) for pointer, text in strings(value)
            for name, pattern in PATTERNS.items() if pattern.search(text)]


def prepare(source, destination, inspection_path):
    inspection = json.loads(inspection_path.read_bytes())
    if not inspection["passed"]:
        raise ValueError("completed public-original crosscheck required")
    expected = inspection["original_public_files"]
    version = inspection["schema"].rsplit(".", 1)[-1]
    if version not in ("v2", "v3"):
        raise ValueError("explicit supported experiment required")
    if destination.exists() or destination.is_symlink():
        raise ValueError("new public evidence directory required")
    if len(expected) != 31 or {p.name for p in source.iterdir() if p.is_file()} != {r["name"] for r in expected}:
        raise ValueError("exact inspected 31-file result directory required")
    inspected, copies, environment = [], {}, None
    for row in expected:
        path = source / row["name"]
        if path.is_symlink() or not path.is_file():
            raise ValueError("regular retained original required")
        raw = path.read_bytes()
        if identity(raw) != {key: row[key] for key in ("bytes", "sha256")}:
            raise ValueError("retained original changed: " + row["name"])
        value = ([json.loads(line) for line in raw.splitlines()] if path.suffix == ".jsonl"
                 else json.loads(raw))
        found = findings(value)
        record = dict(**row, inspected_fields=found)
        if row["name"] == "ENVIRONMENT.json":
            environment = (value, identity(raw))
            record.update(disposition="withheld_private_original",
                published_projection="ENVIRONMENT.PUBLIC.json", original_bytes_published=False)
        else:
            if found:
                raise ValueError("unexpected sensitive marker requires explicit review: " + row["name"])
            copies[row["name"]] = raw
            record.update(disposition="byte_identical_public_copy", published_file=row["name"],
                          original_bytes_published=True)
        inspected.append(record)
    if environment is None or len(copies) != 30:
        raise ValueError("one withheld environment and 30 exact originals required")
    env, env_identity = environment
    projection = dict(schema="hepta.training-environment-public-projection.v1",
        is_projection_not_original=True, original_file="ENVIRONMENT.json",
        original_identity=env_identity, raw_original_retained_privately=True,
        omitted_fields=["executable", "torch_build", "affinity_indices", "cgroup_observation.path", "cgroup_observation.own_pid"],
        python_version=env["python"].split()[0],
        qualified_environment={key: env[key] for key in (
            "torch", "torch_cuda", "torch_git", "threads", "interop_threads", "address_space",
            "aggregate_limit_not_inferred_from_AS", "scientific_seconds", "full_tree_seconds", "external_seconds")},
        affinity_cpu_count=len(env["affinity"]), cgroup_observation={key: env["cgroup_observation"][key]
            for key in ("cpu_max", "memory_max", "own_pid_present")})
    if findings(projection):
        raise ValueError("public environment projection still contains sensitive markers")
    projection_raw = (json.dumps(projection, indent=2, sort_keys=True) + "\n").encode()
    destination.mkdir(mode=0o755, parents=False)
    for name, raw in copies.items():
        (destination / name).write_bytes(raw)
        if (destination / name).read_bytes() != raw:
            raise RuntimeError("exact public-copy verification failed")
    (destination / "ENVIRONMENT.PUBLIC.json").write_bytes(projection_raw)
    manifest = dict(schema="hepta.structured-retention-public-evidence." + version,
        scientific_result_sha256=next(row["sha256"] for row in expected if row["name"] == "RESULT.json"),
        original_files=inspected, byte_identical_copies=30, withheld_originals=1,
        environment_projection_identity=identity(projection_raw),
        every_original_parsed_and_inspected=True, every_exact_copy_rechecked=True,
        private_tensor_content_published=False, scientific_originals_modified=False,
        external_execution_receipts="See RUNTIME_RECEIPT_PROVENANCE.json; their private originals are not copied here.",
        new_model_calls=0, new_training_calls=0)
    (destination / "PUBLIC_EVIDENCE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return dict(byte_identical_copies=30, withheld_originals=1,
        published_original_bytes=sum(map(len, copies.values())),
        environment_projection_identity=identity(projection_raw),
        scientific_result_sha256=manifest["scientific_result_sha256"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--inspection", type=Path, default=HERE / "ACTUAL_EVENT_CHECK.json")
    args = parser.parse_args()
    print(json.dumps(prepare(args.results, args.destination, args.inspection), indent=2))
