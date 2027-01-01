"""One reviewed short training request; create-only root, exact source, no retry."""
import base64
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import zlib

ROOT = Path("/home/qian-qi/ndu-r399-context-one-update-282018-v1")
PYTHON = "/home/qian-qi/ndu-r399-torch291-282018-v1/.venv/bin/python"
CREATED = False


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read_exact(path, expected, maximum):
    if type(expected) is not dict or set(expected) != {"bytes", "sha256"}:
        raise ValueError("bound physical predecessor identity")
    before = path.lstat()
    if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
            or not 0 <= before.st_size <= maximum or path.is_symlink()):
        raise ValueError("unique bounded regular predecessor")
    raw = path.read_bytes()
    after = path.lstat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns,
            before.st_ctime_ns) != (after.st_dev, after.st_ino, after.st_size,
            after.st_mtime_ns, after.st_ctime_ns) or identity(raw) != expected:
        raise ValueError("physical predecessor changed or mismatched")
    return raw


def write(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    primary = None
    try:
        offset = 0
        while offset < len(raw):
            n = os.write(fd, raw[offset:])
            if n <= 0:
                raise OSError("nonprogress launcher write")
            offset += n
        os.fsync(fd)
    except BaseException as exc:
        primary = exc
    try:
        os.close(fd)
    except BaseException as exc:
        if primary is None:
            primary = exc
        else:
            print(json.dumps(dict(launcher_secondary_close=type(exc).__name__)), file=sys.stderr)
    if primary is not None:
        raise primary


try:
    os.umask(0o077)
    raw = sys.stdin.buffer.read(1048577)
    if len(raw) > 1048576 or identity(raw) != dict(bytes=int(sys.argv[1]), sha256=sys.argv[2]):
        raise ValueError("exact bounded reviewed request packet")
    packet = json.loads(raw)
    if (packet["schema"] != "hepta.context-one-update-training-transport-packet.v1"
            or packet["task_root"] != str(ROOT) or packet["interpreter"] != PYTHON
            or sys.executable != PYTHON or sys.version.split()[0] != "3.12.3"):
        raise ValueError("fixed root and restored interpreter")
    read_exact(Path(PYTHON), packet["interpreter_identity"], 16777216)
    predecessor = packet["environment_restore"]
    envraw = read_exact(Path(predecessor["path"]), predecessor["result"], 2097152)
    restored = json.loads(envraw)
    if (restored.get("passed") is not True or restored.get("model_calls") != 0
            or restored.get("tensor_loads") != 0 or restored.get("first_error") is not None
            or restored.get("secondary_errors") or restored.get("interpreter") != PYTHON
            or restored["import_validation"]["torch"] != "2.9.1+cpu"
            or restored["import_validation"]["python"] != "3.12.3"):
        raise ValueError("actual fixed environment predecessor required")
    cursor = Path("/")
    for part in ROOT.parent.parts[1:]:
        cursor /= part
        st = cursor.lstat()
        if not stat.S_ISDIR(st.st_mode) or st.st_uid not in (0, os.geteuid()) or st.st_mode & 0o022:
            raise ValueError("task parent identity or permissions")
    space = os.statvfs(ROOT.parent)
    if space.f_bavail * space.f_frsize < 1073741824:
        raise ValueError("one-GiB task materialization filesystem floor")
    ROOT.mkdir(mode=0o700, exist_ok=False)
    CREATED = True
    write(ROOT / "REQUEST.packet.json", raw)
    for name in ("TRANSPORT_DRIVER.py", "transport_io.py"):
        row = packet["sources"]["transport/"+name]
        size = row["identity"]["bytes"]
        if type(size) is not int or not 0 < size <= 262144:
            raise ValueError("bootstrap source size")
        decoder = zlib.decompressobj()
        source = decoder.decompress(base64.b85decode(row["compressed_b85"]), size+1)
        if (not decoder.eof or decoder.unused_data or decoder.unconsumed_tail
                or identity(source) != row["identity"]):
            raise ValueError("bootstrap exact source")
        write(ROOT / name, source)
    write(ROOT / "LAUNCH_METADATA.json", (json.dumps(dict(
        packet=identity(raw), environment_restore=predecessor,
        interpreter=PYTHON, interpreter_identity=packet["interpreter_identity"],
        model_calls_in_launcher=0, tensor_loads_in_launcher=0,
        external_H_success_not_inferred_from_saved_predecessor=True), sort_keys=True, indent=2)+"\n").encode())
    os.chdir(ROOT)
    os.environ.pop("PYTHONPATH", None)
    os.environ.update(PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1")
    os.execv(PYTHON, [PYTHON, "-B", str(ROOT / "TRANSPORT_DRIVER.py"), str(ROOT / "REQUEST.packet.json")])
except BaseException as exc:
    failure = dict(schema="hepta.r399.short-training-launch-failure.v1",
                   error_type=type(exc).__name__, error=str(exc)[:2048],
                   root_created=CREATED, scientific_completion_not_inferred=True,
                   scientific_retry_performed=False)
    if CREATED:
        try:
            write(ROOT / "LAUNCH_FAILURE.json", (json.dumps(failure, sort_keys=True)+"\n").encode())
        except BaseException as retention:
            failure["retention_error"] = dict(type=type(retention).__name__,message=str(retention)[:1024])
    print(json.dumps(failure, sort_keys=True), file=sys.stderr)
    raise
