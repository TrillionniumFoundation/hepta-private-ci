"""Create private CPU600 inputs/normals only; never dispatch or import joint mathematics."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import stat
import time
import zipfile

TASK = "ndu-q4-joint-policy-parameter-29c21622-v3"
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks") / TASK
MF = "27e7e98ca147004fddfbd748a436093b05eb564f3559d665c4725dc1c8b53e98"
PARENT_ZIP = {"bytes": 650066, "sha256": "effdbee3d772f6094810cbf4ba9dddf2efaf3bf489d6e2aa315afbc2700b98e5"}
CLI = "/home/qian-qi/.local/bin/hepta-compute"
FLAGS = {"exact_sources_and_inputs_reviewed", "mechanical_reader_binding_authorized",
         "full_preservation_and_resources_reviewed", "explicit_runtime_profile_reviewed"}
ARTIFACTS = ["JOINT.part%02d" % i for i in range(24)] + ["JOINT.manifest.json", "JOINT.STATE.json"]


def require(v, code):
    if v is not True:
        raise ValueError(code)


def exact(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a) == set(b) and all(exact(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(exact(x, y) for x, y in zip(a, b))
    return type(a) in (str, int, bool, type(None)) and a == b


def parse(raw):
    def pairs(items):
        d = {}
        for k, v in items:
            require(k not in d, "Duplicate JSON key"); d[k] = v
        return d
    def reject(_):
        raise ValueError("No floats")
    return json.loads(raw, object_pairs_hook=pairs, parse_float=reject, parse_constant=reject)


def blob(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def read(path, cap):
    require(path.is_absolute() and path == path.resolve(), "Canonical path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_uid == os.geteuid() and not before.st_mode & 0o077
                and 0 <= before.st_size <= cap, "Owned private bounded file")
        chunks, remaining = [], cap + 1
        while remaining:
            b = os.read(fd, min(remaining, 65536))
            if not b:
                break
            chunks.append(b); remaining -= len(b)
        raw = b"".join(chunks)
        fields = lambda s: [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_nlink,
                            s.st_size, s.st_mtime_ns, s.st_ctime_ns]
        require(len(raw) == before.st_size and len(raw) <= cap
                and fields(before) == fields(os.fstat(fd)) == fields(path.lstat()), "Stable whole file")
        return raw, fields(before)
    finally:
        os.close(fd)


def sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def normal(args, suffix, timeout, memory=1 << 30, executable=CLI):
    return {"host": "rog", "executable": executable, "args": args, "cwd": "/home/qian-qi",
            "idempotency_key": TASK + "-" + suffix, "timeout_seconds": timeout,
            "cpu_quota_percent": 100, "memory_max_bytes": memory, "nice": 15}


def main():
    started = time.monotonic_ns()
    end = [started + 90 * 10**9]
    signals = {signal.SIGALRM, signal.SIGXCPU, signal.SIGXFSZ}
    def hard(_s, _f):
        os._exit(124)
    def close():
        old = signal.pthread_sigmask(signal.SIG_BLOCK, signals)
        try:
            end[0] = min(end[0], started + 90 * 10**9, time.monotonic_ns() + 30 * 10**9)
            for s in signals:
                signal.signal(s, hard)
            left = end[0] - time.monotonic_ns()
            if left <= 0:
                hard(None, None)
            signal.setitimer(signal.ITIMER_REAL, left / 10**9)
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, old)
    def alarm(s, f):
        close()
        raise TimeoutError("Metadata preparation bound")
    for s in signals:
        signal.signal(s, alarm)
    left = started + 60 * 10**9 - time.monotonic_ns()
    if left <= 0:
        alarm(None, None)
    signal.setitimer(signal.ITIMER_REAL, left / 10**9)
    resource.setrlimit(resource.RLIMIT_CPU, (30, 45))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    p = argparse.ArgumentParser()
    p.add_argument("--review-sha256", required=True)
    p.add_argument("--source-manifest-sha256", required=True)
    p.add_argument("--source-zip-sha256", required=True)
    p.add_argument("--account", choices=("qiqian",), required=True)
    args = p.parse_args()
    reserved = [0, frozenset()]
    made = False
    result_path = ROOT / "prepared_inputs"
    def put(name, raw):
        require(type(raw) is bytes and len(raw) <= 3 << 20 and name not in reserved[1]
                and reserved[0] + len(raw) <= 8 << 20 and len(reserved[1]) < 16, "Nonrefundable metadata cap")
        reserved[:] = [reserved[0] + len(raw), reserved[1] | {name}]
        target = result_path / name
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            view = memoryview(raw)
            while view:
                n = os.write(fd, view); require(n > 0, "Complete metadata write"); view = view[n:]
            os.fsync(fd)
        finally:
            os.close(fd)
        sync(result_path)
        require(read(target, 3 << 20)[0] == raw, "Full metadata readback")
    try:
        source = ROOT / "source_package"
        require(Path(__file__).resolve().parent == source, "Fixed installed metadata entry")
        mf_raw, _ = read(source / "SOURCE_MANIFEST.json", 65536)
        require(blob(mf_raw)["sha256"] == args.source_manifest_sha256, "Exact current carrier MF")
        mf = parse(mf_raw)
        source_before = {"SOURCE_MANIFEST.json": {"pin": blob(mf_raw),
                         "token": read(source / "SOURCE_MANIFEST.json", 65536)[1]}}
        zip_raw, _ = read(ROOT / "CARRIER_SOURCE.zip", 3 << 20)
        require(blob(zip_raw)["sha256"] == args.source_zip_sha256, "Exact installed carrier archive")
        with zipfile.ZipFile(io.BytesIO(zip_raw)) as z:
            infos=z.infolist()
            require(0<len(infos)<=64 and not z.comment and sum(x.file_size for x in infos)<=2<<20
                    and all(x.compress_type==zipfile.ZIP_STORED and not x.flag_bits&1 and not x.extra
                            and not x.is_dir() and stat.S_ISREG(x.external_attr>>16) and x.file_size<=1<<20
                            and len(x.filename.encode())<=256 and len(x.filename.split('/'))<=2
                            and not x.filename.startswith('/') and '\\' not in x.filename
                            and all(y not in ('','.','..') for y in x.filename.split('/')) for x in infos),
                    "Bounded ordinary full source ZIP")
            require(set(z.namelist()) == set(mf["files"]) | {"SOURCE_MANIFEST.json"}
                    and len(z.namelist()) == len(set(z.namelist())), "Whole source archive")
            for name, expected in mf["files"].items():
                raw = z.read(name)
                require(exact(blob(raw), expected) and read(source / name, 1 << 20)[0] == raw,
                        "Installed source whole-member identity")
                source_before[name] = {"pin": blob(raw), "token": read(source / name, 1 << 20)[1]}
            require(z.read("SOURCE_MANIFEST.json") == mf_raw, "Same source manifest body")
        stage = ROOT / "review_staging"
        entries, locks = sorted(stage.iterdir()), {}
        require(len(entries) <= 17, "Finite root-review staging namespace")
        require(any(x.name == "ROOT_PLAN.json" for x in entries), "Root-authored plan required")
        for path in entries:
            if path.name == "ROOT_PLAN.json":
                continue
            require(path.name.startswith(".hepta-lock-"), "Unknown extra staging file")
            b, t = read(path, 0)
            require(b == b"", "Only empty provider lock metadata")
            locks[path.name] = {"pin": blob(b), "token": t}
        review, review_token = read(stage / "ROOT_PLAN.json", 65536)
        require(blob(review)["sha256"] == args.review_sha256, "Actual root review original pin")
        r = parse(review)
        template = parse(read(source / "ROOT_PLAN.template.json", 65536)[0])
        expected = {**template, "approved": True, "flags": {k: True for k in FLAGS},
                    "carrier_manifest_sha256": args.source_manifest_sha256,
                    "carrier_source_archive": blob(zip_raw),
                    "entry": blob(read(source / "COLAB_ENTRY.py", 256 << 10)[0]), "account": args.account}
        require(exact(r, expected), "Exact root-approved rule and current source identity")
        result_path.mkdir(mode=0o700)
        made = True
        sync(ROOT)
        put("CARRIER_SOURCE.zip", zip_raw)
        put("ROOT_PLAN.json", review)
        files = [{"name": n, "path": str(result_path / n), **blob(b)}
                 for n, b in (("CARRIER_SOURCE.zip", zip_raw), ("ROOT_PLAN.json", review))]
        declaration = {"schema": "hepta-private-input-manifest-v1", "owning_task": TASK,
                       "is_private": True, "license_name": "LicenseRef-TaskPrivate",
                       "total_bytes": sum(x["bytes"] for x in files), "files": files}
        require(len(files) == 2 and declaration["total_bytes"] <= 8 << 20
                and all(0 < x["bytes"] <= 4 << 20 for x in files), "Actual CPU600 private input caps")
        put("PRIVATE_INPUT_MANIFEST.json", encoded(declaration))
        plan_args = ["plan", "--request-id", TASK, "--source", str(source / "COLAB_ENTRY.py"),
                     "--provider", "colab", "--account", args.account, "--accelerator", "cpu", "--timeout", "600",
                     "--colab-resource-profile", "private-ml-cpu600-as16g-art96m-v1",
                     "--colab-private-inputs-cpu600-v1",
                     "--private-input-manifest", str(result_path / "PRIVATE_INPUT_MANIFEST.json")]
        for name in ARTIFACTS:
            plan_args += ["--artifact", name]
        normals = {
            "NORMAL_PLAN.json": normal(plan_args, "plan", 240),
            "NORMAL_EXECUTE.json": normal(["execute", "--request-id", TASK], "execute", 1800),
            "NORMAL_INSPECT.json": normal(["inspect", "--request-id", TASK], "inspect-01", 180),
            "NORMAL_COLLECT.json": normal(["collect", "--request-id", TASK, "--max-bytes", str(96 << 20)],
                                         "collect", 900)}
        output = Path("/home/qian-qi/.local/state/hepta-compute/jobs") / hashlib.sha256(TASK.encode()).hexdigest() / "outputs"
        normals["NORMAL_READ_COLLECTED.json"] = normal(
            ["-E", "-s", "-S", "-B", "-u", str(source / "READ_COLLECTED.py"),
             "--artifacts", str(output / "artifacts"), "--router", str(output / "router-receipt.json"),
             "--stdout", str(output / "logs/stdout.log"), "--stderr", str(output / "logs/stderr.log"),
             "--out", str(ROOT / "collected_readback_v1")], "read-collected", 180, 1 << 30, "/usr/bin/python3")
        close()
        for name, value in normals.items():
            put(name, encoded(value))
        source_after = {}
        for name in source_before:
            body, state = read(source / name, 1 << 20)
            source_after[name] = {"pin": blob(body), "token": state}
        require(exact(source_before, source_after), "Complete installed source before/after")
        require(read(stage / "ROOT_PLAN.json", 65536) == (review, review_token), "Review original stable")
        result = {"schema": "ndu.q4.joint-colab-prepared-inputs.v1", "passed": True,
                  "task": TASK, "source_manifest_sha256": args.source_manifest_sha256,
                  "review": blob(review), "provider_locks_observed_untouched": locks,
                  "private_inputs": declaration, "normals": {n: blob(encoded(v)) for n, v in normals.items()},
                  "source_before": source_before, "source_after": source_after,
                  "new_cloud_calls": 0, "actual": None}
        close()
        put("RESULT.json", encoded(result))
        print(json.dumps({"passed": True, "result": blob(encoded(result))}, sort_keys=True), flush=True)
        return 0
    except BaseException as exc:
        close()
        if made:
            raw = encoded({"passed": False, "error_type": type(exc).__name__, "message": str(exc)[:4000],
                           "reserved_bytes": reserved[0], "reserved_names": sorted(reserved[1]), "actual": None})
            put("FAILURE.json", raw)
        raise


if __name__ == "__main__":
    raise SystemExit(main())

