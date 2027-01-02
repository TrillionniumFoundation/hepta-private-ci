"""Read-only original Actions artifact custody and authority acceptance.

No numerical candidate, official compiler, model, or native code is imported.
The already-run frozen in-job reader supplies full-buffer numerical checking;
this reader binds that exact saved result to actual GitHub terminal/artifact data.
"""
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import stat
import sys
import time
import traceback
import zipfile

OUT = None

START = time.monotonic()
CHECKS = 0
REPO = "TrillionniumFoundation/hepta-private-ci"
COMMIT = None
RUN = None
JOB = None
WORKFLOW = ".github/workflows/hepta-fee-act-native-actions-r3.yml"
MANIFEST = {"bytes": 6062, "sha256": "3adca1af6b20cd8408bd15a8ff1c0562e5f2aa92fadce77ff05e4d53ebbdb48f"}
WORKFLOW_PIN = {"bytes": 6691, "sha256": "8c60bd8760bbd39409a42dc01ffb8ad0c716006b3fa1d417b0b1367d0bb8a6fb"}
READER_PIN = {"bytes": 39305, "sha256": "799e4d9ec0cbb0327f3b51966141204bc412112d883db42090206a72dcfa7a5a"}


def need(value, message):
    global CHECKS
    CHECKS += 1
    if not value:
        raise ValueError(message)


def strict(raw):
    def pairs(rows):
        out = {}
        for k, v in rows:
            need(k not in out, "duplicate JSON key")
            out[k] = v
        return out
    def bad(value):
        raise ValueError("nonfinite JSON " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def bounded(path, cap):
    p = Path(path)
    before = p.lstat()
    identity = lambda st: (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
    need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap, "bounded ordinary input")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        need(identity(os.fstat(stream.fileno())) == identity(before), "original input descriptor")
        raw = stream.read(cap + 1)
        need(len(raw) == before.st_size and len(raw) <= cap and stream.read(1) == b"",
             "complete original input EOF")
        need(identity(os.fstat(stream.fileno())) == identity(before), "unchanged original descriptor")
    need(identity(p.lstat()) == identity(before), "unchanged original input path")
    return raw


def tool(path):
    raw = bounded(path, 8 << 20)
    obj = strict(raw)
    need(obj.get("isError") is not True, "successful original connector receipt")
    structured = obj["structuredContent"]
    if "content" in structured and type(structured["content"]) is str:
        return strict(structured["content"]), pin(raw)
    return structured, pin(raw)


def ordinary_zip(raw, cap, max_files):
    z = zipfile.ZipFile(io.BytesIO(raw))
    rows = z.infolist()
    names = [x.filename for x in rows]
    need(len(rows) <= max_files and len(names) == len(set(names)), "bounded unique ZIP members")
    need(sum(x.file_size for x in rows) <= cap, "expanded ZIP byte bound")
    for row in rows:
        name = row.filename.rstrip("/") if row.is_dir() else row.filename
        p = PurePosixPath(name)
        need(name and not p.is_absolute() and p.as_posix() == name and
             all(v not in ("", ".", "..") for v in p.parts) and
             "\\" not in name and "\x00" not in name and
             not row.flag_bits & 1 and
             stat.S_IFMT(row.external_attr >> 16) != stat.S_IFLNK, "safe original ZIP path")
    need(z.testzip() is None, "all original ZIP CRC")
    return z, [x.filename for x in rows if not x.is_dir()]


def same_actions(obj):
    need(obj["repository"] == REPO and obj["sha"] == COMMIT and
         obj["run_id"] == str(RUN) and obj["run_attempt"] == "1" and
         obj["ref"] == "refs/heads/main" and obj["event_name"] == "push" and
         obj["job"] == "native", "original action context")


def main():
    global COMMIT, RUN, JOB, OUT
    resource.setrlimit(resource.RLIMIT_CPU, (30, 35))
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.signal(signal.SIGXCPU, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGXCPU})
    signal.alarm(60)
    base = Path(sys.argv[1])
    binding_raw = bounded(base / "BINDING_R3.private.json", 1 << 20)
    need(pin(binding_raw)["sha256"] == sys.argv[3], "exact external reader binding")
    binding = strict(binding_raw)
    need(binding["schema"] == "fee-act.actions-r3.external-custody-binding.r0" and
         binding["manifest"] == MANIFEST and binding["workflow"] == WORKFLOW_PIN and
         binding["in_job_reader"] == READER_PIN and binding["run_attempt"] == 1,
         "one fixed R3 external review scope")
    COMMIT, RUN, JOB = binding["source_commit"], binding["run_id"], binding["job_id"]
    need(type(COMMIT) is str and len(COMMIT) == 40 and
         all(x in "0123456789abcdef" for x in COMMIT) and
         type(RUN) is type(JOB) is int and RUN > 0 and JOB > 0,
         "exact original source and operation identity types")
    need(pin(bounded(Path(__file__), 1 << 20)) == binding["external_reader_source"],
         "frozen external reader source")
    for name, expected in binding["authority_files"].items():
        need(name in {"RUN_TERMINAL_TOOL.private.json", "JOBS_TERMINAL_TOOL.private.json",
                      "ARTIFACT_METADATA_TOOL.private.json", "ARTIFACT_DOWNLOAD_TOOL.private.json"},
             "original authority file allowlist")
        need(pin(bounded(base / name, 8 << 20)) == expected, "original authority exact bytes")
    need(len(binding["authority_files"]) == 4, "complete original authority inputs")
    out = Path(sys.argv[2])
    out.mkdir(mode=0o700)
    OUT = out
    run, run_pin = tool(base / "RUN_TERMINAL_TOOL.private.json")
    jobs, jobs_pin = tool(base / "JOBS_TERMINAL_TOOL.private.json")
    artifacts, artifacts_pin = tool(base / "ARTIFACT_METADATA_TOOL.private.json")
    download, download_pin = tool(base / "ARTIFACT_DOWNLOAD_TOOL.private.json")
    need(run["id"] == RUN and run["head_sha"] == COMMIT and run["run_attempt"] == 1 and
         run["repository"]["full_name"] == REPO and run["event"] == "push" and
         run["path"] == WORKFLOW and run["status"] == "completed" and
         run["conclusion"] == "success", "authoritative original Actions run success")
    js = jobs["jobs"]
    need(len(js) == 1 and js[0]["id"] == JOB and js[0]["run_id"] == RUN and
         js[0]["name"] == "native" and js[0]["status"] == "completed" and
         js[0]["conclusion"] == "success", "original native job success")
    required = {
        "Record original Actions identity",
        "Checkout the exact reviewed capsule and workflow",
        "Checkout only fixed official compiler inputs",
        "Select the fixed interpreter version",
        "Freeze actual environment and exact single-run request",
        "Run one native service and independently read its saved outputs",
        "Preserve original complete or partial evidence",
        "Record status before immutable upload",
        "Upload immutable original evidence even after failure",
        "Require every original qualification and custody step"}
    steps = js[0]["steps"]
    need(type(steps) is list, "complete original job step summaries")
    for name in required:
        rows = [s for s in steps if s["name"] == name]
        need(len(rows) == 1 and rows[0]["status"] == "completed" and
             rows[0]["conclusion"] == "success", "required original step: " + name)
    name = f"fee-act-native-r3-{COMMIT}-{RUN}-1"
    rows = [a for a in artifacts["artifacts"] if a["name"] == name]
    need(len(rows) == 1, "one exact immutable artifact")
    meta = rows[0]
    need(meta["expired"] is False and meta["workflow_run"]["id"] == RUN and
         meta["workflow_run"]["head_sha"] == COMMIT and
         download["artifact_id"] == meta["id"], "original downloaded artifact identity")
    artifact_path = base / "ACTIONS_ARTIFACT_R3.original.zip"
    raw = bounded(artifact_path, 256 << 20)
    need(meta["size_in_bytes"] == len(raw) and
         meta["digest"] == "sha256:" + pin(raw)["sha256"], "API artifact digest and whole bytes")
    outer, names = ordinary_zip(raw, 196 << 20, 4200)
    prefix = f"hepta-fee-act-native-actions-r3-{RUN}-1-artifact/"
    bootstrap = f"hepta-fee-act-native-actions-r3-{RUN}-1-bootstrap/"
    need(all(n.startswith(prefix) or n.startswith(bootstrap) for n in names),
         "only two original uploaded roots")
    bootstrap_names = {n[len(bootstrap):] for n in names if n.startswith(bootstrap)}
    need(bootstrap_names == {"START.json", "STATUS_BEFORE_UPLOAD.json"}, "bootstrap closed files")
    beginning = strict(outer.read(bootstrap + "START.json"))
    need(beginning["repository"] == REPO and beginning["sha"] == COMMIT and
         beginning["run_id"] == str(RUN) and beginning["run_attempt"] == "1" and
         beginning["native_calls"] == 0 and beginning["event_name"] == "push", "original beginning")
    status = strict(outer.read(bootstrap + "STATUS_BEFORE_UPLOAD.json"))
    need(status["status_before_upload"] == "success" and status["sha"] == COMMIT and
         status["run_id"] == str(RUN) and status["run_attempt"] == "1" and
         status["requires_external_final_run_job_and_artifact_acceptance"] is True,
         "pre-upload marker is conditional")
    manifest_raw = outer.read(prefix + "ARTIFACT_MANIFEST_R3.json")
    manifest = strict(manifest_raw)
    same_actions(manifest["actions"])
    files = manifest["files"]
    actual = {n[len(prefix):] for n in names if n.startswith(prefix)}
    need(actual == set(files) | {"ARTIFACT_MANIFEST_R3.json"} and len(actual) <= 4096,
         "complete final artifact manifest namespace")
    need(sum(x["bytes"] for x in files.values()) + len(manifest_raw) <= 192 << 20,
         "complete final metadata included in outer custody cap")
    for n, expected in files.items():
        need(pin(outer.read(prefix + n)) == expected, "all artifact payload SHA")
    need(not any("FAILURE" in n for n in actual), "no actual preparation/control/custody failure")
    custody_raw = outer.read(prefix + "ARTIFACT_CUSTODY_R3.json")
    custody = strict(custody_raw)
    need(custody["payload_files"] + 2 == len(actual) and
         custody["payload_bytes"] + len(custody_raw) == sum(x["bytes"] for x in files.values()),
         "collector complete metadata file and byte accounting")
    same_actions(custody["actions"])
    need(custody["source_manifest"] == MANIFEST and
         custody["in_job_closure_observed"] is True and
         custody["retained_failure_paths"] == [] and
         custody["new_native_calls"] == custody["new_reference_calls"] == 0,
         "original collector success without new scientific calls")
    need(pin(outer.read(prefix + "published_workflow.yml")) == WORKFLOW_PIN and
         pin(outer.read(prefix + "published_capsule/CAPSULE_MANIFEST_R3.json")) == MANIFEST,
         "exact root-reviewed published workflow and capsule")
    source_manifest = strict(outer.read(prefix + "published_capsule/CAPSULE_MANIFEST_R3.json"))
    need(len(source_manifest["files"]) == 39, "fixed complete39-file source payload")
    need(pin(outer.read(prefix + "frozen/CAPSULE_MANIFEST_R3.json")) == MANIFEST,
         "frozen source manifest exact bytes")
    published_names = {n[len("published_capsule/"):] for n in actual if n.startswith("published_capsule/")}
    frozen_names = {n[len("frozen/"):] for n in actual if n.startswith("frozen/")}
    need(published_names == set(source_manifest["files"]) | {"CAPSULE_MANIFEST_R3.json"} and
         frozen_names == published_names | {"FROZEN_ENVIRONMENT_R0.private.json", "PROTOCOL_R0.private.json"},
         "complete source directories closed at both published and frozen locations")
    for n, p in source_manifest["files"].items():
        need(pin(outer.read(prefix + "published_capsule/" + n)) == p and
             pin(outer.read(prefix + "frozen/" + n)) == p, "published and frozen full source pin")
    need(pin(outer.read(prefix + "published_capsule/source/review_saved.py")) == READER_PIN,
         "the root-reviewed complete numerical reader")
    closure_raw = outer.read(prefix + "control/IN_JOB_CLOSURE_R3.json")
    closure = strict(closure_raw)
    same_actions(closure["actions"])
    final_raw = outer.read(prefix + "native/FINAL.json")
    final = strict(final_raw)
    review_raw = outer.read(prefix + "saved_reader/SAVED_REVIEW_RESULT_R3.json")
    review = strict(review_raw)
    same_actions(review["actions"])
    review_closed = strict(outer.read(prefix + "saved_reader/CLOSED.json"))
    reader_command = strict(outer.read(prefix + "control/commands/saved_reader.result.json"))
    reader_stdout = outer.read(prefix + "control/commands/saved_reader.stdout")
    reader_stderr = outer.read(prefix + "control/commands/saved_reader.stderr")
    need(reader_command["exit_code"] == 0 and reader_command["error"] is None and
         reader_stderr == b"" and strict(reader_stdout)["result"] == pin(review_raw),
         "original saved-reader process and complete streams")
    need(closure["status"] == "passed_in_job" and closure["source_manifest"] == MANIFEST and
         closure["original_final"] == pin(final_raw) and closure["reader_result"] == pin(review_raw) and
         review_closed["result"] == pin(review_raw) and review["status"] == "passed" and
         review["all_8633_full_buffers_and_redzones_checked"] is True,
         "all original in-job saved-review layers")
    expected_counts = {"entered": 8633, "completed": 8633, "success": 8591,
                       "core_refusal": 39, "abi_extent": 2,
                       "abi_alias": 1, "uncertain": 0, "unexpected": 0}
    need(final["status"] == "passed" and final["actual_native_calls"] ==
         review["original_native_calls"] == closure["original_native_calls"] == expected_counts,
         "complete actual fixed-panel counts")
    inner_raw = outer.read(prefix + "native/CLOSED_RAW.zip")
    need(pin(inner_raw) == final["archive"]["archive"] == closure["original_archive"] ==
         review["original_archive"] == custody["original_archive"]["archive"],
         "one exact original native archive across all layers")
    need(len(inner_raw) <= 66 << 20, "original native serialized ZIP byte cap")
    inner, inner_names = ordinary_zip(inner_raw, 65 << 20, 512)
    need(not any(i.is_dir() for i in inner.infolist()), "original native ZIP contains only files")
    native_manifest = strict(inner.read("ARCHIVE_MANIFEST.json"))["files"]
    need([r["path"] for r in native_manifest] + ["ARCHIVE_MANIFEST.json"] == inner_names,
         "exact original native manifest order")
    need(sum(r["bytes"] for r in native_manifest) <= 64 << 20 and
         all(i.compress_type == zipfile.ZIP_STORED for i in inner.infolist()),
         "unchanged original raw and ZIP storage caps")
    for row in native_manifest:
        need(pin(inner.read(row["path"])) == {"bytes": row["bytes"], "sha256": row["sha256"]},
             "all original native payload hashes")
    need(not any(PurePosixPath(n).name == "FAILURE.json" for n in inner_names),
         "no late or archived native failure")
    for name, expected in binding["authority_files"].items():
        need(pin(bounded(base / name, 8 << 20)) == expected, "authority inputs unchanged after review")
    need(pin(bounded(Path(__file__), 1 << 20)) == binding["external_reader_source"], "reader source unchanged")
    need(not any(n == "hepta" or n.startswith("hepta.") for n in sys.modules), "no official imports")
    result = {
        "schema": "fee-act.actions-external-original-artifact-review.r3", "status": "passed",
        "repository": REPO, "commit": COMMIT, "run_id": RUN, "job_id": JOB, "run_attempt": 1,
        "artifact_id": meta["id"], "artifact": pin(raw), "artifact_manifest": pin(manifest_raw),
        "native_archive": pin(inner_raw), "native_archive_members": len(inner_names),
        "FINAL": pin(final_raw), "original_saved_reader": pin(review_raw),
        "native_calls_original": expected_counts, "checks": CHECKS,
        "external_binding": pin(binding_raw), "external_reader_source": binding["external_reader_source"],
        "authority_input_pins": {"run": run_pin, "jobs": jobs_pin, "artifacts": artifacts_pin,
                                 "download": download_pin},
        "new_native_calls": 0, "new_compiler_calls": 0, "new_reference_calls": 0,
        "new_samples": 0, "new_fits": 0, "owner_calls": 0,
        "R0_raw_custody_lost_remains_not_accepted": True,
        "original_Actions_R1_and_R2_remain_failed": True,
        "reader_scope": "Original Actions terminal and immutable artifact/full saved hash acceptance; original in-job exact source reader supplies all8633 numerical full-buffer comparisons. No independent numerical algorithm re-execution.",
        "wall_seconds": time.monotonic() - START, "CPU_seconds": time.process_time()}
    payload = (json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    with (out / "EXTERNAL_REVIEW_RESULT_R3.private.json").open("xb") as f:
        f.write(payload); f.flush(); os.fsync(f.fileno())
    closed = (json.dumps({"schema":"fee-act.actions-external-closed.r3","result":pin(payload),"new_native_calls":0},sort_keys=True,separators=(",",":"))+"\n").encode()
    with (out / "CLOSED.json").open("xb") as f:
        f.write(closed); f.flush(); os.fsync(f.fileno())
    fd = os.open(out, os.O_RDONLY | os.O_DIRECTORY)
    os.fsync(fd); os.close(fd)
    need(time.monotonic() - START < 60, "external custody read wall")
    print(json.dumps({"status": "passed", "result": pin(payload), "checks": CHECKS,
                      "new_native_calls": 0}, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        if OUT is not None:
            try:
                raw = (json.dumps({"schema":"fee-act.actions-external-failure.r3",
                    "type":type(exc).__name__,"message":str(exc),
                    "traceback":traceback.format_exc(),"checks_before_failure":CHECKS,
                    "new_native_calls":0,"new_compiler_calls":0},sort_keys=True)+"\n").encode()
                with (OUT/"FAILURE.json").open("xb") as stream:
                    stream.write(raw);stream.flush();os.fsync(stream.fileno())
            except BaseException:
                pass
        traceback.print_exc()
        raise SystemExit(1)
