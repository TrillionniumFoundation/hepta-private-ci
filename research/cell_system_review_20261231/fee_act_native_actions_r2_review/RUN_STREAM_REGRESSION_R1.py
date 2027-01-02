"""One bounded file-I/O regression of the R2 inventory fix; no HIA/native."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

START = time.monotonic()
OUT = None
RESULTS = []

def need(value, label):
    if not value:
        raise ValueError(label)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def encode(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()

def write_json(path, obj):
    raw = encode(obj)
    need(len(raw) <= 1 << 20, "regression JSON cap")
    with path.open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    return pin(raw)

def rejected(fn, text):
    try:
        fn()
    except ValueError as exc:
        choices = (text,) if type(text) is str else text
        need(any(t in str(exc) for t in choices), "exact expected refusal: " + str(choices))
        return {"type": type(exc).__name__,
                "message": str(exc).replace(str(OUT), "<synthetic-attempt>")}
    raise ValueError("required refusal absent: " + text)

def load_control(path, name, expected):
    raw = path.read_bytes()
    need(pin(raw) == expected, "control source before import")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def one(label, result):
    need(len(RESULTS) < 16 and label not in {r["case"] for r in RESULTS}, "fixed unique control cases")
    RESULTS.append({"case": label, "status": "passed", **result})

def sparse(path, count):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.truncate(count); f.flush(); os.fsync(f.fileno())

def main():
    global OUT
    resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (200 << 20, 200 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.signal(signal.SIGXCPU, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGXCPU})
    signal.alarm(30)
    root = Path(sys.argv[1])
    protocol_raw = (root / "PROTOCOL.json").read_bytes()
    need(hashlib.sha256(protocol_raw).hexdigest() == sys.argv[2], "frozen regression protocol")
    protocol = json.loads(protocol_raw)
    need(protocol["schema"] == "fee-act.stdlib-stream-regression.r1" and
         protocol["cases"] == 16 and protocol["official_calls"] == protocol["native_calls"] == 0,
         "file-only regression scope")
    OUT = Path(protocol["attempt"])
    OUT.mkdir(mode=0o700)
    files = {}
    for name, expected in protocol["files"].items():
        raw = (root / name).read_bytes()
        need(pin(raw) == expected, "all frozen regression source pins")
        files[name] = pin(raw)
    need(pin(Path(sys.executable).resolve().read_bytes()) == protocol["environment"]["python_binary"] and
         sys.version == protocol["environment"]["python_version"] and
         sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
         "actual original regression interpreter")
    need(not any(n == "hepta" or n.startswith("hepta.") for n in sys.modules), "no official imports")
    forbidden = []
    def observe(frame, event, arg):
        if event == "call" and frame.f_globals.get("__name__", "").startswith("hepta"):
            forbidden.append(frame.f_code.co_name)
            raise ValueError("official function prohibited in file regression")
    sys.setprofile(observe)
    try:
        old = load_control(root / "native_common_R1.py", "act_control_old", files["native_common_R1.py"])
        new = load_control(root / "native_common_R2.py", "act_control_new", files["native_common_R2.py"])
        fixture = OUT / "fixtures"; fixture.mkdir()
        small = fixture / "small.bin"; small.write_bytes(bytes(range(256)) * 128)
        small_pin = new.stream_file_pin(small, 32 << 20)
        need(small_pin == old.file_pin(small, 32 << 20) == pin(small.read_bytes()), "same complete small bytes")
        one("small_full_bytes_equal", {"pin": small_pin})
        empty = fixture / "empty.bin"; sparse(empty, 0)
        empty_pin = new.stream_file_pin(empty, 0)
        need(empty_pin == pin(b""), "zero bytes and exact SHA")
        one("empty_zero_remaining_cap", {"pin": empty_pin})
        large_root = fixture / "large_inventory"
        large = large_root / "config-3.12-x86_64-linux-gnu/libpython3.12.a"
        large_size = (33 << 20) + 7; sparse(large, large_size)
        one("old_32MiB_guard_rejects_synthetic_static_archive",
            {"refusal": rejected(lambda: old.file_pin(large, 32 << 20), "bounded ordinary file required"),
             "synthetic_bytes": large_size})
        with large.open("rb") as f:
            independent = {"bytes": large_size, "sha256": hashlib.file_digest(f, "sha256").hexdigest()}
        actual = new.stream_file_pin(large, 192 << 20)
        need(actual == independent, "independent complete large-file digest")
        one("streamed_large_file_exact_hash", {"pin": actual})
        original_get = new.sysconfig.get_path
        def inventory(path):
            new.sysconfig.get_path = lambda name, *a, **k: str(path) if name == "stdlib" else original_get(name, *a, **k)
            try:
                return new.stdlib_inventory()
            finally:
                new.sysconfig.get_path = original_get
        full = inventory(large_root)
        need(full["files"] == {str(large.resolve()): independent} and
             full["excluded_directories"] == sorted(old.EXCLUDED_STDLIB_DIRS),
             "large static archive is included, not excluded")
        one("inventory_keeps_static_archive", {"file_count": 1, "complete_static_archive": independent})
        catalog_small = large_root / "z_second.bin"
        catalog_small.write_bytes(b"second complete frozen member")
        full = new.strict_json(new.encode(inventory(large_root)))
        need(set(full["files"]) == {str(large.resolve()), str(catalog_small.resolve())}, "complete two-file frozen inventory")
        need(new.audit_frozen_stdlib(full) is None, "whole frozen large inventory audit")
        one("inventory_freeze_complete_audit_large_file", {"file_count": 2, "complete_static_archive": independent})
        with large.open("r+b") as f:
            f.write(b"\x01"); f.flush(); os.fsync(f.fileno())
        large_refusal = rejected(lambda: new.audit_frozen_stdlib(full), "frozen stdlib file changed")
        with large.open("r+b") as f:
            f.write(b"\x00"); f.flush(); os.fsync(f.fileno())
        need(new.audit_frozen_stdlib(full) is None, "restored original complete synthetic bytes")
        small_original = catalog_small.read_bytes()
        with catalog_small.open("r+b") as f:
            f.write(b"S"); f.flush(); os.fsync(f.fileno())
        small_refusal = rejected(lambda: new.audit_frozen_stdlib(full), "frozen stdlib file changed")
        with catalog_small.open("r+b") as f:
            f.write(small_original); f.flush(); os.fsync(f.fileno())
        need(new.audit_frozen_stdlib(full) is None, "all frozen files restored and rechecked")
        one("frozen_audit_rejects_same_size_content_change",
            {"large_refusal": large_refusal, "second_file_refusal": small_refusal})

        one("explicit_small_remaining_cap_rejects",
            {"refusal": rejected(lambda: new.stream_file_pin(large, 32 << 20), "remaining_cap=")})
        oversize_root = fixture / "single_over_global"; oversize = oversize_root / "too_large.a"
        sparse(oversize, (192 << 20) + 1)
        one("single_file_over_original_global_cap",
            {"refusal": rejected(lambda: inventory(oversize_root), "remaining_cap=201326592")})
        aggregate = fixture / "aggregate_over_global"
        sparse(aggregate / "a.bin", 33 << 20); sparse(aggregate / "z.bin", (159 << 20) + 1)
        frozen_over = {"files": {str((aggregate / "a.bin").resolve()):
                       {"bytes": 33 << 20, "sha256": "0" * 64},
                       str((aggregate / "z.bin").resolve()):
                       {"bytes": (159 << 20) + 1, "sha256": "0" * 64}}}
        one("aggregate_over_original_global_cap",
            {"refusal": rejected(lambda: inventory(aggregate), "remaining_cap=166723584"),
             "frozen_audit_refusal": rejected(lambda: new.audit_frozen_stdlib(frozen_over), "frozen stdlib total byte envelope")})
        many = fixture / "too_many"; many.mkdir()
        for i in range(4097):
            (many / f"item_{i:04d}").touch(exist_ok=False)
        one("unchanged_4096_file_count_guard",
            {"refusal": rejected(lambda: inventory(many), "stdlib unique bounded inventory")})
        linkroot = fixture / "file_link"; linkroot.mkdir(); (linkroot / "bad").symlink_to(small)
        one("file_symlink_refused",
            {"refusal": rejected(lambda: inventory(linkroot), "stdlib nonordinary file")})
        dirroot = fixture / "directory_link"; dirroot.mkdir()
        (dirroot / "bad").symlink_to(large_root, target_is_directory=True)
        one("directory_symlink_refused",
            {"refusal": rejected(lambda: inventory(dirroot), "stdlib directory links are not admitted")})
        original_fdopen = new.os.fdopen
        def mutation_case(label, replacement):
            target = fixture / (label + ".bin"); target.write_bytes(b"original deterministic bytes")
            original_bytes = target.read_bytes(); state = {"fired": False}
            class Reader:
                def __init__(self, stream):
                    self.stream = stream
                def fileno(self):
                    return self.stream.fileno()
                def read(self, count):
                    data = self.stream.read(count)
                    if replacement == "eof":
                        if data == b"":
                            state["fired"] = True
                            return b"x"
                        return data
                    if not state["fired"]:
                        state["fired"] = True
                        if replacement:
                            target.unlink(); target.write_bytes(original_bytes)
                        else:
                            with target.open("ab") as f:
                                f.write(b"x"); f.flush(); os.fsync(f.fileno())
                    return data
            class Context:
                def __init__(self, fd, *a, **k):
                    self.original = original_fdopen(fd, *a, **k)
                def __enter__(self):
                    return Reader(self.original.__enter__())
                def __exit__(self, *a):
                    return self.original.__exit__(*a)
            new.os.fdopen = Context
            try:
                refusal = rejected(lambda: new.stream_file_pin(target, 1024),
                                   ( "inventory path changed", "inventory file changed during stream") if replacement is True else "inventory stream exact complete length")
            finally:
                new.os.fdopen = original_fdopen
            need(state["fired"], "actual mutation hook fired")
            return refusal
        one("real_append_during_read_refused", {"refusal": mutation_case("append", False)})
        one("same_bytes_path_replacement_refused", {"refusal": mutation_case("replace", True)})
        one("injected_trailing_byte_despite_stable_metadata_refused", {"refusal": mutation_case("injected_eof", "eof")})
    finally:
        sys.setprofile(None)
    need(len(RESULTS) == 16 and not forbidden and
         not any(n == "hepta" or n.startswith("hepta.") for n in sys.modules), "all fixed file-only cases")
    for name, expected in files.items():
        need(pin((root / name).read_bytes()) == expected, "original sources unchanged")
    result = {"schema": "fee-act.stdlib-stream-regression-result.r1", "status": "passed",
              "cases": RESULTS, "case_count": 16, "synthetic_file_IO_only": True,
              "real_R1_failure_not_replayed": True, "actual_R1_libpython_archive_bytes_unknown": True,
              "native_calls": 0, "official_calls": 0, "official_imports": 0,
              "candidate_arithmetic_imports": 0, "control_module_imports": 2,
              "source_before_after": files,
              "CPU_seconds": time.process_time(), "wall_seconds": time.monotonic() - START}
    result_pin = write_json(OUT / "RESULT.json", result)
    write_json(OUT / "CLOSED.json", {"result": result_pin, "native_calls": 0})
    fd = os.open(OUT, os.O_RDONLY | os.O_DIRECTORY); os.fsync(fd); os.close(fd)
    need(time.monotonic() - START < 30, "final file-regression wall")
    print(encode({"status": "passed", "cases": 16, "result": result_pin,
                  "official_calls": 0, "native_calls": 0}).decode(), end="", flush=True)

if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        if OUT is not None:
            try:
                write_json(OUT / "FAILURE.json", {"type": type(exc).__name__, "message": str(exc),
                     "traceback": traceback.format_exc(), "completed_cases": RESULTS,
                     "native_calls": 0, "official_calls": 0})
            except BaseException:
                pass
        traceback.print_exc()
        raise SystemExit(1)
