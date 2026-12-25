"""Read-only inventory of the same R3 provider Torch installation; no scientific imports."""
import base64
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import signal
import stat
import sys
import time
import traceback
import zlib

EXPECTED_PACKED = "__EXPECTED_PACKED__"
EXPECTED_NAMES_SHA256 = "__EXPECTED_NAMES_SHA256__"
OFFICIAL_RECORD_SHA256 = "7da81e0dac13efa936761e3570473be06203c4ac5c59eea74cd3c91c07c4a39d"
PYTHON_SHA256 = "dc9c6efba6e3583b8a2570140928b5278d8d39858dfcfe3792ca39daba7e045f"
BASE = Path("/usr/local/lib/python3.13/dist-packages")
PREFIXES = ("functorch", "torch", "torchgen")
LIMIT = 8 << 20


def need(ok, code):
    if not ok:
        raise ValueError(code)


def digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read_regular(path, cap):
    st = path.lstat()
    need(stat.S_ISREG(st.st_mode) and not path.is_symlink() and st.st_size <= cap, "bounded_regular_input")
    raw = path.read_bytes()
    after = path.lstat()
    need((st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "input_changed")
    need(len(raw) == st.st_size, "input_length")
    return raw


def save(path, raw):
    need(len(raw) <= LIMIT, "bounded_artifact")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def expired(signum, frame):
    raise TimeoutError("inventory_internal_35s_deadline")


def main():
    started = time.monotonic()
    result = {"schema": "hepta.omni.r3.package-inventory.v1", "completed": False,
              "official_record_sha256": OFFICIAL_RECORD_SHA256, "provider_package_files_written": 0,
              "network_calls": 0, "native_calls": 0, "model_calls": 0, "training_updates": 0,
              "scope": "saved names and metadata, not wheel/model qualification"}
    code = 1
    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, 35)
    try:
        result["torch_modules_before"] = sorted(n for n in sys.modules if n == "torch" or n.startswith("torch."))
        need(not result["torch_modules_before"], "no_torch_import")
        need(sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 13, 18), "same_provider_python")
        result["python"] = digest(read_regular(Path(sys.executable).resolve(), 16 << 20))
        need(result["python"] == {"bytes": 6536120, "sha256": PYTHON_SHA256}, "same_python_bytes")
        encoded = base64.b64decode(EXPECTED_PACKED, validate=True)
        decoder = zlib.decompressobj()
        raw = decoder.decompress(encoded, 4 << 20)
        need(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail and
             hashlib.sha256(raw).hexdigest() == EXPECTED_NAMES_SHA256, "fixed_official_name_table")
        expected = json.loads(raw)
        need(expected == sorted(set(expected)) and len(expected) == 12171, "fixed_official_package_names")
        actual, ignored, nonregular = {}, [], []
        for prefix in PREFIXES:
            root = BASE / prefix
            need(root.is_dir() and not root.is_symlink(), "ordinary_package_root")
            for path in root.rglob("*"):
                need(time.monotonic() - started < 35, "absolute_inventory_deadline")
                name = str(path.relative_to(BASE))
                st = path.lstat()
                if "__pycache__" in path.parts or path.suffix == ".pyc":
                    ignored.append(name)
                    continue
                if stat.S_ISDIR(st.st_mode):
                    continue
                if not stat.S_ISREG(st.st_mode):
                    nonregular.append({"name": name, "mode": st.st_mode})
                    continue
                actual[name] = {"bytes": st.st_size, "mode": st.st_mode, "uid": st.st_uid,
                                "gid": st.st_gid, "dev": st.st_dev, "inode": st.st_ino}
                need(len(actual) <= 50000, "package_file_count")
        missing, extra = sorted(set(expected) - set(actual)), sorted(set(actual) - set(expected))
        original_record = read_regular(BASE / "torch-2.14.1+cu130.dist-info/RECORD", LIMIT)
        save(Path("torch_installed_RECORD.txt"), original_record)
        recorded = list(csv.reader(io.StringIO(original_record.decode(), newline="")))
        need(all(len(row) == 3 for row in recorded), "installed_record_rows")
        installed_names = {row[0] for row in recorded}
        extra_identities, hashed = {}, 0
        for name in extra:
            path = BASE / name
            if actual[name]["bytes"] <= 1 << 20 and hashed + actual[name]["bytes"] <= LIMIT:
                body = read_regular(path, 1 << 20)
                extra_identities[name] = digest(body)
                hashed += len(body)
            else:
                extra_identities[name] = {"not_hashed": "declared small-extra-byte bound", **actual[name]}
        result.update(expected_names_sha256=EXPECTED_NAMES_SHA256, expected_count=len(expected),
                      actual_count=len(actual), actual_files=actual, ignored=ignored, nonregular=nonregular,
                      missing=missing, extra=extra, extra_identities=extra_identities,
                      installed_record=digest(original_record), installed_record_rows=len(recorded),
                      extra_in_installed_record=sorted(set(extra) & installed_names))
        result["torch_modules_after"] = sorted(n for n in sys.modules if n == "torch" or n.startswith("torch."))
        need(not result["torch_modules_after"] and not nonregular, "metadata_only_ordinary_tree")
        need(time.monotonic() - started < 35, "return_before_deadline")
        result["completed"], code = True, 0
    except BaseException:
        result["error"] = traceback.format_exc()
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        result["elapsed_seconds"] = time.monotonic() - started
        save(Path("torch_package_inventory.json"), (json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n").encode())
    print(json.dumps({key: value for key, value in result.items() if key not in
                      {"actual_files", "ignored", "extra_identities", "extra_in_installed_record"}}, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
