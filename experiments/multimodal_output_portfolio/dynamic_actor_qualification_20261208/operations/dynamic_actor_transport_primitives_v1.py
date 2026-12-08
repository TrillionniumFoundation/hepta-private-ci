"""Sixteen-part original-cache primitives, extracted without function edits.

The eleven functions are byte-identical to the previously exercised 8a64
retainer. Only this new module's part-name constant changes the archive
population. No old scientific gate or executable main is imported here.
"""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil

PARENT_SOURCE_SHA256 = "8a64e05f98ba9338271f31edff5caf336465a41672286c2a33af2315fe377ad5"
EXPORT_BYTES, EXPORT_FILES = 128 * 2**20, 32
PART_NAMES = [f"PAIRED.part{i:02d}" for i in range(16)]
DECLARED = {"PROVIDER_INTENT.json", "ARCHIVE_MANIFEST.json", "PAIRED_RESULT.json", *PART_NAMES}


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def safe_name(name):
    require(type(name) is str and name and "\\" not in name and "\x00" not in name, "Invalid relative file name")
    path = PurePosixPath(name)
    require(not path.is_absolute() and ".." not in path.parts and str(path) == name and name != ".",
            "Unsafe or noncanonical relative file name")
    return path


def regular(root, name):
    root = Path(root).resolve(); path = root / safe_name(name)
    require(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1
            and path.resolve().is_relative_to(root)
            and not any(p.is_symlink() for p in path.parents if p.is_relative_to(root)), "Unsafe original regular file")
    return path


def sync_dir(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def save_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False); stream.write("\n")
        stream.flush(); os.fsync(stream.fileno())
    sync_dir(Path(path).parent)


def copy_file(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as input_stream, destination.open("xb") as output:
        shutil.copyfileobj(input_stream, output, 1048576); output.flush(); os.fsync(output.fileno())
    sync_dir(destination.parent)
    require(destination.stat().st_size == source.stat().st_size and sha(destination) == sha(source), "Copied bytes changed")


def read_json(path):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            require(key not in value, "Duplicate JSON key")
            value[key] = item
        return value
    return json.loads(Path(path).read_bytes(), object_pairs_hook=unique)


def official_binding(plan, ack, collected, config, submitted_source_sha):
    require(all(packet["ok"] is True for packet in (plan, ack, collected)), "Official original receipt is not successful")
    a, b, c = [packet["result"] for packet in (plan, ack, collected)]
    require(a["state"] == "PLANNED" and c["state"] == "COLLECTED", "Original plan or complete collection missing")
    for row in (a, b, c):
        require(row["schema"] == "hepta-compute-job-v1" and row["provider"] == "kaggle" and row["account"] == "qiqian"
                and row["request_id"] == config["execution_key"] and row["provider_request_id"] == a["provider_request_id"]
                and row["account_identity_sha256"] == a["account_identity_sha256"] and row["digest"] == a["digest"],
                "Original router/provider/account/request binding changed")
        intent = row["intent"]
        require(intent == a["intent"] and intent["source_sha256"] == submitted_source_sha
                and intent["accelerator"] == "cpu" and intent["timeout"] == 600
                and intent["requested_provider"] == "kaggle" and intent["requested_account"] == "qiqian"
                and intent["kaggle_private"] is True and intent["kaggle_internet"] is True
                and len(intent["artifacts"]) == len(DECLARED) and set(intent["artifacts"]) == DECLARED,
                "Original frozen source, resource or Internet transport intent differs")
        require(row["execution_source"] == a["execution_source"]
                and row["execution_source"]["original_sha256"] == submitted_source_sha,
                "Provider execution-source binding changed")
    first, final = b["receipts"]["observation"], c["receipts"]["observation"]
    for observation in (first, final):
        require(observation["schema"] == "hepta-kaggle-job-v1" and observation["identity_verified"] is True
                and observation["request_id"] == a["provider_request_id"] and observation["submission_state"] == "ACCEPTED"
                and observation["remote_submission_state"] == "ACKNOWLEDGED" and observation["remote_effect_unknown"] is False
                and type(observation["kernel_id"]) is int and observation["kernel_id"] > 0
                and observation["notebook_version"] == 1, "Original acknowledged fixed notebook version is missing")
    keys = ("request_id", "kernel_id", "notebook_ref", "notebook_version", "input_digest")
    require(all(first[key] == final[key] for key in keys), "Collection came from a substituted kernel/version/input")
    require(c["outcome"]["provider_terminal_state"] == final["remote_state"]
            and final["remote_state"] not in (None, "UNKNOWN", "RUNNING", "QUEUED"), "Original provider outcome remains unresolved")
    return c, {**{key: final[key] for key in keys}, "router_request_id": a["request_id"],
               "source_sha256": submitted_source_sha, "execution_source_sha256": a["execution_source"]["sha256"]}


def copy_outputs(receipt, destination, download_root=None):
    outputs = receipt["outputs"]
    original_root = Path(outputs["directory"])
    require(original_root.is_absolute(), "Original output root must be absolute")
    source_root = Path(download_root).resolve() if download_root is not None else original_root.resolve()
    require(not destination.resolve().is_relative_to(source_root), "Retention destination is inside original outputs")
    descriptors, names, logs = [], set(), set()
    for row in outputs["files"]:
        relative = safe_name(row["name"])
        require(row["name"] not in names and Path(row["path"]) == original_root / "artifacts" / relative,
                "Duplicate or escaping provider artifact descriptor")
        names.add(row["name"]); descriptors.append(("artifacts/" + row["name"], row))
    for name, row in outputs["logs"].items():
        require(safe_name(name).name == name and row["complete"] is True and row["redacted"] is False
                and row["sha256"] == row["provider_snapshot_sha256"]
                and Path(row["path"]) == original_root / "logs" / (name + ".log"), "Original log is incomplete or altered")
        logs.add(name + ".log"); descriptors.append(("logs/" + name + ".log", row))
    require(logs, "Complete original provider logs are missing")
    metadata, metadata_binding = cache_metadata(source_root, receipt)
    expected = {name for name, _ in descriptors} | {row["path"] for row in metadata}
    actual = {p.relative_to(source_root).as_posix() for p in source_root.rglob("*") if p.is_file()}
    require(actual == expected, "Complete official cache file set differs from provider outputs plus verified router metadata")
    require(not any(p.is_symlink() for p in source_root.rglob("*")), "Official cache contains a symlink")
    require(len(descriptors) <= EXPORT_FILES and all(type(row["bytes"]) is int and row["bytes"] >= 0 for _, row in descriptors)
            and sum(row["bytes"] for _, row in descriptors) <= EXPORT_BYTES, "Complete export exceeds original resource gate")
    copied = []
    for name, row in descriptors:
        original = regular(source_root, name); target = destination / name
        require(original.stat().st_size == row["bytes"] and sha(original) == row["sha256"], "Original delivered bytes differ")
        copy_file(original, target)
        copied.append({"path": name, "sha256": row["sha256"], "bytes": row["bytes"]})
    for row in metadata:
        copy_file(regular(source_root, row["path"]), destination / row["path"])
        require(sha(destination / row["path"]) == row["sha256"]
                and (destination / row["path"]).stat().st_size == row["bytes"], "Original cache sidecar changed while copying")
    require(DECLARED | {"hepta-execution-manifest.json"} <= names and outputs["missing_expected_artifacts"] == [],
            "Normal complete archive parts or provider execution manifest missing; original outputs preserved")
    execution = read_json(destination / "artifacts/hepta-execution-manifest.json")
    require(execution["schema"] == "hepta-artifact-manifest-v1"
            and execution["request_id"] == receipt["provider_request_id"], "Different provider artifact manifest")
    indexed = {row["path"]: row for row in execution["files"]}
    require(len(indexed) == len(execution["files"]) and set(indexed) == names - {"hepta-execution-manifest.json"},
            "Execution manifest omitted extra provider outputs")
    for row in outputs["files"]:
        if row["name"] != "hepta-execution-manifest.json":
            require(indexed[row["name"]] == {"path": row["name"], "bytes": row["bytes"], "sha256": row["sha256"]},
                    "Provider execution and collection manifests disagree")
    return copied, metadata, metadata_binding


def cache_metadata(source_root, receipt):
    """Validate the observed router-produced cache files; not provider exports."""
    paths = ("logs/provider-log-pages.json", "router-receipt.json")
    metadata = [{"path": name, "bytes": regular(source_root, name).stat().st_size,
                 "sha256": sha(regular(source_root, name)), "origin": "controller_generated_cache_metadata"} for name in paths]
    require(read_json(regular(source_root, paths[1])) == receipt, "Cached router receipt differs from original COLLECT.result")
    pages = read_json(regular(source_root, paths[0])); observation = receipt["receipts"]["observation"]
    require(type(pages) is list and 0 < len(pages) <= 1024, "Original provider log page population is invalid")
    log = receipt["outputs"]["logs"]["stdout"]; chunks, generation, offset = [], None, 0
    for i, page in enumerate(pages):
        require(type(page) is dict and type(page.get("text")) is str
                and page["request_id"] == observation["request_id"] == receipt["provider_request_id"]
                and page["notebook_ref"] == observation["notebook_ref"]
                and page["notebook_version"] == observation["notebook_version"]
                and page["redacted"] is False and page["eof"] is (i == len(pages) - 1)
                and page["snapshot_bytes"] == log["bytes"]
                and page["snapshot_sha256"] == log["provider_snapshot_sha256"] == log["sha256"],
                "Original provider log page identity, snapshot or terminal marker differs")
        cursors = [page["cursor"], page["next_cursor"]]
        require(all(type(cursor) is str and len(cursor.split(":")) == 2
                    and all(x.isascii() and x.isdecimal() and str(int(x)) == x for x in cursor.split(":"))
                    for cursor in cursors), "Provider log cursor is not a canonical byte cursor")
        current, following = [tuple(map(int, cursor.split(":"))) for cursor in cursors]
        if generation is None:
            generation = current[0]
        chunk = page["text"].encode("utf-8")
        require(current == (generation, offset) and following == (generation, offset + len(chunk)),
                "Original provider log pages are not a complete contiguous snapshot")
        offset += len(chunk); require(offset <= EXPORT_BYTES, "Original log exceeds export budget")
        chunks.append(chunk)
    payload = b"".join(chunks)
    require(len(payload) == log["bytes"] and hashlib.sha256(payload).hexdigest() == log["sha256"]
            and regular(source_root, "logs/stdout.log").read_bytes() == payload,
            "Provider page payload differs from the complete original stdout snapshot")
    return metadata, {"router_receipt_equals_original_collect_result": True,
        "provider_log_pages": len(pages), "first_cursor": pages[0]["cursor"], "last_cursor": pages[-1]["next_cursor"],
        "complete_provider_pages_match_original_stdout_bytes": True, "stdout_sha256": log["sha256"],
        "controller_metadata_counted_in_local_storage_not_provider_export": True}
