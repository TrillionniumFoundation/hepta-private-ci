"""Create genuine bounded private inputs; never load a model or decode media."""
import argparse
import json
from pathlib import Path
import re
from checkpoint_slice import export
from execution_binding import MAX_FILE, MAX_FILES, MAX_INPUT, NAMES, PROFILE, checked_json, identity

ORIGINALS = {
    "bank": (2803293, "173987dba2cc71f5bde849dc07b06d7b3b6d14143f4cb4737c02d4672d6d63e5"),
    "head8": (3308588, "90fab334794c9dbfae2b1eaf8d64fd97497cd14ca6c615a53686ac18d24b6654"),
    "head8_layout": (5415, "4fc62b34f96f6ebe23bb8e516ec91fd0d2e81177e056a0c987ed1a3e63a3e3d0"),
    "train_bundle": (580684, "6689b628aed6014f15ddccbf28e14f233549e1dda772d32f721fb1db87f7046d"),
}


def build(args):
    if not re.fullmatch("[A-Za-z0-9._-]{1,120}", args.request_id):
        raise ValueError("Explicit owned task identifier required")
    output, operator_root = Path(args.output), Path(args.operator_input_root)
    if not operator_root.is_absolute():
        raise ValueError("Explicit future operator input directory required")
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    files, roles = {}, {}

    def add(role, name, raw):
        if name in files or Path(name).name != name or not 0 < len(raw) <= MAX_FILE:
            raise ValueError("One regular bounded genuine input per declared name")
        path = output/name
        with path.open("xb") as stream:
            stream.write(raw)
        path.chmod(0o600)
        files[name], roles[role] = identity(raw), name

    def original(role, source, name):
        if source is None:
            raise ValueError("Missing genuine original " + role)
        raw = Path(source).read_bytes()
        size, digest = ORIGINALS[role]
        if identity(raw) != {"bytes": size, "sha256": digest}:
            raise ValueError("The genuine original identity differs: " + role)
        add(role, name, raw)

    config = {"schema": "natural-memory-private-task-configuration-v1", "request_id": args.request_id,
              "profile": PROFILE, "role": args.role}
    if args.role == "qualification":
        original("head8", args.head8, "head8.f32le")
        original("train_bundle", args.train_bundle, "stateful_train_inputs.private.zip")
        config["genuine_input_scope"] = "Original head8 and eight-train bundle; qualification does not read them"
    else:
        original("bank", args.bank, "complete_bank.private.zip")
        if not args.time_admission or not args.time_admission_sha256:
            raise ValueError("Published prospective time admission required")
        timing = checked_json(args.time_admission, args.time_admission_sha256)
        if timing["schema"] != "natural-memory-candidate-time-admission-v1" or timing["all_roles_admitted"] is not True:
            raise ValueError("Prospective bounded task timing is not admitted")
        add("time_admission", "TIME_ADMISSION.json", Path(args.time_admission).read_bytes())
        if args.role == "prepare":
            original("head8", args.head8, "head8.f32le")
            original("head8_layout", args.head8_layout, "head8.layout.json")
        elif args.role == "candidate":
            if (args.candidate not in NAMES or args.split not in ("train", "eval")
                    or not args.preparation_root or not args.preparation_manifest_sha256):
                raise ValueError("One candidate from the complete original preparation required")
            sliced = output/"retained_slice"
            exported = export(args.preparation_root, args.preparation_manifest_sha256, args.candidate, sliced)
            binary = [name for name in exported["files"] if name.endswith(".words")]
            if len(binary) != 1:
                raise ValueError("Exactly one complete 22-block checkpoint required")
            metadata = {"checkpoint_relative_name": binary[0], "original_utf8_records": {
                name: (sliced/name).read_bytes().decode("utf-8") for name in exported["files"] if name != binary[0]}}
            add("checkpoint", "candidate.words", (sliced/binary[0]).read_bytes())
            add("slice_metadata", "preparation_slice.json",
                (json.dumps(metadata, indent=2, sort_keys=True, ensure_ascii=False)+"\n").encode())
            config.update(candidate=args.candidate, split=args.split,
                          preparation_slice_sha256=exported["descriptor"]["sha256"])
            if args.split == "eval":
                if not args.training_seal or not args.training_seal_sha256:
                    raise ValueError("The immutable complete training seal must precede eval packaging")
                seal = checked_json(args.training_seal, args.training_seal_sha256)
                if (seal["schema"] != "natural-memory-eight-candidate-training-seal-v1"
                        or seal["candidate_order"] != list(NAMES)
                        or seal["preparation_manifest_sha256"] != args.preparation_manifest_sha256):
                    raise ValueError("The eval seal belongs to a different scientific cohort")
                add("training_seal", "TRAINING_SEAL.json", Path(args.training_seal).read_bytes())
                config["training_seal_sha256"] = args.training_seal_sha256
        else:
            raise ValueError("Qualification, prepare or candidate role required")
    total = sum(record["bytes"] for record in files.values())
    if not 1 <= len(files) <= MAX_FILES or total > MAX_INPUT:
        raise ValueError("The complete genuine input set exceeds CPU600 admission")
    manifest = {"schema": "hepta-private-input-manifest-v1", "is_private": True,
        "license_name": "CC-BY-NC-4.0", "owning_task": args.request_id, "total_bytes": total,
        "files": [{"name": name, "path": str(operator_root/name), **record} for name, record in files.items()]}
    raw = (json.dumps(manifest, indent=2, sort_keys=True)+"\n").encode()
    with (output/"PRIVATE_INPUT_MANIFEST.private.json").open("xb") as stream:
        stream.write(raw)
    config.update(inputs=files, input_roles=roles, private_manifest_sha256=identity(raw)["sha256"])
    config_raw = (json.dumps(config, indent=2, sort_keys=True)+"\n").encode()
    with (output/"TASK_CONFIGURATION.private.json").open("xb") as stream:
        stream.write(config_raw)
    return {"configuration": identity(config_raw), "private_manifest": identity(raw),
            "declared_files": len(files), "declared_original_bytes": total,
            "source_code_contains_private_input_bytes": False,
            "native_transport_size_must_still_be_verified_by_plan": True,
            "remote_delivery_and_file_hash_checks_completed": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("request-id", "operator-input-root", "output"):
        parser.add_argument("--"+name, required=True)
    parser.add_argument("--role", choices=("qualification", "prepare", "candidate"), required=True)
    for name in ("bank", "head8", "head8-layout", "train-bundle", "time-admission", "time-admission-sha256",
                 "candidate", "split", "preparation-root", "preparation-manifest-sha256",
                 "training-seal", "training-seal-sha256"):
        parser.add_argument("--"+name)
    print(json.dumps(build(parser.parse_args()), sort_keys=True))
