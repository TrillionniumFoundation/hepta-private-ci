"""One isolated rerun for the owner_status observation fix, preserving all v1 files."""

import difflib
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import sqlite3
import subprocess
import sys
import tarfile
import time
import traceback

V1 = Path("/home/qian-qi/hepta-cell-8250-memory-owner-v1")
V2 = Path("/home/qian-qi/hepta-cell-8250-memory-owner-v2")
BUILD = Path("/home/qian-qi/hepta-cell-8250-mem-v2/build")
NUMERIC = Path("/home/qian-qi/hepta-cell-8250-mem-v2/qualification")
RESEARCH = Path("research/cell_biomimetic_20261221/continuation_v2/persistent_memory")
HARNESS = str(RESEARCH / "verify_owner.py")
OLD_SHA = "60b9c262aeb76283e5123a65c3c67689a5c7aef1edeeb608a07f8279edba1d4d"
NEW_SHA = "e453cdaf43f64697a08a8982bad41f32e03618f6423c21a691fec96934112941"
ARCHIVE_SHA = "c6955c20fa0b6234ff4e1fc067a234d8720ac217e7d06422743eed403b2dc396"
LIBRARY_SHA = "22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def create(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)


def write(path, value):
    create(path, (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())


def run_phase(name, command, expected, executions):
    started = time.perf_counter()
    process = subprocess.Popen(command, cwd=V2 / "workspace", stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    try:
        stdout, stderr = process.communicate(timeout=60)
    except BaseException:
        process.kill()
        stdout, stderr = process.communicate()
        create(V2 / "logs" / (name + ".stdout"), stdout)
        create(V2 / "logs" / (name + ".stderr"), stderr)
        raise
    create(V2 / "logs" / (name + ".stdout"), stdout)
    create(V2 / "logs" / (name + ".stderr"), stderr)
    executions.append(dict(phase=name, command=command, pid=process.pid, returncode=process.returncode,
                           expected_returncode=expected, wall_seconds=time.perf_counter() - started))
    require(process.returncode == expected, name + " return code")


def owner_status_check():
    report = json.loads((V2 / "owner/pending-cold.json").read_bytes())
    require(report["status"] == "PASS" and type(report.get("owner_status")) is dict,
            "phase status and nested owner_status are both retained")
    database = V2 / "owner/owner.after_pending-cold.sqlite"
    before = digest(database.read_bytes())
    db = sqlite3.connect(database.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    db.row_factory = sqlite3.Row
    try:
        pending = list(db.execute("SELECT * FROM intents WHERE status='pending'"))
        require(len(pending) == 1 and pending[0]["request"] == "pending:first", "original pending row")
        cell = db.execute("SELECT * FROM cells WHERE partition=?", (pending[0]["partition"],)).fetchone()
        identity = json.loads(cell["identity"])
        require(identity["effectful"] is False, "known pure memory component")
        expected = dict(identity=identity, epoch=cell["generation"], sequence=cell["sequence"],
                        remaining_work_units=cell["remaining"], pending=["pending:first"], budget_halt=None)
        require(report["owner_status"] == expected, "direct owner_status equals original SQLite rows")
        require((expected["epoch"], expected["sequence"], expected["remaining_work_units"]) == (0, 0, 9992),
                "same predeclared pending state and reservation")
    finally:
        db.close()
    require(digest(database.read_bytes()) == before, "status check changed original database")
    write(V2 / "OWNER_STATUS_CHECK.json", dict(status="PASS", owner_status=expected,
          database_sha256=before, database_unchanged=True, new_native_calls=0,
          scope="same pending case; only restored observation field checked"))


def main():
    require(not V2.exists(), "new isolated v2 directory")
    require(digest((V1 / "EVIDENCE.tar.xz").read_bytes()) == ARCHIVE_SHA, "original full v1 archive")
    manifest = json.loads((V1 / "ARTIFACT_MANIFEST.json").read_bytes())
    require(len(manifest) == 140, "original 140-member manifest")
    old_files = {}
    for name, pin in manifest.items():
        path = PurePosixPath(name)
        require(not path.is_absolute() and ".." not in path.parts, "v1 canonical relative member")
        raw = (V1 / name).read_bytes()
        require(len(raw) == pin["bytes"] and digest(raw) == pin["sha256"], "original v1 file: " + name)
        old_files[name] = pin
    for name in ("ARTIFACT_MANIFEST.json", "EVIDENCE.tar.xz"):
        raw = (V1 / name).read_bytes()
        old_files[name] = dict(bytes=len(raw), sha256=digest(raw))
    build = json.loads((BUILD / "BUILD_RESULT.json").read_bytes())
    require(build["status"] == "PASS" and build["library_sha256"] == LIBRARY_SHA
            and digest((BUILD / build["library"]).read_bytes()) == LIBRARY_SHA, "unchanged qualified HIA library")
    inputs = json.loads((V1 / "INPUT_MANIFEST.json").read_bytes())
    require(len(inputs) == 116 and len({item["path"] for item in inputs}) == 116, "same 116 source paths")
    V2.mkdir(mode=0o700)
    create(V2 / "RUN_V2.py", Path(__file__).read_bytes())
    executions = []
    result = dict(schema="hepta.persistent-memory-owner-v2.execution.v1", status="FAIL",
                  parent_archive_sha256=ARCHIVE_SHA, library_sha256=LIBRARY_SHA,
                  changed_source=HARNESS, runner_sha256=digest(Path(__file__).read_bytes()))
    started = time.perf_counter_ns()
    try:
        source_manifest = []
        changes = []
        for item in inputs:
            relative = item["path"]
            raw = (V1 / "workspace" / relative).read_bytes()
            require(digest(raw) == item["sha256"] and len(raw) == item["bytes"], "v1 source input")
            if relative == HARNESS:
                old = raw
                source = b"return dict(rejected=rejected, status=status, attempts="
                target = b"return dict(rejected=rejected, owner_status=status, attempts="
                require(digest(raw) == OLD_SHA and raw.count(source) == 1, "single expected old field")
                raw = raw.replace(source, target)
                require(digest(raw) == NEW_SHA, "exact one-field successor")
                changes.append(dict(path=relative, old_bytes=len(old), new_bytes=len(raw),
                                    old_sha256=OLD_SHA, new_sha256=NEW_SHA,
                                    replace_from=source.decode(), replace_to=target.decode()))
                diff = "".join(difflib.unified_diff(old.decode().splitlines(True), raw.decode().splitlines(True),
                               fromfile="v1/" + relative, tofile="v2/" + relative))
                create(V2 / "OWNER_STATUS_FIX.diff", diff.encode())
            create(V2 / "workspace" / relative, raw)
            source_manifest.append(dict(path=relative, bytes=len(raw), sha256=digest(raw)))
        require(len(changes) == 1, "one changed source only")
        write(V2 / "INPUT_MANIFEST.json", source_manifest)
        write(V2 / "SOURCE_DELTA.json", dict(status="PASS", source_files=116, unchanged_files=115,
              changes=changes, runtime_component_and_numeric_sources_unchanged=True,
              behavior="keep phase.status=PASS and expose owner_status in the same pending result"))
        for phase, expected in (("live", 0), ("cold", 0), ("pending-kill", 79), ("pending-cold", 0)):
            command = ["/usr/bin/python3", str(V2 / "workspace" / HARNESS), "--phase", phase,
                       "--build", str(BUILD), "--numeric-evidence", str(NUMERIC), "--evidence", str(V2 / "owner")]
            run_phase(phase, command, expected, executions)
        checker = V2 / "workspace" / RESEARCH / "check_owner_evidence.py"
        run_phase("checker", ["/usr/bin/python3", str(checker), "--evidence", str(V2 / "owner"),
                              "--output", str(V2 / "INDEPENDENT_CHECK.json")], 0, executions)
        owner_status_check()
        require(all(digest((V2 / "workspace" / item["path"]).read_bytes()) == item["sha256"] for item in source_manifest),
                "frozen v2 inputs changed during execution")
        require(all(len((V1 / name).read_bytes()) == pin["bytes"] and digest((V1 / name).read_bytes()) == pin["sha256"]
                    for name, pin in old_files.items()), "original v1 source/database/log/archive changed")
        require(digest((BUILD / build["library"]).read_bytes()) == LIBRARY_SHA, "shared HIA library changed")
        write(V2 / "PREDECESSOR_REVALIDATION.json", dict(status="PASS", checked_files=len(old_files),
              originals_unchanged=True, files=old_files))
        result.update(status="PASS", source_files=116, unchanged_sources=115,
                      native_calls_by_phase={name:json.loads((V2 / "owner" / (name + ".json")).read_bytes())["native_calls"]
                                             for name in ("live", "cold", "pending-cold")},
                      precommit_native_calls=1, owner_status_field_retained=True)
    except BaseException:
        result["error"] = traceback.format_exc()
        raise
    finally:
        result["wall_ns"] = time.perf_counter_ns() - started
        write(V2 / "EXECUTION.json", executions)
        write(V2 / "RUN_RESULT.json", result)
        members = [path for path in V2.rglob("*") if path.is_file()]
        artifacts = {str(path.relative_to(V2)):dict(bytes=path.stat().st_size, sha256=digest(path.read_bytes()))
                     for path in sorted(members)}
        write(V2 / "ARTIFACT_MANIFEST.json", artifacts)
        with tarfile.open(V2 / "EVIDENCE.tar.xz", "w:xz") as archive:
            for path in [*sorted(members), V2 / "ARTIFACT_MANIFEST.json"]:
                archive.add(path, arcname=str(path.relative_to(V2)), recursive=False)
        raw = (V2 / "EVIDENCE.tar.xz").read_bytes()
        print(json.dumps(dict(status=result["status"], archive_bytes=len(raw), archive_sha256=digest(raw),
                              manifest_members=len(artifacts), source_files=result.get("source_files"),
                              error=result.get("error")), sort_keys=True))


if __name__ == "__main__":
    main()
