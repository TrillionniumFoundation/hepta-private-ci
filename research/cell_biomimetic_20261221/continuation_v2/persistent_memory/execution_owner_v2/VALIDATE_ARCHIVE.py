"""Validate the one-field v2 archive, then check its original evidence read-only."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import sqlite3
import subprocess
import sys
import tarfile

RESEARCH = Path("research/cell_biomimetic_20261221/continuation_v2/persistent_memory")
HARNESS = str(RESEARCH / "verify_owner.py")
V1_SHA = "c6955c20fa0b6234ff4e1fc067a234d8720ac217e7d06422743eed403b2dc396"
V2_SHA = "7f8270e456d0858ecb88a7dc21b1d4ab6e750ef5baa9c1df8bd7bd07a5df562d"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def create(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def load_archive(path, pin, expected_count):
    raw = path.read_bytes()
    require(sha(raw) == pin, "complete archive identity")
    with tarfile.open(path, "r:xz") as archive:
        members = archive.getmembers()
        require(len(members) == expected_count and len({m.name for m in members}) == expected_count, "unique member count")
        for member in members:
            relative = PurePosixPath(member.name)
            require(member.isfile() and not relative.is_absolute() and ".." not in relative.parts
                    and str(relative) == member.name and 0 <= member.size <= 16 * 1024 * 1024,
                    "bounded regular canonical member")
        data = {m.name:archive.extractfile(m).read() for m in members}
    manifest = json.loads(data["ARTIFACT_MANIFEST.json"])
    require(set(manifest) == set(data) - {"ARTIFACT_MANIFEST.json"}, "exact manifest coverage")
    require(all(pin == dict(bytes=len(data[name]), sha256=sha(data[name])) for name, pin in manifest.items()), "each member size and SHA")
    return data, manifest


def status_from_database(database):
    before = sha(database.read_bytes())
    db = sqlite3.connect(database.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    db.row_factory = sqlite3.Row
    try:
        pending = list(db.execute("SELECT * FROM intents WHERE status='pending'"))
        require(len(pending) == 1 and pending[0]["request"] == "pending:first", "one original pending request")
        cell = db.execute("SELECT * FROM cells WHERE partition=?", (pending[0]["partition"],)).fetchone()
        identity = json.loads(cell["identity"])
        require(identity["effectful"] is False, "pure retained component")
        value = dict(identity=identity, epoch=cell["generation"], sequence=cell["sequence"],
                     remaining_work_units=cell["remaining"], pending=["pending:first"], budget_halt=None)
    finally:
        db.close()
    require(sha(database.read_bytes()) == before, "read-only status check")
    return dict(status="PASS", owner_status=value, database_sha256=before,
                database_unchanged=True, new_native_calls=0,
                scope="same pending case; only restored observation field checked")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    args = parser.parse_args()
    repository = args.repo.resolve(strict=True)
    base = repository / RESEARCH
    output = base / "execution_owner_v2"
    v1, old_manifest = load_archive(base / "HIA_MEM_OWNER_EVIDENCE.tar.xz", V1_SHA, 141)
    v2, manifest = load_archive(base / "HIA_MEM_OWNER_EVIDENCE_V2.tar.xz", V2_SHA, 147)
    require(len((base / "HIA_MEM_OWNER_EVIDENCE_V2.tar.xz").read_bytes()) == 248248, "complete v2 size")
    before = {item["path"]:item for item in json.loads(v1["INPUT_MANIFEST.json"])}
    after = {item["path"]:item for item in json.loads(v2["INPUT_MANIFEST.json"])}
    require(set(before) == set(after) and len(before) == 116, "same 116 source paths")
    changed, compared = [], {}
    for name, pin in after.items():
        source = v2["workspace/" + name]
        require(pin["bytes"] == len(source) and pin["sha256"] == sha(source), "v2 source manifest")
        old = v1["workspace/" + name]
        if source != old:
            changed.append(name)
            token = b"return dict(rejected=rejected, status=status, attempts="
            require(name == HARNESS and old.count(token) == 1
                    and source == old.replace(token, b"return dict(rejected=rejected, owner_status=status, attempts="), "only owner_status replacement")
            require(source == (output / "source_snapshot/verify_owner.py").read_bytes(), "local frozen v2 harness")
            require((repository / name).read_bytes() in (old, source), "canonical harness is a declared version")
        else:
            require(source == (repository / name).read_bytes(), "unchanged local/runtime/native source")
        compared[name] = pin
    require(changed == [HARNESS], "exactly one changed source")
    require({name for name in v2 if name.startswith("workspace/")} == {"workspace/" + name for name in after}, "no extra source member")
    predecessor = json.loads(v2["PREDECESSOR_REVALIDATION.json"])
    originals = dict(old_manifest)
    originals["ARTIFACT_MANIFEST.json"] = dict(bytes=len(v1["ARTIFACT_MANIFEST.json"]), sha256=sha(v1["ARTIFACT_MANIFEST.json"]))
    originals["EVIDENCE.tar.xz"] = dict(bytes=243080, sha256=V1_SHA)
    require(predecessor["status"] == "PASS" and predecessor["originals_unchanged"] is True
            and predecessor["checked_files"] == 142 and predecessor["files"] == originals, "all 142 original v1 identities revalidated")
    require(v2["RUN_V2.py"] == (output / "RUN_V2.py").read_bytes()
            and v2["OWNER_STATUS_FIX.diff"] == (output / "OWNER_STATUS_FIX.diff").read_bytes(), "exact runner and one-line patch")
    owner_manifest = json.loads(v2["owner/OWNER_SOURCE_MANIFEST.json"])
    require(all(name in after and digest == after[name]["sha256"] for name, digest in owner_manifest.items()), "owner manifest uses frozen v2 inputs")
    args.scratch.mkdir(parents=True, exist_ok=False)
    exported = {}
    for name, raw in v2.items():
        if name.startswith("owner/"):
            leaf = PurePosixPath(name).name
            require(name == "owner/" + leaf, "flat owner evidence")
            target = args.scratch / leaf
            create(target, raw)
            target.chmod(0o444)
        if name.endswith(".json") and not name.startswith("workspace/"):
            target = output / PurePosixPath(name).name
            create(target, raw)
            exported[name] = dict(path=target.name, bytes=len(raw), sha256=sha(raw))
        elif name.startswith("logs/"):
            create(output / name, raw)
            exported[name] = dict(path=name, bytes=len(raw), sha256=sha(raw))
    args.scratch.chmod(0o555)
    original_hashes = {p.name:sha(p.read_bytes()) for p in args.scratch.iterdir()}
    checker = base / "check_owner_evidence.py"
    command = [sys.executable, "-B", str(checker), "--evidence", str(args.scratch.resolve()),
               "--output", str(output / "LOCAL_INDEPENDENT_CHECK.json")]
    process = subprocess.run(command, cwd=repository, capture_output=True, timeout=60)
    create(output / "LOCAL_CHECK.stdout", process.stdout)
    create(output / "LOCAL_CHECK.stderr", process.stderr)
    create(output / "LOCAL_CHECK_EXECUTION.json", encoded(dict(argv=command, returncode=process.returncode, checker_sha256=sha(checker.read_bytes()))))
    require(process.returncode == 0 and (output / "LOCAL_INDEPENDENT_CHECK.json").read_bytes() == v2["INDEPENDENT_CHECK.json"], "independent checker equals remote result")
    status = status_from_database(args.scratch / "owner.after_pending-cold.sqlite")
    pending = json.loads(v2["owner/pending-cold.json"])
    require(pending["status"] == "PASS" and pending["owner_status"] == status["owner_status"], "owner_status retained directly in original phase JSON")
    require(encoded(status) == v2["OWNER_STATUS_CHECK.json"], "independent status check equals remote result")
    create(output / "LOCAL_OWNER_STATUS_CHECK.json", encoded(status))
    require(original_hashes == {p.name:sha(p.read_bytes()) for p in args.scratch.iterdir()}, "original SQLite/evidence bytes unchanged")
    phases = json.loads(v2["EXECUTION.json"])
    require([(item["phase"], item["returncode"]) for item in phases] == [("live", 0), ("cold", 0), ("pending-kill", 79), ("pending-cold", 0), ("checker", 0)], "same four stages and checker")
    require(len({item["pid"] for item in phases[:4]}) == 4, "four distinct actual process IDs")
    result = dict(status="PASS", schema="hepta.persistent-memory-owner-v2.archive-validation.v1",
                  archive_bytes=248248, archive_sha256=V2_SHA, parent_archive_sha256=V1_SHA,
                  tar_members=147, manifest_members=146, all_members_regular=True,
                  source_files=116, unchanged_sources=115, changed_source=HARNESS,
                  source_manifest=compared, checked_members=manifest, exports=exported,
                  v1_originals_revalidated=142, v1_working_files_unchanged_reported=True,
                  readonly_evidence_unchanged=True, checker_byte_equal=True, owner_status_byte_equal=True,
                  direct_owner_status=status["owner_status"], validator_sha256=sha(Path(__file__).read_bytes()),
                  scope="one observation-field fix; no new local native or owner execution")
    create(output / "ARCHIVE_VALIDATION.json", encoded(result))
    print(json.dumps({key:result[key] for key in ("status", "tar_members", "manifest_members", "source_files", "unchanged_sources", "checker_byte_equal", "owner_status_byte_equal")}))


if __name__ == "__main__":
    main()
