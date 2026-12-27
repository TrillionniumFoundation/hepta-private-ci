"""Bounded create-only execution retaining the first actual result and streams."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import zipfile


def encoded(obj):
    return (json.dumps(obj, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()


def pin(path):
    data = path.read_bytes()
    return {"bytes":len(data), "sha256":hashlib.sha256(data).hexdigest()}


def main():
    root = Path(sys.argv[1]).resolve()
    source = root/"source"
    protocol_path, manifest_path = root/"PROTOCOL.json", root/"SOURCE_MANIFEST.json"
    protocol = json.loads(protocol_path.read_bytes())
    manifest = json.loads(manifest_path.read_bytes())
    before = {}
    for member in manifest["members"]:
        name = member["name"]
        before[name] = pin(source/name)
        if before[name] != {k:member[k] for k in ("bytes","sha256")}:
            raise RuntimeError("source identity mismatch")
    if sorted(p.relative_to(source).as_posix() for p in source.rglob("*") if p.is_file()) != sorted(before):
        raise RuntimeError("source namespace mismatch")
    actual = root/"actual_v1"
    actual.mkdir(exist_ok=False)
    request = {"argv":[sys.executable,"-I","-B",str(source/"experiment.py"),
                        "--protocol",str(protocol_path),"--output",str(actual/"returns")],
               "cwd":str(root),"protocol":pin(protocol_path),"source_manifest":pin(manifest_path),
               "cpu_seconds":60,"wall_seconds":60,"address_space_bytes":268435456,
               "retries":0,"remote":False}
    (actual/"REQUEST.json").write_bytes(encoded(request))
    (actual/"SOURCE_BEFORE.json").write_bytes(encoded(before))
    env = dict(os.environ)
    env.update({"PYTHONDONTWRITEBYTECODE":"1","OMP_NUM_THREADS":"1",
                "OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1"})
    def limits():
        resource.setrlimit(resource.RLIMIT_CPU,(60,61))
        resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
        resource.setrlimit(resource.RLIMIT_FSIZE,(8388608,8388608))
    start = time.monotonic()
    code, error = None, None
    try:
        with (actual/"STDOUT.original").open("xb") as stdout, (actual/"STDERR.original").open("xb") as stderr:
            result = subprocess.run(request["argv"],cwd=root,env=env,stdout=stdout,stderr=stderr,
                                    timeout=60,preexec_fn=limits,check=False)
        code = result.returncode
    except Exception as exc:
        error = {"type":type(exc).__name__,"message":str(exc)}
    duration = time.monotonic()-start
    after = {name:pin(source/name) for name in before}
    (actual/"SOURCE_AFTER.json").write_bytes(encoded(after))
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    result_file = actual/"returns/RESULT.json"
    unchanged = before==after and pin(protocol_path)==request["protocol"] and pin(manifest_path)==request["source_manifest"]
    passed = code==0 and error is None and unchanged and result_file.is_file() and json.loads(result_file.read_bytes()).get("passed") is True
    status = {"passed":passed,"returncode":code,"error":error,"wall_seconds":duration,
              "child_peak_rss_kib":usage.ru_maxrss,"child_user_seconds":usage.ru_utime,
              "child_system_seconds":usage.ru_stime,
              "stdout_bytes":(actual/"STDOUT.original").stat().st_size,
              "stderr_bytes":(actual/"STDERR.original").stat().st_size,
              "source_before_after_equal":before==after,
              "protocol_after_equal":pin(protocol_path)==request["protocol"],
              "manifest_after_equal":pin(manifest_path)==request["source_manifest"],
              "result":pin(result_file) if result_file.exists() else None,
              "actual_attempt_number":1,"automatic_retries":0}
    (actual/"STATUS.original.json").write_bytes(encoded(status))
    archive_path = root/"ACTUAL.original.zip"
    members = sorted(p for p in actual.rglob("*") if p.is_file())
    members += [protocol_path,manifest_path]+[source/name for name in sorted(before)]
    with zipfile.ZipFile(archive_path,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for path in members:
            archive.write(path,path.relative_to(root).as_posix())
    report = []
    with zipfile.ZipFile(archive_path) as archive:
        for info in archive.infolist():
            data = archive.read(info.filename)
            if data != (root/info.filename).read_bytes():
                raise RuntimeError("archive original mismatch")
            report.append({"name":info.filename,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),"crc":info.CRC})
        if archive.testzip() is not None:
            raise RuntimeError("archive CRC failure")
    (root/"ARCHIVE_REPORT.json").write_bytes(encoded({"archive":pin(archive_path),"members":report}))
    print(json.dumps(status,sort_keys=True))
    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    main()
