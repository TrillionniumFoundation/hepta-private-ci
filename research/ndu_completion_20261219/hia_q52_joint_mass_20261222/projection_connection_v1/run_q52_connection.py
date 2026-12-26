"""One rustc and one saved-Receipt/adapter/HIA harness; no projection or old experiment rerun."""
from hashlib import sha256
from pathlib import Path
import json
import os
import stat
import sys
import time
import byte_inputs as bio
import build_profile
import worker_checks as checks
import connection_checks
from q52_disk import WorkerDisk
from byte_inputs import ROOT, SOURCE, require

OUT = ROOT/"run_v1"
TOOLCHAIN = Path("/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu")
PROFILE_PIN = {"bytes": 64682, "sha256": "76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4"}
LIMITS = {"H_seconds": 300, "work_seconds": 240, "final_seconds": 285,
          "memory_bytes": 1073741824, "cpu_percent": 100,
          "rustc_seconds": 120, "harness_seconds": 30, "Owner_commands": 2}
RUSTC_ARGS = [str(TOOLCHAIN/"bin/rustc"), str(SOURCE/"q52_connection_harness.rs"),
    "--crate-name", "hepta_q52_connection_fixed", "--crate-type", "bin", "--edition=2021",
    "--target", "x86_64-unknown-linux-gnu", "--emit=link",
    "-C", "opt-level=0", "-C", "debuginfo=0", "-C", "overflow-checks=yes",
    "-C", "panic=unwind", "-C", "linker=/usr/bin/x86_64-linux-gnu-gcc-13",
    "--error-format=json", "-o", str(OUT/"compiled/q52_connection")]


def error(record, exc, where):
    item = {"where": where, "type": type(exc).__name__, "message": str(exc)}
    if record["first_error"] is None:
        record["first_error"] = item
    else:
        record["cleanup_errors"].append(item)


def read_json(path, deadline, pin=None, cap=1 << 20):
    actual, raw, meta = bio.read_file(path, deadline, cap, keep=True)
    if pin is not None:
        require(actual == pin, "whole_JSON_pin:" + str(path))
    return connection_checks.decode(raw), {"pin": actual, "metadata": meta}


def put_json(path, value, deadline, cap):
    bio.check_time(deadline)
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
    require(len(raw) <= cap, "bounded_output_JSON")
    bio.write_new(path, raw)
    pin, _, metadata = bio.read_file(path, deadline, cap)
    require(pin == {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}, "durable_output_readback")
    return {"pin": pin, "metadata": metadata}


def source_snapshot(freeze, freeze_pin, deadline, result):
    expected = dict(freeze["files"])
    expected["SOURCE_FREEZE.json"] = freeze_pin
    require({p.name for p in SOURCE.iterdir()} == set(expected), "whole_flat_source_set")
    for name, pin in sorted(expected.items()):
        actual, _, metadata = bio.read_file(SOURCE/name, deadline, 4 << 20)
        result[name] = {"pin": actual, "metadata": metadata}
        require(actual == pin, "source_pin:" + name)


def runtime_snapshot(deadline, result):
    spec, _ = read_json(SOURCE/"OWNER_RUNTIME.json", deadline)
    require(spec["actual_commit"] == "5dcdc3a2695f03572fd4bc51749ad7dd140c5674"
            and len(spec["files"]) == 15, "original_Owner7_runtime_catalog")
    for path, pin in sorted(spec["files"].items()):
        actual, _, metadata = bio.read_file(path, deadline, 32 << 20)
        result[path] = {"pin": actual, "metadata": metadata}
        require(actual == pin, "current_original_Owner7_file:" + path)


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    primary = None
    try:
        os.fsync(fd)
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as exc:
            bio.CLEANUP.append({"type": type(exc).__name__, "message": str(exc)})
            if primary is None:
                raise


def retain(deadline, record):
    original = OUT/"compiled/q52_connection"
    destination = OUT/"execution_artifacts/q52_connection"
    record.update(original_path=str(original), original_pin=None,
                  original_metadata=None, retained=None, retained_attempt=str(destination))
    before = original.lstat()
    require(original.resolve(strict=True) == original and stat.S_ISREG(before.st_mode)
            and before.st_nlink == 1 and before.st_mode & 0o111
            and 0 < before.st_size <= 16 << 20, "one_direct_rustc_executable")
    stream = destination.open("xb")
    primary = None
    try:
        pin, _, metadata = bio.read_file(original, deadline, 16 << 20, dest=stream)
        record.update(original_pin=pin, original_metadata=metadata)
        stream.flush()
        os.fsync(stream.fileno())
        os.fchmod(stream.fileno(), 0o755)
        os.fsync(stream.fileno())
    except BaseException as exc:
        primary = exc
        raise
    finally:
        bio.close_one(stream, primary)
    sync_dir(destination.parent)
    copied, _, meta = bio.read_file(destination, deadline, 16 << 20)
    require(copied == pin and meta[:2] != metadata[:2] and meta[5] == 1
            and stat.S_IMODE(meta[2]) == 0o755, "independent_retained_rustc_artifact")
    record["retained"] = {"path": str(destination), "pin": copied, "metadata": meta}


def artifacts_after(record, deadline):
    for path, pin, meta in (
            (record["original_path"], record["original_pin"], record["original_metadata"]),
            (record["retained"]["path"], record["retained"]["pin"], record["retained"]["metadata"])):
        actual, _, observed = bio.read_file(path, deadline, 16 << 20)
        require(actual == pin and observed == meta, "whole_executable_after")


def inventory(deadline):
    members, total = {}, 0
    def walk_error(exc):
        raise exc
    for directory, dirs, files in os.walk(OUT, followlinks=False, onerror=walk_error):
        require(len(Path(directory).relative_to(OUT).parts) <= 4
                and all(not (Path(directory)/n).is_symlink() for n in dirs),
                "output_directories")
        for name in sorted(files):
            bio.check_time(deadline)
            require(len(members) < 32, "bounded_output_members")
            path = Path(directory)/name
            pin, _, meta = bio.read_file(path, deadline, 64 << 20)
            members[path.relative_to(OUT).as_posix()] = {"pin": pin, "metadata": meta}
            total += pin["bytes"]
            require(total <= 128 << 20, "bounded_output_inventory_bytes")
    return members



def hia_copy_after(row, deadline):
    pin, _, meta = bio.read_file(row["path"], deadline, 13728)
    require(pin == row["pin"] == connection_checks.ELF_PIN
            and meta == row["metadata"], "embedded_and_loaded_ELF_copy_first_last")

def main(freeze, freeze_pin, auth_sha, bootstrap):
    started = time.monotonic()
    work, final = started + LIMITS["work_seconds"], started + LIMITS["final_seconds"]
    record = {"schema": "hepta.q52-connect.qualification-result.v1", "passed": False,
        "first_error": None, "cleanup_errors": [], "source_freeze": freeze_pin,
        "bootstrap": bootstrap, "limits": LIMITS, "source_before": {}, "source_after": {},
        "owner_runtime_before": {}, "owner_runtime_after": {}, "compiler_before": None,
        "compiler_after": None, "compiler_profile_raw_pin": None, "adapter": {},
        "comparison": {}, "artifact": {}, "commands": checks.OBSERVED,
        "actual_native_calls": None, "hia_admission": {}, "hia_copy": {}, "actuals": {"H": None}, "no_retry": True,
        "JS_candidate_calls": 0, "oracle_calls": 0, "model_calls": 0, "projection_reruns": 0,
        "PEN_UJI_reads": 0, "Cargo_calls": 0, "training_calls": 0}
    created, auth_pin, meter = False, None, None
    try:
        os.umask(0o077)
        require(sys.executable == "/usr/bin/python3.14" and
                ROOT.resolve(strict=True) == ROOT and not os.path.lexists(OUT),
                "fixed_new_output_absent")
        auth, auth_row = read_json(ROOT/"AUTH_v1.json", work, cap=65536)
        auth_pin = auth_row["pin"]
        record["AUTH"] = auth_row
        require(auth_pin["sha256"] == auth_sha and
                auth["schema"] == "hepta.q52-connect.AUTH.v1" and
                auth["approved"] is auth["source_review_complete"] is
                auth["materialization_complete"] is auth["hia_binding_review_complete"] is True and
                auth["source_root"] == str(SOURCE) and auth["output_root"] == str(OUT) and
                auth["source_freeze"] == freeze_pin and auth["limits"] == LIMITS and
                auth["compiler_profile"] == PROFILE_PIN and
                type(auth["source_publication"]) is str and
                len(auth["source_publication"]) == 40 and
                all(c in "0123456789abcdef" for c in auth["source_publication"]) and
                auth["source_publication"] != "0"*40, "Root_approved_exact_request")
        source_snapshot(freeze, freeze_pin, work, record["source_before"])
        local = ("run_q52_connection", "connection_checks", "q52_disk", "byte_inputs",
                 "worker_checks", "owned_command", "build_profile")
        require(all(Path(sys.modules[n].__file__).resolve(strict=True) == SOURCE/(n+".py")
                    for n in local), "actual_frozen_module_paths")
        OUT.mkdir(mode=0o700)
        created = True
        for name in ("commands", "compiled", "execution_artifacts", "tmp", "build_inputs"):
            (OUT/name).mkdir(mode=0o700)
        sync_dir(OUT)
        sync_dir(ROOT)
        runtime_snapshot(work, record["owner_runtime_before"])
        expected, profile_row = read_json(SOURCE/"COMPILER_PROFILE.original.json",
                                         work, PROFILE_PIN)
        record["compiler_profile_raw_pin"] = profile_row
        record["compiler_before"] = build_profile.snapshot(work)
        require(record["compiler_before"] == expected,
                "actual_complete_97_path_original_compiler_profile")
        meter = WorkerDisk(final)
        meter.check_free(work, "admission", force=True)
        meter.sample(ROOT, work, strict=True)
        require(auth["hia_actual_publication"] == "1aa484805fa95b276aa2a3a3322f6c3b5644676f",
                "fixed_HIA_actual_publication")
        hia, hia_raw = {}, {}
        for name in ("BUILD_RECEIPT", "NATIVE_VERIFICATION", "EVALUATION",
                     "MEASUREMENTS", "NATIVE_OUTPUT_BINDING"):
            filename = "HIA_" + name + ".json"
            _, raw, _ = bio.read_file(SOURCE/filename, work, 131072, keep=True)
            hia_raw[filename] = raw
            hia[name] = connection_checks.decode(raw)
        connection_checks.hia_admission(hia["BUILD_RECEIPT"], hia["NATIVE_VERIFICATION"],
            hia["EVALUATION"], hia["MEASUREMENTS"], hia["NATIVE_OUTPUT_BINDING"],
            hia_raw, record["hia_admission"])
        actual, ELF_raw, meta = bio.read_file(SOURCE/"actual_hia.so", work, 13728, keep=True)
        require(actual == connection_checks.ELF_PIN and ELF_raw[:6] == b"\x7fELF\x02\x01"
                and int.from_bytes(ELF_raw[16:18], "little") == 3
                and int.from_bytes(ELF_raw[18:20], "little") == 62, "actual_HIA_ELF_copy_input")
        destination = OUT/"build_inputs/libq52_four_mass.so"
        bio.write_new(destination, ELF_raw)
        copied, copied_raw, copied_meta = bio.read_file(destination, work, 13728, keep=True)
        require(copied == actual and copied_raw == ELF_raw and copied_meta[:2] != meta[:2]
                and copied_meta[5] == 1, "independent_actual_HIA_ELF_copy")
        record["hia_copy"] = {"path": str(destination), "pin": copied, "metadata": copied_meta}
        saved = {}
        for name in ("NATIVE24_RESULT.json", "NATIVE24_MANIFEST.json", "NATIVE24_RECEIPT.json",
                     "NATIVE24_H_STATUS.json", "NATIVE24_ROOT_REVIEW.json"):
            saved[name], _ = read_json(SOURCE/name, work, cap=2 << 20)
        _, saved_raw, _ = bio.read_file(SOURCE/"SAVED_NATIVE24.stdout", work, 131072, keep=True)
        _, case_raw, _ = bio.read_file(SOURCE/"saved_receipts.rs", work, 262144, keep=True)
        typed = connection_checks.prepare(saved_raw, saved["NATIVE24_RESULT.json"],
            saved["NATIVE24_MANIFEST.json"], saved["NATIVE24_RECEIPT.json"],
            saved["NATIVE24_H_STATUS.json"], saved["NATIVE24_ROOT_REVIEW.json"],
            case_raw, record["adapter"])
        record["adapter_output"] = put_json(OUT/"ADAPTER.json", record["adapter"], work, 65536)
        env = {"PATH": str(TOOLCHAIN/"bin")+":/usr/bin:/bin", "LANG": "C.UTF-8",
               "LC_ALL": "C.UTF-8", "TMPDIR": str(OUT/"tmp"), "RUST_BACKTRACE": "0",
               "LD_PRELOAD": "", "LD_LIBRARY_PATH": ""}
        logs = OUT/"commands"
        checks.command(RUSTC_ARGS, SOURCE, env, logs, "rustc_q52_connection", work,
                       LIMITS["rustc_seconds"], 1 << 20, meter)
        retain(work, record["artifact"])
        hia_copy_after(record["hia_copy"], work)
        streams, _ = checks.command([record["artifact"]["retained"]["path"]], SOURCE,
            env, logs, "connect24", work, LIMITS["harness_seconds"], 1 << 20, meter)
        connection_checks.compare(streams["stdout"], typed, record["comparison"],
            str(OUT/"build_inputs/libq52_four_mass.so"), record["artifact"]["retained"]["path"])
        require(streams["stderr"] == b"", "connection_harness_stderr_empty")
        record["actual_native_calls"] = {"adapter_started": 24, "adapter_returned": 24,
            "accepted": 19, "expected_rejected": 5, "FFI_started": 19, "FFI_returned": 19,
            "projection_reruns": 0, "old_wire_replays": 0, "mock_callbacks": 0}
        require(len(checks.OBSERVED) == 2 and all(x["complete"] for x in checks.OBSERVED),
                "exactly_two_closed_owners")
        record["command_inputs"] = {}
        for name in ("rustc_q52_connection", "connect24"):
            argv_record, argv_pin = read_json(logs/(name+".argv.json"), work, cap=65536)
            empty_pin, _, empty_meta = bio.read_file(logs/(name+".stdin.bin"), work, 0)
            require(argv_record["stdin_bytes"] == 0 and
                    argv_record["stdin_sha256"] == sha256(b"").hexdigest() and
                    empty_pin == {"bytes": 0, "sha256": sha256(b"").hexdigest()},
                    "fixed_empty_stdin")
            record["command_inputs"][name] = {"argv": argv_pin,
                "stdin": {"pin": empty_pin, "metadata": empty_meta}}
    except BaseException as exc:
        error(record, exc, "qualification")
    finally:
        actions = []
        if record["artifact"].get("retained") is not None:
            actions.append(("executables_after", lambda: artifacts_after(record["artifact"], final)))
        if record["hia_copy"]:
            actions.append(("HIA_copy_after", lambda: hia_copy_after(record["hia_copy"], final)))
        if record["owner_runtime_before"]:
            actions.append(("Owner_runtime_after",
                            lambda: runtime_snapshot(final, record["owner_runtime_after"])))
        if record["compiler_before"] is not None:
            actions.append(("compiler_after",
                lambda: record.update(compiler_after=build_profile.snapshot(final))))
        if record["source_before"]:
            actions.append(("source_after",
                lambda: source_snapshot(freeze, freeze_pin, final, record["source_after"])))
        if meter is not None:
            actions.append(("disk_after", lambda: meter.sample(ROOT, final, strict=True)))
        for name, action in actions:
            try:
                action()
            except BaseException as exc:
                error(record, exc, name)
        try:
            require(record["source_before"] and record["source_before"] == record["source_after"],
                    "complete_source_first_last")
            require(record["owner_runtime_before"] and
                    record["owner_runtime_before"] == record["owner_runtime_after"],
                    "complete_original_Owner_runtime_first_last")
            require(record["compiler_before"] is not None and
                    record["compiler_before"] == record["compiler_after"],
                    "complete_original_compiler_first_last")
            if created:
                require(list((OUT/"tmp").iterdir()) == [], "new_tmp_final_empty")
            if auth_pin is not None:
                pin, _, meta = bio.read_file(ROOT/"AUTH_v1.json", final, 65536)
                record["AUTH_after"] = {"pin": pin, "metadata": meta}
                require(pin == auth_pin and meta == record["AUTH"]["metadata"],
                        "approved_AUTH_first_last")
        except BaseException as exc:
            error(record, exc, "final_identity")
        record["cleanup_errors"].extend(bio.CLEANUP)
        record["disk"] = None if meter is None else meter.report()
        record["command_read_reservations"] = checks.RESERVATIONS
        record["io_before_outputs"] = dict(bio.IO)
        record["elapsed_seconds_before_outputs"] = time.monotonic()-started
        record["passed"] = (record["first_error"] is None and not record["cleanup_errors"] and
            record["adapter"].get("complete") is True and
            record["hia_admission"].get("complete") is True and
            record["comparison"].get("complete") is True and
            len(checks.OBSERVED) == 2 and all(x["complete"] for x in checks.OBSERVED))
        if created:
            try:
                record["comparison_output"] = put_json(OUT/"COMPARISON.json",
                    record["comparison"], final, 1 << 20)
                members = inventory(final)
                members["RESULT.json"] = put_json(OUT/"RESULT.json", record, final, 2 << 20)
                manifest = {"schema": "hepta.q52-connect.output-manifest.v1",
                    "members": members, "result_passed_before_manifest": record["passed"],
                    "H_terminal_and_all_members_required": True}
                put_json(OUT/"MANIFEST.json", manifest, final, 65536)
                bio.check_time(final)
            except BaseException as exc:
                error(record, exc, "final_output")
                record["passed"] = False
                try:
                    put_json(OUT/"FINALIZATION_FAILED.json",
                        {"schema": "hepta.q52-connect.finalization-failure.v1",
                         "first_error": record["first_error"],
                         "cleanup_errors": record["cleanup_errors"]},
                        final, 65536)
                except BaseException:
                    pass
        terminal = {"schema": "hepta.q52-connect.outer-terminal.v1",
            "passed": record["passed"], "first_error": record["first_error"],
            "cleanup_errors": record["cleanup_errors"], "commands": len(checks.OBSERVED),
            "actual_native_calls": record["actual_native_calls"],
            "io_after_outputs": dict(bio.IO), "io_cleanup_after_outputs": list(bio.CLEANUP),
            "elapsed_seconds": time.monotonic()-started,
            "no_retry": True}
        print(json.dumps(terminal, sort_keys=True, separators=(",", ":"), allow_nan=False),
              flush=True)
    return 0 if record["passed"] else 1
