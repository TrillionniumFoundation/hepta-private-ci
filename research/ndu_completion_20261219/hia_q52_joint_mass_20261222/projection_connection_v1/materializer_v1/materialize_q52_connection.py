"""Two-phase create-only Q52 bridge materialization; no candidate execution.
Success requires original H0 plus final stdout and the pinned receipt. The receipt
precedes its own final close; any later close/error makes stdout/H fail.
"""
import base64
import hashlib
import json
import os
from pathlib import PurePosixPath
import stat
import sys
import time

ROOT = "/home/qian-qi/.cache/ndu-q52-projection-hia-282018167c22-v1"
PARENT = "/home/qian-qi/.cache"
LEAF = "ndu-q52-projection-hia-282018167c22-v1"
SOURCE = ROOT + "/source_v1"
AUTH_NAME = "AUTH_v1.json"
SOURCE_RECEIPT = "SOURCE_RECEIPT.json"
AUTH_RECEIPT = "AUTH_RECEIPT.json"
RECEIPT_NAME = None
PHASE = None
ALLOW_RECEIPT = False
BUNDLE_PIN = {"bytes": 1007743, "sha256": "1368c782943ec7f6f5407906de05280d2a37f687c131241039eabc2c8a91e53e"}
FREEZE_PIN = {"bytes": 4406, "sha256": "b67bc53a0bce9af5764270fce1db15f30d6be1089753ed50540692d36c976caa"}
AUTH_TEMPLATE_PIN = {"bytes": 1790, "sha256": "edeebe74e7a10b71dbcf0a982ca8305d6abe5276c24f6a57e74834d9aaa05489"}
AUTH_TEMPLATE_RAW = "{\n  \"schema\": \"hepta.q52-connect.AUTH.v1\",\n  \"approved\": false,\n  \"source_review_complete\": false,\n  \"materialization_complete\": false,\n  \"hia_binding_review_complete\": false,\n  \"source_publication\": null,\n  \"source_root\": \"/home/qian-qi/.cache/ndu-q52-projection-hia-282018167c22-v1/source_v1\",\n  \"output_root\": \"/home/qian-qi/.cache/ndu-q52-projection-hia-282018167c22-v1/run_v1\",\n  \"source_freeze\": {\n    \"bytes\": 4406,\n    \"sha256\": \"b67bc53a0bce9af5764270fce1db15f30d6be1089753ed50540692d36c976caa\"\n  },\n  \"limits\": {\n    \"H_seconds\": 300,\n    \"work_seconds\": 240,\n    \"final_seconds\": 285,\n    \"memory_bytes\": 1073741824,\n    \"cpu_percent\": 100,\n    \"rustc_seconds\": 120,\n    \"harness_seconds\": 30,\n    \"Owner_commands\": 2\n  },\n  \"compiler_profile\": {\n    \"bytes\": 64682,\n    \"sha256\": \"76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4\"\n  },\n  \"hia_actual_publication\": \"1aa484805fa95b276aa2a3a3322f6c3b5644676f\",\n  \"purpose\": \"New saved-Receipt -> safe adapter -> exact HIA ABI connection only; no projection rerun, model, Cargo, old workload replay or claimed performance improvement.\",\n  \"accepted_original_projection_actual\": \"fbb9dacfbea6be2fd4c5f16727da9874cc98457a\",\n  \"Owner_source\": \"f63107c6786ada223029e7ea0a572b5ed796f783\",\n  \"binding_scope\": \"Exact published ELF and five actual originals, including explicit caller/loader/SafeCore limitations; this flag does not assert full retention of every HIA proof/cost dependency.\",\n  \"fixed_counts\": {\n    \"adapter\": 24,\n    \"FFI\": 19,\n    \"original_failed_receipts_without_FFI\": 5,\n    \"projection\": 0,\n    \"old_wire_cases\": 0,\n    \"Owner\": 2\n  },\n  \"unknown_start_policy\": \"Keep exact logical idempotency key and original receipt identity; no new-key repeat of an unknown or completed job.\",\n  \"actual\": null\n}\n".encode("utf-8")
INPUT_CAP, READ_CAP, WRITE_CAP = 1 << 20, 4 << 20, 1 << 20
READ_CALL_CAP, WRITE_CALL_CAP, OPEN_CAP = 2048, 256, 512
FSYNC_CAP, STAT_CAP, LIST_CAP, LIVE_FD_CAP = 128, 4096, 128, 16
SOURCE_BYTES, SOURCE_COUNT, PY_COUNT = 936872, 31, 8
START = time.monotonic()
WORK_END, FINAL_END = START + 90, START + 110
IO = {"read_requested_bytes": 0, "read_returned_bytes": 0, "read_calls": 0,
      "write_bytes": 0, "write_calls": 0, "opens": 0, "close_attempts": 0,
      "closes": 0, "fsyncs": 0, "stats": 0, "listings": 0, "peak_owned_fds": 0}
CLEANUP, LIVE, DIRS = [], {}, {}
STATE = {"schema": "hepta.q52-connect.create-only-materialization.v1",
    "phase": None, "phase_complete": False, "source_materialization_complete": False,
    "authority_materialization_complete": False, "first_error": None, "errors": [],
    "bundle": BUNDLE_PIN, "freeze": FREEZE_PIN, "authority": None,
    "source_publication": None, "compile_only": [], "created": [],
    "root_before": None, "readbacks": {}, "source_files": SOURCE_COUNT,
    "source_bytes": SOURCE_BYTES, "candidate_exec": False, "candidate_import": False,
    "network": False, "subprocesses": 0, "models": 0, "fits": 0,
    "old_qualifications_replayed": False, "run_v1_created": False,
    "accepted_source": None, "source_receipt_observations": {}, "directory_identities": {},
    "receipt_is_not_sufficient_without_final_H_and_stdout": True}


def need(ok, rule):
    if not ok:
        raise ValueError(rule)


def clock(deadline):
    need(time.monotonic() < deadline, "absolute_materialization_deadline")


def err(exc):
    row = {"type": type(exc).__name__, "message": str(exc)[:2000]}
    if STATE["first_error"] is None:
        STATE["first_error"] = row
    if len(STATE["errors"]) < 64:
        STATE["errors"].append(row)


def unique(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "duplicate_JSON_key")
        out[key] = value
    return out


def decode(raw):
    return json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=unique,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite_JSON")))


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii") + b"\n"


def same(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a) == set(b) and all(same(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return a == b


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def hexval(value, width):
    return (type(value) is str and len(value) == width
            and set(value) <= set("0123456789abcdef") and value != "0" * width)


def stamp(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid,
            s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]


def stated(name, parent=None):
    need(IO["stats"] < STAT_CAP, "stat_cap")
    IO["stats"] += 1
    return os.stat(name, dir_fd=parent, follow_symlinks=False)


def absent(name, parent):
    try:
        stated(name, parent)
    except FileNotFoundError:
        return
    raise ValueError("create_only_target_already_exists:" + name)


def opened(name, flags, mode=0o600, parent=None):
    need(IO["opens"] < OPEN_CAP and len(LIVE) < LIVE_FD_CAP, "explicit_open_cap")
    IO["opens"] += 1
    fd = os.open(name, flags | os.O_NOFOLLOW | os.O_CLOEXEC, mode, dir_fd=parent)
    need(fd not in LIVE, "unique_owned_descriptor")
    LIVE[fd] = str(name)
    IO["peak_owned_fds"] = max(IO["peak_owned_fds"], len(LIVE))
    return fd


def closed(fd, primary=None):
    if fd is None:
        return primary
    need(fd in LIVE, "only_once_owned_descriptor_close")
    label = LIVE.pop(fd)
    IO["close_attempts"] += 1
    try:
        os.close(fd)
        IO["closes"] += 1
    except BaseException as exc:
        CLEANUP.append({"descriptor": label, "type": type(exc).__name__,
                        "message": str(exc)[:1000]})
        return primary if primary is not None else exc
    return primary


def synced(fd):
    need(IO["fsyncs"] < FSYNC_CAP, "fsync_cap")
    IO["fsyncs"] += 1
    os.fsync(fd)


def listed(fd):
    need(IO["listings"] < LIST_CAP, "directory_listing_cap")
    IO["listings"] += 1
    names = os.listdir(fd)
    need(len(names) <= 64 and len(set(names)) == len(names), "bounded_directory_entries")
    return sorted(names)


def ordinary_directory(fd, private=False):
    s = os.fstat(fd)
    need(stat.S_ISDIR(s.st_mode), "ordinary_open_directory")
    if private:
        need(s.st_uid == os.geteuid() and stat.S_IMODE(s.st_mode) == 0o700,
             "owned_private_directory_mode")
    return stamp(s)


def ordinary_file(s, length):
    need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1
         and s.st_uid == os.geteuid() and stat.S_IMODE(s.st_mode) == 0o600
         and s.st_size == length, "owned_mode600_single_link_regular_file")


def read_bytes(fd, amount, deadline):
    clock(deadline)
    need(0 < amount <= 65536 and IO["read_calls"] < READ_CALL_CAP
         and IO["read_requested_bytes"] + amount <= READ_CAP, "reserved_read_cap")
    IO["read_calls"] += 1
    IO["read_requested_bytes"] += amount
    raw = os.read(fd, amount)
    IO["read_returned_bytes"] += len(raw)
    return raw


def stdin_bytes():
    raw = bytearray()
    while True:
        part = read_bytes(0, min(65536, INPUT_CAP + 1 - len(raw)), WORK_END)
        raw.extend(part)
        need(len(raw) <= INPUT_CAP, "whole_stdin_cap")
        if not part:
            return bytes(raw)


def validate():
    global PHASE, RECEIPT_NAME
    need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == 1
         and sys.flags.no_site == 1 and sys.flags.dont_write_bytecode == 1
         and sys.executable == "/usr/bin/python3.14"
         and sys.version_info[:3] == (3, 14, 4) and len(sys.argv) == 4
         and sys.argv[0] == "-c", "fixed_system_python314_isolated_code_entry")
    PHASE = sys.argv[1]
    need(PHASE in ("source", "authority") and sys.argv[2].isdigit()
         and str(int(sys.argv[2])) == sys.argv[2] and hexval(sys.argv[3], 64),
         "fixed_phase_AUTH_length_and_whole_stdin_SHA")
    auth_length = int(sys.argv[2])
    need(0 < auth_length <= 65536, "bounded_actual_AUTH_segment")
    RECEIPT_NAME = SOURCE_RECEIPT if PHASE == "source" else AUTH_RECEIPT
    STATE["phase"] = PHASE
    raw = stdin_bytes()
    STATE["stdin"] = pin(raw)
    need(STATE["stdin"]["sha256"] == sys.argv[3], "whole_exact_request_stdin_SHA")
    prefix = ('{"schema":"hepta.q52-connect.materializer-input.v1","phase":"' +
              PHASE + '","bundle":').encode("ascii")
    delimiter = b',"qualification_AUTH":'
    after_auth = b',"preparation":'
    start, end = len(prefix), len(prefix) + BUNDLE_PIN["bytes"]
    need(raw.startswith(prefix) and raw[end:end+len(delimiter)] == delimiter,
         "exact_prefix_and_known_bundle_length")
    body = raw[start:end]
    need(pin(body) == BUNDLE_PIN, "whole_original_unescaped_bundle_pin")
    astart = end + len(delimiter)
    aend = astart + auth_length
    need(raw[aend:aend+len(after_auth)] == after_auth and raw.endswith(b"}\n"),
         "exact_AUTH_length_delimiter_and_suffix")
    auth_raw = raw[astart:aend]
    prep_raw = raw[aend+len(after_auth):-2]
    item, bundle, auth, prep = decode(raw), decode(body), decode(auth_raw), decode(prep_raw)
    need(type(item) is dict and set(item) ==
         {"schema", "phase", "bundle", "qualification_AUTH", "preparation"}
         and item["schema"] == "hepta.q52-connect.materializer-input.v1"
         and item["phase"] == PHASE and same(item["bundle"], bundle)
         and same(item["qualification_AUTH"], auth) and same(item["preparation"], prep),
         "whole_duplicate_key_rejecting_JSON_matches_all_raw_segments")
    need(type(prep) is dict and set(prep) == {"schema", "phase", "approved",
         "source_review_complete", "source_publication", "source_freeze", "accepted_source"}
         and prep["schema"] == "hepta.q52-connect.preparation-authority.v1"
         and prep["phase"] == PHASE and prep["approved"] is prep["source_review_complete"] is True
         and hexval(prep["source_publication"], 40) and same(prep["source_freeze"], FREEZE_PIN),
         "Root_source_only_preparation_authority")
    STATE["source_publication"] = prep["source_publication"]
    STATE["preparation"] = prep
    need(type(bundle) is dict and set(bundle) == {"schema", "source_root", "files"}
         and bundle["schema"] == "hepta.q52-connect.fixed-source-bundle.v1"
         and bundle["source_root"] == SOURCE and type(bundle["files"]) is list
         and len(bundle["files"]) == SOURCE_COUNT, "fixed_original_bundle_structure")
    files = {}
    for row in bundle["files"]:
        clock(WORK_END)
        need(type(row) is dict and set(row) ==
             {"name", "bytes", "sha256", "blob_sha", "encoding", "content"},
             "exact_bundle_member_fields")
        name = row["name"]
        need(type(name) is str and 1 <= len(name) <= 192 and name not in ("", ".", "..")
             and "/" not in name and "\\" not in name and name not in files
             and str(PurePosixPath(name)) == name and hexval(row["blob_sha"], 40)
             and type(row["bytes"]) is int and 0 <= row["bytes"] <= 512 << 10
             and hexval(row["sha256"], 64) and type(row["content"]) is str,
             "safe_unique_flat_frozen_member")
        if name == "actual_hia.so":
            need(row["encoding"] == "base64", "only_ELF_binary_encoding")
            data = base64.b64decode(row["content"], validate=True)
            need(base64.b64encode(data).decode("ascii") == row["content"],
                 "canonical_original_ELF_base64")
        else:
            need(row["encoding"] == "utf-8", "all_other_files_exact_UTF8")
            data = row["content"].encode("utf-8", errors="strict")
        need(pin(data) == {"bytes": row["bytes"], "sha256": row["sha256"]},
             "full_member_pin")
        if name.endswith(".json"):
            decode(data)
        files[name] = data
    need(len(files) == SOURCE_COUNT and sum(map(len, files.values())) == SOURCE_BYTES
         and pin(files["SOURCE_FREEZE.json"]) == FREEZE_PIN, "exact31_source_bytes")
    freeze = decode(files["SOURCE_FREEZE.json"])
    need(set(freeze) == {"schema", "source_root", "files"}
         and freeze["schema"] == "hepta.q52-connect.source-freeze.v1"
         and freeze["source_root"] == SOURCE and type(freeze["files"]) is dict
         and set(freeze["files"]) == set(files)-{"SOURCE_FREEZE.json"}
         and all(same(pin(files[n]), p) for n, p in freeze["files"].items()),
         "complete_original_freeze_join")
    need(pin(AUTH_TEMPLATE_RAW) == AUTH_TEMPLATE_PIN, "frozen_qualification_AUTH_template")
    if PHASE == "source":
        need(auth is None and auth_raw == b"null" and prep["accepted_source"] is None,
             "source_phase_cannot_publish_future_qualification_AUTH")
    else:
        accepted = prep["accepted_source"]
        need(type(accepted) is dict and set(accepted) == {"receipt", "H", "Root_review"},
             "previous_source_acceptance_fields")
        prior_pin, H, review = accepted["receipt"], accepted["H"], accepted["Root_review"]
        need(type(prior_pin) is dict and set(prior_pin) == {"bytes", "sha256"}
             and type(prior_pin["bytes"]) is int and 0 < prior_pin["bytes"] <= 65536
             and hexval(prior_pin["sha256"], 64), "accepted_source_receipt_full_pin")
        need(type(H) is dict and set(H) == {"id", "request_digest", "exit_code",
             "output_complete", "output_durable", "terminal_publication_confirmed",
             "stdout_eof", "stderr_eof", "cancelled", "timed_out"}
             and type(H["id"]) is str and 1 <= len(H["id"]) <= 128
             and set(H["id"]) <= set("0123456789abcdef-") and hexval(H["request_digest"], 64)
             and type(H["exit_code"]) is int and H["exit_code"] == 0
             and all(H[k] is True for k in ("output_complete", "output_durable",
                 "terminal_publication_confirmed", "stdout_eof", "stderr_eof"))
             and H["cancelled"] is H["timed_out"] is False,
             "Root_attested_original_source_H0_and_dual_EOF")
        need(type(review) is dict and set(review) == {"publication", "blob_sha", "bytes", "sha256"}
             and hexval(review["publication"], 40) and hexval(review["blob_sha"], 40)
             and type(review["bytes"]) is int and 0 < review["bytes"] <= 65536
             and hexval(review["sha256"], 64), "Root_accepted_original_source_review_pin")
        template = decode(AUTH_TEMPLATE_RAW)
        need(type(auth) is dict and set(auth) == set(template)
             and all(auth[k] is True for k in ("approved", "source_review_complete",
                 "materialization_complete", "hia_binding_review_complete"))
             and auth["source_publication"] == prep["source_publication"],
             "qualification_AUTH_only_after_Root_accepted_source_stage")
        for key in ("approved", "source_review_complete", "materialization_complete",
                    "hia_binding_review_complete", "source_publication"):
            template[key] = auth[key]
        need(same(auth, template), "only_five_declared_qualification_AUTH_changes")
        STATE["authority"] = pin(auth_raw)
        STATE["accepted_source"] = accepted
    python_names = sorted(n for n in files if n.endswith(".py"))
    need(len(python_names) == PY_COUNT, "exact8_Python_sources")
    # Every payload and authority gate precedes all compile-only work and all writes.
    for name in python_names:
        clock(WORK_END)
        code = compile(files[name], SOURCE + "/" + name, "exec", dont_inherit=True, optimize=0)
        del code
        STATE["compile_only"].append({"name": name, "pin": pin(files[name]), "completed": True})
    need(len(STATE["compile_only"]) == PY_COUNT and not LIVE,
         "eight_compile_only_before_first_filesystem_write")
    return files, auth_raw, prep


def open_parent():
    fd = None
    primary = None
    try:
        fd = opened("/", os.O_RDONLY | os.O_DIRECTORY)
        ordinary_directory(fd)
        for name in ("home", "qian-qi", ".cache"):
            nxt = opened(name, os.O_RDONLY | os.O_DIRECTORY, parent=fd)
            ordinary_directory(nxt)
            error = closed(fd)
            fd = nxt
            if error is not None:
                raise error
        need(stamp(stated(PARENT)) == stamp(os.fstat(fd)), "fixed_parent_fd_identity")
        return fd
    except BaseException as exc:
        primary = exc
    primary = closed(fd, primary)
    raise primary


def new_directory(name, parent, label):
    clock(WORK_END)
    absent(name, parent)
    os.mkdir(name, mode=0o700, dir_fd=parent)
    STATE["created"].append({"kind": "directory", "path": label})
    synced(parent)
    fd = opened(name, os.O_RDONLY | os.O_DIRECTORY, parent=parent)
    ordinary_directory(fd, True)
    need(not listed(fd), "new_directory_empty")
    DIRS[label] = fd
    return fd


def write_file(parent, name, raw, label, deadline):
    clock(deadline)
    need(type(raw) is bytes and len(raw) <= 512 << 10
         and IO["write_bytes"] + len(raw) <= WRITE_CAP, "reserved_total_write_cap")
    absent(name, parent)
    row = {"kind": "file", "path": label, "intended": pin(raw),
           "creation_attempted": True, "created": False, "written": 0, "closed": False}
    STATE["created"].append(row)
    fd, primary, cursor = None, None, 0
    try:
        fd = opened(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, parent=parent)
        row["created"] = True
        while cursor < len(raw):
            clock(deadline)
            need(IO["write_calls"] < WRITE_CALL_CAP, "write_call_cap")
            IO["write_calls"] += 1
            part = raw[cursor:cursor + 65536]
            n = os.write(fd, part)
            need(0 < n <= len(part), "bounded_write_progress")
            cursor += n
            row["written"] = cursor
            IO["write_bytes"] += n
        ordinary_file(os.fstat(fd), len(raw))
        synced(fd)
    except BaseException as exc:
        primary = exc
    primary = closed(fd, primary)
    if primary is not None:
        raise primary
    row["closed"] = True
    synced(parent)


def read_file(parent, name, expected, deadline, keep=False):
    clock(deadline)
    before = stated(name, parent)
    ordinary_file(before, expected["bytes"])
    fd, primary = None, None
    total, digest, parts = 0, hashlib.sha256(), []
    try:
        fd = opened(name, os.O_RDONLY, parent=parent)
        need(stamp(os.fstat(fd)) == stamp(before), "read_open_identity")
        while True:
            amount = min(65536, before.st_size - total + 1)
            raw = read_bytes(fd, amount, deadline)
            total += len(raw)
            need(total <= before.st_size, "read_not_growing")
            if not raw:
                break
            digest.update(raw)
            if keep:
                parts.append(raw)
        actual = {"bytes": total, "sha256": digest.hexdigest()}
        need(actual == expected and stamp(os.fstat(fd)) == stamp(before),
             "full_readback_content_and_fd_metadata")
    except BaseException as exc:
        primary = exc
    primary = closed(fd, primary)
    if primary is not None:
        raise primary
    need(stamp(stated(name, parent)) == stamp(before), "readback_path_metadata")
    row = {"pin": actual, "metadata": stamp(before)}
    return (row, b"".join(parts)) if keep else row


def prepare_directories():
    global ALLOW_RECEIPT
    cache = open_parent()
    DIRS["parent"] = cache
    try:
        before = stated(LEAF, cache)
    except FileNotFoundError:
        before = None
    if PHASE == "source":
        if before is None:
            root = new_directory(LEAF, cache, "root")
            old = {}
        else:
            need(stat.S_ISDIR(before.st_mode) and before.st_uid == os.geteuid()
                 and stat.S_IMODE(before.st_mode) == 0o700, "ordinary_existing_private_root")
            root = opened(LEAF, os.O_RDONLY | os.O_DIRECTORY, parent=cache)
            need(stamp(os.fstat(root)) == stamp(before), "existing_root_fd_identity")
            DIRS["root"] = root
            names = listed(root)
            need(len(names) <= 60, "preserved_root_entry_cap")
            old = {}
            for name in names:
                previous = stated(name, root)
                need(stat.S_ISREG(previous.st_mode) or stat.S_ISDIR(previous.st_mode),
                     "ordinary_preserved_root_entry")
                old[name] = stamp(previous)
        STATE["root_before"] = {"existed": before is not None, "members": old}
        for name in ("source_v1", "transport_v1", "run_v1", AUTH_NAME):
            absent(name, root)
        new_directory("transport_v1", root, "transport")
        ALLOW_RECEIPT = True
        new_directory("source_v1", root, "")
    else:
        need(before is not None and stat.S_ISDIR(before.st_mode), "accepted_source_root_exists")
        root = opened(LEAF, os.O_RDONLY | os.O_DIRECTORY, parent=cache)
        DIRS["root"] = root
        need(stamp(os.fstat(root)) == stamp(before), "accepted_source_root_fd")
        ordinary_directory(root, True)
        absent("run_v1", root)
        absent(AUTH_NAME, root)
        for name, key in (("source_v1", ""), ("transport_v1", "transport")):
            fd = opened(name, os.O_RDONLY | os.O_DIRECTORY, parent=root)
            DIRS[key] = fd
            ordinary_directory(fd, True)
            need(stamp(stated(name, root)) == stamp(os.fstat(fd)), "accepted_child_directory_fd")
        need(listed(DIRS["transport"]) == [SOURCE_RECEIPT], "only_accepted_source_receipt")
        expected = STATE["accepted_source"]["receipt"]
        observed, raw = read_file(DIRS["transport"], SOURCE_RECEIPT, expected, WORK_END, keep=True)
        prior = decode(raw)
        need(prior["schema"] == "hepta.q52-connect.create-only-materialization.v1"
             and prior["phase"] == "source" and prior["phase_complete"] is True
             and prior["source_materialization_complete"] is True
             and prior["authority_materialization_complete"] is False
             and prior["first_error"] is None and prior["errors"] == []
             and prior["cleanup_errors_before_receipt"] == []
             and same(prior["bundle"], BUNDLE_PIN) and same(prior["freeze"], FREEZE_PIN)
             and prior["source_publication"] == STATE["source_publication"]
             and prior["source_files"] == SOURCE_COUNT and prior["source_bytes"] == SOURCE_BYTES
             and len(prior["compile_only"]) == PY_COUNT
             and len(prior["readbacks"]["first"]) == SOURCE_COUNT
             and same(prior["readbacks"]["first"], prior["readbacks"]["second"]),
             "whole_accepted_source_phase_receipt")
        old = prior["root_before"]["members"]
        need(type(old) is dict and len(old) <= 60
             and set(listed(root)) == set(old) | {"source_v1", "transport_v1"},
             "accepted_source_exact_top_set")
        for name, saved in old.items():
            need(stamp(stated(name, root)) == saved, "preserved_prior_root_entry_metadata")
        current_dirs = {"root": stamp(os.fstat(root)), "source": stamp(os.fstat(DIRS[""])),
                        "transport": stamp(os.fstat(DIRS["transport"]))}
        expected_dirs = prior["directory_identities"]["second"]
        need(current_dirs["root"] == expected_dirs["root"]
             and current_dirs["source"] == expected_dirs["source"]
             and current_dirs["transport"][:6] == expected_dirs["transport"][:6],
             "source_root_full_identity_and_transport_inode_after_prior_receipt")
        STATE["root_before"] = {"existed": True, "members": old}
        STATE["source_receipt_observations"]["first"] = observed
        STATE["accepted_source_files"] = prior["readbacks"]["second"]
        STATE["source_materialization_complete"] = True
    STATE["directory_open_identities"] = {
        "root": stamp(os.fstat(DIRS["root"])),
        "source": stamp(os.fstat(DIRS[""])),
        "transport": stamp(os.fstat(DIRS["transport"]))}


def scan_sources(files, label, auth_written):
    clock(FINAL_END)
    root, source, transport = DIRS["root"], DIRS[""], DIRS["transport"]
    need(stamp(stated(LEAF, DIRS["parent"])) == stamp(os.fstat(root)),
         "current_root_path_fd_identity")
    old = STATE["root_before"]["members"]
    wanted_root = set(old) | {"source_v1", "transport_v1"}
    if auth_written:
        wanted_root.add(AUTH_NAME)
    need(set(listed(root)) == wanted_root, "preserved_exact_top_set")
    for name, saved in old.items():
        need(stamp(stated(name, root)) == saved, "old_root_member_metadata_unchanged")
    absent("run_v1", root)
    if not auth_written:
        absent(AUTH_NAME, root)
    for name, key in (("source_v1", ""), ("transport_v1", "transport")):
        need(stamp(stated(name, root)) == stamp(os.fstat(DIRS[key])), "top_directory_path_fd")
        ordinary_directory(DIRS[key], True)
    ordinary_directory(root, True)
    need(set(listed(source)) == set(files), "exact31_flat_source_set")
    need(listed(transport) == ([] if PHASE == "source" else [SOURCE_RECEIPT]),
         "no_transport_mutation_before_this_receipt")
    current = {"root": stamp(os.fstat(root)), "source": stamp(os.fstat(source)),
               "transport": stamp(os.fstat(transport))}
    for name, saved in STATE["directory_open_identities"].items():
        need(current[name][:6] == saved[:6], "owned_directory_inode_mode_owner")
    STATE["directory_identities"][label] = current
    result = {}
    STATE["readbacks"][label] = result
    for name, raw in sorted(files.items()):
        result[name] = read_file(source, name, pin(raw), FINAL_END)
        if PHASE == "authority":
            need(same(result[name], STATE["accepted_source_files"].get(name)),
                 "every_source_same_bytes_and_metadata_as_accepted_A")
    need(len(result) == SOURCE_COUNT, "complete31_source_readback")
    return result


def accepted_receipt_after(label):
    observed = read_file(DIRS["transport"], SOURCE_RECEIPT,
                        STATE["accepted_source"]["receipt"], FINAL_END)
    need(same(observed, STATE["source_receipt_observations"]["first"]),
         "original_source_receipt_bytes_and_metadata_unchanged")
    STATE["source_receipt_observations"][label] = observed


def close_others(keep):
    for fd in list(LIVE):
        if fd not in keep:
            e = closed(fd)
            if e is not None:
                err(e)


def main():
    global ALLOW_RECEIPT
    success, receipt_pin = False, None
    previous_umask = None
    auth_raw = None
    auth_written = False
    authority_post_receipt = None
    try:
        files, auth_raw, prep = validate()
        previous_umask = os.umask(0o077)
        prepare_directories()
        if PHASE == "source":
            for name, raw in sorted(files.items()):
                write_file(DIRS[""], name, raw, SOURCE + "/" + name, WORK_END)
        scan_sources(files, "first", False)
        if PHASE == "authority":
            # No AUTH or failure receipt is written until the entire accepted
            # source set has passed current full-byte/metadata admission.
            ALLOW_RECEIPT = True
            write_file(DIRS["root"], AUTH_NAME, auth_raw, ROOT + "/" + AUTH_NAME, WORK_END)
            auth_written = True
            STATE["authority_readbacks"] = {
                "first": read_file(DIRS["root"], AUTH_NAME, pin(auth_raw), FINAL_END)}
        scan_sources(files, "second", auth_written)
        need(same(STATE["readbacks"]["first"], STATE["readbacks"]["second"]),
             "two_full_stable_source_passes")
        if PHASE == "source":
            need(same(STATE["directory_identities"]["first"],
                      STATE["directory_identities"]["second"]), "source_directory_first_last")
        else:
            accepted_receipt_after("second")
            STATE["authority_readbacks"]["second"] = read_file(
                DIRS["root"], AUTH_NAME, pin(auth_raw), FINAL_END)
            need(same(STATE["authority_readbacks"]["first"],
                      STATE["authority_readbacks"]["second"]), "two_full_stable_AUTH_passes")
        need(not CLEANUP, "no_source_or_AUTH_close_error")
        success = True
    except BaseException as exc:
        err(exc)
    finally:
        keep = {DIRS[k] for k in ("root", "transport") if k in DIRS and DIRS[k] in LIVE}
        close_others(keep)
        success = success and STATE["first_error"] is None and not CLEANUP
        STATE["phase_complete"] = success
        if PHASE == "source":
            STATE["source_materialization_complete"] = success
        elif PHASE == "authority":
            STATE["authority_materialization_complete"] = success
        STATE["cleanup_errors_before_receipt"] = list(CLEANUP)
        STATE["io_before_receipt"] = dict(IO)
        STATE["elapsed_seconds_before_receipt"] = time.monotonic() - START
        if ALLOW_RECEIPT and DIRS.get("transport") in LIVE:
            try:
                clock(FINAL_END)
                raw = canonical(STATE)
                need(len(raw) <= 65536, "bounded_receipt_bytes")
                receipt_pin = pin(raw)
                write_file(DIRS["transport"], RECEIPT_NAME, raw,
                           ROOT + "/transport_v1/" + RECEIPT_NAME, FINAL_END)
                observed = read_file(DIRS["transport"], RECEIPT_NAME, receipt_pin, FINAL_END)
                need(observed["pin"] == receipt_pin, "complete_receipt_readback")
                if success:
                    expected_transport = {SOURCE_RECEIPT}
                    if PHASE == "authority":
                        expected_transport.add(AUTH_RECEIPT)
                    need(set(listed(DIRS["transport"])) == expected_transport,
                         "final_exact_transport_set")
                    expected_root = set(STATE["root_before"]["members"]) | {"source_v1", "transport_v1"}
                    if PHASE == "authority":
                        expected_root.add(AUTH_NAME)
                        accepted_receipt_after("after_authority_receipt")
                        authority_post_receipt = read_file(
                            DIRS["root"], AUTH_NAME, pin(auth_raw), FINAL_END)
                        need(same(authority_post_receipt, STATE["authority_readbacks"]["first"]),
                             "AUTH_unchanged_after_transport_receipt")
                    else:
                        absent(AUTH_NAME, DIRS["root"])
                    need(set(listed(DIRS["root"])) == expected_root, "final_exact_root_set")
                    absent("run_v1", DIRS["root"])
                    for name, saved in STATE["root_before"]["members"].items():
                        need(stamp(stated(name, DIRS["root"])) == saved,
                             "preserved_old_root_metadata_after_receipt")
            except BaseException as exc:
                err(exc)
                success = False
        else:
            success = False
        close_others(set())
        if previous_umask is not None:
            try:
                os.umask(previous_umask)
            except BaseException as exc:
                CLEANUP.append({"type": type(exc).__name__, "message": str(exc)[:1000]})
                err(exc)
        success = (success and STATE["first_error"] is None and not CLEANUP and not LIVE
                   and IO["opens"] == IO["closes"])
        try:
            clock(FINAL_END)
        except BaseException as exc:
            err(exc)
            success = False
        summary = {"schema": "hepta.q52-connect.materialization-summary.v1",
            "phase": PHASE, "passed": success, "phase_complete": success,
            "first_error": STATE["first_error"], "cleanup_errors": CLEANUP,
            "receipt": receipt_pin,
            "receipt_path": ROOT + "/transport_v1/" + RECEIPT_NAME if RECEIPT_NAME else None,
            "qualification_AUTH": STATE["authority"], "source_freeze": FREEZE_PIN,
            "source_files": SOURCE_COUNT, "source_bytes": SOURCE_BYTES,
            "compile_only_completed": len(STATE["compile_only"]),
            "two_source_readback_passes_equal": (len(STATE["readbacks"]) == 2
                and same(STATE["readbacks"].get("first"), STATE["readbacks"].get("second"))),
            "source_receipt_observations": STATE["source_receipt_observations"],
            "authority_post_receipt": authority_post_receipt,
            "io_after_all_close": dict(IO), "run_v1_created": False,
            "elapsed_seconds": time.monotonic() - START,
            "candidate_execution": False, "ELF_loaded": False, "rustc": False,
            "Owner": False, "projection": False, "model": False}
        # The durable receipt precedes final descriptor close. H0 + this final
        # stdout + complete receipt must all agree. A stdout error is uncaught.
        print(json.dumps(summary, sort_keys=True, separators=(",", ":"), allow_nan=False),
              flush=True)
    return 0 if success else 1


raise SystemExit(main())
