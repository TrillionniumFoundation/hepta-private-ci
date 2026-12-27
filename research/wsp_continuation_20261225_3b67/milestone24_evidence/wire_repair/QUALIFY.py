"""One approved legal-wire recovery qualification: fixed tiny and saved-world structure."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback
import types

OPERATION = "wsp-3b67-e6-event-adapter-legal-wire-recovery-v2-q1"
HERE = Path(__file__).resolve().parent


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path, maximum=2 << 20):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        a = os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and a.st_size <= maximum, "regular bounded file")
        raw = f.read(maximum + 1)
        b = os.fstat(f.fileno())
    av = (a.st_dev, a.st_ino, a.st_size, a.st_mtime_ns)
    bv = (b.st_dev, b.st_ino, b.st_size, b.st_mtime_ns)
    need(av == bv and len(raw) <= maximum, "file changed during read")
    return raw, av


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def put(root, name, value):
    raw = canonical(value)
    need(len(raw) <= 2 << 20, "bounded output")
    with (root / name).open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return pin(raw)


def main():
    need(len(sys.argv) == 3, "request SHA and approval SHA required")
    for digest in sys.argv[1:]:
        need(len(digest) == 64 and all(c in "0123456789abcdef" for c in digest), "SHA format")
    request_raw, request_version = read(HERE / "QUALIFICATION_REQUEST.json")
    approval_raw, approval_version = read(HERE / "ROOT_EXECUTION_APPROVAL.json")
    need(pin(request_raw)["sha256"] == sys.argv[1] and pin(approval_raw)["sha256"] == sys.argv[2],
         "control identities")
    request, approval = json.loads(request_raw), json.loads(approval_raw)
    need(request["schema"] == "hepta.e6.event-adapter.legal-wire-request.v2"
         and request["operation_key"] == OPERATION, "fixed synthetic request")
    need(approval["schema"] == "hepta.e6.event-adapter.legal-wire-root-approval.v2"
         and approval["operation_key"] == OPERATION and approval["request"] == pin(request_raw)
         and approval["freeze"] == request["freeze"] and approval["authorized"] is True
         and type(approval["allowed_runs"]) is int and approval["allowed_runs"] == 1,
         "explicit root source/protocol approval")
    out = HERE / "qualification_q1"
    out.mkdir(exist_ok=False, mode=0o700)
    start, cpu = time.monotonic(), time.process_time()
    tracked = {"QUALIFICATION_REQUEST.json": (pin(request_raw), request_version),
               "ROOT_EXECUTION_APPROVAL.json": (pin(approval_raw), approval_version)}
    raw_sources = {}
    structure_counts, structure_state = None, {}
    result = {"operation_key": OPERATION, "passed": False, "fixture_started": False,
              "phase": "preconditions", "new_TEST_model_RN_Core_native": 0, "structural_started": False,
              "decision": None, "outer_trusted_terminal_required": True}
    exit_code = 1
    try:
        need(sys.platform == "linux" and sys.flags.isolated and sys.flags.no_site and not sys.flags.optimize,
             "Linux, -I -S without optimization")
        allowed = os.sched_getaffinity(0)
        need(bool(allowed), "nonempty allowed CPU set")
        os.sched_setaffinity(0, {min(allowed)})
        need(len(os.sched_getaffinity(0)) == 1, "one allowed CPU")
        need(request["resource_limits"] == {"CPU_soft_seconds": 10, "CPU_hard_seconds": 12,
             "address_space_bytes": 268435456, "wall_seconds": 20, "file_bytes": 4194304},
             "fixed synthetic limits")
        for key, soft, hard in ((resource.RLIMIT_CPU, 10, 12),
                               (resource.RLIMIT_AS, 268435456, 268435456),
                               (resource.RLIMIT_FSIZE, 4194304, 4194304)):
            current = resource.getrlimit(key)
            need((current[0] == resource.RLIM_INFINITY or current[0] >= soft)
                 and (current[1] == resource.RLIM_INFINITY or current[1] >= hard),
                 "do not weaken an existing stricter limit")
            resource.setrlimit(key, (soft, hard))
        signal.signal(signal.SIGALRM, lambda _s, _f: (_ for _ in ()).throw(TimeoutError("fixed tiny wall")))
        signal.alarm(20)
        sys.set_int_max_str_digits(100000)
        frozen_raw, frozen_version = read(HERE / "FREEZE.json")
        need(pin(frozen_raw) == request["freeze"], "source freeze identity")
        freeze = json.loads(frozen_raw)
        tracked["FREEZE.json"] = (pin(frozen_raw), frozen_version)
        need(freeze["schema"] == "hepta.e6.event-adapter.source-freeze.v1", "freeze schema")
        for member in freeze["members"]:
            name = member["path"]
            need(type(name) is str and Path(name).name == name and name not in tracked, "flat unique frozen name")
            raw, version = read(HERE / name)
            expected = {"bytes": member["bytes"], "sha256": member["sha256"]}
            need(pin(raw) == expected, "frozen source bytes: " + name)
            tracked[name] = (expected, version)
            raw_sources[name] = raw
        result["phase"] = "fixed_synthetic_menu"
        loader = types.ModuleType("frozen_event_tiny_loader")
        loader.__file__ = str(HERE / "TINY_LOADER.py")
        exec(compile(raw_sources["TINY_LOADER.py"], loader.__file__, "exec"), loader.__dict__)
        result["fixture_started"] = True
        menu = loader.qualify({name: raw_sources[name] for name in loader.EXPECTED})
        result.update(menu=menu, passed=False, phase="fixed_saved_world_structure")
        need(menu["passed"] is True and menu["methods"] == 15
             and menu["api"] == {"attempts": 72, "returns": 17, "expected_refusals": 55},
             "fixed 15-method/72-call synthetic menu")
        structure = types.ModuleType("frozen_event_structure_regression")
        structure.__file__ = str(HERE / "STRUCTURE_REGRESSION.py")
        exec(compile(raw_sources["STRUCTURE_REGRESSION.py"], structure.__file__, "exec"), structure.__dict__)
        from collections import Counter
        structure_counts = Counter()
        result["structural_started"] = True
        record = structure.run({n: raw_sources[n] for n in structure.NAMES},
            raw_sources["FIRST_WORLD_INPUTS.json"], structure_counts, structure_state)
        need(record["passed"] is True and record["join_attempts"] == 2
             and record["join_returns"] == record["expected_refusals"] == 1
             and not loader.forbidden(), "complete fixed saved-world structural menu")
        result.update(structure=record, passed=True, phase="complete_pending_after")
        exit_code = 0
    except BaseException as error:
        result.update(passed=False, failure_type=type(error).__name__, failure=str(error)[:2000],
                      traceback=traceback.format_exc(limit=8)[-12000:])
        module = sys.modules.get("test_tiny")
        if module is not None:
            result["partial_api"] = dict(module.API)
            result["partial_work"] = dict(module.WORK)
            result["partial_independent_work"] = dict(module.DIRECT)
    finally:
        signal.alarm(0)
        after, errors = {}, {}
        for name, (expected, version) in tracked.items():
            try:
                raw, observed_version = read(HERE / name)
                need(pin(raw) == expected and observed_version == version, "source after identity")
                after[name] = expected
            except BaseException as error:
                errors[name] = str(error)[:1000]
        if errors:
            result["passed"] = False
            exit_code = 1
        result.update(structural_counts={} if structure_counts is None else dict(structure_counts),
            structural_state=structure_state,
            source_before={k: v[0] for k, v in tracked.items()}, source_after=after,
            after_errors=errors, source_after_equal=not errors,
            cpu_seconds=time.process_time() - cpu, wall_seconds=time.monotonic() - start,
            maxrss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            maxrss_unit="platform native; Linux KiB, macOS bytes",
            actual_python=sys.version, actual_executable=sys.executable,
            affinity=sorted(os.sched_getaffinity(0)),
            external_full_interpreter_dependency_identity_record_required=True,
            resource_limits_actual={name: list(resource.getrlimit(getattr(resource, name))) for name in
                ("RLIMIT_CPU", "RLIMIT_AS", "RLIMIT_FSIZE")},
            alarm_covers_menu_not_final_after_cleanup=True, automatic_retry=False)
        identity = put(out, "RESULT.json", result)
        print(json.dumps({"passed": result["passed"], "result": identity, "operation_key": OPERATION,
                          "outer_trusted_terminal_required": True}, sort_keys=True))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

