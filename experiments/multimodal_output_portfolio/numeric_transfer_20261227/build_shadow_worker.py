"""Bind the shadow worker to actual published R3 locators and old pinned shards."""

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
JOINT_NAMES = ("reverse_array.py", "joint_model.py", "execution.py", "train_joint.py", "PROTOCOL.json")


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def checked_local(entry):
    blob = Path(entry["local_path"]).read_bytes()
    if len(blob) != entry["bytes"] or digest(blob) != entry["sha256"]:
        raise ValueError("Local frozen input changed: " + entry["local_path"])
    return blob


def build(args):
    source_map = json.loads(args.input_map.read_text())
    index = json.loads(args.release_index.read_text())
    if set(index["r3_result"]) != {"1103", "2207", "3301"}:
        raise ValueError("All three real R3 result locators are required")
    local = {name: checked_local(entry) for name, entry in source_map.items()}
    core = {name: blob for name, blob in local.items() if name.startswith("src/")}
    for name in JOINT_NAMES:
        blob = local["collections/r3_seed1103/r3/" + name]
        if any(local["collections/r3_seed" + str(seed) + "/r3/" + name] != blob for seed in (2207, 3301)):
            raise ValueError("Collected R3 cores are not identical")
        core["common_r3/" + name] = blob
    downloads = {}
    for seed in (1103, 2207, 3301):
        locator = index["r3_result"][str(seed)]
        path = PurePosixPath(locator["git_path"])
        if (not re.fullmatch(r"[0-9a-f]{40}", locator["commit"]) or path.is_absolute()
                or ".." in path.parts or "\\" in str(path) or any(c.isspace() for c in str(path))):
            raise ValueError("Expected a real immutable commit and safe repository result path")
        prefix = "collections/r3_seed" + str(seed) + "/result/"
        for name, blob in local.items():
            if not name.startswith(prefix):
                continue
            filename = name[len(prefix):]
            published_local = Path(locator["local_path"]) / filename
            if published_local.read_bytes() != blob:
                raise ValueError("Published R3 locator differs from the frozen diagnostic input")
            downloads[name] = {"url": PREFIX + locator["commit"] + "/" + str(path) + "/" + filename,
                               "bytes": len(blob), "sha256": digest(blob)}
    if len(downloads) != 24 or len(source_map) != 44:
        raise ValueError("Expected exactly24 result members and44 complete input bindings")
    old = json.loads(args.old_cloud_index.read_text())["train_seed1103.py"]["download_contracts"]
    if any(not item["url"].startswith(PREFIX + OLD_COMMIT + "/") for item in old["restored_parts"]):
        raise ValueError("Old input archive shards are not pinned to the registered source commit")
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, blob in sorted(core.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, blob)
    payload = stream.getvalue()
    config = {"core_b85": base64.b85encode(payload).decode(), "core_sha256": digest(payload),
              "core_members": {name: {"bytes": len(blob), "sha256": digest(blob)} for name, blob in core.items()},
              "joint_source_names": list(JOINT_NAMES), "candidate_downloads": downloads,
              "restored_parts": old["restored_parts"], "restored_sha256": old["restored_sha256"],
              "input_manifest": {name: {"bytes": entry["bytes"], "sha256": entry["sha256"]}
                                 for name, entry in source_map.items()},
              "builder_source_sha256": digest(Path(__file__).read_bytes()),
              "release_index_sha256": digest(args.release_index.read_bytes()),
              "new_evaluation_data_read": False, "HIA_executed": False}
    template = Path(__file__).with_name("shadow_worker_template.py").read_text()
    if template.count("CONFIG = None") != 1:
        raise ValueError("Shadow template configuration slot changed")
    source = template.replace("CONFIG = None", "CONFIG = " + repr(config))
    if len(source.encode()) >= 64 * 1024:
        raise ValueError("Bound worker exceeds the small-source limit")
    compile(source, "shadow_all_models.py", "exec")
    args.output.mkdir(parents=True, exist_ok=False)
    path = args.output / "shadow_all_models.py"
    path.write_text(source)
    record = {"worker": path.name, "bytes": path.stat().st_size, "sha256": digest(path.read_bytes()),
              "core_compressed_bytes": len(payload), "expected_artifacts": ["shadow_receipt.json", "shadow_artifacts.zip"],
              "template_sha256": digest(Path(__file__).with_name("shadow_worker_template.py").read_bytes()),
              "builder_sha256": config["builder_source_sha256"], "release_index_sha256": config["release_index_sha256"],
              "input_members": config["input_manifest"], "candidate_downloads": downloads,
              "restored_parts": config["restored_parts"], "restored_sha256": config["restored_sha256"]}
    (args.output / "SHADOW_WORKER_INDEX.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"worker": str(path), "bytes": record["bytes"], "sha256": record["sha256"]}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-map", type=Path, required=True)
    parser.add_argument("--release-index", type=Path, required=True)
    parser.add_argument("--old-cloud-index", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    build(parser.parse_args())
