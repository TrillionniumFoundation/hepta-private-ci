"""One isolated qualification of the new exact rational-input RN32 backend.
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

KEY = "wsp601614-rational-rn32-qualification-20261220-v1"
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
    need(p["key"] == KEY and p["maximum_cases"] == 25
         and p["no_scientific_input_reads"] is True and p["automatic_retry"] is False,
         "new25 fixed functional contract")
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
          "case_execution_started": False, "maximum_cases": 25, "automatic_retry": False})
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
    counts = {"case_started": 0, "case_completed": 0, "round_attempts": 0,
              "round_completed": 0, "round_expected_overflows": 0,
              "verifier_attempts": 0, "verifier_completed": 0, "verifier_expected_rejections": 0,
              "original_lift_integration_checks": 0, "model_calls": 0, "scientific_input_reads": 0}
    denials, rows = [], []
    code, result = 2, {"key": KEY, "passed": False, "Python": sys.version, "uname": list(os.uname()),
                      "python_executable": dict(path=str(runtime_path), **runtime_pin)}
    try:
        forbidden = {"numpy", "scipy", "torch", "jax", "tensorflow", "requests", "httpx",
                     "google", "googleapiclient", "kaggle", "boto3", "colab_cli"}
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
        need(set(originals) == {"runner", "rational_f32", "exact_f32_round", "vectors"}, "four closed functional inputs")
        source_root = Path(p["source_root"])
        sys.path.insert(0, str(source_root))
        import rational_f32 as rn
        import exact_f32_round as lift
        from fractions import Fraction as F
        need(Path(rn.__file__).resolve() == source_root / "rational_f32.py"
             and Path(lift.__file__).resolve() == source_root / "exact_f32_round.py",
             "actual module origins")
        cases = json.loads(originals["vectors"])["cases"]
        need(len(cases) == 25 and len({c["name"] for c in cases}) == 25, "complete fixed vector set")
        def event(value):
            events.write(encode(value)); events.flush(); os.fsync(events.fileno())
        def value_of(case):
            if "rational" in case:
                need("terms" not in case and len(case["rational"]) == 2, "one exact rational expression")
                return F(int(case["rational"][0]), int(case["rational"][1]))
            total = F(0)
            for coefficient, exponent in case["terms"]:
                need(type(coefficient) is int and type(exponent) is int and -150 <= exponent <= 128,
                     "bounded literal power term")
                total += F(coefficient << exponent) if exponent >= 0 else F(coefficient, 1 << (-exponent))
            return total
        def expect_error(function, expected):
            try:
                function()
            except Exception as error:
                need(type(error).__name__ == expected, "exact expected exception type")
                return
            raise AssertionError("expected rejection did not occur")
        for index, case in enumerate(cases):
            event({"event": "CASE_STARTED", "index": index, "name": case["name"]})
            counts["case_started"] += 1
            value = value_of(case)
            zero_sign = case.get("zero_sign", 0)
            actual = None
            if "supplied_hex" in case:
                bits = int(case["supplied_hex"], 16)
                counts["verifier_attempts"] += 1
                expect_error(lambda: rn.verify_rational_nearest_even(value, bits, zero_sign), case["expected_exception"])
                counts["verifier_expected_rejections"] += 1
            elif "expected_exception" in case:
                counts["round_attempts"] += 1
                expect_error(lambda: rn.round_rational_to_f32(value, zero_sign), case["expected_exception"])
                counts["round_expected_overflows"] += 1
                bits = rn.F32_MAX | ((1 << 31) if value < 0 else 0)
                counts["verifier_attempts"] += 1
                expect_error(lambda: rn.verify_rational_nearest_even(value, bits, zero_sign), case["expected_exception"])
                counts["verifier_expected_rejections"] += 1
            else:
                counts["round_attempts"] += 1
                bits = rn.round_rational_to_f32(value, zero_sign)
                counts["round_completed"] += 1
                need(bits == int(case["expected_hex"], 16), "independently fixed expected storage bits")
                counts["verifier_attempts"] += 1
                need(rn.verify_rational_nearest_even(value, bits, zero_sign), "independent neighbour proof")
                counts["verifier_completed"] += 1
                word64 = lift.lift_f32_word_to_f64(bits)
                magnitude = F(lift.f64_magnitude(word64), 1 << 1074)
                signed = -magnitude if word64 >> 63 else magnitude
                need(signed == rn.f32_value(bits) and word64 >> 63 == bits >> 31,
                     "old exact lift integration including signed zero")
                counts["original_lift_integration_checks"] += 1
                actual = "%08x" % bits
            rows.append({"index": index, "name": case["name"], "passed": True, "actual_hex": actual,
                         "expected_exception": case.get("expected_exception")})
            counts["case_completed"] += 1
            event(dict(event="CASE_COMPLETED", **rows[-1]))
        expected_counts = {"case_started": 25, "case_completed": 25, "round_attempts": 22,
             "round_completed": 20, "round_expected_overflows": 2, "verifier_attempts": 25,
             "verifier_completed": 20, "verifier_expected_rejections": 5,
             "original_lift_integration_checks": 20, "model_calls": 0, "scientific_input_reads": 0}
        need(counts == expected_counts and not denials, "all new fixed cases exactly once")
        need(pin(runtime_path.read_bytes()) == runtime_pin, "interpreter bytes unchanged")
        for item in p["files"]:
            need(Path(item["path"]).read_bytes() == originals[item["role"]], "source/vector bytes unchanged")
        need(resource.getrlimit(resource.RLIMIT_CPU) == (5, 6)
             and resource.getrlimit(resource.RLIMIT_AS) == (268435456, 268435456)
             and os.sched_getaffinity(0) == {0} and os.getpriority(os.PRIO_PROCESS, 0) == 15,
             "resource limits unchanged")
        result.update(passed=True, status="RATIONAL_RN32_25_FIXED_CASES_PASSED", input_pins_unchanged=True)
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
             automatic_retry=False, scientific_executions=0, qualification_is_not_model_quality=True)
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
