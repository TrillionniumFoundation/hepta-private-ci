"""Bounded byte IO copied from the fixed raw extractor; no model or subprocess."""
import hashlib
import json
import os
from pathlib import Path
import stat
import time

START = time.monotonic()
FINAL = START + 27
OUTPUT = None
IO = dict(opens=0, read_calls=0, reserved_bytes=0, returned_bytes=0, observations=[], cleanup_errors=[])
WORK = dict(hash_bytes=0)
OUT = dict(attempts=[], files={}, reserved_bytes=0, returned_bytes=0)
BEFORE = {}
FINAL_ERRORS = []


def need(ok, why):
    if not ok:
        raise ValueError(why)


def checkpoint(final=False):
    need(time.monotonic() < (FINAL if final else START + 20), "extract_deadline")


def pin(raw):
    WORK["hash_bytes"] += len(raw)
    need(WORK["hash_bytes"] <= 64 << 20, "hash_byte_cap")
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def valid_pin(p, cap):
    return (type(p) is dict and set(p) == {"bytes", "sha256"}
            and type(p["bytes"]) is int and 0 < p["bytes"] <= cap
            and type(p["sha256"]) is str and len(p["sha256"]) == 64
            and all(c in "0123456789abcdef" for c in p["sha256"]))


def stamp(s):
    return {k: getattr(s, k) for k in ("st_dev", "st_ino", "st_mode", "st_nlink",
                                      "st_size", "st_mtime_ns", "st_ctime_ns")}


def read(path, expected, cap, role, phase):
    checkpoint(True)
    item = dict(role=role, phase=phase, path=str(path), expected=expected, before=None,
                after=None, returned=None, error=None)
    IO["observations"].append(item)
    stream, fd, primary, raw = None, None, None, None
    try:
        need(valid_pin(expected, cap) and path.is_absolute() and path.resolve(strict=True) == path,
             "absolute_exact_input")
        s = path.lstat(); item["before"] = stamp(s)
        need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_size == expected["bytes"], "regular_input_size")
        need(IO["opens"] < 64 and IO["read_calls"] < 64
             and IO["reserved_bytes"] + s.st_size + 1 <= 40 << 20, "input_pre_read_cap")
        IO["opens"] += 1
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        stream = os.fdopen(fd, "rb"); fd = None
        need(stamp(os.fstat(stream.fileno())) == item["before"], "same_input_fd")
        IO["read_calls"] += 1; IO["reserved_bytes"] += s.st_size + 1
        raw = stream.read(s.st_size + 1)
        IO["returned_bytes"] += len(raw); item["returned"] = pin(raw)
        item["after"] = stamp(path.lstat())
        need(item["before"] == item["after"] == stamp(os.fstat(stream.fileno()))
             and item["returned"] == expected, "unchanged_exact_input")
        if phase == "before":
            need(role not in BEFORE, "one_first_read_per_role")
            BEFORE[role] = dict(path=str(path), expected=expected, cap=cap, natural=item["before"])
        elif phase == "after":
            need(BEFORE[role]["natural"] == item["before"], "same_current_metadata_before_after")
    except BaseException as error:
        primary = error; item["error"] = dict(type=type(error).__name__, message=str(error)[:1000])
    for close in ([lambda: os.close(fd)] if fd is not None else []) + ([stream.close] if stream is not None else []):
        try:
            close()
        except BaseException as error:
            IO["cleanup_errors"].append(dict(type=type(error).__name__, message=str(error)[:1000]))
            if primary is None:
                primary = error
    if primary is not None:
        raise primary
    return raw


def unique_object(pairs):
    result = {}
    for k, v in pairs:
        need(k not in result, "duplicate_JSON_key"); result[k] = v
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique_object,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError("nonfinite_JSON:" + x)))


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def put(name, raw, emergency=False):
    checkpoint(True)
    need(name in ("FEATURE.json", "QUALIFICATION.json", "RESULT.json", "MANIFEST.json", "FINALIZATION_FAILED.json")
         and len(OUT["attempts"]) < 5, "fixed_output_name")
    need(len(raw) <= 1 << 20 and OUT["reserved_bytes"] + len(raw) <= (2 << 20) - (0 if emergency else 65536),
         "output_pre_write_cap")
    OUT["reserved_bytes"] += len(raw)
    event = dict(name=name, expected=pin(raw), returned=0, readback=False)
    OUT["attempts"].append(event)
    with (OUTPUT / name).open("xb") as stream:
        event["returned"] = stream.write(raw); OUT["returned_bytes"] += event["returned"]
        need(event["returned"] == len(raw), "complete_output_write")
        stream.flush(); os.fsync(stream.fileno())
    need(read(OUTPUT / name, event["expected"], 1 << 20, "output/" + name, "readback") == raw,
         "complete_output_readback")
    event["readback"] = True; OUT["files"][name] = event["expected"]


import sys
import types

BASE = Path("/home/qian-qi/.cache/ndu-visibility-bit-conditional12-source-282018167c22-v1/frozen_v1")
RESULT_ROOT = Path("/home/qian-qi/.cache/ndu-visibility-bit-conditional12-result-282018167c22-v1")
io = sys.modules[__name__]

PYTHON = dict(bytes=7477160, sha256="52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41")
FILES = ("visibility_feature.py", "visibility_feature_qualification.py",
         "run_visibility_feature.py", "EXPECTED_PLAN.json")
INPUTS = {
    "P": Path("/home/qian-qi/.cache/hepta-ndu-joint-282018167c22/study-v1/inputs/train.npz"),
    "C": Path("/home/qian-qi/.cache/hepta-ndu-state-flag-edit-282018167c22-v1/frozen_v2/inputs/data.npz"),
}

def load_verified(name, raw):
    module = types.ModuleType(name)
    module.__file__ = str(BASE / (name + ".py"))
    module.__package__ = ""
    sys.modules[name] = module
    exec(compile(raw, module.__file__, "exec", dont_inherit=True), module.__dict__)
    return module

def main():
    record = dict(schema="hepta.visibility-bit.run.v1", mode=None, passed=False,
                  first_error=None, final_errors=io.FINAL_ERRORS, IO=io.IO, byte_work=None,
                  qualification=None, source=None, python=None, outputs=io.OUT,
                  models=0, AD=0, subprocesses=0, RNG=0,
                  runtime_scope="current fixed Python executable and listed source bytes only; not a full stdlib/703-runtime requalification")
    made, feature, qualification = False, None, None
    try:
        io.need(len(sys.argv) == 4 and sys.argv[1] in ("qualification", "actual"), "fixed_mode")
        mode = sys.argv[1]; record["mode"] = mode
        io.need(sys.argv[2].isascii() and sys.argv[2].isdecimal() and 1 <= len(sys.argv[2]) <= 6
                and (sys.argv[2] == "0" or not sys.argv[2].startswith("0")), "freeze_size_argument")
        freeze_pin = dict(bytes=int(sys.argv[2]), sha256=sys.argv[3])
        io.need(io.valid_pin(freeze_pin, 65536), "freeze_pin_argument")
        io.need(Path(__file__).resolve(strict=True) == BASE / "run_visibility_feature.py"
                and sys.executable == "/usr/bin/python3.14"
                and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode, "fixed_interpreter_entry")
        io.OUTPUT = RESULT_ROOT / ("qualification_v1" if mode == "qualification" else "feature_actual_v1")
        io.OUTPUT.mkdir(parents=True, exist_ok=False); made = True
        freeze_raw = io.read(BASE / "SOURCE_FREEZE.json", freeze_pin, 65536, "freeze", "before")
        freeze = io.parse(freeze_raw)
        io.need(set(freeze) == {"schema", "files"} and freeze["schema"] == "hepta.visibility-bit.source-freeze.v1"
                and set(freeze["files"]) == set(FILES), "fixed_source_freeze")
        python_raw = io.read(Path(sys.executable), PYTHON, 8 << 20, "python", "before")
        record["python"] = dict(version=sys.version, executable=sys.executable, pin=io.pin(python_raw))
        sources = {name: io.read(BASE / name, freeze["files"][name], 65536, "source/" + name, "before")
                   for name in FILES}
        record["source"] = dict(freeze=freeze_pin, files=freeze["files"])
        io.checkpoint()
        decoder = load_verified("visibility_feature", sources["visibility_feature.py"])
        if mode == "qualification":
            tests = load_verified("visibility_feature_qualification", sources["visibility_feature_qualification.py"])
            qualification = tests.run_feature_qualification(); record["qualification"] = qualification
            io.need(qualification["passed"] is True and qualification["passed_cases"] == 8
                    and len(qualification["cases"]) == 8, "all_eight_byte_cases")
        else:
            data = {name: io.read(path, dict(bytes=decoder.PINS[name][0], sha256=decoder.PINS[name][1]), 262144, "input/" + name, "before")
                    for name, path in INPUTS.items()}
            work = decoder.FeatureWork(); work.started = io.START; record["byte_work"] = work.state
            _, feature, _ = decoder.extract_visibility(data["P"], data["C"], sources["EXPECTED_PLAN.json"], work)
        io.checkpoint()
    except BaseException as error:
        record["first_error"] = dict(type=type(error).__name__, message=str(error)[:2000])
        if record["byte_work"] is None and hasattr(error, "feature_work"):
            record["byte_work"] = error.feature_work
    for role, before in list(io.BEFORE.items()):
        try:
            io.read(Path(before["path"]), before["expected"], before["cap"], role, "after")
        except BaseException as error:
            io.FINAL_ERRORS.append(dict(role=role, type=type(error).__name__, message=str(error)[:1000]))
    success = (record["first_error"] is None and not io.FINAL_ERRORS and not io.IO["cleanup_errors"]
               and (feature is not None or qualification is not None))
    if not made:
        print(json.dumps(record, sort_keys=True, allow_nan=False), flush=True)
        return 1
    try:
        if qualification is not None:
            io.put("QUALIFICATION.json", io.encoded(qualification))
        if success and feature is not None:
            io.put("FEATURE.json", feature)
        record["passed"] = success
        record["elapsed_before_RESULT"] = io.time.monotonic() - io.START
        record["outputs_before_RESULT"] = dict(io.OUT["files"])
        io.put("RESULT.json", io.encoded(record))
        io.put("MANIFEST.json", io.encoded(io.OUT["files"]))
        io.checkpoint(True)
        print(json.dumps(dict(passed=success, mode=record["mode"], files=io.OUT["files"],
                              recorded_roles_after_equal=not io.FINAL_ERRORS,
                              wall_seconds=io.time.monotonic()-io.START), sort_keys=True), flush=True)
        return 0 if success else 1
    except BaseException as error:
        failure = dict(passed=False, first_error=record["first_error"], final_errors=io.FINAL_ERRORS,
                       late_error=dict(type=type(error).__name__, message=str(error)[:2000]),
                       IO=io.IO, output=io.OUT, byte_work=record["byte_work"])
        try:
            io.put("FINALIZATION_FAILED.json", io.encoded(failure), True)
        except BaseException as late:
            failure["failure_artifact_error"] = str(late)[:1000]
        print(json.dumps(failure, sort_keys=True, allow_nan=False), flush=True)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
