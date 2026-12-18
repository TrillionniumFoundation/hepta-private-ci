"""Once-only ordinary-host asset preparation launcher; no model execution."""

import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import subprocess
import sys
import time

EXPECTED = {
    "download_assets.py": "d3ac495399cfa4672df16cd7496d4150ab01eb63",
    "ASSET_MANIFEST.json": "4bca19f79ae6a2c7bf0c430d1faf84d0e63e83e8",
    "DESIGN_ZH.md": "d6d779ff641f7353f1ed5e2fb4412dff38d214e3",
    "PROTOCOL.json": "90cdcc1cd51ac22bddcf0bcbb15e3335092f776a",
}
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-stable-unclip-c4fa2c55-81f0-v1")


def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def blob(body):
    return hashlib.sha1(b"blob " + str(len(body)).encode() + b"\0" + body).hexdigest()


def create_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def main():
    if len(sys.argv) != 3 or not re.fullmatch(r"[0-9a-f]{40}", sys.argv[1]):
        raise ValueError("Fixed published source commit and namespace required")
    commit, target = sys.argv[1], Path(sys.argv[2])
    if target != ROOT or target.parent.resolve() != target.parent:
        raise ValueError("Fixed real task parent required")
    if sys.version_info[:3] != (3, 12, 3):
        raise ValueError("Registered desktop Python version differs")
    raw = sys.stdin.buffer.read(262145)
    if len(raw) > 262144:
        raise ValueError("Frozen source package exceeds byte bound")
    data = json.loads(raw)
    if set(data) != {"files"} or set(data["files"]) != set(EXPECTED):
        raise ValueError("Complete exact four-file source package required")
    sources = {}
    identities = {}
    for name, expected in EXPECTED.items():
        body = data["files"][name].encode("utf-8")
        if blob(body) != expected:
            raise ValueError("Frozen source identity differs: " + name)
        sources[name] = body
        identities[name] = dict(
            bytes=len(body), git_blob=expected, sha256=hashlib.sha256(body).hexdigest()
        )
    target.mkdir(mode=0o700, exist_ok=False)
    source_dir = target / "sources"
    source_dir.mkdir(mode=0o700)
    for name, body in sources.items():
        with (source_dir / name).open("xb") as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
    create_json(
        target / "SOURCE_BINDING.json",
        dict(
            source_commit=commit,
            files=identities,
            stdin_sha256=hashlib.sha256(raw).hexdigest(),
            python=sys.executable,
            version=sys.version,
            model_calls=0,
        ),
    )
    create_json(
        target / "BEGIN.json",
        dict(
            utc=utc(),
            pid=os.getpid(),
            namespace=str(target),
            source_commit=commit,
            automatic_retry=False,
        ),
    )
    started = time.monotonic()
    usage_start = resource.getrusage(resource.RUSAGE_CHILDREN)
    exit_code = 125
    timed_out = False
    error = None
    try:
        argv = [
            sys.executable,
            "-I",
            "-B",
            str(source_dir / "download_assets.py"),
            str(source_dir / "ASSET_MANIFEST.json"),
            str(target / "assets"),
        ]
        with (
            (target / "download.stdout").open("xb") as out,
            (target / "download.stderr").open("xb") as err,
        ):
            try:
                child = subprocess.run(
                    argv,
                    cwd=source_dir,
                    stdin=subprocess.DEVNULL,
                    stdout=out,
                    stderr=err,
                    timeout=1740,
                    check=False,
                )
                exit_code = child.returncode
            except subprocess.TimeoutExpired:
                timed_out = True
                exit_code = 124
        if exit_code == 0:
            result = json.loads((target / "assets/RESULT.json").read_text())
            if (
                result["status"] != "complete"
                or len(result["files"]) != 19
                or result["transferred_bytes"] != 6391916119
                or result["model_calls"] != 0
                or result["elapsed_seconds"] > 1700
            ):
                raise ValueError("Child complete-asset receipt differs")
    except BaseException as exc:
        error = dict(type=type(exc).__name__, message=str(exc))
        if exit_code == 0:
            exit_code = 125
    finally:
        after = {}
        for name in EXPECTED:
            path = source_dir / name
            if path.is_file():
                body = path.read_bytes()
                after[name] = dict(
                    bytes=len(body),
                    git_blob=blob(body),
                    sha256=hashlib.sha256(body).hexdigest(),
                )
        unchanged = after == identities
        if not unchanged and exit_code == 0:
            exit_code = 125
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        logs = {}
        for name in ("download.stdout", "download.stderr"):
            path = target / name
            if path.is_file():
                body = path.read_bytes()
                logs[name] = dict(
                    bytes=len(body), sha256=hashlib.sha256(body).hexdigest()
                )
        end = dict(
            schema="hepta.renderer.asset-outer-receipt.v1",
            utc=utc(),
            source_commit=commit,
            child_exit_code=exit_code,
            timed_out=timed_out,
            elapsed_seconds=time.monotonic() - started,
            source_unchanged=unchanged,
            source_after=after,
            logs=logs,
            error=error,
            model_calls=0,
            child_cpu_seconds=(
                usage.ru_utime
                + usage.ru_stime
                - usage_start.ru_utime
                - usage_start.ru_stime
            ),
            child_maxrss_bytes=usage.ru_maxrss * 1024,
            no_fsize_change=True,
            no_model_execution=True,
            automatic_retry=False,
        )
        create_json(target / "END.json", end)
        print(
            json.dumps(
                dict(
                    exit_code=exit_code,
                    source_unchanged=unchanged,
                    namespace=str(target),
                    model_calls=0,
                ),
                sort_keys=True,
            )
        )
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
