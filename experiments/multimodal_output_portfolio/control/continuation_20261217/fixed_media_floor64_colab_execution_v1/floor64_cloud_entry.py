#!/usr/bin/env python3
"""Official private-input carrier; frozen floor64 source is entered exactly once."""
import sys
import time
BOOT_WALL, BOOT_CPU = time.monotonic(), time.process_time()
sys.dont_write_bytecode = True

import hashlib
import json
import os
from pathlib import Path
import resource
import runpy
import signal
import traceback

REQUEST = "ndu-fixed-media-floor-probe-colab-v1"
TOTAL_WALL, TOTAL_CPU, ADMISSION_WALL = 24.0, 11.0, 4.0
FILE_CAP, READ_CAP, CARRIER_CAP = 4 * 1024**2, 24 * 1024**2, 65536
INPUT_SHA = "9f592281d5d9274f38e792717957053d97f640a8def6049a42779d5b59757ea7"
SOURCE_NAME, INPUT_NAME = "fixed_media_probe.py", "INPUT.json"
REPORT_DIR = "fixed_media_floor_probe_v1"
ALIASES = (("OUTCOME.json", "FLOOR_OUTCOME.json"),
           ("MANIFEST.json", "FLOOR_MANIFEST.json"))
CARRIER_NAME = "FLOOR_CARRIER.json"
FILES = [
  {
    "name": "fixed_media_probe.py",
    "bytes": 27930,
    "sha256": "d7f00ca84263db8e9fd2d6870dacb90b0957ed8faf7a043b07b15004b2bb8fd5",
    "git_blob": "e9a33fd9469559ee153770e63e253df973b48534"
  },
  {
    "name": "INPUT.json",
    "bytes": 9182,
    "sha256": "9f592281d5d9274f38e792717957053d97f640a8def6049a42779d5b59757ea7",
    "git_blob": "d6995315098e94659e6dc958b2a77fc68f165e05"
  },
  {
    "name": "RATIONAL_AND_QUALITY.json",
    "bytes": 1234701,
    "sha256": "33023b3a10eb32ff15bbd02063f5612389be22920c46467a7c25feb6e42db5d8",
    "git_blob": "03e118c64fdb68a0e392672ca1f313d9f0a10325"
  },
  {
    "name": "RESULT.original.json",
    "bytes": 8781,
    "sha256": "af14d8a94611572df46a39ea8802ee14446ca6029c0fb010efb1015dc1a31f3f",
    "git_blob": "15ffd5caac3e08cc78a5fca72d86539a72bae335"
  },
  {
    "name": "ROOT_RECEPTION.json",
    "bytes": 6812,
    "sha256": "6a7b710f384486e47e19507262d75c65e2f9cc365639d0bece9435b13f15b785",
    "git_blob": "42e44bf0795ce7676421c8d5e733faa2bffb031a"
  },
  {
    "name": "RECEIVER_MANIFEST.json",
    "bytes": 1160,
    "sha256": "d6e9e7b9f5a17ed4c22a0e0b91d066800493c2af87242c239fda30fd9454803c",
    "git_blob": "5b6d94e1af62f2a3d7c22cf50b27fc1370640c02"
  },
  {
    "name": "ORIGINAL_FLOORS.json",
    "bytes": 5042,
    "sha256": "ccbb363e927a6c771618995072bc3577791f3097e1ef7e072ff5de5c4c5ad273",
    "git_blob": "9f25a11a0e0d1a8afb095de0cc92a9ab815aa225"
  }
]
READ_BYTES = 0


class CarrierLimit(RuntimeError):
    pass


def guard():
    if time.monotonic() - BOOT_WALL > TOTAL_WALL:
        raise CarrierLimit("original wrapper wall deadline")
    if time.process_time() - BOOT_CPU > TOTAL_CPU:
        raise CarrierLimit("wrapper CPU within unchanged hard CPU limit")


def need(ok, reason):
    guard()
    if not ok:
        raise ValueError(reason)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                git_blob=hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest())


def no_duplicates(items):
    out = {}
    for key, value in items:
        if key in out:
            raise ValueError("duplicate JSON key")
        out[key] = value
    return out


def decode(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=no_duplicates,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def read_regular(path, cap=FILE_CAP):
    global READ_BYTES
    need(path.is_absolute() and not path.is_symlink()
         and path.resolve(strict=True) == path and path.is_file(), "literal regular file")
    need(path.stat().st_size <= cap, "bounded complete file")
    with path.open("rb") as stream:
        raw = stream.read(cap + 1)
    READ_BYTES += len(raw)
    need(len(raw) <= cap and READ_BYTES <= READ_CAP, "wrapper complete-read caps")
    return raw


def write_exclusive(path, raw, cap):
    need(len(raw) <= cap and not path.exists() and not path.is_symlink(), "new bounded flat artifact")
    with path.open("xb") as stream:
        stream.write(raw)
    need(read_regular(path, cap) == raw, "complete copied artifact byte equality")
    return pin(raw)


def lower_limit(kind, soft, hard):
    old_soft, old_hard = resource.getrlimit(kind)
    new_hard = hard if old_hard == resource.RLIM_INFINITY else min(hard, old_hard)
    new_soft = min(soft, new_hard)
    if old_soft != resource.RLIM_INFINITY:
        new_soft = min(new_soft, old_soft)
    resource.setrlimit(kind, (new_soft, new_hard))


def on_limit(signum, frame):
    raise CarrierLimit("wrapper process signal " + str(signum))


def remaining_timer():
    remaining = TOTAL_WALL - (time.monotonic() - BOOT_WALL)
    if remaining <= 0:
        raise CarrierLimit("no wrapper wall publication budget remains")
    signal.signal(signal.SIGALRM, on_limit)
    signal.signal(signal.SIGXCPU, on_limit)
    signal.setitimer(signal.ITIMER_REAL, remaining)


def limits():
    need(sys.implementation.name == "cpython" and sys.platform.startswith("linux")
         and (3, 10) <= sys.version_info[:2] < (3, 15), "Linux CPython3.10..3.14")
    lower_limit(resource.RLIMIT_CPU, 11, 12)
    lower_limit(resource.RLIMIT_AS, 512 * 1024**2, 512 * 1024**2)
    lower_limit(resource.RLIMIT_FSIZE, FILE_CAP, FILE_CAP)
    remaining_timer()


def exception_record(exc):
    return dict(type=type(exc).__name__, message=str(exc)[:2048],
                traceback=traceback.format_exc()[-8192:])


def manifest_metadata(raw, outcome, source_exit):
    obj = decode(raw)
    expected_source = {k: FILES[0][k] for k in ("bytes", "sha256", "git_blob")}
    expected_input = {k: FILES[1][k] for k in ("bytes", "sha256", "git_blob")}
    need(obj["schema"] == "fixed-media-floor-probe.v1.publication"
         and obj["publication_complete"] is True
         and type(obj["normal"]) is bool
         and obj["process_exit_code"] == source_exit,
         "original complete publication metadata and original exit")
    need(obj["files"] == [dict(pin(outcome), name="OUTCOME.json")]
         and obj["input"] == expected_input and obj["source"] == expected_source,
         "unchanged original manifest links complete OUTCOME and frozen inputs")
    need(obj["original_failure_not_converted_to_success"] is True,
         "original failure semantics retained")
    if source_exit == 0:
        need(obj["normal"] is True, "zero exit requires original normal manifest")
    else:
        need(obj["normal"] is False, "nonzero original publication remains nonnormal")
    return dict(original_normal=obj["normal"], publication_complete=True,
                process_exit_code=source_exit, scientific_fields_recomputed=False)


def main():
    work = None
    source_exit = None
    source_entered = False
    namespace_admitted = False
    system_exit_observed = False
    source_returned = False
    source_exception = None
    admission = None
    copies, errors = [], []
    manifest = None
    old_argv = list(sys.argv)
    source_started = None
    try:
        limits()
        raw_root = os.environ.get("HEPTA_PRIVATE_INPUT_ROOT")
        raw_attestation = os.environ.get("HEPTA_PRIVATE_INPUT_ATTESTATION")
        need(type(raw_root) is str and raw_root and type(raw_attestation) is str and raw_attestation,
             "official private-input environment required")
        inputs, attestation = Path(raw_root), Path(raw_attestation)
        need(inputs.is_absolute() and inputs.name == "inputs" and not inputs.is_symlink()
             and inputs.resolve(strict=True) == inputs and inputs.is_dir(),
             "canonical private inputs namespace")
        candidate_work = inputs.parent / "work"
        need(candidate_work.is_dir() and not candidate_work.is_symlink()
             and candidate_work.resolve(strict=True) == candidate_work
             and attestation.is_absolute() and attestation.parent == candidate_work
             and attestation != candidate_work / CARRIER_NAME,
             "attestation and inputs belong to the same private namespace")
        attestation_pin = pin(read_regular(attestation))
        work = candidate_work
        need(not (work / REPORT_DIR).exists() and not (work / REPORT_DIR).is_symlink()
             and all(not (work / name).exists() and not (work / name).is_symlink()
                     for name in (CARRIER_NAME,) + tuple(alias for _, alias in ALIASES)),
             "fresh outputs only; no previous request is replayed")
        namespace_admitted = True
        actual_files = []
        for expected in FILES:
            path = inputs / expected["name"]
            actual = pin(read_regular(path, 65536 if expected["name"] in (SOURCE_NAME, INPUT_NAME) else FILE_CAP))
            need(all(actual[key] == expected[key] for key in ("bytes", "sha256", "git_blob")),
                 "exact frozen private-input closure")
            actual_files.append(dict(actual, name=expected["name"]))
        available = sorted(os.sched_getaffinity(0))
        need(available and len(available) <= 4096, "nonempty bounded current CPU affinity")
        selected_cpu = available[0]
        os.sched_setaffinity(0, {selected_cpu})
        need(os.sched_getaffinity(0) == {selected_cpu}, "one currently permitted CPU")
        os.chdir(work)
        need(Path.cwd() == work, "source cwd is the private work directory")
        admission = dict(files=actual_files, attestation_pin=attestation_pin,
                         inputs=str(inputs), work=str(work), available_cpus=available,
                         selected_cpu=selected_cpu,
                         resource_limits={name: list(resource.getrlimit(kind)) for name, kind in (
                             ("CPU", resource.RLIMIT_CPU), ("AS", resource.RLIMIT_AS), ("FSIZE", resource.RLIMIT_FSIZE))})
        need(time.monotonic() - BOOT_WALL <= ADMISSION_WALL, "fixed wrapper admission wall cap")
        argv = [str(inputs / SOURCE_NAME), "--input", str(inputs / INPUT_NAME), "--input-sha256", INPUT_SHA]
        sys.argv = argv
        source_started = dict(wall=time.monotonic() - BOOT_WALL, cpu=time.process_time() - BOOT_CPU)
        source_entered = True
        try:
            runpy.run_path(str(inputs / SOURCE_NAME), run_name="__main__")
            source_returned = True
        except SystemExit as exc:
            system_exit_observed = True
            if type(exc.code) is int and 0 <= exc.code <= 255:
                source_exit = exc.code
            else:
                source_exception = dict(type="UnexpectedSystemExit", value=repr(exc.code)[:2048])
        except BaseException as exc:
            source_exception = exception_record(exc)
        finally:
            sys.argv = old_argv
        remaining_timer()
        need(not source_returned and system_exit_observed and source_exit is not None,
             "source must retain its original SystemExit; no fabricated source status")
    except BaseException as exc:
        errors.append(exception_record(exc))
        sys.argv = old_argv
    try:
        remaining_timer()
        need(work is not None, "no valid private work directory for carrier publication")
        report_dir = work / REPORT_DIR
        originals = {}
        if source_entered and namespace_admitted and (report_dir.exists() or report_dir.is_symlink()):
            need(not report_dir.is_symlink(), "no report directory symlink")
            need(report_dir.is_dir() and report_dir.resolve(strict=True) == report_dir,
                 "literal original report directory")
            names = sorted(path.name for path in report_dir.iterdir())
            need(set(names) <= {name for name, _ in ALIASES}, "only original fixed report names")
            for original, alias in ALIASES:
                path = report_dir / original
                if path.exists() or path.is_symlink():
                    raw = read_regular(path)
                    originals[original] = raw
                    copied = write_exclusive(work / alias, raw, FILE_CAP)
                    copies.append(dict(original_name=original, alias_name=alias, **copied))
        if set(originals) == {"OUTCOME.json", "MANIFEST.json"} and source_exit is not None:
            manifest = manifest_metadata(originals["MANIFEST.json"], originals["OUTCOME.json"], source_exit)
        if source_exit == 0:
            need(len(copies) == 2 and manifest is not None and manifest["original_normal"] is True,
                 "zero source exit cannot replace complete original output reception")
    except BaseException as exc:
        errors.append(exception_record(exc))
    wrapper_exit = source_exit if source_exit not in (None, 0) else (0 if not errors and manifest is not None else 1)
    carrier = dict(
        schema="floor64-official-private-input-carrier.v1", request=REQUEST,
        namespace_admitted=namespace_admitted,
        source_entered=source_entered, source_entry_calls=int(source_entered),
        source_entry_call_scope="attempted runpy invocation; not a claim that mathematical work completed",
        source_system_exit_observed=system_exit_observed, source_exit_code=source_exit,
        source_returned_without_SystemExit=source_returned, source_exception=source_exception,
        wrapper_exit_code=wrapper_exit, carrier_complete=not errors and len(copies) == 2 and manifest is not None,
        admission=admission, source_start=source_started, copied_original_files=copies,
        original_manifest_metadata=manifest, missing_original_files=[
            original for original, _ in ALIASES if original not in {row["original_name"] for row in copies}],
        errors=errors, wrapper_read_bytes_before_carrier=READ_BYTES,
        clock_scope="wrapper start through before carrier serialization; source uses its unchanged own BOOT clocks",
        cpu_seconds_before_carrier=time.process_time() - BOOT_CPU,
        wall_seconds_before_carrier=time.monotonic() - BOOT_WALL,
        no_scientific_fields_recomputed=True, no_original_file_rewritten=True,
        original_source_failure_not_promoted=True,
        limits=dict(source_work_CPU=8, source_work_wall=12, source_publication_CPU=10,
                    source_publication_wall=18, wrapper_total_CPU=TOTAL_CPU,
                    wrapper_total_wall=TOTAL_WALL, CPU_soft=11, CPU_hard=12,
                    AS=512 * 1024**2, FSIZE=FILE_CAP, wrapper_read=READ_CAP,
                    source_files_never_replayed=True))
    try:
        remaining_timer()
        need(work is not None and namespace_admitted, "valid fresh admitted work namespace required")
        raw = (json.dumps(carrier, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")
        write_exclusive(work / CARRIER_NAME, raw, CARRIER_CAP)
        guard()
        print(json.dumps(dict(wrapper_exit_code=wrapper_exit, source_exit_code=source_exit,
                              carrier_complete=carrier["carrier_complete"],
                              artifacts=[row["alias_name"] for row in copies] + [CARRIER_NAME],
                              wall_seconds=time.monotonic() - BOOT_WALL,
                              cpu_seconds=time.process_time() - BOOT_CPU,
                              wrapper_read_bytes_total=READ_BYTES), sort_keys=True))
    except BaseException as exc:
        print("FLOOR_CARRIER_PUBLICATION_INCOMPLETE " + type(exc).__name__ + ": " + str(exc)[:2048], file=sys.stderr)
        return source_exit if source_exit not in (None, 0) else 1
    return wrapper_exit


if __name__ == "__main__":
    raise SystemExit(main())
