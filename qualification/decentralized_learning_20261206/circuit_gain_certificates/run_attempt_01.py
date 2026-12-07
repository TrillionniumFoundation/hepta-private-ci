#!/usr/bin/env python3
"""One sealed exact-arithmetic attempt; publication is verified by the caller."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import stat
import subprocess
import sys
import tarfile
import time

ROOT = Path("/home/qian-qi/hepta-circuit-gain-dcd208d0bfcd")
SOURCE = ROOT / "source-v1"
OUT = ROOT / "attempt-01"
PYTHON = Path("/home/qian-qi/hepta-receiver-information-dcd208d0bfcd/venv/bin/python")
REVIEW = Path("/home/qian-qi/hepta-receiver-information-dcd208d0bfcd/CIRCUIT_GAIN_SOURCE_REVIEW_01.md")
EXPECTED = {
    "certificate_study.py": "e2e26f6a0109aa94f2107640458aa72bb9191b4fce02c192e747eed519251f78",
    "PROTOCOL.json": "77cb7ecb04c4e581ec7286d9b1d53e5b7d3f713f3a7ab04ab626a68057b379b4",
    "CERTIFICATE.zh-CN.md": "3a4abcbbcf93dfa7787973583eabd9d88699964ff1e828fdc86e635e68d4e636",
}
REVIEW_SHA = "45c915e73efe404f79e8dcb8007aa1909f091d39b0ac8c34919faeb7fb3dcda9"

def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def verified(path, expected):
    meta = path.lstat()
    require(stat.S_ISREG(meta.st_mode) and meta.st_nlink == 1 and meta.st_uid == os.getuid(), "bad input identity")
    require(meta.st_mode & 0o077 == 0, "nonprivate input")
    data = path.read_bytes()
    require(digest(data) == expected, "changed input: " + str(path))
    return data

def sync_dir():
    fd = os.open(OUT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def write_new(name, data):
    fd = os.open(OUT / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    sync_dir()

def write_json(name, data):
    write_new(name, (json.dumps(data, indent=2, sort_keys=True) + "\n").encode())

def main():
    os.umask(0o077)
    require(sys.flags.optimize == 0 and __debug__, "outer Python optimization must be disabled")
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    require(re.fullmatch("[0-9a-f]{40}", args.source_commit) is not None, "actual published source commit required")
    snapshots = {name: verified(SOURCE / name, sha) for name, sha in EXPECTED.items()}
    review = verified(REVIEW, REVIEW_SHA)
    OUT.mkdir(mode=0o700, exist_ok=False)
    (OUT / "source").mkdir(mode=0o700)
    for name, data in snapshots.items():
        write_new("source/" + name, data)
    write_new("SOURCE_REVIEW.md", review)
    command = [str(PYTHON), "-I", "-c",
        "import json,runpy,sys; "
        "assert sys.flags.optimize==0 and __debug__; "
        "print(json.dumps({'python':sys.version,'optimize':sys.flags.optimize,'debug':__debug__}),flush=True); "
        "sys.argv=sys.argv[1:]; runpy.run_path(sys.argv[0],run_name='__main__')",
        str(SOURCE / "certificate_study.py"), "--output", str(OUT / "raw"),
        "--source-commit", args.source_commit]
    started = utc()
    write_json("INTENT.json", {
        "schema": "hepta.circuit-gain.original-exact-attempt.v1",
        "source_commit": args.source_commit, "source_sha256": EXPECTED,
        "source_review_sha256": REVIEW_SHA, "started_utc": started, "command": command,
        "source_commit_publication_checked_externally_by_caller": True,
        "outer_optimize": sys.flags.optimize, "outer_debug": __debug__,
        "automatic_retry": False, "fits": 0, "provider_calls": 0, "backward_calls": 0,
        "count_note": "520/9 retained delay prefixes include t=0; actual dynamic delay assertions are 512/8.",
    })
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.monotonic()
    code, error = None, None
    try:
        with (OUT / "stdout.log").open("xb") as stdout, (OUT / "stderr.log").open("xb") as stderr:
            try:
                p = subprocess.run(command, cwd=SOURCE, stdout=stdout, stderr=stderr, timeout=120, check=False,
                    env={**os.environ, "PYTHONOPTIMIZE": "0", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1"})
                code = p.returncode
            finally:
                stdout.flush()
                stderr.flush()
                os.fsync(stdout.fileno())
                os.fsync(stderr.fileno())
        for name, sha in EXPECTED.items():
            verified(SOURCE / name, sha)
        if code == 0:
            execution = json.loads((OUT / "raw/EXECUTION.json").read_bytes())
            require(execution["source_commit"] == args.source_commit and execution["sources"] == EXPECTED, "child source identity drift")
            require(execution["complete"] is True, "incomplete original calculator")
    except BaseException as exc:
        error = repr(exc)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    success = code == 0 and error is None
    write_json("OUTER_EXECUTION.json", {
        "command": command, "started_utc": started, "ended_utc": utc(),
        "child_exit_code": code, "error": error, "success": success,
        "wall_seconds": time.monotonic() - start,
        "child_user_seconds": after.ru_utime - before.ru_utime,
        "child_system_seconds": after.ru_stime - before.ru_stime,
        "child_maxrss_kib": after.ru_maxrss,
        "automatic_retry": False, "actual_network_gain_proved": False,
    })
    members = []
    for path in sorted(OUT.rglob("*")):
        if path.is_file():
            data = path.read_bytes()
            members.append({"name": path.relative_to(OUT).as_posix(), "bytes": len(data), "sha256": digest(data)})
    write_json("ARCHIVE_MEMBERS.json", {"members": members, "excluded_secrets": [], "all_inputs_public_research_material": True})
    archive = ROOT / "attempt-01.tar.xz"
    require(not archive.exists(), "archive already exists")
    with archive.open("xb") as stream:
        with tarfile.open(fileobj=stream, mode="w:xz", preset=6) as tar:
            for row in members + [{"name": "ARCHIVE_MEMBERS.json"}]:
                tar.add(OUT / row["name"], arcname=row["name"], recursive=False)
        stream.flush()
        os.fsync(stream.fileno())
    archive_data = archive.read_bytes()
    write_json("ARCHIVE_RECEIPT.json", {
        "path": str(archive), "bytes": len(archive_data), "sha256": digest(archive_data),
        "git_blob_sha1": hashlib.sha1(b"blob " + str(len(archive_data)).encode() + b"\0" + archive_data).hexdigest(),
        "member_count": len(members) + 1, "success": success,
    })
    print(json.dumps({"output": str(OUT), "archive": str(archive), "success": success, "child_exit_code": code, "error": error}), flush=True)
    return 0 if success else 1

if __name__ == "__main__":
    raise SystemExit(main())
