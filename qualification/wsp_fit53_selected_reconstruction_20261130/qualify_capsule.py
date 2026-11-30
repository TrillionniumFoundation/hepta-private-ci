"""One source-owned read-only current-ROG capsule qualification, zero science."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback


def main():
    begun = time.monotonic()
    protocol_path, protocol_sha, reader_path, output_path = sys.argv[1:]
    source = Path(protocol_path).resolve().parent
    output = Path(output_path)
    output.mkdir(mode=0o700, exist_ok=False)
    result = dict(schema="hepta-selected-rebuild-runtime-qualification-v1",
        status="FAILED", error=None, capsules_attempted=0, capsules_completed=0,
        model_calls=0, hidden_forwards=0, readouts=0, DP_calls=0, solver_calls=0,
        compress_calls=0, input_objects_read=0, entropy_calls=0, modules_imported=False)
    modules = None

    def budget():
        if time.process_time() > 10 or time.monotonic()-begun > 12:
            raise TimeoutError("metadata-only ten-CPU/twelve-wall body budget")

    def alarm(_signum, _frame):
        raise TimeoutError("metadata-only fifteen-second wall alarm")

    try:
        if not sys.dont_write_bytecode:
            raise ValueError("owned -B required")
        signal.signal(signal.SIGALRM, alarm)
        signal.alarm(15)
        for which, wanted in ((resource.RLIMIT_CPU, (10, 12)),
                              (resource.RLIMIT_FSIZE, (1 << 20, 1 << 20)),
                              (resource.RLIMIT_AS, (2 << 30, 2 << 30))):
            _, hard = resource.getrlimit(which)
            if hard != resource.RLIM_INFINITY and hard < wanted[1]:
                raise ValueError("inherited metadata limit is tighter than frozen contract")
            resource.setrlimit(which, wanted)
        raw = Path(protocol_path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != protocol_sha:
            raise ValueError("whole metadata protocol")
        p = json.loads(raw)
        if p["status"] != "DRAFT" or p["qualified_runtime_capsule"] is not None:
            raise ValueError("one pre-freeze metadata qualification only")
        own = Path(__file__).read_bytes()
        if dict(bytes=len(own), sha256=hashlib.sha256(own).hexdigest()) != p["read_only_probe"]["source"]:
            raise ValueError("qualification source identity")
        run_path = source/"run.py"
        raw_run = run_path.read_bytes()
        if (run_path.is_symlink() or dict(bytes=len(raw_run),
                sha256=hashlib.sha256(raw_run).hexdigest()) != p["source_files"]["run.py"]):
            raise ValueError("actual scientific entry source identity")
        if "run" in sys.modules:
            raise ValueError("foreign entry preload")
        affinity = p["expected_current_numeric"]["cpu_affinity"]
        result["initial_cpu_affinity"] = sorted(os.sched_getaffinity(0))
        if not set(affinity) <= set(result["initial_cpu_affinity"]):
            raise ValueError("predeclared CPU unavailable")
        for name in p["threadpool_variables"]:
            os.environ[name] = "1"
        os.sched_setaffinity(0, affinity)
        sys.path.insert(0, str(source))
        import run
        if Path(run.__file__).resolve() != run_path:
            raise ValueError("actual entry import origin")
        budget()
        modules = run.load_scientific_modules(source, p)
        result["modules_imported"] = True
        result["original_work_before"] = dict(modules["vg"].WORK)
        if any(result["original_work_before"].values()):
            raise ValueError("unexpected source scientific work during import")
        reader = Path(reader_path)
        reader_pin = modules["runtime_capsule"].file_pin(reader)
        if reader_pin != p["extras"]["numeric/mxcsr.so"]:
            raise ValueError("original retained reader complete bytes")
        result["reader"] = reader_pin
        zlib = modules["runtime_capsule"].zlib
        spec = getattr(zlib, "__spec__", None)
        result["zlib_observation_before_capsule"] = dict(
            spec_origin=getattr(spec, "origin", None),
            spec_name=getattr(spec, "name", None),
            module_file=getattr(zlib, "__file__", None),
            builtin_name_present="zlib" in sys.builtin_module_names,
            loader_type=type(getattr(spec, "loader", None)).__name__)
        budget()
        result["capsules_attempted"] = 1
        capsule = modules["runtime_capsule"].capture(
            modules["np"], modules["linalg_extension"], modules["fresh_io"],
            reader, reader_pin["sha256"], p["source_files"]["original_gzip312.py"]["sha256"])
        result["capsules_completed"] = 1
        result["capsule"] = capsule
        result["capsule_commitment"] = modules["runtime_capsule"].commitment(capsule)
        result["source_files"] = p["source_files"]
        result["protocol_sha256"] = protocol_sha
        if {k: v for k, v in capsule["numeric"].items() if k != "mxcsr_hex"} != p["expected_current_numeric"]:
            raise ValueError("original predeclared numeric identity changed")
        result["original_work_after"] = dict(modules["vg"].WORK)
        if result["original_work_after"] != result["original_work_before"]:
            raise ValueError("unexpected scientific work during metadata capture")
        budget()
        result["status"] = "COMPLETE"
    except BaseException:
        result["error"] = traceback.format_exc()
    finally:
        signal.alarm(0)
        result["source_work"] = dict(modules["vg"].WORK) if modules is not None else None
        result["cost"] = dict(self_cpu_cumulative=time.process_time(),
            wall_from_main=time.monotonic()-begun,
            unmeasured_tail="This final receipt write/fsync and interpreter exit; external terminal/wait cost is separate.")
        result["scope"] = "Read-only current runtime qualification, zero scientific input decode, readout, DP, solver or compression. Does not recover HEAD/MODEL or replace actual owner/exit."
        body = (json.dumps(result, sort_keys=True, allow_nan=False)+"\n").encode()
        with (output/"RESULT.json").open("xb") as stream:
            stream.write(body); stream.flush(); os.fsync(stream.fileno())
        fd = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    if result["status"] == "COMPLETE":
        budget()
    return 0 if result["status"] == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
