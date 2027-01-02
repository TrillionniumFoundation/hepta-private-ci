"""Preserve complete or partial original evidence; never executes a candidate."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

START = time.monotonic()
C = None
DEST = None
FILES = {}
TOTAL = 0
CAP = 192 << 20


def bootstrap():
    capsule = Path(sys.argv[1]).resolve()
    raw = (capsule / "CONTROL_MANIFEST_R1.json").read_bytes()
    if len(raw) > 1 << 20 or hashlib.sha256(raw).hexdigest() != sys.argv[2]:
        raise ValueError("reviewed control manifest")
    manifest = json.loads(raw)
    helper = (capsule / "ci/ci_common.py").read_bytes()
    wanted = manifest["files"]["ci/ci_common.py"]
    if len(helper) != wanted["bytes"] or hashlib.sha256(helper).hexdigest() != wanted["sha256"]:
        raise ValueError("collector helper before import")
    sys.path.insert(0, str(capsule / "ci"))
    import ci_common
    return capsule, ci_common


def copy_one(source, name):
    global TOTAL
    C.relative(name)
    C.need(name not in FILES and len(FILES) < 4096, "unique bounded custody members")
    raw = C.read(source, 66 << 20)
    C.need(TOTAL + len(raw) <= CAP, "total original custody cap")
    FILES[name] = C.write_new(DEST / name, raw, 66 << 20)
    C.need(C.pin(C.read(DEST / name, 66 << 20)) == FILES[name], "complete custody readback")
    TOTAL += len(raw)


def copy_tree(source, prefix):
    if not source.exists():
        return
    names, unused = C.namespace(source)
    C.need(len(names) <= 3000, "bounded partial source namespace")
    for name in sorted(names):
        copy_one(source / name, prefix + "/" + name)


def main():
    global C, DEST
    capsule, C = bootstrap()
    C.limits(30, 35, 60, address_space=512 << 20)
    manifest_raw, unused = C.verify_capsule(capsule, sys.argv[2])
    actions = C.context()
    work = C.work_path(actions)
    DEST = work.parent / (work.name + "-artifact")
    DEST.mkdir(mode=0o700)
    # Original archives first. Partial raw files remain available after failure.
    stages = work / "stages"
    if stages.exists():
        for stage in ("reference", "compile", "native"):
            path = stages / stage
            if not path.exists():
                continue
            for name in ("STAGE_RAW.zip", "CLOSED.json", "FAILURE.json", "COUNTS_AT_FAILURE.json"):
                if (path / name).exists():
                    copy_one(path / name, "stages/" + stage + "/" + name)
            if not (path / "CLOSED.json").exists():
                copy_tree(path / "raw", "stages/" + stage + "/partial_raw")
    for name in ("PREPARATION_FAILURE.json", "CONTROLLER_FAILURE.json"):
        if (work / name).exists():
            copy_one(work / name, name)
    for name in ("control", "services", "probe", "saved_reader", "frozen", "official_compiler",
                 "reference_input"):
        copy_tree(work / name, name)
    copy_tree(capsule, "published_capsule")
    copy_one(Path(os.environ["GITHUB_WORKSPACE"]) / C.WORKFLOWS[actions["phase"]],
             "published_workflow.yml")
    closure_path = work / "control/IN_JOB_CLOSURE.json"
    passed = closure_path.exists()
    failures = [p for p in FILES if "FAILURE" in p]
    if passed:
        closure = C.strict(C.read(closure_path))
        C.need(closure["actions"] == actions and closure["status"] == "passed_in_job" and
               not failures, "complete original in-job closure with no late failure")
        required = ("reference",) if actions["phase"] == "reference" else ("compile", "native")
        C.need(all("stages/" + s + "/STAGE_RAW.zip" in FILES and
                   "stages/" + s + "/CLOSED.json" in FILES for s in required),
               "all actual original stage archives retained")
    result = {"schema": "hepta.prior-migration.artifact-custody.r1",
              "actions": actions, "source_manifest": C.pin(manifest_raw),
              "in_job_closure_observed": passed, "retained_failure_paths": failures,
              "payload_files": len(FILES), "payload_bytes": TOTAL, "new_native_calls": 0,
              "requires_external_job_and_artifact_API_identity_readback": True}
    raw = C.encode(result)
    C.need(TOTAL + len(raw) <= CAP, "complete metadata capacity")
    FILES["ARTIFACT_CUSTODY.json"] = C.write_new(DEST / "ARTIFACT_CUSTODY.json", raw)
    index = C.encode({"schema": "hepta.prior-migration.artifact-manifest.r1",
                      "actions": actions, "files": FILES})
    C.need(TOTAL + len(raw) + len(index) <= CAP, "final exact artifact capacity")
    C.write_new(DEST / "ARTIFACT_MANIFEST.json", index, 4 << 20)
    for folder in sorted((p for p in DEST.rglob("*") if p.is_dir()), reverse=True):
        C.fsync_dir(folder)
    C.fsync_dir(DEST)
    C.need(time.monotonic() - START < 60, "custody wall including fsync")
    print(C.encode({"status": "custody_complete", "in_job_closure_observed": passed,
                    "files": len(FILES), "failures": failures}).decode(), end="", flush=True)
    C.need(time.monotonic() - START < 60, "custody wall after stdout")


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        if C is not None and DEST is not None:
            try:
                C.save(DEST / "ARTIFACT_COLLECTION_FAILURE.json", {
                    "type": type(error).__name__, "message": str(error),
                    "traceback": traceback.format_exc(), "retained": FILES, "bytes": TOTAL})
            except BaseException:
                pass
        traceback.print_exc()
        raise SystemExit(1)
