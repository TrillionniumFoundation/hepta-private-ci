"""Wait for the registered final rename and independently audit the sealed results."""
import ctypes
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys


VALIDATOR = "c0a98dec58cc1da962ae0bcf293bbe623ef28ab1740a332f77a441fab99e1f6d"
BINDING = "aaa6009556688ebc4d73322f06700e2b3ff5c042988b6ce95e1009e883caa67a"
NORMALIZATION = "ba871eb72a0c97bd6dca62251bf2e9b7b7bc195af649a1872d20850263de25a7"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pin_inputs(folder):
    if digest((folder / "BINDING.json").read_bytes()) != BINDING:
        raise RuntimeError("registered algorithm fingerprint changed")
    if digest((folder / "NORMALIZATION.json").read_bytes()) != NORMALIZATION:
        raise RuntimeError("registered normalization fingerprint changed")


def emit(stage, **fields):
    stamp = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    print(json.dumps(dict(utc=stamp, stage=stage, **fields)), flush=True)


def wait_for_atomic_seal(path):
    # The original writer publishes its sibling .new file with os.replace.
    # Register the directory watch before checking for an existing seal.
    lib = ctypes.CDLL(None, use_errno=True)
    fd = lib.inotify_init1(os.O_CLOEXEC)
    if fd < 0:
        raise OSError(ctypes.get_errno(), "inotify_init1")
    try:
        flags = 0x0080 | 0x0400 | 0x0800  # IN_MOVED_TO, IN_DELETE_SELF, IN_MOVE_SELF
        if lib.inotify_add_watch(fd, os.fsencode(path.parent), flags) < 0:
            raise OSError(ctypes.get_errno(), "inotify_add_watch")
        while not path.is_file():
            buf = os.read(fd, 65536)
            offset = 0
            while offset < len(buf):
                _, mask, _, size = struct.unpack_from("iIII", buf, offset)
                offset += 16 + size
                if mask & (0x0400 | 0x0800 | 0x8000):
                    raise RuntimeError("original sealed result directory changed")
                # A queue overflow still has a safe existence check at loop head.
    finally:
        os.close(fd)


def main(code):
    if digest(code.encode()) != VALIDATOR:
        raise RuntimeError("unexpected independent validator")
    root = Path.home() / ".local/state/hcsn-38f92-long-gpu"
    out = root / "out"
    pin_inputs(out)
    private = root / "independent-verification-037661"
    private.mkdir(mode=0o700, exist_ok=True)
    seal = out / "VERIFIED.json"
    result = private / "retrieval_audit.json"
    with (private / "seal-audit.lock").open("a+") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            emit("existing_seal_observer_active")
            return
        emit("armed_for_original_final_rename", validator_sha256=VALIDATOR)
        wait_for_atomic_seal(seal)
        pin_inputs(out)
        seal_bytes = seal.read_bytes()
        final = json.loads(seal_bytes)
        if final.get("active_optimizer_seconds", 0) < 73440 or not final.get("metrics") or not final.get("paired"):
            raise RuntimeError("original final receipt does not meet registered thresholds")
        identity = dict(seal_sha256=digest(seal_bytes), train_sha256=digest((out / "TRAIN.json").read_bytes()),
                        binding_sha256=BINDING, normalization_sha256=NORMALIZATION, validator_sha256=VALIDATOR)
        if result.is_file():
            data = json.loads(result.read_bytes())
            if data.get("identity") != identity or not data.get("audit", {}).get("verified_held_tables"):
                raise RuntimeError("existing independent receipt has different identity")
            emit("existing_independent_audit", sha256=digest(result.read_bytes()))
            return
        emit("original_seal_received", **identity)
        interpreter = Path.home() / ".venvs/rocm10/bin/python"
        measured = subprocess.run([str(interpreter), "-c", code, str(out)], capture_output=True)
        if measured.returncode:
            errmsg = measured.stderr.decode(errors="replace").replace(str(Path.home()), "~")
            raise RuntimeError("independent verify failed: " + errmsg[-1600:])
        audit = json.loads(measured.stdout)
        payload = json.dumps(dict(identity=identity, audit=audit), ensure_ascii=False, allow_nan=False) + "\n"
        pending = private / f".retrieval-audit-{os.getpid()}.tmp"
        try:
            with pending.open("x") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.link(pending, result)
        finally:
            pending.unlink(missing_ok=True)
        emit("independent_audit_complete", sha256=digest(result.read_bytes()),
             active_optimizer_seconds=audit["optimizer_s"], checked_held_tables=audit["verified_held_tables"])


if __name__ == "__main__":
    main(sys.argv[1])
