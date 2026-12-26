"""One source-pinned, resource-bounded execution of the synthetic rank-lock menu."""
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
import types


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def require(value, name):
    if not value:
        raise ValueError(name)


def exact_json(value):
    if type(value) is Fraction:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    raise TypeError(type(value).__name__)


def main():
    start, cpu = time.monotonic(), time.process_time()
    root = Path(__file__).resolve().parent
    protocol_raw = (root / "PROTOCOL.json").read_bytes()
    approval_raw = (root / "ROOT_TINY_APPROVAL.json").read_bytes()
    protocol, approval = json.loads(protocol_raw), json.loads(approval_raw)
    require(protocol["status"] == "frozen_not_run" and approval["approved"] is True
            and approval["allowed_runs"] == 1 and approval["protocol"] == pin(protocol_raw),
            "SOURCE_PINNED_SINGLE_EXECUTION")
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
            "ISOLATED_STDLIB_INTERPRETER")
    runtime = Path(sys.executable).resolve()
    require(str(runtime) == protocol["runtime"]["realpath"]
            and pin(runtime.read_bytes()) == protocol["runtime"]["identity"]
            and sys.version == protocol["runtime"]["version"], "EXACT_RUNTIME")
    source = {name: (root / name).read_bytes() for name in protocol["sources"]}
    require({name: pin(raw) for name, raw in source.items()} == protocol["sources"],
            "SOURCE_BEFORE")
    output = root / "tiny_q1"
    output.mkdir(mode=0o700, exist_ok=False)
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU, (5, 8))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20, 2 << 20))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.getpriority(os.PRIO_PROCESS, 0) < 19:
        os.setpriority(os.PRIO_PROCESS, 0, 19)
    def expire(*_):
        raise TimeoutError("FIXED_12_SECOND_ALARM")
    signal.signal(signal.SIGALRM, expire)
    signal.alarm(12)
    def write(name, value):
        raw = (json.dumps(value, default=exact_json, sort_keys=True, indent=2,
                          ensure_ascii=False, allow_nan=False) + "\n").encode()
        require(len(raw) <= 2 << 20, "OUTPUT_BOUND")
        with (output / name).open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        return pin(raw)
    write("ENVIRONMENT.json", {"runtime":protocol["runtime"],"affinity":sorted(os.sched_getaffinity(0)),
        "nice":os.getpriority(os.PRIO_PROCESS,0),"resources":{
            name:list(resource.getrlimit(getattr(resource,name)))
            for name in ("RLIMIT_CPU","RLIMIT_AS","RLIMIT_FSIZE")}})
    error, result, module = None, None, None
    try:
        for name in ("rn64_reference", "threshold", "rank_lock", "test_rank_lock"):
            require(name not in sys.modules, "NO_PRELOADED_SOURCE")
            module = types.ModuleType(name)
            module.__file__ = str(root / (name + ".py"))
            sys.modules[name] = module
            exec(compile(source[name + ".py"], module.__file__, "exec"), module.__dict__)
        result = module.run_fixed_menu()
        require(all(result[key] == value for key,value in protocol["expected"].items()),
                "FROZEN_MENU_COUNTS")
        require(result["passed"] is True, "FIXED_MENU_PASS")
    except BaseException as exc:
        error = {"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    after = {name:pin((root/name).read_bytes()) for name in source}
    unchanged = after == protocol["sources"] and (root/"PROTOCOL.json").read_bytes() == protocol_raw
    unchanged = unchanged and (root/"ROOT_TINY_APPROVAL.json").read_bytes() == approval_raw
    if not unchanged and error is None:
        error = {"type":"SourceChanged","message":"source, protocol or approval changed"}
    signal.alarm(0)
    payload = write("DETAILS.json", {"completed_menu":result,
        "attempted_prefix":getattr(sys.modules.get("test_rank_lock"),"STATE",None)})
    summary = None if result is None else {k:v for k,v in result.items() if k != "rows"}
    result_pin = write("RESULT.json", {"status":"PASS" if error is None else "FAIL",
        "error":error,"summary":summary,"details":payload,"protocol":pin(protocol_raw),
        "source_after":after,"source_before_after_equal":unchanged,
        "wall_seconds":time.monotonic()-start,"cpu_seconds":time.process_time()-cpu,
        "max_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "actual_rows_read":0,"model_calls":0,"TRAIN_queries":0,"TEST_queries":0,
        "Core_calls":0,"native_calls":0,"parameter_writes":0})
    files = {f.name:pin(f.read_bytes()) for f in sorted(output.iterdir())}
    write("MANIFEST.json", {"files":files,"bytes_before_manifest":sum(v["bytes"] for v in files.values())})
    print(json.dumps({"status":"PASS" if error is None else "FAIL","result":result_pin},sort_keys=True))
    return 0 if error is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
