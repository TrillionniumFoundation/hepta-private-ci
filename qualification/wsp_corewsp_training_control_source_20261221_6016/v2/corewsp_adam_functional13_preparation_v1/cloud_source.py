"""SOURCE_ONLY normal-private envelope; no metadata result is fabricated."""
from __future__ import annotations
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import resource
import stat
import struct
import sys
import time
import traceback
import zipfile
sys.dont_write_bytecode = True
KEY = "wsp601614-corewsp-adam-qual13-colab-20261221-v1"
CONFIG = {"status": "UNBOUND_COMPLETED_METADATA_REQUIRED"}
FILE_CAP, ZIP_CAP, TERMINAL_CAP = 4194304, 4194304, 131072
MAX_MEMBERS, PREFIX_CAP = 272, 3407872

def need(ok, message):
    if not bool(ok):
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()

def safe_relative(name):
    p = PurePosixPath(name)
    need(type(name) is str and name and not p.is_absolute()
         and str(p) == name and ".." not in p.parts and "\\" not in name,
         "fixed safe relative path")
    return p

def read_whole(path, pin=None, cap=FILE_CAP):
    path = Path(path)
    need(path.is_absolute() and not path.is_symlink(), "real absolute file")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        before = os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= cap, "single bounded regular file")
        raw = f.read(before.st_size + 1)
        after = os.fstat(f.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(len(raw) == before.st_size and all(getattr(before, k) == getattr(after, k)
                                          for k in fields), "stable whole bytes")
    if pin is not None:
        need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "full fixed pin")
    return raw

def save_new(path, raw, cap=FILE_CAP):
    need(len(raw) <= cap, "bounded output bytes")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    written = 0
    try:
        while written < len(raw):
            n = os.write(fd, raw[written:])
            need(type(n) is int and 0 < n <= len(raw)-written, "positive exact write")
            written += n
        os.fsync(fd)
    finally:
        os.close(fd)
    need(read_whole(path, cap=cap) == raw, "full output readback")
    return {"bytes": len(raw), "sha256": sha(raw)}

def unpack_exact(raw, preparation, expected):
    need(0 < len(expected) <= 48, "bounded preparation namespace")
    preparation.mkdir(mode=0o700, exist_ok=False)
    total = 0
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        need(len(infos) == len(expected) == len({i.filename for i in infos})
             and {i.filename for i in infos} == set(expected), "complete exact members")
        for info in infos:
            name = str(safe_relative(info.filename))
            need(not info.is_dir() and stat.S_IFMT(info.external_attr >> 16)
                 in (0, stat.S_IFREG), "regular original member")
            pin = expected[name]
            need(info.file_size == pin["bytes"] <= 1048576, "bounded original member size")
            data = z.read(info)
            need(len(data) == pin["bytes"] and sha(data) == pin["sha256"], "member full pin")
            total += len(data)
            need(total <= FILE_CAP, "total private preparation bytes")
            dest = preparation / name
            for parent in reversed(dest.parents):
                if parent == preparation or preparation in parent.parents:
                    if not parent.exists():
                        parent.mkdir(mode=0o700, exist_ok=False)
                    need(parent.is_dir() and not parent.is_symlink(), "real created parent")
            save_new(dest, data, 1048576)
    return {"members": len(expected), "bytes": total, "all_bytes_verified": True}

def process_gate():
    expected = {resource.RLIMIT_CPU: (45, 46), resource.RLIMIT_AS: (1073741824,)*2,
                resource.RLIMIT_FSIZE: (4194304,)*2, resource.RLIMIT_NOFILE: (64,)*2,
                resource.RLIMIT_CORE: (0, 0)}
    actual = {str(k): list(resource.getrlimit(k)) for k in expected}
    need(all(resource.getrlimit(k) == v for k, v in expected.items()), "ordinary private profile")
    need(len(os.sched_getaffinity(0)) == 1 and os.getpriority(os.PRIO_PROCESS, 0) == 15,
         "one CPU and nice15")
    need(sys.implementation.name == "cpython" and sys.byteorder == "little"
         and os.uname().sysname == "Linux" and os.uname().machine == "x86_64"
         and struct.calcsize("P") == struct.calcsize("L") == 8, "fixed parser host class")
    pin = CONFIG["python"]
    need(Path(sys.executable).resolve() == Path(pin["path"]), "exact interpreter origin")
    read_whole(pin["path"], pin, 33554432)
    return {"rlimits": actual, "affinity": sorted(os.sched_getaffinity(0)), "nice": 15,
            "python": pin, "new_child_processes": 0, "independent_watchdog": False}

def error(stage, exc):
    return {"stage": stage, "type": type(exc).__name__, "message": str(exc)[:2000],
            "traceback": traceback.format_exc()[-8000:]}

def archive_prefix(work):
    # Only this request's originals, never a recursive archive of itself.
    entries, total = [], 0
    for rel in ("CLAIM.json", "CLOUD_BEFORE.json", "ENTRY_RESULT.json"):
        p = work / rel
        if p.exists() or p.is_symlink():
            entries.append((rel, p))
    science = work / "scientific"
    if science.exists():
        need(science.is_dir() and not science.is_symlink(), "real scientific prefix")
        for root, dirs, files in os.walk(science, followlinks=False):
            need(len(dirs) + len(files) <= MAX_MEMBERS, "bounded prefix directory")
            for name in dirs:
                need(not (Path(root)/name).is_symlink(), "no linked prefix directory")
            for name in files:
                p = Path(root) / name
                rel = str(p.relative_to(work))
                safe_relative(rel)
                entries.append((rel, p))
                need(len(entries) <= MAX_MEMBERS, "bounded prefix file count")
    need(len({name for name, _ in entries}) == len(entries), "unique prefix paths")
    contents, manifest = [], []
    for name, path in sorted(entries):
        raw = read_whole(path, cap=1048576)
        total += len(raw)
        need(total <= PREFIX_CAP, "all retained raw prefixes bounded")
        contents.append((name, raw))
        manifest.append({"path": name, "bytes": len(raw), "sha256": sha(raw)})
    manifest_raw = canonical({"schema": "corewsp-functional13-prefix-archive-v1",
        "key": KEY, "all_originals": manifest, "raw_bytes": total,
        "contents_may_include_partial_or_failed_files": True,
        "success_is_not_inferred_from_presence": True,
        "source_and_provenance_referenced_by_config_not_repeated": True})
    need(len(manifest_raw) <= TERMINAL_CAP, "archive manifest reserve")
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as z:
        for name, raw in contents + [("ARCHIVE_MANIFEST.json", manifest_raw)]:
            zi = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            zi.external_attr = (stat.S_IFREG | 0o600) << 16
            z.writestr(zi, raw)
    rawzip = b.getvalue()
    need(len(rawzip) <= ZIP_CAP, "fixed output ZIP <=4MiB")
    with zipfile.ZipFile(io.BytesIO(rawzip)) as z:
        need(len(z.infolist()) == len(contents)+1, "complete archive namespace")
        for name, raw in contents:
            need(z.read(name) == raw, "every retained prefix roundtrip")
        need(z.read("ARCHIVE_MANIFEST.json") == manifest_raw, "archive manifest roundtrip")
    return {"archive": save_new(work/"OUTPUTS.zip", rawzip, ZIP_CAP),
            "manifest": {"bytes": len(manifest_raw), "sha256": sha(manifest_raw)},
            "raw_file_count": len(contents), "raw_bytes": total,
            "complete_whole_byte_archive_readback": True}

def main():
    cpu0, wall0 = time.process_time(), time.monotonic()
    work, private, process, transport = None, None, None, None
    errors, entry_outcome, archive = [], None, None
    stage, attempted, returned, code, unchanged = "source_unbound_gate", False, False, None, False
    try:
        need(CONFIG.get("status") == "FROZEN_ACTUAL_METADATA_BOUND"
             and CONFIG["key"] == KEY, "SOURCE_ONLY: actual completed metadata still required")
        need(sha(canonical({k:v for k,v in CONFIG.items() if k != "config_sha256"}))
             == CONFIG["config_sha256"], "complete frozen bootstrap config")
        provider_work = Path.cwd().resolve()
        need(str(provider_work).startswith("/content/") and provider_work.is_dir(),
             "ordinary private provider work")
        work = provider_work / KEY
        work.mkdir(mode=0o700, exist_ok=False)
        save_new(work/"CLAIM.json", canonical({"key": KEY, "pid": os.getpid(),
            "config_sha256": CONFIG["config_sha256"], "no_automatic_replay": True}))
        stage = "ordinary_process_gate"
        process = process_gate()
        private = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]).resolve(strict=True)
        need(private.is_absolute() and private.is_dir(), "official private input root")
        stage = "all_source_and_provenance_bytes"
        original = read_whole(private/"SOURCE_PREPARATION.zip", CONFIG["private_bundle"])
        preparation = work / "preparation"
        transport = unpack_exact(original, preparation, CONFIG["members"])
        entry_raw = read_whole(preparation/"entry.py", CONFIG["entry_pin"])
        read_whole(preparation/"PROTOCOL_FROZEN.json", CONFIG["protocol_pin"])
        save_new(work/"CLOUD_BEFORE.json", canonical({"key": KEY,
            "process": process, "transport": transport, "private_bundle": CONFIG["private_bundle"],
            "entry": CONFIG["entry_pin"], "protocol": CONFIG["protocol_pin"],
            "same_process_entry": True, "no_real_fixture_input": True}))
        stage = "single_synthetic_entry"
        os.chdir(work); sys.argv = [str(preparation/"entry.py")]
        attempted = True
        try:
            exec(compile(entry_raw, str(preparation/"entry.py"), "exec", dont_inherit=True),
                 {"__name__": "__main__", "__file__": str(preparation/"entry.py"),
                  "__package__": None, "__loader__": None})
        except SystemExit as exc:
            need(exc.code is None or type(exc.code) is int, "integer entry termination")
            code = 0 if exc.code is None else exc.code
        else:
            code = 0
        returned = True
    except BaseException as exc:
        errors.append(error(stage, exc))
    finally:
        if work is not None:
            try:
                if private is not None:
                    read_whole(private/"SOURCE_PREPARATION.zip", CONFIG["private_bundle"])
                    unchanged = True
            except BaseException as exc:
                errors.append(error("private_original_unchanged", exc))
            try:
                ep = work / "ENTRY_RESULT.json"
                if ep.exists():
                    entry_outcome = json.loads(read_whole(ep, cap=TERMINAL_CAP))
            except BaseException as exc:
                errors.append(error("entry_original_readback", exc))
            try:
                archive = archive_prefix(work)
            except BaseException as exc:
                errors.append(error("complete_original_prefix_archive", exc))
    completed = bool(attempted and returned and code == 0 and unchanged and archive
        and archive["complete_whole_byte_archive_readback"] and entry_outcome
        and entry_outcome.get("key") == KEY and entry_outcome.get("entry_completed") is True
        and entry_outcome.get("scientific_completed") is True
        and entry_outcome.get("source_and_provenance_unchanged") is True
        and not entry_outcome.get("errors") and entry_outcome.get("denied", {}).get("count") == 0
        and entry_outcome.get("closeout", {}).get("all_evidence_closed_and_readback") is True
        and not errors)
    result = {"schema": "corewsp-functional13-normal-private-source-v1", "key": KEY,
        "scientific_completed": completed, "entry_attempted": attempted,
        "entry_returned": returned, "entry_exit_code": code, "errors": errors,
        "original_private_bytes_unchanged": unchanged, "archive": archive,
        "process": process, "new_subprocesses": 0, "source_is_independent_watchdog": False,
        "official_provider_terminal_input_and_resource_attestations_required": True,
        "process_CPU_snapshot_before_terminal": time.process_time(),
        "source_CPU_increment_before_terminal": time.process_time()-cpu0,
        "source_wall_before_terminal": time.monotonic()-wall0,
        "hard_kill_can_prevent_finalization": True,
        "same_identity_reconciliation_only": True, "no_automatic_retry": True,
        "real_fixture_training_admitted": False}
    if work is not None:
        save_new(work/"CLOUD_SOURCE_RESULT.json", canonical(result), TERMINAL_CAP)
    print(json.dumps({"key": KEY, "scientific_completed": completed,
                      "entry_attempted": attempted, "errors": errors}, sort_keys=True), flush=True)
    return 0 if completed else 2

if __name__ == "__main__":
    raise SystemExit(main())
