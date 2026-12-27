"""Package reviewed R4 sources and immutable original-training/R3 inputs."""

import argparse
import base64
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import zipfile

PREFIX = "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"
OLD_COMMIT = "6e802aa9b714ecb400f4489b619693816728859d"
R4_NAMES = ("monotone_method.py", "train_monotone.py", "PROTOCOL.json")


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def contract(blob):
    return {"bytes": len(blob), "sha256": digest(blob)}


def build(args):
    root = Path(__file__).parent
    source = {name: (root / name).read_bytes() for name in R4_NAMES}
    protocol = json.loads(source["PROTOCOL.json"])
    qualification = json.loads((root / "QUALIFICATION.json").read_text())
    if (qualification["all_passed"] is not True
            or any(qualification["source_sha256"][name] != digest(blob) for name, blob in source.items())
            or qualification["source_sha256"]["qualify_monotone.py"] != digest((root / "qualify_monotone.py").read_bytes())):
        raise ValueError("Current scientific source does not match the completed synthetic qualification")
    index = json.loads(args.release_index.read_text())
    if not re.fullmatch(r"[0-9a-f]{40}", args.source_commit):
        raise ValueError("Pass the actual published R4 source commit after review/readback")
    original_train = args.train.read_bytes()
    if digest(original_train) != protocol["original_training"]["sha256"]:
        raise ValueError("Original training identity changed")
    old = json.loads(args.old_cloud_index.read_text())["train_seed1103.py"]["download_contracts"]
    if any(not item["url"].startswith(PREFIX + OLD_COMMIT + "/") for item in old["restored_parts"]):
        raise ValueError("Original training shards are not pinned to the registered commit")
    template = (root / "monotone_worker_template.py").read_text()
    if template.count("CONFIG = None") != 1:
        raise ValueError("Worker configuration slot changed")
    worker_qualification = json.loads((root / "WORKER_QUALIFICATION.json").read_text())
    if (worker_qualification["all_passed"] is not True or worker_qualification["template_sha256"] != digest(template.encode())
            or worker_qualification["qualifier_sha256"] != digest((root / "qualify_monotone_worker.py").read_bytes())):
        raise ValueError("Current worker does not match its completed isolated qualification")
    args.output.mkdir(parents=True, exist_ok=False)
    records = {}
    for seed in protocol["checkpoint_seeds"]:
        collection = args.collections / ("r3_seed" + str(seed))
        location = index["r3_result"][str(seed)]
        git_path = PurePosixPath(location["git_path"])
        if (location["commit"] != protocol["frozen_r3_candidate_commit"] or git_path.is_absolute()
                or ".." in git_path.parts or "\\" in str(git_path) or any(c.isspace() for c in str(git_path))):
            raise ValueError("R3 candidate locator changed or is not safe")
        core = {"src/" + name: blob for name, blob in source.items()}
        for name, expected in protocol["frozen_r3_sources"].items():
            blob = (collection / "r3" / name).read_bytes()
            if digest(blob) != expected:
                raise ValueError("Frozen R3 source changed: " + name)
            core["collections/r3_seed" + str(seed) + "/r3/" + name] = blob
        input_manifest = {name: contract(blob) for name, blob in core.items()}
        input_manifest["train.npz"] = contract(original_train)
        downloads = {}
        expected_result = {arm + ".npz": expected for arm, expected in protocol["candidate_sha256"][str(seed)].items()}
        expected_result["CANDIDATE_SEAL.json"] = protocol["r3_candidate_seal_sha256"][str(seed)]
        for name, expected in expected_result.items():
            blob = (collection / "result" / name).read_bytes()
            if digest(blob) != expected or (Path(location["local_path"]) / name).read_bytes() != blob:
                raise ValueError("R3 local result differs from the published source: " + name)
            target = "collections/r3_seed" + str(seed) + "/result/" + name
            input_manifest[target] = contract(blob)
            downloads[target] = {**contract(blob), "url": PREFIX + location["commit"] + "/" + str(git_path) + "/" + name}
        if len(input_manifest) != 12:
            raise ValueError("Expected exactly12 scientific source/input bindings")
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for name, blob in sorted(core.items()):
                info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(info, blob)
        payload = stream.getvalue()
        config = {"seed": seed, "core_b85": base64.b85encode(payload).decode(), "core_sha256": digest(payload),
                  "core_members": {name: contract(blob) for name, blob in core.items()}, "input_manifest": input_manifest,
                  "candidate_downloads": downloads, "restored_parts": old["restored_parts"],
                  "restored_sha256": old["restored_sha256"], "r4_source_commit_declared": args.source_commit,
                  "r4_source_binding": "Embedded exact SHA; declared Git commit supplied after parent review and publication readback",
                  "builder_sha256": digest(Path(__file__).read_bytes()),
                  "scientific_qualification_sha256": digest((root / "QUALIFICATION.json").read_bytes()),
                  "worker_qualification_sha256": digest((root / "WORKER_QUALIFICATION.json").read_bytes()),
                  "release_index_sha256": digest(args.release_index.read_bytes()), "new_evaluation_data_read": False}
        bound = template.replace("CONFIG = None", "CONFIG = " + repr(config))
        if len(bound.encode()) >= 64 * 1024:
            raise ValueError("Worker exceeds the registered small-source limit")
        name = "r4_seed" + str(seed) + ".py"
        compile(bound, name, "exec")
        (args.output / name).write_text(bound)
        records[name] = {**contract(bound.encode()), "seed": seed, "expected_artifacts": ["r4_receipt.json", "r4_artifacts.zip"],
                         "template_sha256": digest(template.encode()), "builder_sha256": config["builder_sha256"],
                         "input_manifest": input_manifest, "candidate_downloads": downloads,
                         "r4_source_commit_declared": args.source_commit,
                         "scientific_qualification_sha256": config["scientific_qualification_sha256"],
                         "worker_qualification_sha256": config["worker_qualification_sha256"],
                         "release_index_sha256": config["release_index_sha256"]}
    (args.output / "R4_WORKER_INDEX.json").write_text(json.dumps(records, indent=2, sort_keys=True) + "\n")
    print(json.dumps({name: {key: value for key, value in record.items() if key in ("bytes", "sha256", "seed")}
                      for name, record in records.items()}, sort_keys=True), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collections", type=Path, required=True)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--release-index", type=Path, required=True)
    parser.add_argument("--old-cloud-index", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    build(parser.parse_args())
