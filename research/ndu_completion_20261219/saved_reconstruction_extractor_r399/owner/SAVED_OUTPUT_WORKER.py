"""Fresh native worker for saved bytes or synthetic codec fixtures; no model call.

The freeze and all real input pins must be supplied by the reviewing owner. This
file does not create a freeze, discover data, launch jobs, or install dependencies.
"""
from pathlib import Path
import ctypes
import hashlib
import json
import os
import resource
import signal
import stat
import sys
import time
import traceback
import types

MIB = 1024 * 1024
ORDER = ("saved_tensor_io", "saved_reconstruction_words", "saved_tensor_codec",
         "saved_reconstruction_binding", "output_mixture_optimizer", "saved_output_point",
         "saved_reconstruction_pipeline")
LIMITS = dict(cpu=[900, 960], as_bytes=4 * 1024**3, wall_seconds=1200, parent_seconds=1215)
STATE = dict(phase="ADMISSION", pending_signal=None)


def problem(error):
    return dict(type=type(error).__name__, message=str(error)[:2048])


def observation(s):
    return {key: getattr(s, "st_" + key) for key in
            ("dev", "ino", "mode", "uid", "gid", "nlink", "size", "mtime_ns", "ctime_ns")}


def checked(path, expected, row, cap, private, keep=True):
    row.update(path=str(path), status="STARTED", bytes_read=0)
    descriptor, primary, pieces = None, None, []
    digest = hashlib.sha256()
    try:
        if (type(expected) is not dict or set(expected) != {"bytes", "sha256"}
                or type(expected["bytes"]) is not int or not 0 <= expected["bytes"] <= cap
                or type(expected["sha256"]) is not str or len(expected["sha256"]) != 64
                or any(x not in "0123456789abcdef" for x in expected["sha256"])):
            raise ValueError("canonical fixed pin")
        p = Path(path)
        if not p.is_absolute():
            raise ValueError("absolute pinned path")
        first = p.lstat()
        row["before"] = observation(first)
        if (not stat.S_ISREG(first.st_mode) or first.st_size > cap
                or (private and (first.st_uid != os.getuid() or first.st_nlink != 1
                                 or stat.S_IMODE(first.st_mode) & 0o077))):
            raise ValueError("bounded regular private input")
        descriptor = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
        if observation(os.fstat(descriptor)) != row["before"]:
            raise ValueError("pinned file changed before open")
        while True:
            part = os.read(descriptor, min(65536, cap + 1 - row["bytes_read"]))
            if not part:
                break
            row["bytes_read"] += len(part)
            digest.update(part)
            if keep:
                pieces.append(part)
            if row["bytes_read"] > cap:
                raise ValueError("pinned input cap")
        row.update(observed=dict(bytes=row["bytes_read"], sha256=digest.hexdigest()),
                   after=observation(os.fstat(descriptor)), path_after=observation(p.lstat()))
        if (row["observed"] != expected or row["bytes_read"] != first.st_size
                or row["before"] != row["after"] or row["before"] != row["path_after"]):
            raise ValueError("complete pinned file identity")
        row["status"] = "COMPLETE"
        return b"".join(pieces) if keep else None
    except BaseException as error:
        primary = error
        row.update(status="FAILED", first_error=problem(error), prefix_sha256=digest.hexdigest())
        if keep:
            row["retained_prefix"] = b"".join(pieces)
        raise
    finally:
        if descriptor is not None:
            try:
                os.close(descriptor)
            except BaseException as error:
                row["close_error"] = problem(error)
                if primary is None:
                    row.update(status="FAILED", first_error=problem(error))
                    raise
                primary.add_note("close: " + str(error)[:512])


def strict_json(raw):
    def pairs(items):
        answer = {}
        for key, value in items:
            if key in answer:
                raise ValueError("duplicate freeze member")
            answer[key] = value
        return answer
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite freeze")))


def stop(signum, frame):
    STATE["pending_signal"] = signum
    if STATE["phase"] in ("ADMISSION", "WORKING", "EXITING"):
        raise TimeoutError("saved-output worker signal " + str(signum))


def main(argv):
    if len(argv) != 4:
        raise ValueError("worker requires freeze path, bytes, SHA256")
    report = dict(schema="hepta.saved-output.worker.v1", status="STARTED", first_error=None,
                  secondary_errors=[], sources_before={}, sources_after={}, freeze_before={}, freeze_after={},
                  interpreter_before={}, interpreter_after={}, runtime_before={}, runtime_after={},
                  input_before={}, input_after={}, binding_before={}, binding_after={}, work={}, modules_loaded=[], work_entered=0, work_returned=0,
                  new_model_calls=0, provider_calls=0, old_science_replays=0)
    started = time.monotonic_ns()
    freeze, io, actual_root, primary, result_pin = None, None, None, None, None
    after_plan = []
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGXCPU, stop)
    signal.signal(signal.SIGALRM, stop)
    try:
        if not sys.flags.isolated or not sys.dont_write_bytecode:
            raise ValueError("isolated no-bytecode interpreter required")
        expected_parent = int(os.environ.get("SAVED_OUTPUT_EXPECTED_PARENT", "0"))
        parent_signal = ctypes.c_int()
        libc = ctypes.CDLL(None, use_errno=True)
        if (sys.platform != "linux" or expected_parent <= 0 or os.getppid() != expected_parent
                or libc.prctl(2, ctypes.byref(parent_signal), 0, 0, 0) != 0
                or parent_signal.value != signal.SIGKILL):
            raise ValueError("same live parent and Linux parent-death SIGKILL")
        report["parent_death_binding"] = dict(expected_parent=expected_parent, observed_parent=os.getppid(),
                                               observed_signal=parent_signal.value)
        freeze_pin = dict(bytes=int(argv[2]), sha256=argv[3])
        raw = checked(argv[1], freeze_pin, report["freeze_before"], MIB, True)
        freeze = strict_json(raw)
        required = {"schema", "run_identity", "mode", "execution_root", "source_root", "sources",
                    "interpreter", "runtime", "input", "binding_receipt", "limits"}
        if type(freeze) is not dict or set(freeze) != required or freeze["schema"] != "hepta.saved-output.freeze.v1":
            raise ValueError("exact saved-output freeze")
        mode = freeze["mode"]
        if mode != "SAVED_OUTPUT_EXTRACTION" or freeze["limits"] != LIMITS:
            raise ValueError("fixed saved-output physical limits")
        if (type(freeze["run_identity"]) is not str or not 1 <= len(freeze["run_identity"]) <= 128
                or not freeze["run_identity"].isascii()):
            raise ValueError("bounded unique run identity")
        report.update(run_identity=freeze["run_identity"], mode=mode, declared_limits=freeze["limits"])
        root = Path(freeze["execution_root"])
        source_root = Path(freeze["source_root"])
        if not root.is_absolute() or not source_root.is_absolute():
            raise ValueError("absolute frozen roots")
        # The launcher creates only the outer execution root; the worker owns actual_v1.
        st = root.lstat()
        if (not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or stat.S_IMODE(st.st_mode) != 0o700):
            raise ValueError("private launcher execution root")
        actual_root = root / "actual_v1"
        actual_root.mkdir(mode=0o700, exist_ok=False)
        interpreter = freeze["interpreter"]
        if (type(interpreter) is not dict or set(interpreter) != {"invocation_path", "path", "pin", "version"}
                or os.path.abspath(sys.executable) != interpreter["invocation_path"]
                or str(Path(sys.executable).resolve()) != interpreter["path"]):
            raise ValueError("fixed real interpreter path")
        if list(sys.version_info[:3]) != interpreter["version"]:
            raise ValueError("fixed interpreter version")
        after_plan.append(("interpreter_after", None, interpreter["path"], interpreter["pin"], False, 32 * MIB))
        checked(interpreter["path"], interpreter["pin"], report["interpreter_before"], 32 * MIB, False, False)
        names = {"source/" + x + ".py" for x in ORDER} | {
            "owner/SAVED_OUTPUT_WORKER.py", "owner/RUN_ONCE.py", "owner/BIND_SAVED_INPUTS.py"}
        if type(freeze["sources"]) is not dict or set(freeze["sources"]) != names:
            raise ValueError("complete frozen source closure")
        if Path(__file__).resolve() != source_root / "owner/SAVED_OUTPUT_WORKER.py":
            raise ValueError("same frozen worker location")
        checked_sources = {}
        for name, expected in freeze["sources"].items():
            row = {}
            report["sources_before"][name] = row
            after_plan.append(("sources_after", name, source_root / name, expected, False, MIB))
            checked_sources[name] = checked(source_root / name, expected, row, MIB, False)
        limits = freeze["limits"]
        resource.setrlimit(resource.RLIMIT_CPU, tuple(limits["cpu"]))
        resource.setrlimit(resource.RLIMIT_AS, (limits["as_bytes"],) * 2)
        resource.setrlimit(resource.RLIMIT_FSIZE, (64 * MIB,) * 2)
        resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        if os.nice(0) < 15:
            os.nice(15 - os.nice(0))
        signal.alarm(limits["wall_seconds"])
        report["environment"] = dict(affinity=sorted(os.sched_getaffinity(0)), nice=os.nice(0),
            cpu=resource.getrlimit(resource.RLIMIT_CPU), address_space=resource.getrlimit(resource.RLIMIT_AS),
            file_size=resource.getrlimit(resource.RLIMIT_FSIZE), pid=os.getpid(), pgid=os.getpgrp(),
            python=sys.version, isolated=sys.flags.isolated, dont_write_bytecode=sys.dont_write_bytecode)
        if any(x in sys.modules for x in ("torch", "numpy")):
            raise ValueError("fresh third-party import state")
        for name in ORDER:
            relative = "source/" + name + ".py"
            module = types.ModuleType(name)
            module.__file__ = str(source_root / relative)
            module.__package__ = ""
            sys.modules[name] = module
            exec(compile(checked_sources[relative], module.__file__, "exec"), module.__dict__)
            report["modules_loaded"].append(name)
        io = sys.modules["saved_tensor_io"]
        runtime = freeze["runtime"]
        if type(runtime) is not dict or set(runtime) != {"torch", "numpy", "pyvenv_cfg", "provenance_receipt"}:
            raise ValueError("explicit runtime initializer and restoration receipt binding")
        for name, binding in runtime.items():
            if type(binding) is not dict or set(binding) != {"path", "pin"}:
                raise ValueError("runtime path and pin")
            row = {}
            report["runtime_before"][name] = row
            after_plan.append(("runtime_after", name, binding["path"], binding["pin"], name == "provenance_receipt", 4 * MIB))
            checked(binding["path"], binding["pin"], row, 4 * MIB, name == "provenance_receipt", False)
        if str((Path(sys.prefix) / "pyvenv.cfg").resolve()) != runtime["pyvenv_cfg"]["path"]:
            raise ValueError("same bound virtual environment")
        report["runtime_admission"] = {}
        torch = sys.modules["saved_tensor_codec"].torch_runtime(journal=report["runtime_admission"])
        numpy = sys.modules["numpy"]
        if (str(Path(torch.__file__).resolve()) != runtime["torch"]["path"]
                or str(Path(numpy.__file__).resolve()) != runtime["numpy"]["path"]):
            raise ValueError("same bound runtime initializer paths")
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        report["runtime_observed"] = dict(torch=str(torch.__version__), numpy=numpy.__version__,
            torch_threads=torch.get_num_threads(), interop_threads=torch.get_num_interop_threads(),
            transitive_runtime_closure_revalidated=False)
        STATE["phase"] = "WORKING"
        binding = freeze["input"]
        if type(binding) is not dict or set(binding) != {"path", "pin"}:
            raise ValueError("input manifest path and pin")
        after_plan.append(("input_after", None, binding["path"], binding["pin"], True, MIB))
        raw = checked(binding["path"], binding["pin"], report["input_before"], MIB, True)
        manifest = strict_json(raw)
        expected = {Path(name).name: item for name, item in freeze["sources"].items() if name.startswith("source/")}
        if manifest["run_identity"] != freeze["run_identity"] or manifest["sources"] != expected:
            raise ValueError("same manifest identity and seven runtime modules")
        binding_result = freeze["binding_receipt"]
        if type(binding_result) is not dict or set(binding_result) != {"path", "pin"}:
            raise ValueError("same binding receipt path and pin")
        after_plan.append(("binding_after", None, binding_result["path"], binding_result["pin"], True, 4 * MIB))
        accepted = strict_json(checked(binding_result["path"], binding_result["pin"], report["binding_before"], 4 * MIB, True))
        if (accepted.get("schema") != "hepta.saved-output.bind.v1" or accepted.get("status") != "PASS"
                or accepted.get("completed_inputs") != 20 or accepted.get("first_error") is not None
                or accepted.get("secondary_errors") != [] or accepted.get("manifest_path") != binding["path"]
                or accepted.get("manifest_pin") != binding["pin"]):
            raise ValueError("completed exact twenty-input binding")
        report["work_entered"] = 1
        sys.modules["saved_reconstruction_pipeline"].run_saved_outputs(
            manifest, actual_root / "output", report["work"], wall_seconds=limits["wall_seconds"] - 30)
        report["work_returned"] = 1
    except BaseException as error:
        primary = error
        report["first_error"] = dict(**problem(error), traceback=traceback.format_exc()[-8192:])
    finally:
        STATE["phase"] = "FINALIZING"
        for bucket, label, path, expected, private, cap in after_plan:
            row = report[bucket] if label is None else {}
            if label is not None:
                report[bucket][label] = row
            try:
                checked(path, expected, row, cap, private, False)
            except BaseException as error:
                report["secondary_errors"].append(dict(scope=str(path), **problem(error)))
                if primary is None:
                    primary = error
                    report["first_error"] = problem(error)
        try:
            checked(argv[1], dict(bytes=int(argv[2]), sha256=argv[3]), report["freeze_after"], MIB, True, False)
        except BaseException as error:
            report["secondary_errors"].append(dict(scope="freeze_after", **problem(error)))
            if primary is None:
                primary = error
                report["first_error"] = problem(error)
        report.update(elapsed_ns=time.monotonic_ns() - started, pending_signal=STATE["pending_signal"])
        passed = primary is None and report["work_returned"] == 1 and STATE["pending_signal"] is None
        if passed:
            passed = report["work"].get("status") == "COMPLETE"
        report["status"] = "PASS" if passed else "FAILED"
        if io is not None and actual_root is not None:
            retention = {}
            try:
                result_pin = io.write_json(actual_root / "RESULT.json", report, retention, cap=64 * MIB)
            except BaseException as error:
                report["secondary_errors"].append(dict(scope="RESULT_retention", **problem(error)))
                report["status"] = "FAILED"
                report["retention_failure"] = retention
        else:
            report["status"] = "FAILED"
            report["retention_unavailable"] = "failure before checked writer module and actual directory"
        signal.alarm(0)
    STATE["phase"] = "EXITING"
    summary = dict(status=report["status"], result=result_pin, work_entered=report["work_entered"],
                   work_returned=report["work_returned"], first_error=report["first_error"],
                   secondary_errors=report["secondary_errors"], pending_signal=STATE["pending_signal"],
                   retention_failure=report.get("retention_failure"), elapsed_ns=report["elapsed_ns"])
    print(json.dumps(summary, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False))
    return 0 if report["status"] == "PASS" and result_pin is not None and STATE["pending_signal"] is None else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
