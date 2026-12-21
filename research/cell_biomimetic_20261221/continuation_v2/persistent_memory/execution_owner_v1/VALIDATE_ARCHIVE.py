"""Read-only validation of the pinned MEM owner archive and frozen source tree.

Creates evidence exports and read-only scratch copies. Runs only the existing
independent integer/SQLite checker, never archived code, native or CellOwner.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tarfile
import time

EXPECTED_BYTES = 243080
EXPECTED_SHA256 = "c6955c20fa0b6234ff4e1fc067a234d8720ac217e7d06422743eed403b2dc396"
RESEARCH = Path("research/cell_biomimetic_20261221/continuation_v2/persistent_memory")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, description):
    if not condition:
        raise ValueError(description)


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def create(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    args = parser.parse_args()
    repository = args.repo.resolve(strict=True)
    directory = repository / RESEARCH
    archive = directory / "HIA_MEM_OWNER_EVIDENCE.tar.xz"
    output = directory / "execution_owner_v1"
    raw = archive.read_bytes()
    require(len(raw) == EXPECTED_BYTES and sha(raw) == EXPECTED_SHA256, "exact complete archive identity")
    started = time.perf_counter_ns()
    with tarfile.open(archive, "r:xz") as tar:
        members = tar.getmembers()
        require(len(members) == 141 and len({member.name for member in members}) == 141, "141 unique members")
        for member in members:
            path = PurePosixPath(member.name)
            require(member.isfile() and not path.is_absolute() and ".." not in path.parts
                    and str(path) == member.name and 0 <= member.size <= 16 * 1024 * 1024,
                    "regular bounded canonical member: " + member.name)
        data = {member.name: tar.extractfile(member).read() for member in members}
    manifest = json.loads(data["ARTIFACT_MANIFEST.json"])
    require(type(manifest) is dict and len(manifest) == 140
            and set(manifest) == set(data) - {"ARTIFACT_MANIFEST.json"}, "complete artifact manifest")
    checked = {}
    for name, expected in manifest.items():
        actual = dict(bytes=len(data[name]), sha256=sha(data[name]))
        require(actual == expected, "archive member identity: " + name)
        checked[name] = actual
    inputs = json.loads(data["INPUT_MANIFEST.json"])
    require(type(inputs) is list and len(inputs) == 116 and len({item["path"] for item in inputs}) == 116, "116 unique frozen inputs")
    compared = {}
    for item in inputs:
        path = PurePosixPath(item["path"])
        require(not path.is_absolute() and ".." not in path.parts and str(path) == item["path"], "source path")
        name = "workspace/" + item["path"]
        local = (repository / item["path"]).read_bytes()
        require(local == data[name] and len(local) == item["bytes"] and sha(local) == item["sha256"], "frozen local/source archive equality: " + name)
        compared[item["path"]] = dict(bytes=len(local), sha256=sha(local))
    require({name for name in data if name.startswith("workspace/")} == {"workspace/" + name for name in compared}, "source export has no extra files")
    owner_sources = json.loads(data["owner/OWNER_SOURCE_MANIFEST.json"])
    require(all(name in compared and pin == compared[name]["sha256"] for name, pin in owner_sources.items()), "actual owner source manifest is frozen input subset")
    args.scratch.mkdir(parents=True, exist_ok=False)
    for name, value in data.items():
        if name.startswith("owner/"):
            leaf = PurePosixPath(name).name
            require(name == "owner/" + leaf, "flat bounded owner evidence")
            target = args.scratch / leaf
            create(target, value)
            target.chmod(0o444)
    args.scratch.chmod(0o555)
    before = {path.name: sha(path.read_bytes()) for path in args.scratch.iterdir()}
    exported = {}
    for name, value in data.items():
        if name.endswith(".json") and not name.startswith("workspace/"):
            target = output / PurePosixPath(name).name
            create(target, value)
            exported[name] = dict(path=target.name, bytes=len(value), sha256=sha(value))
        elif name.startswith("logs/"):
            (output / "logs").mkdir(exist_ok=True)
            target = output / name
            create(target, value)
            exported[name] = dict(path=name, bytes=len(value), sha256=sha(value))
    checker = directory / "check_owner_evidence.py"
    command = [sys.executable, "-B", str(checker), "--evidence", str(args.scratch.resolve()),
               "--output", str(output / "LOCAL_INDEPENDENT_CHECK.json")]
    process = subprocess.run(command, cwd=repository, capture_output=True, timeout=60)
    create(output / "LOCAL_CHECK.stdout", process.stdout)
    create(output / "LOCAL_CHECK.stderr", process.stderr)
    after = {path.name: sha(path.read_bytes()) for path in args.scratch.iterdir()}
    execution = dict(argv=command, returncode=process.returncode,
                     checker_sha256=sha(checker.read_bytes()), python=sys.version,
                     original_evidence_unchanged=before == after, scope="read-only SQLite/integer consistency only")
    create(output / "LOCAL_CHECK_EXECUTION.json", json_bytes(execution))
    require(process.returncode == 0 and before == after, "local checker pass and byte-identical original evidence")
    require(sha(archive.read_bytes()) == EXPECTED_SHA256, "original archive unchanged")
    require(all(sha((repository / name).read_bytes()) == value["sha256"] for name, value in compared.items()), "frozen sources unchanged during check")
    result = dict(status="PASS", schema="hepta.persistent-memory-owner.archive-validation.v1",
                  validator_sha256=sha(Path(__file__).read_bytes()), archive_bytes=EXPECTED_BYTES,
                  archive_sha256=EXPECTED_SHA256, tar_members=141, manifest_members=140,
                  manifest_self_excluded=True, all_members_regular=True, duplicate_members=False,
                  total_member_bytes=sum(len(value) for value in data.values()), checked_members=checked,
                  source_files_compared=len(compared), source_files_byte_identical=True,
                  frozen_source_manifest=compared, owner_source_manifest_entries=len(owner_sources),
                  exports=exported, readonly_scratch_files_unchanged=before == after,
                  local_checker=json.loads((output / "LOCAL_INDEPENDENT_CHECK.json").read_bytes()),
                  wall_ns=time.perf_counter_ns() - started,
                  scope="archive/source identity plus independent read-only replay; no new native or owner calls")
    create(output / "ARCHIVE_VALIDATION.json", json_bytes(result))
    print(json.dumps({key: result[key] for key in ("status", "tar_members", "manifest_members", "source_files_compared", "source_files_byte_identical", "readonly_scratch_files_unchanged")}))


if __name__ == "__main__":
    main()
