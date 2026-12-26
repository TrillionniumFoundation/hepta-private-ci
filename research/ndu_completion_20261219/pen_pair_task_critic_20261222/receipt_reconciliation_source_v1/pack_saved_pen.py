"""One fixed read-only PEN output reconciliation/packing job; no process/model API."""
from pathlib import Path
from hashlib import sha256
import importlib
import gzip
import io
import json
import os
import stat
import sys
import tarfile
import time

ROOT = Path("/home/qian-qi/.cache/ndu-pen-pair-task-critic-282018167c22-v1")
SOURCE = ROOT / "receipt_reconciliation_source_v1"
INPUT = ROOT / "science_numpy_v1"
OUTPUT = ROOT / "receipt_reconciliation_v1"
AUTH = ROOT / "AUTH_receipt_reconciliation_v1.json"
PYTHON = Path("/usr/bin/python3.14")
PYTHON_PIN = dict(bytes=7477160, sha256="52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41")
BIO_PIN = dict(bytes=9535, sha256="f7ff52c473a76eec30cf4257b710239d45bb812e130544c3ecc0606e4583e757")
LIMITS = dict(H_seconds=120, work_seconds=90, final_seconds=110,
              memory_bytes=536870912, cpu_percent=100,
              read_bytes=100663296, read_calls=256, read_opens=128,
              write_bytes=33554432, write_calls=4,
              archive_bytes=25165824, result_bytes=1048576, manifest_bytes=65536)
START = time.monotonic()
BOOT = dict(reads=0, bytes=0)
BOOK = dict(read_opens=0, directory_entries=0, output_attempts=[], output_created=False,
            output_identity=None)
STATE = dict(schema="hepta.pen-pair.receipt-pack-result.v1", passed=False,
             source_before={}, source_after={}, original_before={}, original_after={},
             runtime_before=None, runtime_after=None, qualification={},
             reconciliation={}, archive=None, first_error=None, cleanup_errors=[],
             original_H_exit_code=1, original_quality_passed=False,
             whole_experiment_accepted=False, new_model_calls=0, new_Owner_calls=0,
             new_fit_calls=0, new_exp_calls=0, automatic_replay_allowed=False)

def need(ok, why):
    if not ok:
        raise ValueError(why)

def pin(raw):
    return dict(bytes=len(raw), sha256=sha256(raw).hexdigest())

def stamp(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns]

def error(exc, stage):
    return dict(stage=stage, type=type(exc).__name__, message=str(exc)[:2000])

def boot(path, cap):
    need(time.monotonic() < START+20 and BOOT["reads"] < 3, "bounded_bootstrap")
    st = path.lstat()
    need(path.resolve(strict=True) == path and stat.S_ISREG(st.st_mode) and
         st.st_nlink == 1 and 0 <= st.st_size <= cap, "bootstrap_fixed_regular")
    BOOT["reads"] += 1
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        need(stamp(os.fstat(stream.fileno())) == stamp(st), "bootstrap_open_identity")
        raw = stream.read(st.st_size+1)
        BOOT["bytes"] += len(raw)
        need(len(raw) == st.st_size and
             stamp(os.fstat(stream.fileno())) == stamp(st) == stamp(path.lstat()),
             "bootstrap_whole_identity")
    return raw

def read(bio, path, expected, deadline, keep=True):
    need(BOOK["read_opens"] + BOOT["reads"] < LIMITS["read_opens"], "fixed_read_open_cap")
    BOOK["read_opens"] += 1
    p, raw, metadata = bio.read_file(path, deadline, max(1, expected["bytes"]), keep=keep)
    need(p == expected, "whole_expected_pin:" + str(path))
    return raw, dict(pin=p, metadata=metadata)

def write(bio, name, raw, cap, deadline):
    bio.check_time(deadline)
    need(name in {"ORIGINALS.tar.gz", "RESULT.json", "MANIFEST.json"} and
         len(raw) <= cap and len(BOOK["output_attempts"]) < 4 and
         not any(r["name"] == name for r in BOOK["output_attempts"]),
         "fixed_create_only_output")
    need(BOOK["output_created"] and OUTPUT.resolve(strict=True) == OUTPUT and
         stamp(OUTPUT.lstat())[:5] == BOOK["output_identity"], "owned_output_identity")
    row = dict(name=name, pin=pin(raw), complete=False)
    BOOK["output_attempts"].append(row)
    bio.write_new(OUTPUT/name, raw)
    same, obs = read(bio, OUTPUT/name, row["pin"], deadline)
    need(same == raw, "output_full_readback")
    row.update(complete=True, metadata=obs["metadata"])
    return row["pin"]

def bounded_names(path, cap):
    names = set()
    with os.scandir(path) as entries:
        for entry in entries:
            need(time.monotonic() < START+LIMITS["final_seconds"] and len(names) < cap,
                 "fixed_directory_entry_bound")
            names.add(entry.name)
            BOOK["directory_entries"] += 1
    return names

def create_output():
    need(not BOOK["output_created"] and not os.path.lexists(OUTPUT), "new_output_only")
    OUTPUT.mkdir(mode=0o700)
    BOOK["output_created"] = True
    BOOK["output_identity"] = stamp(OUTPUT.lstat())[:5]
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def directory_scope():
    need(INPUT.resolve(strict=True) == INPUT and (INPUT/"commands").resolve(strict=True) ==
         INPUT/"commands", "canonical_original_roots")
    a, b = INPUT.lstat(), (INPUT/"commands").lstat()
    need(stat.S_ISDIR(a.st_mode) and stat.S_ISDIR(b.st_mode), "original_real_directories")
    top = bounded_names(INPUT, 31)
    commands = bounded_names(INPUT/"commands", 8)
    need(len(top) == 31 and len(commands) == 8, "exact_original_directory_counts")
    return dict(root=stamp(a), commands=stamp(b), top=sorted(top), names=sorted(commands))

def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()

def main():
    need(len(sys.argv) == 5 and sys.argv[1] == "--source-freeze-sha256" and
         sys.argv[3] == "--authority-sha256", "fixed_arguments")
    need(sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1 and
         Path(sys.executable).resolve() == PYTHON and
         Path(__file__).resolve() == SOURCE/"pack_saved_pen.py" and
         ROOT.resolve(strict=True) == ROOT and SOURCE.resolve(strict=True) == SOURCE and
         not os.path.lexists(OUTPUT), "isolated_fixed_roots")
    os.umask(0o077)
    fr, ar = boot(SOURCE/"SOURCE_FREEZE.json", 65536), boot(AUTH, 65536)
    need(pin(fr)["sha256"] == sys.argv[2] and pin(ar)["sha256"] == sys.argv[4],
         "exact_Root_freeze_AUTH")
    freeze, auth = json.loads(fr), json.loads(ar)
    expected_auth = {"schema", "approved", "source_freeze", "source_root", "output_root",
                     "input_root", "limits", "source_publication", "original_publication",
                     "original_H", "original_exit_code", "model_replay_allowed"}
    need(set(auth) == expected_auth and auth["schema"] == "hepta.pen-receipt-pack-authority.v1" and
         auth["approved"] is True and auth["source_freeze"] == pin(fr) and
         auth["source_root"] == str(SOURCE) and auth["output_root"] == str(OUTPUT) and
         auth["input_root"] == str(INPUT) and auth["limits"] == LIMITS and
         auth["original_publication"] == "ecc891fb6f40b240c5f437f3d458370053d4f251" and
         auth["original_H"] == "1a2b1adfb7d-d253-2e25b" and
         auth["original_exit_code"] == 1 and auth["model_replay_allowed"] is False and
         type(auth["source_publication"]) is str and len(auth["source_publication"]) == 40 and
         set(auth["source_publication"]) <= set("0123456789abcdef"), "exact_read_only_authority")
    need(freeze["schema"] == "hepta.pen-receipt-pack-freeze.v1" and
         freeze["source_root"] == str(SOURCE) and len(freeze["files"]) == 11 and
         all("/" not in n and "\\" not in n and n not in ("", ".", "..", "SOURCE_FREEZE.json")
             for n in freeze["files"]) and
         bounded_names(SOURCE, 12) == set(freeze["files"]) | {"SOURCE_FREEZE.json"} and
         freeze["files"]["byte_inputs.py"] == BIO_PIN, "fixed_eleven_source_payloads")
    need(pin(boot(SOURCE/"byte_inputs.py", 16384)) == BIO_PIN, "original_reader_bootstrap")
    sys.path.insert(0, str(SOURCE))
    bio = importlib.import_module("byte_inputs")
    bio.READ_CAP = LIMITS["read_bytes"] - BOOT["bytes"]
    bio.READ_CALL_CAP = LIMITS["read_calls"] - BOOT["reads"]
    bio.WRITE_CAP = LIMITS["write_bytes"]
    work, final = START+LIMITS["work_seconds"], START+LIMITS["final_seconds"]
    source_raw, files = {}, {}
    try:
        for name, expected in freeze["files"].items():
            raw, obs = read(bio, SOURCE/name, expected, work)
            source_raw[name] = raw
            STATE["source_before"][str(SOURCE/name)] = obs
        for path, raw in ((SOURCE/"SOURCE_FREEZE.json", fr), (AUTH, ar)):
            same, obs = read(bio, path, pin(raw), work)
            need(same == raw, "full_bootstrap_join")
            STATE["source_before"][str(path)] = obs
        _, STATE["runtime_before"] = read(bio, PYTHON, PYTHON_PIN, work, False)
        import receipt_reconcile as core
        import pen_checks
        import meter_snapshot_cases as cases
        need(all(Path(sys.modules[n].__file__).resolve() == SOURCE/(n+".py")
                 for n in ("byte_inputs", "owned_command", "worker_checks", "pen_checks",
                           "receipt_reconcile", "meter_snapshot_cases")),
             "fixed_local_module_origins")
        need(not any(n == "numpy" or n.startswith("numpy.") or n == "torch" or n.startswith("torch.")
                     for n in sys.modules), "no_numeric_or_model_import")
        spec = core.decode(source_raw["ORIGINAL_INPUTS.json"])
        need(spec["roots"] == dict(input=str(INPUT), source=str(SOURCE), output=str(OUTPUT),
             authority=str(AUTH)) and spec["native_input_files"] == 38 and
             spec["native_input_bytes"] == 19559544 and spec["archive_members"] == 40,
             "exact_original_scope_and_fixed_cost")
        cases.run_cases(pen_checks.Meter, STATE["qualification"])
        need(STATE["qualification"]["passed"] is True, "six_new_snapshot_cases")
        before_dirs = directory_scope()
        need(set(before_dirs["top"]) == {n for n in spec["members"] if "/" not in n} | {"commands"} and
             set(before_dirs["names"]) == {n.split("/")[1] for n in spec["members"] if "/" in n},
             "only_original_input_whitelist")
        STATE["original_directory_before"] = before_dirs
        for name in sorted(spec["members"]):
            raw, obs = read(bio, INPUT/name, spec["members"][name]["pin"], work)
            files[name] = raw
            STATE["original_before"][name] = obs
        core.reconcile(files, spec, source_raw["ORIGINAL_H_STATUS.json"],
                       source_raw["ORIGINAL_ROOT_PREFIX_SCOPE.json"],
                       STATE["reconciliation"], lambda: bio.check_time(work))
        packed = dict(files)
        packed["_provenance/ORIGINAL_H_STATUS.json"] = source_raw["ORIGINAL_H_STATUS.json"]
        packed["_provenance/ORIGINAL_ROOT_PREFIX_SCOPE.json"] = source_raw["ORIGINAL_ROOT_PREFIX_SCOPE.json"]
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w", format=tarfile.USTAR_FORMAT) as archive:
            for name in sorted(packed):
                bio.check_time(work)
                row = tarfile.TarInfo(name)
                row.size, row.mode = len(packed[name]), 0o600
                row.uid = row.gid = row.mtime = 0
                row.uname = row.gname = ""
                archive.addfile(row, io.BytesIO(packed[name]))
        raw_archive = buffer.getvalue()
        need(len(raw_archive) <= LIMITS["archive_bytes"], "bounded_uncompressed_archive")
        compressed = gzip.compress(raw_archive, compresslevel=6, mtime=0)
        need(len(compressed) <= LIMITS["archive_bytes"], "bounded_gzip_archive")
        decoded = gzip.decompress(compressed)
        need(decoded == raw_archive, "whole_gzip_round_trip")
        with tarfile.open(fileobj=io.BytesIO(decoded), mode="r:") as archive:
            rows = archive.getmembers()
            need(len(rows) == 40 and [r.name for r in rows] == sorted(packed) and
                 all(r.isfile() and r.mode == 0o600 and r.uid == r.gid == r.mtime == 0
                     for r in rows), "exact_forty_archive_members")
            for row in rows:
                bio.check_time(work)
                with archive.extractfile(row) as stream:
                    restored = stream.read(row.size+1)
                need(restored == packed[row.name], "archive_raw_member_parity")
        create_output()
        STATE["archive_uncompressed"] = pin(raw_archive)
        STATE["compression"] = dict(format="gzip", compresslevel=6, mtime=0,
                                     compress_calls=1, decompress_calls=1)
        STATE["archive"] = write(bio, "ORIGINALS.tar.gz", compressed,
                                  LIMITS["archive_bytes"], work)
        STATE["archive_members"] = {n:pin(raw) for n,raw in sorted(packed.items())}
        STATE["archive_mode"] = "deterministic USTAR in gzip(level6,mtime0); all original member bytes unchanged"
    except BaseException as exc:
        STATE["first_error"] = error(exc, "qualification_read_reconcile_pack")
    finally:
        for path, expected in STATE["source_before"].items():
            try:
                _, obs = read(bio, Path(path), expected["pin"], final, False)
                STATE["source_after"][path] = obs
                need(obs == expected, "source_first_last")
            except BaseException as exc:
                STATE["cleanup_errors"].append(error(exc, "source_after:"+path))
        for name, expected in STATE["original_before"].items():
            try:
                _, obs = read(bio, INPUT/name, expected["pin"], final, False)
                STATE["original_after"][name] = obs
                need(obs == expected, "original_file_first_last")
            except BaseException as exc:
                STATE["cleanup_errors"].append(error(exc, "original_after:"+name))
        if STATE["runtime_before"] is not None:
            try:
                _, obs = read(bio, PYTHON, PYTHON_PIN, final, False)
                STATE["runtime_after"] = obs
                need(obs == STATE["runtime_before"], "interpreter_first_last")
            except BaseException as exc:
                STATE["cleanup_errors"].append(error(exc, "interpreter_after"))
        if "original_directory_before" in STATE:
            try:
                STATE["original_directory_after"] = directory_scope()
                need(STATE["original_directory_after"] == STATE["original_directory_before"],
                     "original_directory_first_last")
            except BaseException as exc:
                STATE["cleanup_errors"].append(error(exc, "original_directories_after"))
    STATE["byte_cleanup"] = list(bio.CLEANUP)
    STATE["IO_before_result"] = dict(bio.IO)
    STATE["bootstrap"] = dict(BOOT)
    STATE["output_work_before_result"] = json.loads(json.dumps(BOOK))
    STATE["passed"] = (STATE["first_error"] is None and not STATE["cleanup_errors"] and
                       not bio.CLEANUP and STATE["qualification"].get("passed") is True and
                       STATE["reconciliation"].get("reconciled") is True and
                       len(STATE["original_after"]) == 38 and STATE["archive"] is not None)
    # A failed new pack never changes the original H failure or original QUALITY=false.
    if not BOOK["output_created"]:
        create_output()
    rp = write(bio, "RESULT.json", canonical(STATE), LIMITS["result_bytes"], final)
    manifest = dict(schema="hepta.pen-pair.receipt-pack-manifest.v1", passed=STATE["passed"],
                    original_H_exit_code=1, original_quality_passed=False,
                    files={r["name"]:r["pin"] for r in BOOK["output_attempts"] if r["complete"]})
    mp = write(bio, "MANIFEST.json", canonical(manifest), LIMITS["manifest_bytes"], final)
    need(bio.IO["write_calls"] <= LIMITS["write_calls"] and not bio.CLEANUP, "final_fixed_IO")
    print(json.dumps(dict(passed=STATE["passed"],RESULT=rp,MANIFEST=mp,
          archive=STATE["archive"],original_H_exit_code=1,quality_passed=False,
          actual_final_IO=dict(bio.IO),bootstrap=dict(BOOT),
          combined_read_bytes=BOOT["bytes"]+bio.IO["read_bytes"],
          combined_read_calls=BOOT["reads"]+bio.IO["read_calls"],
          combined_read_opens=BOOT["reads"]+BOOK["read_opens"],
          book=BOOK,automatic_replay_allowed=False),
          sort_keys=True,allow_nan=False), flush=True)
    return 0 if STATE["passed"] else 1

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(json.dumps(dict(passed=False,late_error=error(exc,"finalization"),
              first_error=STATE["first_error"],cleanup_errors=STATE["cleanup_errors"],
              attempted_original_files=sorted(STATE["original_before"]),
              output_prefix=BOOK,original_H_exit_code=1,quality_passed=False,
              automatic_replay_allowed=False),sort_keys=True,allow_nan=False),flush=True)
        raise SystemExit(1)
