"""Copy original Actions evidence for immutable upload, including failures.

This is custody only: no Hepta, numerical reader, or native code is imported.
Successful copying does not turn a failed qualification step into success.
"""
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import time
import traceback
import zipfile

START = time.monotonic()
C = None
DEST = None
FILES = {}
TOTAL = 0
CAP = 192 << 20


def bootstrap():
    capsule = Path(sys.argv[1]).resolve()
    raw = (capsule / "CAPSULE_MANIFEST_R1.json").read_bytes()
    if len(raw) > 1 << 20 or hashlib.sha256(raw).hexdigest() != sys.argv[2]:
        raise ValueError("reviewed capsule manifest")
    data = json.loads(raw)
    common = (capsule / "ci/ci_common.py").read_bytes()
    wanted = data["files"]["ci/ci_common.py"]
    if len(common) != wanted["bytes"] or hashlib.sha256(common).hexdigest() != wanted["sha256"]:
        raise ValueError("control helper before import")
    sys.path.insert(0, str(capsule / "ci"))
    import ci_common
    return capsule, ci_common


def copy_one(source, name, cap=8 << 20):
    global TOTAL
    C.relative(name)
    C.need(name not in FILES and len(FILES) < 4096, "bounded unique artifact members")
    raw = C.read(source, cap)
    C.need(TOTAL + len(raw) <= CAP, "aggregate custody cap")
    identity = C.write_new(DEST / name, raw, cap)
    C.need(C.pin(C.read(DEST / name, cap)) == identity, "original artifact copy complete")
    FILES[name] = identity
    TOTAL += len(raw)
    return raw


def copy_tree(source, prefix):
    if not source.exists():
        return
    names, _ = C.namespace(source)
    C.need(len(names) <= 3000, "bounded evidence tree")
    for name in sorted(names):
        copy_one(source / name, prefix + "/" + name)


def check_original_zip(raw):
    result = {"present": True, "archive": C.pin(raw), "complete": False}
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            info = archive.infolist()
            names = [i.filename for i in info]
            C.need(len(info) <= 512 and len(names) == len(set(names)), "original ZIP namespace")
            C.need(all(not i.is_dir() and i.file_size <= 8 << 20 and
                       i.compress_type == zipfile.ZIP_STORED and not i.flag_bits & 1
                       for i in info) and sum(i.file_size for i in info) <= 65 << 20,
                   "original ZIP size and storage contract")
            C.need(archive.testzip() is None, "original ZIP CRC")
            manifest = C.strict(archive.read("ARCHIVE_MANIFEST.json"))
            rows = manifest["files"]
            C.need(sum(r["bytes"] for r in rows) <= 64 << 20, "original raw corpus cap")
            C.need({r["path"] for r in rows} | {"ARCHIVE_MANIFEST.json"} == set(names) and
                   len(rows) + 1 == len(names), "original ZIP closed manifest")
            for row in rows:
                C.relative(row["path"])
                C.need(C.pin(archive.read(row["path"])) ==
                       {"bytes": row["bytes"], "sha256": row["sha256"]},
                       "original ZIP member SHA")
            result.update({"complete": True, "members": len(info),
                           "payload_files": len(rows), "all_CRC_and_hashes": True})
    except BaseException as exc:
        result["failure"] = {"type": type(exc).__name__, "message": str(exc)}
    return result


def main():
    global C, DEST
    capsule, C = bootstrap()
    C.limits(20, 25, 45, address_space=512 << 20)
    manifest_raw, _ = C.verify_capsule(capsule, sys.argv[2])
    actions = C.context()
    work = C.work_path(actions)
    DEST = work.parent / (work.name + "-artifact")
    DEST.mkdir(mode=0o700)
    original_zip = work / "native/CLOSED_RAW.zip"
    archive = {"present": False, "complete": False}
    # Preserve the original closed object first, before optional ancillary copies.
    if original_zip.exists():
        raw = copy_one(original_zip, "native/CLOSED_RAW.zip", 66 << 20)
        archive = check_original_zip(raw)
    if (work / "native/FINAL.json").exists():
        copy_one(work / "native/FINAL.json", "native/FINAL.json", 4 << 20)
    if archive["complete"]:
        # A late failure may be written after the archive was sealed.
        late = work / "native/raw/FAILURE.json"
        if late.exists():
            copy_one(late, "native/late_raw_FAILURE.json")
    else:
        copy_tree(work / "native/raw", "native/partial_raw")
    for name in ("PREPARATION_FAILURE.json", "CONTROLLER_FAILURE_R1.json"):
        if (work / name).exists():
            copy_one(work / name, name)
    for name in ("control", "probe", "saved_reader", "frozen"):
        copy_tree(work / name, name)
    copy_tree(capsule, "published_capsule")
    workflow = Path(os.environ["GITHUB_WORKSPACE"]) / C.WORKFLOW
    copy_one(workflow, "published_workflow.yml", 1 << 20)
    passed = (work / "control/IN_JOB_CLOSURE_R1.json").exists()
    errors = [name for name in FILES if "FAILURE" in name]
    if passed:
        closure = C.strict(C.read(work / "control/IN_JOB_CLOSURE_R1.json"))
        C.need(archive["complete"] and not errors and closure["actions"] == actions and
               closure["original_archive"] == archive["archive"] and
               closure["status"] == "passed_in_job", "in-job closure and full original custody")
    custody = {
        "schema": "fee-act.actions-artifact-custody.r1", "actions": actions,
        "source_manifest": C.pin(manifest_raw), "original_archive": archive,
        "in_job_closure_observed": passed, "retained_failure_paths": errors,
        "new_native_calls": 0, "new_reference_calls": 0, "new_samples": 0,
        "R0_unique_raw_was_lost_and_not_reconstructed": True,
        "external_acceptance_requires_original_job_success_attempt1_and_artifact_readback": True,
        "payload_files": len(FILES), "payload_bytes": TOTAL,
        "CPU_seconds": time.process_time(), "wall_seconds": time.monotonic() - START}
    custody_raw = C.encode(custody)
    complete_files = dict(FILES)
    complete_files["ARTIFACT_CUSTODY_R1.json"] = C.pin(custody_raw)
    outer_manifest = {"schema": "fee-act.actions-artifact-manifest.r1",
                      "actions": actions, "files": complete_files}
    manifest_raw = C.encode(outer_manifest)
    C.need(TOTAL + len(custody_raw) + len(manifest_raw) <= CAP and
           len(complete_files) + 1 <= 4096, "complete artifact including final metadata cap")
    FILES["ARTIFACT_CUSTODY_R1.json"] = C.write_new(DEST / "ARTIFACT_CUSTODY_R1.json", custody_raw)
    C.write_new(DEST / "ARTIFACT_MANIFEST_R1.json", manifest_raw, 4 << 20)
    for folder in sorted((p for p in DEST.rglob("*") if p.is_dir()), reverse=True):
        C.fsync_dir(folder)
    C.fsync_dir(DEST)
    C.need(time.monotonic() - START < 45, "custody final wall")
    print(C.encode({"status": "custody_complete", "payload_files": len(FILES),
                    "original_archive": archive,
                    "in_job_closure_observed": passed}).decode(), end="")


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        if C is not None and DEST is not None:
            try:
                C.save(DEST / "ARTIFACT_COLLECTION_FAILURE_R1.json",
                       {"type": type(exc).__name__, "message": str(exc),
                        "traceback": traceback.format_exc(), "copied_files": FILES,
                        "copied_bytes": TOTAL, "native_calls": 0})
            except BaseException:
                pass
        traceback.print_exc()
        raise SystemExit(1)
