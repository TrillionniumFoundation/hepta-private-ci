"""Root-authorized, single HEAD role. No GET, model import, install, or retry."""
import argparse
import os
from pathlib import Path
import platform
import re
import resource
import shutil
import signal
import sys
import time
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from origin_io import (ContractError, canonical, digest, encoded, error_projection,
                       exclusive, file_identity, parse, require, stable,
                       sync_directory, write_all)

class Run:
    def __init__(self, args):
        self.args = args
        self.started = time.monotonic()
        self.root = None
        self.fd = None
        self.sequence = 0
        self.journal_bytes = 0
        self.written_bytes = 0
        self.private_sequence = 0
        self.errors = []
        self.job = os.environ.get("HEPTA_RUNTIME_JOB_ID")
        self.counts = {"opener_calls_started": 0, "opener_normal_returns": 0,
                      "request_intents": 0, "responses_observed": 0,
                      "responses_retained": 0, "redirects_authorized": 0,
                      "GET_requests": 0, "automatic_retries": 0}
        self.plan = None
        self.source = None
        self.original_source = {}
        self.auth = None
        self.termination_requested = False

    def put_raw(self, name, raw):
        path = self.root / name
        require(not Path(name).is_absolute() and ".." not in Path(name).parts,
                "relative retained name")
        identity = exclusive(path, raw)
        self.written_bytes += len(raw)
        return {"path": name, **identity}

    def put(self, name, value):
        return self.put_raw(name, encoded(value))

    def private(self, label, raw):
        require(re.fullmatch("[a-z_]+", label) is not None, "private record label")
        self.private_sequence += 1
        name = "private/%06d_%s.original" % (self.private_sequence, label)
        # No deadline check precedes preservation of an already-returned object.
        return self.put_raw(name, raw)

    def event(self, tag, data):
        self.sequence += 1
        raw = (encoded({"sequence": self.sequence,
                        "elapsed_seconds": time.monotonic() - self.started,
                        "tag": tag, "data": data}).decode("utf8"))
        # Compact one-line JSON preserves a lossless, separately hashed sequence.
        import json
        line = (json.dumps(parse(raw), sort_keys=True, ensure_ascii=False,
                           allow_nan=False, separators=(",", ":")) + "\n").encode("utf8")
        require(len(line) <= 1048576, "bounded public event")
        offset = self.journal_bytes
        write_all(self.fd, line)
        os.fsync(self.fd)
        require(os.pread(self.fd, len(line), offset) == line, "journal append readback")
        self.journal_bytes += len(line)

    def remaining(self):
        self.gate()
        return self.deadline - time.monotonic()

    def gate(self):
        require(not self.termination_requested, "normal termination requested")
        require(time.monotonic() < self.deadline, "HEAD admission deadline")
        require(os.environ.get("HEPTA_RUNTIME_JOB_ID") == self.job,
                "inherited normal job identity unchanged")
        require(self.written_bytes + self.journal_bytes <=
                self.plan["resources"]["output_cap_bytes"], "retained output capacity")

    def source_check(self):
        for name, raw in self.original_source.items():
            require(stable(self.source / name, 1048576) == raw,
                    "complete frozen source unchanged")

    def setup(self):
        source = canonical(self.args.source)
        require(source == Path(__file__).resolve().parent, "actual entry source directory")
        manifest_raw = stable(source / "SOURCE_MANIFEST.json", 1048576)
        require(digest(manifest_raw) == self.args.source_manifest, "source manifest identity")
        manifest = parse(manifest_raw)
        require(manifest["schema"] == "hepta.model-official-head.source.v1",
                "source manifest schema")
        originals = {"SOURCE_MANIFEST.json": manifest_raw}
        for row in manifest["members"]:
            name = row["path"]
            require(type(name) is str and re.fullmatch("[A-Za-z0-9_.-]+", name) is not None
                    and name not in originals, "unique flat source member")
            raw = stable(source / name, 1048576)
            require(len(raw) == row["bytes"] and digest(raw) == row["sha256"],
                    "source member identity")
            originals[name] = raw
        require(set(p.name for p in source.iterdir()) == set(originals),
                "complete flat source closure")
        self.source, self.original_source = source, originals
        self.plan = parse(originals["PLAN_FIXED.json"])
        p = self.plan
        require(str(source) == p["source_root"] and p["role"] == "official_head",
                "fixed source and role")
        root = canonical(p["output"])
        require(root.parent == canonical(p["workspace"]) and root.parent.is_dir(),
                "known owned workspace")
        root.mkdir(mode=0o700, exist_ok=False)
        sync_directory(root.parent)
        self.root = root
        self.fd = os.open(str(root / "JOURNAL.jsonl"),
                          os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600)
        for name, raw in originals.items():
            self.put_raw("source/" + name, raw)
        authorization = canonical(self.args.authorization)
        require(str(authorization) == p["authorization"], "fixed root authorization path")
        auth_raw = stable(authorization, 65536)
        self.put_raw("AUTHORIZATION.original.json", auth_raw)
        auth = parse(auth_raw)
        require(auth["schema"] == "hepta.model-official-head.authorization.v1",
                "actual authorization schema")
        require(auth["actual_source_commit"] == self.args.commit
                and re.fullmatch("[0-9a-f]{40}", self.args.commit) is not None,
                "actual published source commit")
        require(auth["source_manifest_sha256"] == self.args.source_manifest
                and auth["host"] == p["host"] and auth["role"] == p["role"]
                and auth["output"] == p["output"], "actual role authority binding")
        require(auth["all_source_bytes_verified"] is True
                and auth["execution_authorized"] is True,
                "root source review and execution authority")
        require(not auth.get("source_only_template", False)
                and not auth.get("do_not_launch_before_root_publication", False),
                "authorization is not a template")
        self.auth = auth
        require(type(self.job) is str and bool(self.job), "normal inherited job identity")
        unexpected = sorted(k for k in os.environ
                            if k.startswith("HEPTA_") and k != "HEPTA_RUNTIME_JOB_ID")
        require(not unexpected, "no other HEPTA environment keys")
        require(platform.python_version() == p["python_version"],
                "fixed actual Python version")
        require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
                "isolated no-site bytecode-disabled entry")
        base = file_identity(p["base_python"], 16777216)
        require(base == {"bytes": p["base_python_bytes"],
                         "sha256": p["base_python_sha256"]}, "fixed Python bytes")
        require(str(canonical(sys.executable)) == p["base_python"], "fixed interpreter path")
        limits = p["resources"]
        require(shutil.disk_usage(root).free >= limits["free_bytes"], "free-space admission")
        available = sorted(os.sched_getaffinity(0))
        require(bool(available), "available CPU affinity")
        os.sched_setaffinity(0, {available[0]})
        actual_affinity = sorted(os.sched_getaffinity(0))
        require(actual_affinity == [available[0]], "single CPU affinity readback")
        requested = {"RLIMIT_AS": (limits["memory_bytes"], limits["memory_bytes"]),
                     "RLIMIT_CPU": (limits["cpu_seconds"], limits["cpu_seconds"]),
                     "RLIMIT_FSIZE": (limits["file_size_bytes"], limits["file_size_bytes"]),
                     "RLIMIT_NOFILE": (limits["open_files"], limits["open_files"]),
                     "RLIMIT_CORE": (0, 0)}
        actual = {}
        for name, wanted in requested.items():
            resource.setrlimit(getattr(resource, name), wanted)
            got = resource.getrlimit(getattr(resource, name))
            require(got == wanted, "actual resource-limit readback")
            actual[name] = list(got)
        self.deadline = self.started + limits["work_seconds"]
        def stop(signum, frame):
            self.termination_requested = True
            raise ContractError("normal termination requested")
        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGINT, stop)
        self.put("ADMISSION.json", {
            "schema": "hepta.model-official-head.admission.v1",
            "role": p["role"], "host_declared": p["host"],
            "normal_operator_is_host_authority": True,
            "actual_source_commit": self.args.commit,
            "source_manifest_sha256": self.args.source_manifest,
            "job_before": self.job, "python": platform.python_version(),
            "python_original": base, "HEPTA_variable_names": ["HEPTA_RUNTIME_JOB_ID"],
            "requested_limits": {k: list(v) for k, v in requested.items()},
            "actual_limits": actual, "actual_affinity": actual_affinity,
            "work_seconds": limits["work_seconds"],
            "old_prefix_opened": False, "model_imports": 0, "science_calls": 0
        })
        self.event("ADMITTED", {"role": p["role"], "job": self.job})
        self.gate()

    def note_error(self, phase, error):
        row = {"phase": phase, "error": error_projection(error)}
        self.errors.append(row)
        try:
            sys.stderr.write(encoded(row).decode("utf8"))
            sys.stderr.flush()
        except BaseException:
            pass

    def finish(self, wanted_pass, primary_error):
        archive_identity = None
        members = None
        if self.root is None:
            return False
        try:
            if self.fd is not None:
                self.event("ROLE_FINISHED", {
                    "success_requested": wanted_pass, "counts": dict(self.counts),
                    "job_before": self.job,
                    "job_after": os.environ.get("HEPTA_RUNTIME_JOB_ID"),
                    "error": primary_error
                })
        except BaseException as exc:
            self.note_error("journal_final_event", exc)
        if self.fd is not None:
            fd, self.fd = self.fd, None
            try:
                os.fsync(fd)
            except BaseException as exc:
                self.note_error("journal_fsync", exc)
            try:
                os.close(fd)
            except BaseException as exc:
                self.note_error("journal_close", exc)
        try:
            journal = stable(self.root / "JOURNAL.jsonl", 16777216)
            rows = [parse(line) for line in journal.splitlines()]
            require(len(rows) == self.sequence
                    and [r["sequence"] for r in rows] == list(range(1, len(rows) + 1)),
                    "complete journal sequence")
            self.put("JOURNAL_CLOSE.json", {
                "bytes": len(journal), "sha256": digest(journal), "events": len(rows),
                "last_tag": rows[-1]["tag"] if rows else None
            })
        except BaseException as exc:
            self.note_error("journal_complete_readback", exc)
        try:
            self.source_check()
        except BaseException as exc:
            self.note_error("source_revalidation", exc)
        try:
            require(os.environ.get("HEPTA_RUNTIME_JOB_ID") == self.job,
                    "final normal job unchanged")
        except BaseException as exc:
            self.note_error("job_revalidation", exc)
        try:
            used = resource.getrusage(resource.RUSAGE_SELF)
            self.put("PROCESS.json", {
                "schema": "hepta.model-official-head.process.v1",
                "status": "PASSED" if wanted_pass and not self.errors else "FAILED",
                "error": primary_error, "finalization_errors": list(self.errors),
                "wall_seconds": time.monotonic() - self.started,
                "user_cpu_seconds": used.ru_utime, "system_cpu_seconds": used.ru_stime,
                "max_rss_kib": used.ru_maxrss,
                "counts": dict(self.counts), "job_before": self.job,
                "job_after": os.environ.get("HEPTA_RUNTIME_JOB_ID"),
                "model_imports": 0, "science_calls": 0, "GET_requests": 0
            })
        except BaseException as exc:
            self.note_error("process_record", exc)
        try:
            members = {}
            for path in sorted(self.root.rglob("*")):
                require(not path.is_symlink(), "no retained symlink")
                if path.is_dir():
                    continue
                name = path.relative_to(self.root).as_posix()
                members[name] = {**file_identity(path, 67108864),
                                 "private": name.startswith("private/")}
            self.put("CONTROL_MANIFEST.json", {
                "schema": "hepta.model-official-head.controls.v1",
                "members": members, "finalization_errors": list(self.errors),
                "private_HTTP_originals_remain_on_host": True,
                "public_archive_excludes_private_payloads": True
            })
        except BaseException as exc:
            self.note_error("control_manifest", exc)
        # Archive preservation is attempted independently even if a prior seal failed.
        try:
            temporary = self.root / "PUBLIC_CONTROL_ARCHIVE.partial.zip"
            final = self.root / "PUBLIC_CONTROL_ARCHIVE.original.zip"
            names = []
            for path in sorted(self.root.rglob("*")):
                if path.is_file() and not path.is_symlink():
                    name = path.relative_to(self.root).as_posix()
                    if not name.startswith("private/") and name not in (
                            temporary.name, final.name, "RECEIPT.json"):
                        names.append(name)
            with temporary.open("xb") as handle:
                with zipfile.ZipFile(handle, "w", compression=zipfile.ZIP_STORED) as archive:
                    for name in names:
                        archive.writestr(name, stable(self.root / name, 16777216))
                handle.flush()
                os.fsync(handle.fileno())
            require(not final.exists(), "fresh public archive")
            os.rename(temporary, final)
            sync_directory(self.root)
            with zipfile.ZipFile(final, "r") as archive:
                require(archive.testzip() is None and archive.namelist() == names,
                        "public archive complete CRC")
            archive_identity = file_identity(final, 16777216)
        except BaseException as exc:
            self.note_error("public_archive", exc)
        status = "PASSED" if wanted_pass and not self.errors else "FAILED"
        receipt = {
            "schema": "hepta.model-official-head.receipt.v1", "status": status,
            "error": primary_error, "finalization_errors": list(self.errors),
            "public_archive": archive_identity, "private_payloads_in_archive": False,
            "source_manifest_sha256": self.args.source_manifest,
            "actual_source_commit": self.args.commit,
            "job_before": self.job, "job_after": os.environ.get("HEPTA_RUNTIME_JOB_ID"),
            "counts": dict(self.counts),
            "GET_authorized": False, "model_imports": 0, "science_calls": 0
        }
        try:
            self.put("RECEIPT.json", receipt)
        except BaseException as exc:
            self.note_error("receipt_record", exc)
            status = "FAILED"
        print(encoded({"status": status, "public_archive": archive_identity,
                       "GET_requests": 0, "model_imports": 0,
                       "finalization_error_count": len(self.errors)}).decode("utf8"),
              end="", flush=True)
        return status == "PASSED"

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--source-manifest", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--authorization", required=True)
    args = parser.parse_args()
    g = Run(args)
    passed, error = False, None
    try:
        g.setup()
        from origin_http import run
        answer = run(g)
        g.put("RETURNED_HEAD_RESULT.json", answer)
        g.source_check()
        g.gate()
        g.put("RESULT.json", {
            "schema": "hepta.model-official-head.result.v1",
            "status": "PASSED", "role": "official_head",
            "actual_source_commit": args.commit,
            "source_manifest_sha256": args.source_manifest,
            "result": answer, "GET_authorized": False,
            "model_imports": 0, "science_calls": 0
        })
        passed = True
    except BaseException as exc:
        error = error_projection(exc)
        if g.root is not None:
            try:
                private = g.private("exception", encoded({
                    "type": error["type"], "message": str(exc),
                    "locations": error["locations"]
                }))
                g.put("FAILURE.json", {"error": error, "private_exception_original": private})
            except BaseException as secondary:
                g.note_error("failure_preservation", secondary)
        else:
            g.note_error("pre_output_failure", exc)
    return 0 if g.finish(passed, error) else 1

if __name__ == "__main__":
    raise SystemExit(main())
