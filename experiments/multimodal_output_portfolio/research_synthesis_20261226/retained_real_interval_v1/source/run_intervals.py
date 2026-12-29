"""Bounded stdlib-only qualification OR retained-law interval run, never both."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import shutil
import stat
import sys
import traceback
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from exact_core import Refused
from interval_audit import Audit, encoded, plain, write_new
from retained_input import INPUT_SHA, INPUT_BYTES, read_original, project
from interval_tree import evaluate_all
from qualify_intervals import run as qualify, NAMES

PYTHON_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
BYTES_CAP = 96 << 20


def require(ok, message):
    if not ok:
        raise Refused(message)


def stable(path, limit):
    path = Path(path)
    require(path.is_absolute() and not path.is_symlink(), "Absolute regular file")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= limit,
                "Bounded single-link original")
        raw = b""
        while len(raw) <= limit:
            part = os.read(fd, min(1 << 20, limit + 1 - len(raw)))
            if not part:
                break
            raw += part
        after = os.fstat(fd)
    finally:
        os.close(fd)
    token = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(token(before) == token(after) and len(raw) == before.st_size, "Unchanged complete original")
    return raw


def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def load(raw):
    def bad(x):
        raise Refused("Nonfinite JSON constant " + x)
    return json.loads(raw, parse_constant=bad)


def unwrap(raw):
    value = load(raw)
    if type(value) is dict and "content" in value:
        require(value.get("isError") is not True, "Successful original normal response")
        rows = [x["text"] for x in value["content"] if x.get("type") == "text"]
        require(len(rows) == 1, "One complete original normal response")
        value = load(rows[0])
    return value


def source_bytes(expected):
    raw = stable(HERE / "SOURCE_MANIFEST.json", 65536)
    require(sha256(raw).hexdigest() == expected, "Frozen source manifest")
    manifest = load(raw)
    result = {"SOURCE_MANIFEST.json": raw}
    for row in manifest["members"]:
        name = row["path"]
        require(type(name) is str and "/" not in name and name not in (".", ".."), "Flat bounded source closure")
        body = stable(HERE / name, 256 << 10)
        require(identity(body) == {k: row[k] for k in ("bytes", "sha256")}, "Actual source bytes: " + name)
        result[name] = body
    require({p.name for p in HERE.iterdir()} == set(result), "No undeclared source member")
    return result


def qualification_gate(binding, source_sha, out):
    require(type(binding) is dict and binding.get("accepted_by_root") is True
            and binding.get("source_manifest_sha256") == source_sha, "Actual same-source qualification authority")
    originals = {}
    for key in ("result", "process", "receipt", "manifest", "normal_status", "normal_logs"):
        pin = binding[key]
        raw = stable(pin["path"], BYTES_CAP)
        require(identity(raw) == {k: pin[k] for k in ("bytes", "sha256")}, "Qualification original " + key)
        write_new(out / ("QUALIFICATION_" + key + ".original.json"), raw)
        originals[key] = load(raw)
    status = unwrap(stable(binding["normal_status"]["path"], 1 << 20))
    logs = unwrap(stable(binding["normal_logs"]["path"], 1 << 20))
    job = binding["normal_job_id"]
    require(status.get("job_id") == logs.get("job_id") == job
            and status.get("state") == "succeeded" and type(status.get("exit_code")) is int
            and status["exit_code"] == 0 and status.get("output_complete") is True
            and status.get("output_durable") is True and status.get("terminal_publication_confirmed") is True
            and status.get("timed_out") is False and status.get("cancelled") is False,
            "Actual complete/durable normal qualification terminal")
    for stream in ("stdout", "stderr"):
        row = logs[stream]
        body = bytes.fromhex(row["bytes_hex"])
        require(row["offset"] == 0 and row["eof"] is True and row["next_offset"] == row["size"] == len(body)
                and body.decode("utf-8") == row["text"] and status["log_bytes"][stream] == {"seen": len(body), "stored": len(body)}
                and status["log_synced"][stream] is True and status["log_truncated"][stream] is False
                and status["log_errors"][stream] is None, "Complete original qualification stream")
    result, process, receipt = (originals[k] for k in ("result", "process", "receipt"))
    require(result.get("schema") == "ndu.saved-reference.rational-qualification.v1"
            and result.get("passed") is True and result.get("case_names") == list(NAMES)
            and result.get("case_count") == 18 and result.get("expected_refusal_count") == 6
            and result.get("logical_requests") == 75 and result.get("actual_returns") == 71
            and result.get("read_saved_RESULT") is False and result.get("native_model_tree_targets") == 0,
            "All eighteen actual pure cases, no retrospective skipped qualification")
    require(process.get("passed") is True and process.get("role") == "qualify"
            and process.get("error") is None and process.get("close") is not None
            and process.get("finalization_errors") == []
            and process.get("source_manifest_sha256") == source_sha
            and receipt.get("passed") is True and receipt.get("finalization_errors") == []
            and receipt.get("process") == process, "Actual close, source-after and archive success")
    manifest = originals["manifest"]
    root = Path(binding["result"]["path"]).parent
    require(Path(binding["process"]["path"]) == root / "PROCESS.json"
            and Path(binding["manifest"]["path"]) == root / "FILE_MANIFEST.json", "One complete qualification root")
    expected = manifest["files"]
    require(manifest.get("inventory_errors") == [] and len(expected) <= 256, "Complete qualification inventory")
    for name, pin in expected.items():
        require(".." not in Path(name).parts and not Path(name).is_absolute(), "Relative qualification member")
        require(identity(stable(root/name, BYTES_CAP)) == pin, "Actual qualification member " + name)
    require({p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
            == set(expected) | {"FILE_MANIFEST.json"}, "Exact original qualification membership")
    archive = receipt["archive"]
    require(archive.get("full_SHA_CRC_EOF") is True, "Actually complete qualification archive")
    raw = stable(archive["path"], BYTES_CAP)
    require(identity(raw) == {k: archive[k] for k in ("bytes", "sha256")}, "Complete qualification archive identity")
    all_members = dict(expected)
    all_members["FILE_MANIFEST.json"] = {k: binding["manifest"][k] for k in ("bytes", "sha256")}
    with zipfile.ZipFile(archive["path"]) as z:
        require(len(z.infolist()) == len(all_members) and set(z.namelist()) == set(all_members), "Exact qualification archive membership")
        require(sum(x.file_size for x in z.infolist()) <= BYTES_CAP and
                all(x.file_size == all_members[x.filename]["bytes"] and
                    x.compress_type == zipfile.ZIP_STORED and not (x.flag_bits & 1)
                    for x in z.infolist()), "Bounded uncompressed qualification archive")
        for name, pin in all_members.items():
            require(identity(z.read(name)) == pin, "Qualification member SHA/CRC/EOF")
    return {"passed": True, "normal_job_id": job, "source_manifest_sha256": source_sha,
            "evidence": binding, "qualification_replayed": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--role", choices=("qualify", "diagnose"), required=True)
    for name in ("source-manifest", "commit", "publication", "output"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--input")
    args = parser.parse_args()
    require(len(args.commit) == 40 and all(c in "0123456789abcdef" for c in args.commit),
            "Actual immutable commit; publication placeholders are refused")
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
            "Explicit isolated stdlib-only no-bytecode interpreter")
    sources = source_bytes(args.source_manifest)
    plan = load(sources["PROTOCOL.json"])
    pubraw = stable(args.publication, 1 << 20)
    pub = load(pubraw)
    require(pub.get("schema") == "ndu.saved-reference.rational-publication.v1"
            and pub.get("commit") == args.commit and pub.get("source_manifest_sha256") == args.source_manifest
            and pub.get("source_full_readback_passed") is True and pub.get("authorize_role") == args.role
            and pub.get("output") == args.output and not pub.get("source_only", False), "Actual role-specific root publication")
    require((args.input is None) == (args.role == "qualify"), "Qualification cannot read a saved result")
    require(identity(stable(Path(sys.executable).resolve(), 32 << 20))["sha256"] == PYTHON_SHA,
            "Frozen stdlib interpreter identity; no environment substitution")
    out = Path(args.output)
    require(out.is_absolute() and out.parent.is_dir() and not out.exists(), "New independent output")
    require(shutil.disk_usage(out.parent).free >= 192 << 20, "Fixed preservation headroom")
    affinity = sorted(os.sched_getaffinity(0)); require(bool(affinity), "Available CPU")
    os.sched_setaffinity(0, {affinity[0]})
    if os.getpriority(os.PRIO_PROCESS, 0) < 15:
        os.nice(15-os.getpriority(os.PRIO_PROCESS,0))
    seconds = plan["qualification_seconds" if args.role == "qualify" else "diagnostic_seconds"]
    for kind, limit in ((resource.RLIMIT_CPU, (seconds, seconds+5)),
                        (resource.RLIMIT_AS, (512 << 20,)*2),
                        (resource.RLIMIT_FSIZE, (BYTES_CAP,)*2),
                        (resource.RLIMIT_NOFILE, (64,64)), (resource.RLIMIT_CORE,(0,0))):
        resource.setrlimit(kind,limit)
    os.umask(0o077)
    audit = Audit(out, seconds)
    result = primary = close = None
    errors = []
    def save(name, value):
        return write_new(out/name, encoded(value))
    try:
        write_new(out/"PUBLICATION.original.json", pubraw)
        (out/"source").mkdir()
        for name, raw in sources.items():
            write_new(out/"source"/name, raw)
        save("REQUEST.json", {"argv": sys.argv, "role": args.role,
            "normal_job": os.environ.get("HEPTA_RUNTIME_JOB_ID"),
            "source_manifest_sha256": args.source_manifest, "commit": args.commit,
            "seconds": seconds, "affinity": sorted(os.sched_getaffinity(0)),
            "python_sha256": PYTHON_SHA, "new_native_model_tree_targets": 0})
        if args.role == "qualify":
            result = qualify(audit)
        else:
            qualification_gate(pub["actual_qualification"], args.source_manifest, out)
            require(pub.get("original_reference_result_fully_verified_by_root") is True,
                    "Actual reference result authority")
            original = read_original(args.input)
            write_new(out/"INPUT_RESULT.original.json", original)
            tables = audit.call("input_admission", {"path": args.input, "bytes": INPUT_BYTES,
                "sha256": INPUT_SHA}, lambda: project(original))
            result = evaluate_all(tables, audit)
        save("RESULT.json", result)
    except BaseException as error:
        primary = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
        try:
            save("FAILURE.json", primary)
        except BaseException as secondary:
            errors.append({"stage":"failure_record","error":repr(secondary)})
    finally:
        try:
            close = audit.close()
        except BaseException as error:
            errors.append({"stage":"journal_close","error":repr(error)})
        try:
            after = source_bytes(args.source_manifest)
            require(after == sources, "All source bytes unchanged after work")
            save("SOURCE_AFTER.json", {"passed": True, "files": {n:identity(r) for n,r in after.items()}})
        except BaseException as error:
            errors.append({"stage":"source_after","error":repr(error)})
        process = {"passed": primary is None and not errors and result is not None,
            "role":args.role,"source_manifest_sha256":args.source_manifest,
            "commit":args.commit,"error":primary,"finalization_errors":list(errors),
            "counts":audit.counts(),"close":close,"automatic_retry":False,
            "source_qualification_is_not_whole_IEEE_or_hard_quality_proof":True}
        try:
            save("PROCESS.json", process)
        except BaseException as error:
            errors.append({"stage":"process_record","error":repr(error)})
        archive = None
        try:
            files = {}
            for path in sorted(out.rglob("*")):
                require(not path.is_symlink(), "No output symlink")
                if path.is_file():
                    files[path.relative_to(out).as_posix()] = identity(stable(path,BYTES_CAP))
            require(sum(x["bytes"] for x in files.values()) < BYTES_CAP-(1<<20), "Archive byte reserve")
            mf = save("FILE_MANIFEST.json", {"files":files,"inventory_errors":[]})
            files["FILE_MANIFEST.json"] = {k:mf[k] for k in ("bytes","sha256")}
            target = out.parent/(out.name+".original.zip")
            with zipfile.ZipFile(target,"x",compression=zipfile.ZIP_STORED) as z:
                for name in sorted(files):
                    z.write(out/name,name)
            with target.open("rb") as handle:
                os.fsync(handle.fileno())
            body = stable(target,BYTES_CAP)
            with zipfile.ZipFile(target) as z:
                require(len(z.infolist()) == len(files) and set(z.namelist()) == set(files), "Full archive membership")
                for name,pin in files.items():
                    require(identity(z.read(name)) == pin, "Full archive member SHA/CRC/EOF")
            archive = {"path":str(target),**identity(body),"members":len(files),"full_SHA_CRC_EOF":True}
        except BaseException as error:
            errors.append({"stage":"archive","error":repr(error)})
        receipt = {"passed":primary is None and not errors and result is not None,
            "process":process,"archive":archive,"finalization_errors":errors}
        try:
            write_new(out.parent/(out.name+".RECEIPT.json"),encoded(receipt))
        except BaseException as error:
            errors.append({"stage":"receipt","error":repr(error)})
        print(json.dumps({"passed":receipt["passed"] and not errors,"output":str(out),"archive":archive,
                          "errors":errors},sort_keys=True),flush=True)
    return 0 if receipt["passed"] and not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
