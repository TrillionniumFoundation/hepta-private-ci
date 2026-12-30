"""Frozen 48-case qualification; only the designated runtime executor may run it."""
import argparse
from decimal import Decimal, localcontext, FloatOperation
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import stat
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
                print(item["retention_error"], file=sys.stderr)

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
    raw = freeze_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("frozen source identity")
    manifest = json.loads(raw)
    result = []
    for row in manifest["files"]:
        path = Path(row["path"])
        st = path.lstat()
        if not stat.S_ISREG(st.st_mode) or path.is_symlink() or st.st_size > 131072:
            raise ValueError("bounded regular source")
        content = path.read_bytes()
        got = {"path":str(path),"bytes":len(content),"sha256":hashlib.sha256(content).hexdigest()}
        if got["bytes"]!=row["bytes"] or got["sha256"]!=row["sha256"]:
            raise ValueError("source identity changed")
        result.append(got)
    return result

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-freeze", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    before = source_pins(args.source_freeze, args.freeze_sha256)
    records = []
    started = time.monotonic()
    report = {"schema":"hepta.finite-census-interval-qualification.v1","passed":False,
              "authority":"DENY_ALL","model_calls":0,"native_calls":0,"training_updates":0,
              "scientific_dataset_reads":0,"expected_records":EXPECTED_RECORDS,"expected_rejections":EXPECTED_REJECTIONS,
              "sources_before":before,"sources_after":None}
    primary = None
    try:
        run_suite(args.output, records)
        after = source_pins(args.source_freeze, args.freeze_sha256)
        require(before == after)
        report.update(passed=True, sources_before=before, sources_after=after)
    except BaseException as error:
        primary = error
        report.update(error_type=type(error).__name__,error=str(error)[:1024],
                      traceback=traceback.format_exc()[-4096:])
        raise
    finally:
        report.update(records=records, wall_seconds=time.monotonic()-started,
                      arithmetic_work=f.WORK, elementary_work=e.WORK)
        try:
            save(args.output/"QUALIFICATION.json", report)
        except BaseException as retention:
            if primary is None:
                raise
            print("QUALIFICATION_RETENTION_FAILURE:"+type(retention).__name__+":"+str(retention)[:512], file=sys.stderr)

if __name__ == "__main__":
    main()
