"""Create only the frozen split preparation source. No Owner/compiler/model/network."""
from pathlib import Path
from hashlib import sha256
import json
import os
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-mm384-split-282018-v2")
SOURCE = ROOT / "prepare_source_v1"
OUT = ROOT / "prepare_materialization_v1"
BUNDLE = Path("/home/qian-qi/.cache/ndu-mm384-split-preparation-282018-v2.bundle.json")
BUNDLE_PIN = {"bytes":5529375,"sha256":"9ce26756cc2d9c1921bf09737e9b72f3e1d0c30d4fdb7fcebdfc82215bc4bb74"}
FREEZE_PIN = {"bytes":2000,"sha256":"62d1fb580876b764f6ef615b9b0f8de17eb835c94225fcbcbccacd92ec52ed2b"}
SOURCE_NAMES = ["CACHE_LINK_PAIRS.json","COMMON_FIXED_BUNDLE.json","MATERIALS.json","SOURCE_DELTA_BUNDLE.json","SOURCE_MAP.template.json","owned_command.py","run_split_prepare.py","split_build_transfer.py","split_git_export.py","split_install.py","split_materials.py","split_pack.py","split_prepare_io.py"]
STAGING = ("prepare_inputs_v1", "received_material_parts_v1", "received_build_parts_v1")
STARTED = time.monotonic()
WORK = STARTED + 90
FINAL = STARTED + 110
DEADLINE = WORK
STATE = {"schema": "hepta.minilm.split-prepare-materialization.v1",
         "complete": False, "first_error": None, "cleanup_errors": [],
         "late_error": None, "inputs": {}, "outputs": [], "compile_only": [],
         "old_top": None, "after_top": None, "root_created": False, "created_dirs": [],
         "source_publication": None, "host": None,
         "read_bytes": 0, "requested_bytes": 0, "read_calls": 0,
         "write_bytes": 0, "write_calls": 0, "opens": 0,
         "metadata_calls": 0, "fsync_calls": 0, "free_calls": 0,
         "candidate_calls": 0, "Owner_calls": 0, "compiler_calls": 0,
         "model_calls": 0, "AUTH_files_created": 0}


def need(ok, rule):
    if not ok:
        raise RuntimeError(rule)


def check():
    need(time.monotonic() < DEADLINE, "absolute_materialization_deadline")


def error(exc, late=False):
    value = {"type": type(exc).__name__, "message": str(exc)[:1600]}
    field = "late_error" if late else "first_error"
    if STATE[field] is None:
        STATE[field] = value
    else:
        STATE["cleanup_errors"].append(value)


def close_all(fds, primary=None):
    raised = primary
    for fd in fds:
        if fd is None:
            continue
        try:
            os.close(fd)
        except BaseException as exc:
            STATE["cleanup_errors"].append({"type": type(exc).__name__, "message": str(exc)[:512]})
            if raised is None:
                raised = exc
    if primary is None and raised is not None:
        raise raised


def sync(fd):
    check()
    STATE["fsync_calls"] += 1
    need(STATE["fsync_calls"] <= 128, "fsync_call_cap")
    os.fsync(fd)


def stamp(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid,
            s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def meta(name, directory=None):
    check()
    STATE["metadata_calls"] += 1
    need(STATE["metadata_calls"] <= 1024, "metadata_call_cap")
    return os.stat(name, dir_fd=directory, follow_symlinks=False)


def opened(name, flags, directory=None, mode=0o600):
    check()
    need(STATE["opens"] < 1024, "open_call_cap")
    fd = os.open(name, flags, mode, dir_fd=directory)
    STATE["opens"] += 1
    return fd


def parent(path):
    path = Path(path)
    need(path.is_absolute() and ".." not in path.parts, "fixed_absolute_path")
    fd = opened("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in path.parts[1:-1]:
            nxt = opened(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, fd)
            old, fd = fd, nxt
            close_all((old,))
        return fd
    except BaseException as exc:
        close_all((fd,), exc)
        raise


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def unique(pairs):
    value = {}
    for k, v in pairs:
        need(k not in value, "duplicate_JSON_key")
        value[k] = v
    return value


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("constant")))


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def read(path, cap):
    d = parent(path)
    fd = None
    first = None
    blocks, digest, size = [], sha256(), 0
    try:
        before = meta(Path(path).name, d)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and 0 <= before.st_size <= cap, "ordinary_bounded_source_file")
        fd = opened(Path(path).name, os.O_RDONLY | os.O_NOFOLLOW, d)
        need(stamp(os.fstat(fd)) == stamp(before), "opened_source_identity")
        while size < before.st_size:
            check()
            amount = min(1 << 20, before.st_size - size)
            need(STATE["requested_bytes"] + amount <= 64 << 20
                 and STATE["read_bytes"] + amount <= 64 << 20
                 and STATE["read_calls"] < 4096, "materialization_read_budget")
            STATE["requested_bytes"] += amount
            STATE["read_calls"] += 1
            block = os.read(fd, amount)
            STATE["read_bytes"] += len(block)
            need(block, "premature_source_EOF")
            size += len(block)
            digest.update(block)
            blocks.append(block)
        need(STATE["requested_bytes"] + 1 <= 64 << 20
             and STATE["read_bytes"] + 1 <= 64 << 20
             and STATE["read_calls"] < 4096, "EOF_read_budget")
        STATE["requested_bytes"] += 1
        STATE["read_calls"] += 1
        tail = os.read(fd, 1)
        STATE["read_bytes"] += len(tail)
        need(tail == b"" and stamp(os.fstat(fd)) == stamp(before)
             and stamp(meta(Path(path).name, d)) == stamp(before), "complete_stable_source")
    except BaseException as exc:
        first = exc
        raise
    finally:
        close_all((fd, d), first)
    raw = b"".join(blocks)
    return raw, {"pin": {"bytes": size, "sha256": digest.hexdigest()}, "metadata": stamp(before)}


def disk():
    check()
    STATE["free_calls"] += 1
    need(STATE["free_calls"] <= 128, "free_call_cap")
    value = os.statvfs(ROOT.parent)
    available = value.f_bavail * value.f_frsize
    required = (12 << 30) + ((16 << 20) - STATE["write_bytes"])
    need(available >= required, "original_12GiB_floor_plus_auxiliary_write_headroom")
    STATE["latest_free"] = {"available": available, "required": required, "reservation": False}


def top():
    d = parent(ROOT)
    fd = None
    first = None
    try:
        try:
            row = meta(ROOT.name, d)
        except FileNotFoundError:
            return None
        need(stat.S_ISDIR(row.st_mode) and row.st_uid == os.getuid()
             and row.st_mode & 0o7777 == 0o700, "private_owned_existing_root")
        fd = opened(ROOT.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, d)
        need(stamp(os.fstat(fd)) == stamp(row), "root_descriptor_identity")
        entries = {}
        with os.scandir(fd) as it:
            for item in it:
                need(len(entries) < 64, "bounded_root_top")
                entries[item.name] = stamp(meta(item.name, fd))
        return {"identity": stamp(row)[:5], "metadata": stamp(row), "entries": entries}
    except BaseException as exc:
        first = exc
        raise
    finally:
        close_all((fd, d), first)


def new_dir(path):
    d = parent(path)
    first = None
    try:
        check()
        os.mkdir(Path(path).name, 0o700, dir_fd=d)
        STATE["created_dirs"].append(str(path))
        sync(d)
    except BaseException as exc:
        first = exc
        raise
    finally:
        close_all((d,), first)


def put(path, raw):
    check()
    need(len(raw) + STATE["write_bytes"] <= 16 << 20
         and len(STATE["outputs"]) < 24, "fixed_materialization_write_budget")
    disk()
    d = parent(path)
    fd = None
    first = None
    row = {"path": str(path), "expected_pin": pin(raw), "written_bytes": 0,
           "pin": None, "metadata": None, "complete": False}
    try:
        fd = opened(Path(path).name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, d)
        STATE["outputs"].append(row)
        view = memoryview(raw)
        while view:
            check()
            need(STATE["write_calls"] < 4096, "write_call_cap")
            STATE["write_calls"] += 1
            count = os.write(fd, view)
            STATE["write_bytes"] += count
            row["written_bytes"] += count
            need(0 < count <= len(view), "write_progress")
            view = view[count:]
        os.fchmod(fd, 0o600)
        sync(fd)
        row["pin"], row["metadata"] = pin(raw), stamp(os.fstat(fd))
        need(row["metadata"][5] == 1 and row["metadata"][2] & 0o7777 == 0o600,
             "new_independent_regular_source")
        sync(d)
    except BaseException as exc:
        first = exc
        raise
    finally:
        close_all((fd, d), first)
    copied, observed = read(path, len(raw))
    need(copied == raw and observed == {"pin": row["pin"], "metadata": row["metadata"]},
         "full_destination_byte_and_metadata_readback")
    row["complete"] = True
    return row


def main():
    global DEADLINE
    config = None
    sources = None
    try:
        need(__debug__ and len(sys.argv) == 2 and sys.byteorder == "little"
             and sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1,
             "isolated_control_invocation")
        raw = sys.stdin.buffer.read(65537)
        need(len(raw) <= 65536 and pin(raw)["sha256"] == sys.argv[1],
             "exact_small_approved_request")
        STATE["config_pin"] = pin(raw)
        config = decode(raw)
        need(set(config) == {"schema", "approved", "source_review_complete", "source_publication",
                            "host", "hostname", "control_version", "bundle_path", "bundle_pin",
                            "source_root", "source_freeze"}
             and config["schema"] == "hepta.minilm.split-prepare-materialization-request.v1"
             and config["approved"] is True and config["source_review_complete"] is True
             and type(config["source_publication"]) is str and len(config["source_publication"]) == 40
             and set(config["source_publication"]) <= set("0123456789abcdef")
             and config["source_publication"] != "0" * 40
             and config["bundle_path"] == str(BUNDLE) and config["bundle_pin"] == BUNDLE_PIN
             and config["source_root"] == str(SOURCE) and config["source_freeze"] == FREEZE_PIN,
             "approved_exact_materializer_request")
        host = config["host"]
        need(host in ("desktop", "rog") and os.uname().machine == "x86_64"
             and config["hostname"] == os.uname().nodename
             and config["control_version"] == sys.version
             and sys.executable == ("/usr/bin/python3.12" if host == "desktop"
                                    else "/usr/bin/python3.14"), "actual_selected_host")
        STATE["host"], STATE["source_publication"] = host, config["source_publication"]
        raw, row = read(BUNDLE, 8 << 20)
        need(row["pin"] == BUNDLE_PIN, "entire_fixed_source_bundle")
        STATE["inputs"]["bundle"] = row
        STATE["bundle_full_byte_checks"] = 1
        bundle = decode(raw)
        need(bundle["schema"] == "hepta.minilm.split-preparation-source-bundle.v1"
             and bundle["root"] == str(ROOT) and bundle["source_root"] == str(SOURCE)
             and type(bundle["files"]) is dict and len(bundle["files"]) == 14
             and set(bundle["files"]) == set(SOURCE_NAMES) | {"SOURCE_FREEZE.json"},
             "complete_fixed_bundle_members")
        sources = {}
        for name in sorted(bundle["files"]):
            need(Path(name).name == name and name not in (".", "..") and "\\" not in name,
                 "flat_fixed_source_member")
            item = bundle["files"][name]
            need(set(item) == {"encoding", "pin", "content"} and item["encoding"] == "utf-8"
                 and type(item["content"]) is str, "exact_bundle_row")
            data = item["content"].encode("utf-8")
            need(len(data) <= 4 << 20 and pin(data) == item["pin"], "each_entire_source_pin")
            sources[name] = data
        need(sum(map(len, sources.values())) == bundle["source_bytes"]
             and bundle["source_bytes"] <= 8 << 20, "bounded_source_payload")
        freeze_raw = sources["SOURCE_FREEZE.json"]
        need(pin(freeze_raw) == FREEZE_PIN and len(freeze_raw) <= 65536, "actual_prepare_freeze")
        freeze = decode(freeze_raw)
        need(freeze["schema"] == "hepta.minilm.split-preparation-freeze.v1"
             and freeze["source_root"] == str(SOURCE)
             and freeze["files"] == {name: pin(data) for name, data in sources.items()
                                      if name != "SOURCE_FREEZE.json"}, "exact_thirteen_file_freeze")
        for name, data in sources.items():
            if name.endswith(".py"):
                check()
                compile(data, str(SOURCE / name), "exec", dont_inherit=True)
                STATE["compile_only"].append(name)
        need(len(STATE["compile_only"]) == 8, "eight_compile_only_before_first_write")
        again, second = read(BUNDLE, 8 << 20)
        need(second == row and again == raw, "source_bundle_second_whole_prewrite_read")
        STATE["bundle_full_byte_checks"] += 1
        STATE["old_top"] = top()
        old = STATE["old_top"]
        need(old is None, "new_common_cache_root_absent_before_first_write")
        new_names = {SOURCE.name, OUT.name} | set(STAGING)
        need(old is None or not set(old["entries"]) & new_names, "all_destinations_create_only")
        need((0 if old is None else len(old["entries"])) + len(new_names) <= 64,
             "complete_top_inventory_fits_before_first_write")
        disk()
        if old is None:
            new_dir(ROOT)
            STATE["root_created"] = True
        new_dir(SOURCE)
        new_dir(OUT)
        for name in STAGING:
            new_dir(ROOT / name)
        for name, data in sources.items():
            put(SOURCE / name, data)
        STATE["source_freeze"] = FREEZE_PIN
        STATE["source_count"] = 14
        STATE["new_empty_input_directories"] = list(STAGING)
    except BaseException as exc:
        error(exc)
    finally:
        DEADLINE = FINAL
        try:
            if "bundle" in STATE["inputs"]:
                _, after = read(BUNDLE, 8 << 20)
                need(after == STATE["inputs"]["bundle"], "source_bundle_third_whole_read")
                STATE["bundle_full_byte_checks"] += 1
            if STATE["outputs"]:
                actual_names = set()
                d = parent(SOURCE)
                fd = None
                primary = None
                try:
                    fd = opened(SOURCE.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, d)
                    with os.scandir(fd) as it:
                        for item in it:
                            need(len(actual_names) < 14, "bounded_exact_source_inventory")
                            actual_names.add(item.name)
                except BaseException as exc:
                    primary = exc
                    raise
                finally:
                    close_all((fd, d), primary)
                expected_created = {Path(x["path"]).name for x in STATE["outputs"]}
                need(actual_names == expected_created, "exact_materialized_source_prefix")
                for written in STATE["outputs"]:
                    _, observed = read(written["path"], 4 << 20)
                    need(written["complete"] and observed == {
                        "pin": written["pin"], "metadata": written["metadata"]},
                        "complete_source_second_readback")
            after = top()
            old = STATE["old_top"]
            if old is not None:
                need(after is not None and after["identity"] == old["identity"],
                     "same_existing_root_identity")
                for name, expected in old["entries"].items():
                    need(after["entries"].get(name) == expected, "old_top_member_preserved")
            if after is not None and config is not None:
                expected_new = {SOURCE.name, OUT.name} | set(STAGING)
                old_names = set() if old is None else set(old["entries"])
                need(set(after["entries"]) - old_names <= expected_new, "only_declared_new_directories")
            STATE["after_top"] = after
            need(not STATE["cleanup_errors"], "no_descriptor_cleanup_error")
        except BaseException as exc:
            error(exc)
        STATE["complete"] = STATE["first_error"] is None and not STATE["cleanup_errors"]
        STATE["elapsed_seconds_before_outputs"] = time.monotonic() - STARTED
        if str(OUT) in STATE["created_dirs"]:
            try:
                snapshot = encode(STATE)
                need(len(snapshot) <= 1 << 20, "bounded_materialization_receipt")
                receipt = put(OUT / "RESULT.json", snapshot)
                files = {Path(x["path"]).relative_to(ROOT).as_posix():
                         {"pin": x["pin"], "metadata": x["metadata"]}
                         for x in STATE["outputs"] if x["complete"]}
                mf = encode({"schema": "hepta.minilm.split-materialization-manifest.v1",
                    "files": files, "source_freeze": FREEZE_PIN, "stage_passed": STATE["complete"],
                    "complete_observed_prefix": True})
                need(len(mf) <= 65536, "bounded_materialization_manifest")
                put(OUT / "OUTPUT_MANIFEST.json", mf)
                need(not STATE["cleanup_errors"], "no_late_close_failure")
                disk()
                STATE["result_pin"] = receipt["pin"]
            except BaseException as exc:
                error(exc, late=True)
        passed = STATE["complete"] and STATE["late_error"] is None and not STATE["cleanup_errors"]
        summary = encode({"schema": "hepta.minilm.split-materialization-summary.v1",
            "passed": passed, "result_pin": STATE.get("result_pin"),
            "source_freeze": FREEZE_PIN, "source_count": STATE.get("source_count"),
            "first_error": STATE["first_error"], "late_error": STATE["late_error"],
            "cleanup_errors": STATE["cleanup_errors"], "compile_only": STATE["compile_only"],
            "created_dirs": STATE["created_dirs"], "output_prefix": STATE["outputs"],
            "read_bytes": STATE["read_bytes"], "requested_bytes": STATE["requested_bytes"],
            "write_bytes": STATE["write_bytes"], "elapsed_seconds": time.monotonic() - STARTED,
            "Owner_calls": 0, "compiler_calls": 0, "model_calls": 0, "AUTH_files_created": 0})
        need(len(summary) <= 1 << 20, "bounded_materializer_stdout")
        check()
        need(sys.stdout.buffer.write(summary) == len(summary), "complete_materialization_stdout")
        sys.stdout.buffer.flush()
        check()
        return 0 if passed else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except BaseException as exc:
        error(exc, late=True)
        raw = encode({"schema": "hepta.minilm.split-materialization-late-failure.v1",
                      "complete": False, "state": STATE})
        if len(raw) <= 1 << 20:
            sys.stdout.buffer.write(raw)
            sys.stdout.buffer.flush()
        raise SystemExit(2)
