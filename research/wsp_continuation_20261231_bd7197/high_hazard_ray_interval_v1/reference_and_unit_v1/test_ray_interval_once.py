"""One bounded reference-unit qualification, 34 predeclared cases; no real data."""
import time
START = time.monotonic()
import argparse, hashlib, importlib.util, json, os, resource, signal, struct, sys, traceback
from fractions import Fraction as F
from pathlib import Path
ROOT = Path(__file__).resolve().parent

def main():
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    def alarm(sig, frame):
        raise TimeoutError("Reference unit deadline")
    signal.signal(signal.SIGALRM, alarm)
    signal.signal(signal.SIGTERM, alarm)
    signal.setitimer(signal.ITIMER_REAL, max(.001, 8 - (time.monotonic() - START)))
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--source-sha256", required=True)
    args = ap.parse_args()
    path = ROOT / "ray_interval.py"
    source = path.read_bytes()
    assert not sys.flags.optimize
    assert hashlib.sha256(source).hexdigest() == args.source_sha256
    out = ROOT / "unit_once"
    out.mkdir(exist_ok=False)
    result = {"schema": "hepta.posterior-ray-reference-unit.v1",
              "status": "running", "cases": [],
              "source_sha256": args.source_sha256,
              "real_data_reads": 0, "new_candidates": 0, "model_calls": 0,
              "head_calls": 0, "native_calls": 0, "optimizer_steps": 0,
              "RNG_calls": 0, "production_adoptions": 0}
    def record(name):
        result["cases"].append({"name": name, "pass": True})
    def bounded(rows=(), word=0, cost=F(0), rms=F(1), budget=F(4)):
        return mod.protected_interval(word, cost, rms, budget, rows, len(rows))
    try:
        spec = importlib.util.spec_from_file_location("reviewed_ray_reference", path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        samples = [0, 0x80000000, 1, 0x007FFFFF, 0x00800000, 0x00800001,
                   0x1A000000, 0x1FFFFFFF, 0x20000000, 0x3ECCCCCD,
                   0x3F000000, 0x3F000001, 0x3F7FFFFF, 0x3F800000,
                   0x3F800001, 0x40000000, 0x7F7FFFFF]
        for word in samples:
            oracle = F.from_float(struct.unpack("<f", struct.pack("<I", word))[0])
            assert mod.f32(word) == oracle
            canonical = 0 if word == 0x80000000 else word
            assert mod.first_word(2 * oracle) == mod.last_word(2 * oracle) == canonical
            record("IEEE_DECODE_AND_EXACT_ENDPOINT_" + str(word))
        for bad in [True, -1, 1 << 32, 0x80000001, 0x7F800000, 0x7FC00000]:
            try:
                mod.f32(bad)
            except ValueError:
                record("REJECT_WORD_" + repr(bad))
            else:
                raise AssertionError("Invalid F32 word accepted")
        assert mod.first_word(F(-1)) == 0 and mod.last_word(F(-1)) is None
        record("NEGATIVE_THRESHOLD")
        maximum = F((1 << 24) - 1) * (1 << 105)
        assert mod.first_word(maximum) == mod.last_word(maximum) == mod.MAX_WORD
        record("EXACT_MAXIMUM_EFFECTIVE_COEFFICIENT")
        assert mod.first_word(maximum + 1) is None and mod.last_word(maximum + 1) == mod.MAX_WORD
        record("ABOVE_MAXIMUM_BY_EXACT_ONE")
        assert mod.first_word(F(1, 1 << 150)) == 1 and mod.last_word(F(1, 1 << 150)) == 0
        record("BELOW_SMALLEST_POSITIVE_EFFECTIVE_COEFFICIENT")
        z = bounded()
        assert z.status == "NONEMPTY_F32_RAY" and (z.first, z.last) == (0, 0x40000000) and z.original_pass
        record("NO_PROTECTION_ROWS")
        z = bounded(word=0x3F800000, budget=F(1))
        assert z.status == "EMPTY_DECLARED_REAL_RAY" and not z.original_pass
        record("BUDGET_BELOW_ORIGINAL_COEFFICIENT")
        row = mod.Row("positive", 1, F(0), F(0), F(3, 8), F(1, 8), F(1, 4))
        z = bounded((row,))
        assert z.status == "NONEMPTY_F32_RAY" and z.first == 0x3F000001 and z.last == 0x40000000
        assert not z.original_pass
        record("POSITIVE_SLOPE_ROUND_INWARD")
        row = mod.Row("negative", 1, F(1), F(1), F(1, 8), F(3, 8), F(1, 8))
        z = bounded((row,), word=0x3F000000)
        assert z.status == "NONEMPTY_F32_RAY" and z.first == 0x3F000000 and z.last == 0x3FDFFFFF
        assert z.original_pass
        record("NEGATIVE_SLOPE_ROUND_INWARD")
        qp, qm = (1 + mod.GAMMA) / 2, (1 - mod.GAMMA) / 2
        row = mod.Row("constant_conflict", 1, F(0), F(0), qp, qm, F(0))
        z = bounded((row,))
        assert z.status == "EMPTY_DECLARED_REAL_RAY" and z.constant_conflicts == ("constant_conflict",)
        record("ZERO_SLOPE_CONFLICT")
        row = mod.Row("constant_vacuous", 1, F(1), F(1), qp, qm, F(0))
        z = bounded((row,))
        assert z.status == "NONEMPTY_F32_RAY" and z.original_pass
        record("ZERO_SLOPE_VACUOUS")
        target = F(1, 3)
        lower_margin = (F(1, 2) - mod.GAMMA) * target - mod.TINY
        upper_margin = 1 + (-F(1, 2) - mod.GAMMA) * target - mod.GAMMA - mod.TINY
        lower_row = mod.Row("exact_lower", 1, F(0), F(0), F(3, 4), F(1, 4), lower_margin)
        upper_row = mod.Row("exact_upper", 1, F(1), F(1), F(1, 4), F(3, 4), upper_margin)
        z = bounded((lower_row, upper_row))
        assert z.status == "EMPTY_DECLARED_F32_GRID" and z.lower == z.upper == target and z.first > z.last
        record("NONEMPTY_REAL_INTERVAL_WITH_NO_F32_VALUE")
        assert len(result["cases"]) == 34 and path.read_bytes() == source
        result["status"] = "passed"
    except BaseException as exc:
        result.update(status="failed", error_type=type(exc).__name__,
                      error=str(exc), traceback=traceback.format_exc())
    result.update(case_count=len(result["cases"]),
                  elapsed_before_receipt_fsync_seconds=time.monotonic() - START)
    raw = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode()
    with (out / "UNIT_RESULT.json").open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    fd = os.open(str(out), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    elapsed = time.monotonic() - START
    assert elapsed < 8
    signal.setitimer(signal.ITIMER_REAL, 0)
    print(json.dumps({"status": result["status"], "cases": result["case_count"],
                      "elapsed_including_receipt_fsync_seconds": elapsed,
                      "result_sha256": hashlib.sha256(raw).hexdigest()}))
    return 0 if result["status"] == "passed" else 1

if __name__ == "__main__":
    raise SystemExit(main())
