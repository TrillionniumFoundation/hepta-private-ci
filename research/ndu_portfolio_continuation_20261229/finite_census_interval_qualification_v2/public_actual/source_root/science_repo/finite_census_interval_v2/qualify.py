"""Frozen 48-case qualification; only the designated runtime executor may run it."""
import argparse
from decimal import Decimal, localcontext, FloatOperation
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import stat
import os
import resource
import signal
import sys
import time
import traceback
from . import interval_fixed as f
from . import elementary as e
from . import census as c

EXPECTED_RECORDS = 48
EXPECTED_REJECTIONS = 10

def contains(interval, exact):
    exact = Fraction(exact)
    return interval.lo * exact.denominator <= exact.numerator * f.SCALE <= interval.hi * exact.denominator

def exact_result(interval, exact):
    if not contains(interval, exact):
        raise AssertionError("exact target not enclosed")
    return {"interval": interval.record(), "exact_numerator": str(Fraction(exact).numerator),
            "exact_denominator": str(Fraction(exact).denominator)}

def require(condition):
    if not condition:
        raise AssertionError("qualification condition failed")

def save(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if len(raw) > 2097152:
        raise ValueError("bounded qualification output")
    path.write_bytes(raw)

def run_suite(output, records):
    def record(name, fn, rejection=False):
        item = {"name": name, "kind": "rejection" if rejection else "positive", "passed": False}
        primary = None
        try:
            if rejection:
                item["entered"] = True
                try:
                    fn()
                except (ValueError, TypeError) as error:
                    item.update(passed=True, error_type=type(error).__name__, error=str(error)[:512])
                else:
                    raise AssertionError("invalid input accepted")
            else:
                item.update(values=fn(), passed=True)
        except BaseException as error:
            primary = error
            item.update(error_type=type(error).__name__, error=str(error)[:512])
            raise
        finally:
            records.append(item)
            try:
                save(output / "PARTIAL.json", {"records": records, "complete": False})
            except BaseException as retention:
                item["retention_error"] = type(retention).__name__ + ":" + str(retention)[:512]
                if primary is None:
                    raise
                try:
                    print(item["retention_error"], file=sys.stderr)
                except BaseException:
                    pass  # The original case exception is still raised by the enclosing handler.

    record("rational-positive", lambda: exact_result(f.rational(1, 3), Fraction(1, 3)))
    record("rational-negative", lambda: exact_result(f.rational(-1, 3), Fraction(-1, 3)))
    def multiplication():
        value = f.mul(f.Interval(-2*f.SCALE, 3*f.SCALE), f.Interval(4*f.SCALE, 5*f.SCALE))
        require(value == f.Interval(-10*f.SCALE, 15*f.SCALE))
        return value.record()
    record("mixed-sign-multiplication", multiplication)
    def division():
        value = f.div(f.Interval(-3*f.SCALE, -2*f.SCALE), f.Interval(4*f.SCALE, 5*f.SCALE))
        require(contains(value, Fraction(-3,4)) and contains(value, Fraction(-2,5)))
        return value.record()
    record("negative-division", division)
    def sqrt_two():
        value = f.sqrt_bounds(f.rational(2))
        require(value.lo**2 <= 2*f.SCALE**2 <= value.hi**2 and value.hi-value.lo <= 1)
        return value.record()
    record("integer-sqrt-two", sqrt_two)
    record("integer-sqrt-four", lambda: exact_result(f.sqrt_bounds(f.rational(4)), 2))
    record("binary64-one", lambda: exact_result(f.recorded_binary64("3ff0000000000000"), 1))
    record("binary64-min-subnormal", lambda: exact_result(
        f.recorded_binary64("0000000000000001"), Fraction(1, 1 << 1074)))

    for numerator, denominator in [(0,1),(1,8),(1,4),(1,2),(1,1),(2,1),(4,1)]:
        def logarithm(n=numerator, d=denominator):
            value = e.log_cosh_point(n * f.SCALE // d)
            with localcontext() as context:
                context.prec = 110
                context.traps[FloatOperation] = True
                x = Decimal(n) / Decimal(d)
                reference = ((x.exp() + (-x).exp()) / Decimal(2)).ln()
            require(contains(value, Fraction(reference)))
            return {"interval": value.record(), "decimal_reference": str(reference),
                    "reference_digits": 110, "reference_is_not_outward_proof": True}
        record("log-cosh-reference:"+str(numerator)+"/"+str(denominator), logarithm)

    for numerator, denominator in [(-3,1),(-2,1),(-1,1),(-1,2),(-1,4),(-1,8),(-1,1024),(0,1)]:
        def inverse_check(n=numerator, d=denominator):
            x = n * f.SCALE // d
            target = e.h_point(x)
            result = e.inverse(target)
            require(result.lo <= x <= result.hi and result.hi-result.lo <= 8*e.ROOT_WIDTH_UNITS)
            return {"known_argument": str(x), "h_interval": target.record(), "inverse_interval": result.record()}
        record("inverse-known-argument:"+str(numerator)+"/"+str(denominator), inverse_check)

    moment_cache = {}
    specifications = [
        ("zero", [f.ZERO], [(1,1)], Fraction(0), Fraction(0)),
        ("minus-one", [f.rational(-1)], [(1,1)], Fraction(-1), Fraction(0)),
        ("endpoints", [f.ZERO,f.rational(-1)], [(1,2),(1,2)], Fraction(-1,2), Fraction(1,4)),
        ("thirds", [f.ZERO,f.rational(-1,2),f.rational(-1)], [(1,3)]*3, Fraction(-1,2), Fraction(1,6)),
        ("missing", [c.PAYOFF_BOX,c.PAYOFF_BOX], [(1,2),(1,2)], None, None),
        ("zero-weight", [f.ZERO,f.rational(-1)], [(0,1),(1,1)], Fraction(-1), Fraction(0)),
    ]
    for name, payoffs, weights, mean, variance in specifications:
        def moments_check(n=name, p=payoffs, w=weights, m=mean, v=variance):
            result = c.moments(p, w)
            if m is None:
                require(contains(result["mean"], -1) and contains(result["mean"], 0)
                        and contains(result["variance"], 0) and contains(result["variance"], Fraction(1,4)))
            else:
                require(contains(result["mean"], m) and contains(result["variance"], v))
            moment_cache[n] = result
            return c.record_moments(result)
        record("moments:"+name, moments_check)

    zero_fees = [f.ZERO] * 8
    value_cache = {}
    def value_zero():
        result = c.value(moment_cache["zero"], zero_fees, f.ZERO, conditional_deterministic=True)
        require(result == f.ZERO)
        value_cache["zero"] = result
        return result.record()
    record("value-zero", value_zero)
    def value_constant():
        result = c.value(moment_cache["minus-one"], zero_fees, f.ZERO, conditional_deterministic=True)
        require(-f.SCALE <= result.lo <= result.hi <= 0)
        value_cache["constant"] = result
        return result.record()
    record("value-constant", value_constant)
    def value_fee():
        fee = f.rational(1,10000)
        result = c.value(moment_cache["zero"], [fee]*8, fee, conditional_deterministic=True)
        require(-f.SCALE <= result.lo <= result.hi < 0)
        return result.record()
    record("value-paid-zero-payoff", value_fee)
    def risk_order():
        deterministic = c.moments([f.rational(-1,2)], [(1,1)])
        risky = c.value(moment_cache["endpoints"], zero_fees, f.ZERO, conditional_deterministic=True)
        certain = c.value(deterministic, zero_fees, f.ZERO, conditional_deterministic=True)
        require(risky.hi < certain.lo)
        return {"risky": risky.record(), "certain": certain.record()}
    record("value-same-mean-risk-order", risk_order)
    def missing_contains():
        incomplete = c.value(moment_cache["missing"], zero_fees, f.ZERO, conditional_deterministic=True)
        complete = c.value(moment_cache["endpoints"], zero_fees, f.ZERO, conditional_deterministic=True)
        require(incomplete.lo <= complete.lo <= complete.hi <= incomplete.hi)
        return {"missing": incomplete.record(), "complete": complete.record()}
    record("value-missing-preserves-weight", missing_contains)

    record("regret-tie", lambda: exact_result(c.regret([f.ZERO, f.ZERO], 0), 0))
    record("regret-separated", lambda: exact_result(c.regret([f.rational(-1),f.rational(-1,2)],0), Fraction(1,2)))
    def overlap():
        result = c.regret([f.Interval(-4*f.SCALE//5,-f.SCALE//5),
                           f.Interval(-7*f.SCALE//10,-3*f.SCALE//10)], 0)
        require(result.lo == 0 and result.hi <= f.SCALE and contains(result, Fraction(1,2)))
        return result.record()
    record("regret-overlap", overlap)
    def value_regret():
        result = c.regret([value_cache["constant"], value_cache["zero"]], 0)
        require(result == f.neg(value_cache["constant"]))
        return result.record()
    record("regret-evaluated-values", value_regret)

    invalid = [
        ("binary64-nan", lambda: f.recorded_binary64("7ff8000000000000")),
        ("binary64-infinity", lambda: f.recorded_binary64("7ff0000000000000")),
        ("binary64-format", lambda: f.recorded_binary64("not-a-float-word")),
        ("zero-denominator", lambda: f.rational(1,0)),
        ("reversed-interval", lambda: f.Interval(1,0)),
        ("negative-square-root", lambda: f.sqrt_bounds(f.Interval(-1,0))),
        ("division-through-zero", lambda: f.div(f.ONE,f.Interval(0,f.SCALE))),
        ("inverse-outside-box", lambda: e.inverse(f.rational(1))),
        ("weights-not-one", lambda: c.moments([f.ZERO],[(1,2)])),
        ("unknown-cost", lambda: c.value(moment_cache["zero"],[None]*8,f.ZERO,conditional_deterministic=True)),
    ]
    for name, fn in invalid:
        record("reject:"+name, fn, True)
    require(len(records)==EXPECTED_RECORDS and sum(x["kind"]=="rejection" for x in records)==EXPECTED_REJECTIONS)

def source_pins(freeze_path, expected):
    metadata = freeze_path.lstat()
    if (not stat.S_ISREG(metadata.st_mode) or freeze_path.is_symlink()
            or metadata.st_size > 131072):
        raise ValueError("bounded regular source freeze")
    raw = freeze_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("frozen source identity")
    manifest = json.loads(raw)
    result = []
    for row in manifest["files"]:
        relative = Path(row["relative_path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("relative frozen source path required")
        path = freeze_path.parent / relative
        st = path.lstat()
        if not stat.S_ISREG(st.st_mode) or path.is_symlink() or st.st_size > 131072:
            raise ValueError("bounded regular source")
        content = path.read_bytes()
        got = {"relative_path":relative.as_posix(),"bytes":len(content),
               "sha256":hashlib.sha256(content).hexdigest()}
        if got["bytes"]!=row["bytes"] or got["sha256"]!=row["sha256"]:
            raise ValueError("source identity changed")
        result.append(got)
    return result

def verify_work_limits():
    caps = {"inverse_calls":72, "inverse_point_calls":142, "inverse_iterations":18176,
            "h_evaluations":18256, "cosh_series_terms":18263*80,
            "log_series_terms":18263*128}
    require(all(type(e.WORK[key]) is int and 0 <= e.WORK[key] <= cap for key,cap in caps.items()))
    require(type(f.WORK["integer_square_root_calls"]) is int
            and 0 <= f.WORK["integer_square_root_calls"] <= 109596)
    return {"elementary":caps,"integer_square_root_calls":109596}

def expired(signum, frame):
    raise TimeoutError("fixed 120-second qualification phase")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-freeze", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    # Failures before a new output directory exists remain in external process logs.
    args.output.mkdir(parents=True, exist_ok=False, mode=0o700)
    records = []
    started = time.monotonic()
    primary, primary_tb = None, None
    before, after = None, None
    report = {"schema":"hepta.finite-census-interval-qualification.v1","source_version":"V2",
              "passed":False,"authority":"DENY_ALL","model_calls":0,"native_calls":0,
              "training_updates":0,"scientific_dataset_reads":0,"expected_records":EXPECTED_RECORDS,
              "expected_rejections":EXPECTED_REJECTIONS,"profile_f64_words":f.PROFILE_WORDS,
              "sources_before":None,"sources_after":None,"retention_errors":[]}
    def secondary(stage, error):
        nonlocal primary, primary_tb
        report["retention_errors"].append(
            {"stage":stage,"error_type":type(error).__name__,"error":str(error)[:512]})
        if primary is None:
            primary, primary_tb = error, error.__traceback__
    try:
        signal.signal(signal.SIGALRM, expired)
        signal.setitimer(signal.ITIMER_REAL, 120)
        before = source_pins(args.source_freeze, args.freeze_sha256)
        report["sources_before"] = before
        report["resources"] = {"affinity":sorted(os.sched_getaffinity(0)),
                               "rlimit_as":list(resource.getrlimit(resource.RLIMIT_AS))}
        require(len(report["resources"]["affinity"])==1
                and report["resources"]["rlimit_as"]==[536870912]*2)
        package = args.source_freeze.parent / "science_repo/finite_census_interval_v2"
        report["module_origins"] = {name:str(Path(module.__file__).resolve())
                                    for name,module in (("interval_fixed",f),("elementary",e),("census",c))}
        report["module_origins"]["qualify"] = str(Path(__file__).resolve())
        require(all(origin==str((package/(name+".py")).resolve())
                    for name,origin in report["module_origins"].items()))
        run_suite(args.output, records)
        report["work_limits"] = verify_work_limits()
    except BaseException as error:
        primary, primary_tb = error, error.__traceback__
    finally:
        report["qualification_phase_seconds"] = time.monotonic()-started
        try:
            signal.setitimer(signal.ITIMER_REAL, 0)
        except BaseException as error:
            secondary("cancel_phase_timer",error)
        try:
            after = source_pins(args.source_freeze, args.freeze_sha256)
            report["sources_after"] = after
            if before is not None:
                require(before == after)
        except BaseException as error:
            secondary("source_after",error)
        report.update(passed=primary is None and before is not None and before==after,
                      records=records,wall_seconds_before_report_write=time.monotonic()-started,
                      arithmetic_work=dict(f.WORK),elementary_work=dict(e.WORK))
        if primary is not None:
            report.update(error_type=type(primary).__name__,error=str(primary)[:1024],
                          traceback="".join(traceback.format_exception(
                              type(primary),primary,primary_tb))[-4096:])
        for filename in ("PARTIAL.json","QUALIFICATION.json"):
            try:
                save(args.output/filename,report)
            except BaseException as error:
                secondary("write_"+filename,error)
                report["passed"] = False
                try:
                    print("QUALIFICATION_RETENTION_FAILURE:"+type(error).__name__+":"+str(error)[:512],
                          file=sys.stderr)
                except BaseException as stream_error:
                    secondary("write_stderr_"+filename,stream_error)
    if primary is not None:
        raise primary.with_traceback(primary_tb)

if __name__ == "__main__":
    main()
