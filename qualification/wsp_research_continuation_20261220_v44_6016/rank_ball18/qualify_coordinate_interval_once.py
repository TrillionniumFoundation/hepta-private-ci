"""One isolated qualification of new finite F32 rank/ball-interval primitives.
This is not a model or scientific-data experiment. No old test suite is rerun.
"""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

KEY = "wsp601614-onecoord-rank-ball-qualification-20261220-v1"
CPU_BEGIN = time.process_time()
WALL_BEGIN = time.monotonic()

def need(ok, message):
    if not ok:
        raise ValueError(message)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()

def write(path, value):
    raw = encode(value)
    need(len(raw) <= 1 << 20, "bounded functional evidence")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return dict(path=path.name, **pin(raw))

def main():
    need(len(sys.argv) == 3, "fixed protocol path and full SHA")
    protocol_path = Path(sys.argv[1])
    raw = protocol_path.read_bytes()
    need(hashlib.sha256(raw).hexdigest() == sys.argv[2], "frozen qualification protocol")
    p = json.loads(raw)
    need(p["key"] == KEY and p["maximum_cases"] == 18
         and p["no_scientific_input_reads"] is True and p["automatic_retry"] is False,
         "new18 fixed rank/ball functional contract")
    expected_resources = {"CPU_soft_seconds": 5, "CPU_hard_seconds": 6, "wall_seconds": 15,
                          "address_space_bytes": 268435456, "file_size_bytes": 1048576,
                          "open_files": 64, "affinity": [0], "nice": 15}
    need(p["resources"] == expected_resources, "same short functional envelope")
    runtime_path = Path(sys.executable).resolve()
    runtime_pin = pin(runtime_path.read_bytes())
    need(str(runtime_path) == p["python_executable"]["path"]
         and runtime_pin == {k: p["python_executable"][k] for k in ("bytes", "sha256")},
         "actual frozen Python interpreter")
    output = Path(p["execution_root"])
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    write(output / "STARTED.json", {"key": KEY, "protocol": pin(raw), "pid": os.getpid(),
          "case_execution_started": False, "maximum_cases": 18, "automatic_retry": False})
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1048576, 1048576))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    need(0 in os.sched_getaffinity(0), "frozen CPU0 available")
    os.sched_setaffinity(0, {0})
    os.setpriority(os.PRIO_PROCESS, 0, 15)
    def expired(signum, frame):
        raise TimeoutError("frozen CPU/wall budget reached")
    signal.signal(signal.SIGALRM, expired)
    signal.signal(signal.SIGXCPU, expired)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 15 - (time.monotonic() - WALL_BEGIN)))

    original_stdout, original_stderr = sys.stdout, sys.stderr
    stdout = (output / "stdout.log").open("x", encoding="utf-8")
    stderr = (output / "stderr.log").open("x", encoding="utf-8")
    events = (output / "CASE_EVENTS.jsonl").open("xb")
    sys.stdout, sys.stderr = stdout, stderr
    counts = {"case_started":0,"case_completed":0,"literal_rank_word_checks":0,
              "interval_calls":0,"empty_interval_cases":0,"nonempty_interval_cases":0,
              "objective_selections":0,"model_calls":0,"scientific_input_reads":0}
    denials, rows = [], []
    operations = {}
    code, result = 2, {"key": KEY, "passed": False, "Python": sys.version, "uname": list(os.uname()),
                      "python_executable": dict(path=str(runtime_path), **runtime_pin)}
    try:
        forbidden = {"numpy", "scipy", "torch", "jax", "tensorflow", "requests", "httpx",
                     "google", "googleapiclient", "kaggle", "boto3", "colab_cli",
                     "linear_coordinate_families", "load_shared_problem", "one_coordinate_worker"}
        need(not any(name.split(".", 1)[0] in forbidden or name.startswith("hepta_") for name in sys.modules),
             "no SDK/framework already imported")
        def audit(event, args):
            if event.startswith("socket.") or event in ("subprocess.Popen", "os.system", "os.fork",
                    "os.forkpty", "os.posix_spawn", "os.exec", "pty.spawn"):
                denials.append(event)
                raise PermissionError("functional qualification has no network/process permission")
            if event == "import" and args:
                top = str(args[0]).split(".", 1)[0]
                if top in forbidden or top.startswith("hepta_"):
                    denials.append("import:" + top)
                    raise PermissionError("SDK/model framework unavailable in functional test")
        sys.addaudithook(audit)
        originals = {}
        for item in p["files"]:
            path = Path(item["path"])
            need(path.is_file() and not path.is_symlink(), "regular reviewed source/vector")
            b = path.read_bytes()
            need(pin(b) == {k: item[k] for k in ("bytes", "sha256")}, "full fixed file " + item["role"])
            originals[item["role"]] = b
        need(set(originals) == {"runner", "rational_f32", "f32_coordinate_interval", "vectors"}, "four closed functional inputs")
        source_root = Path(p["source_root"])
        sys.path.insert(0, str(source_root))
        import rational_f32 as rn
        import f32_coordinate_interval as ci
        from fractions import Fraction as F
        need(Path(rn.__file__).resolve() == source_root / "rational_f32.py"
             and Path(ci.__file__).resolve() == source_root / "f32_coordinate_interval.py",
             "actual closed module origins")
        cases = json.loads(originals["vectors"])["cases"]
        need(len(cases) == 18 and len({c["name"] for c in cases}) == 18,
             "complete18 new literal rank/interval cases")
        def event(value):
            events.write(encode(value)); events.flush(); os.fsync(events.fileno())
        def value_of(terms):
            need(type(terms) is list and 1 <= len(terms) <= 2, "at most two literal dyadic terms")
            total = F(0)
            for coefficient, exponent in terms:
                need(type(coefficient) is int and abs(coefficient) <= 16777215
                     and type(exponent) is int and -301 <= exponent <= 128,
                     "bounded literal power term")
                total += F(coefficient << exponent) if exponent >= 0 else F(coefficient, 1 << (-exponent))
            return total
        def bounded_case(stage, ordinal):
            need(time.process_time() < 5 and time.monotonic() - WALL_BEGIN < 15,
                 "fixed functional resource budget")
        for index, case in enumerate(cases):
            event({"event": "CASE_STARTED", "index": index, "name": case["name"]})
            counts["case_started"] += 1
            observed = None
            if case.get("mode") == "rank":
                need(index == 0 and len(case["words"]) == 8, "one fixed rank convention case")
                observed = []
                for entry in case["words"]:
                    word, rank = int(entry["word"], 16), int(entry["rank"], 16)
                    actual = ci.finite_word_rank(word)
                    canonical = ci.rank_word(rank)
                    need(actual == rank and canonical == int(entry["canonical"], 16),
                         "literal rank and merged-zero inverse")
                    need(ci.finite_word_rank(canonical) == rank,
                         "canonical numeric rank inverse")
                    counts["literal_rank_word_checks"] += 1
                    observed.append({"word": entry["word"], "rank": "%08x" % actual,
                                     "canonical": "%08x" % canonical})
            else:
                lower, upper, center, radius2, target = (value_of(case[k]) for k in ("L","U","center","C","target"))
                answer = ci.sphere_rank_interval(lower, upper, center, radius2, operations, bounded_case)
                counts["interval_calls"] += 1
                if "empty" in case:
                    need(answer["empty"] is True and answer["reason"] == case["empty"],
                         "independent literal empty-family reason")
                    counts["empty_interval_cases"] += 1
                    observed = {"empty": True, "reason": answer["reason"]}
                else:
                    need(answer["empty"] is False, "literal nonempty interval")
                    chosen = ci.objective_optimal_word(target, answer, int(case["baseline"],16), operations)
                    actual = [answer["lower_word"], answer["upper_word"], "%08x" % chosen]
                    need(actual == case["expected"], "literal complete interval and optimal storage word")
                    value = rn.f32_value(chosen)
                    need(lower <= value <= upper and (value-center)**2 <= radius2,
                         "stored numeric value satisfies original literal interval and ball")
                    counts["nonempty_interval_cases"] += 1
                    counts["objective_selections"] += 1
                    observed = {"empty": False, "words": actual,
                                "lower_steps": answer["lower_binary_steps"],
                                "upper_steps": answer["upper_binary_steps"]}
            rows.append({"index": index, "name": case["name"], "passed": True, "observed": observed})
            counts["case_completed"] += 1
            event(dict(event="CASE_COMPLETED", **rows[-1]))
        expected_counts = {"case_started":18,"case_completed":18,"literal_rank_word_checks":8,
             "interval_calls":17,"empty_interval_cases":7,"nonempty_interval_cases":10,
             "objective_selections":10,"model_calls":0,"scientific_input_reads":0}
        need(counts == expected_counts == p["expected_counts"] and not denials,
             "only all18 new fixed cases exactly once")
        need(operations.get("auxiliary_direct_rational_RN32_completed",0) <= 17*4
             and operations.get("ball_lower_binary_search_steps",0) <= 17*32
             and operations.get("ball_upper_binary_search_steps",0) <= 17*32,
             "finite new primitive operation counts")
        result["new_function_operation_counts"] = operations
        need(pin(runtime_path.read_bytes()) == runtime_pin, "interpreter bytes unchanged")
        for item in p["files"]:
            need(Path(item["path"]).read_bytes() == originals[item["role"]], "source/vector bytes unchanged")
        need(resource.getrlimit(resource.RLIMIT_CPU) == (5, 6)
             and resource.getrlimit(resource.RLIMIT_AS) == (268435456, 268435456)
             and os.sched_getaffinity(0) == {0} and os.getpriority(os.PRIO_PROCESS, 0) == 15,
             "resource limits unchanged")
        result.update(passed=True, status="ONE_COORDINATE_RANK_BALL_18_FIXED_CASES_PASSED", input_pins_unchanged=True)
        code = 0
    except BaseException as error:
        result.update(status="FAILED_WITH_RETAINED_PREFIX", error_type=type(error).__name__,
                      error=str(error), traceback=traceback.format_exc())
        traceback.print_exc(file=stderr)
    finally:
        events.flush(); stdout.flush(); stderr.flush()
        result.update(exit_code=code, protocol_sha256=sys.argv[2], source_files=p["files"],
             counts=counts, cases=rows, denials=denials, process_CPU_seconds=time.process_time(),
             wall_seconds=time.monotonic() - WALL_BEGIN, process_maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
             automatic_retry=False, scientific_executions=0, qualification_is_not_model_quality=True,
             new_function_operation_counts=dict(operations))
        result["event_file"] = pin((output / "CASE_EVENTS.jsonl").read_bytes())
        rp = write(output / "RESULT.json", result)
        stdout.write(json.dumps({"key": KEY, "status": result["status"], "exit_code": code, "RESULT": rp}, sort_keys=True) + "\n")
        stdout.flush(); stderr.flush()
        terminal = {"key": KEY, "exit_code": code, "passed": result["passed"], "RESULT": rp,
                    "stdout.log": pin((output / "stdout.log").read_bytes()),
                    "stderr.log": pin((output / "stderr.log").read_bytes()),
                    "case_completed": counts["case_completed"], "automatic_retry": False}
        write(output / "TERMINAL.json", terminal)
        signal.setitimer(signal.ITIMER_REAL, 0)
        sys.stdout, sys.stderr = original_stdout, original_stderr
        original_stdout.write(json.dumps(terminal, sort_keys=True) + "\n"); original_stdout.flush()
        events.close(); stdout.close(); stderr.close()
    return code

if __name__ == "__main__":
    raise SystemExit(main())
