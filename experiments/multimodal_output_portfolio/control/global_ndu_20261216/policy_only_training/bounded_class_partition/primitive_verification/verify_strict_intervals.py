"""One finite Decimal/CDF/positive-row engineering gate; no actor or random data."""
import time
START = time.monotonic()
import argparse
import decimal
from decimal import Decimal as D, Context, localcontext, ROUND_FLOOR, ROUND_CEILING
from decimal import ROUND_HALF_EVEN, ROUND_UP, Inexact
from fractions import Fraction as F
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import resource
import sys
import traceback
import types

PINS = {
    "strict_intervals.py": {
        "bytes": 12547,
        "sha256": "c946e41089631e26c7ed7943d651fcfd336ac129ace8822ca930b4b6da709f0d",
        "git_blob": "44ce191bc6aa9abd3ad7816218f32cae67a0b1bc"
    },
    "partition_rows.py": {
        "bytes": 10980,
        "sha256": "165c1509b25bb4fe740cb3920f6c5fa82e609f5e2f2cafe55cb6e28a32a67897",
        "git_blob": "c3e5c74bf0b0dd675aad08f984d28cd745a5e6c8"
    },
    "STRICT_INTERVALS_PROOF_ZH.md": {
        "bytes": 5226,
        "sha256": "76280233257551474e5826edfee5407cb0a7566d912795d57337652aa87f95c7",
        "git_blob": "22c9b232a7ae303bd400ba345ad2a69d873f90b5"
    }
}
REF = Context(prec=160, rounding=ROUND_HALF_EVEN, Emin=-9999, Emax=9999)
POINTS = (("0.5", 65536), ("0.999", 32768), ("1", 32768), ("1.001", 32768),
          ("3.999", 32768), ("4", 32768), ("4.001", 32768), ("7.999", 32768),
          ("8", 32768), ("8.001", 32768), ("9.999", 32768), ("10", 32768),
          ("10.001", 1024), ("12", 512))
INTERVALS = (("-12", "12"), ("-1", "1"), ("1", "4"), ("4", "8"), ("3.999", "4.001"))
GROUPS = ("exact_arithmetic", "transcendental_enclosures", "normal_cdf_enclosures",
          "positive_row_extrema", "domain_rejections")


def need(ok, message):
    if not ok:
        raise AssertionError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    need(len(raw) <= 2 * 1024**2, "diagnostic JSON cap")
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def pairs(value):
    return [str(value.lo), str(value.hi)]


def contains(box, lo, hi):
    if not F(box.lo) <= F(lo) <= F(hi) <= F(box.hi):
        raise AssertionError("independent enclosure not contained: " + json.dumps(
            {"actual": pairs(box), "reference": [str(lo), str(hi)]}))


def directed(value, rounding, precision=160):
    with localcontext(REF) as ctx:
        ctx.prec, ctx.rounding = precision, rounding
        value = F(value)
        return ctx.divide(D(value.numerator), D(value.denominator))


def trans_reference(operation, lower, upper):
    lower = directed(lower, ROUND_FLOOR)
    upper = directed(upper, ROUND_CEILING)
    if lower == upper and ((operation == "exp" and lower == 0)
                          or (operation == "ln" and lower == 1)
                          or (operation == "sqrt" and lower == 0)):
        exact = D(1) if operation == "exp" else D(0)
        return exact, exact
    with localcontext(REF) as ctx:
        return ctx.next_minus(getattr(ctx, operation)(lower)), ctx.next_plus(getattr(ctx, operation)(upper))


def bbp():
    total = F(0)
    for k in range(160):
        total += (F(4, 8*k+1) - F(2, 8*k+4) - F(1, 8*k+5) - F(1, 8*k+6)) / 16**k
    return total, total + F(64, 15*(8*160+1)*16**160)


def phi_reference(x, pi):
    root = trans_reference("sqrt", 2*pi[0], 2*pi[1])
    exponential = trans_reference("exp", -F(x)**2 / 2, -F(x)**2 / 2)
    return (directed(F(exponential[0]) / F(root[1]), ROUND_FLOOR),
            directed(F(exponential[1]) / F(root[0]), ROUND_CEILING))


def cdf_reference(x, depth, pi, deadline):
    """Positive-integral Mills ratio bounds, not the subject's Taylor series."""
    x = D(x)
    need(x > 0 and depth >= 1, "positive continued fraction domain")
    with localcontext(REF) as ctx:
        low = D(0)
        ctx.rounding = ROUND_CEILING
        high = ctx.divide(D(depth), x)
        for n in range(depth-1, 0, -1):
            if n % 1024 == 0:
                need(time.monotonic() <= deadline, "reference deadline")
            ctx.rounding = ROUND_CEILING
            denominator_high = ctx.add(x, high)
            ctx.rounding = ROUND_FLOOR
            denominator_low = ctx.add(x, low)
            next_low = ctx.divide(D(n), denominator_high)
            ctx.rounding = ROUND_CEILING
            high = ctx.divide(D(n), denominator_low)
            low = next_low
        ctx.rounding = ROUND_CEILING
        denominator_high = ctx.add(x, high)
        ctx.rounding = ROUND_FLOOR
        denominator_low = ctx.add(x, low)
        ratio_low = ctx.divide(D(1), denominator_high)
        ctx.rounding = ROUND_CEILING
        ratio_high = ctx.divide(D(1), denominator_low)
    density_low, density_high = phi_reference(x, pi)
    lower = directed(1 - F(density_high)*F(ratio_high), ROUND_FLOOR)
    upper = directed(1 - F(density_low)*F(ratio_low), ROUND_CEILING)
    return lower, upper


def arithmetic(S):
    intervals = ((("-3", "2"), ("1/3", "7/3")), (("0", "1/7"), ("-5", "-2")),
                 (("1/3", "2/3"), ("2/5", "4/5")), (("-9/7", "-2/7"), ("1", "1")))
    rows = []
    for left, right in intervals:
        a, b = S.from_bounds(*left), S.from_bounds(*right)
        ae, be = tuple(F(x) for x in left), tuple(F(x) for x in right)
        for op in ("add", "sub", "mul", "div"):
            if op == "add":
                lo, hi, result = ae[0]+be[0], ae[1]+be[1], a+b
            elif op == "sub":
                lo, hi, result = ae[0]-be[1], ae[1]-be[0], a-b
            else:
                corners = [x*y if op == "mul" else x/y for x in ae for y in be]
                lo, hi = min(corners), max(corners)
                result = a*b if op == "mul" else a/b
            contains(result, lo, hi)
            rows.append({"left": left, "right": right, "op": op, "result": pairs(result),
                         "exact": [str(lo), str(hi)]})
    scalar_rows = []
    values = (0, 1, -2, F(1, 3), F(-7, 9), D("1e-9000"), "2/7", "1."+"0"*90+"1")
    for value in values:
        result = S.scalar(value)
        contains(result, F(value), F(value))
        scalar_rows.append({"input": str(value), "result": pairs(result)})
    def signature():
        return [pairs(-S.from_bounds("1.123456789", "2.987654321")),
                pairs(S.scalar(F(1, 3))+F(2, 7)), pairs(S.exp("0.7")), pairs(S.ln("3")),
                pairs(S.sqrt("2")), pairs(S.normal_cdf("1.001"))]
    expected = signature()
    with localcontext() as caller:
        caller.prec, caller.rounding, caller.traps[Inexact] = 3, ROUND_UP, True
        need(signature() == expected, "caller Decimal context leaked")
    return {"operations": rows, "scalars": scalar_rows, "hostile_context_signature": expected,
            "operation_cases": 16, "scalar_cases": 8, "context_cases": 1}


def transcendentals(S):
    cases = (("exp", "-80"), ("exp", "-1"), ("exp", "0"), ("exp", "80"),
             ("ln", "1/3"), ("ln", "1"), ("ln", "80"),
             ("sqrt", "0"), ("sqrt", "2"), ("sqrt", "4"), ("sqrt", "1/7"))
    rows = []
    for operation, value in cases:
        actual = getattr(S, operation)(S.scalar(value))
        expected = trans_reference(operation, F(value), F(value))
        contains(actual, *expected)
        rows.append({"operation": operation, "input": value, "actual": pairs(actual),
                     "reference": list(map(str, expected))})
    return {"rows": rows, "cases": len(rows), "reference_precision": 160}


def cdf_checks(S, deadline):
    pi = bbp()
    machin = S.pi_fraction_bounds()
    need(machin[0] <= pi[0] <= pi[1] <= machin[1], "independent BBP not inside Machin")
    contains(S.pi_interval(), *pi)
    reference, rows = {"0": (D("0.5"), D("0.5"))}, []
    for value, depth in POINTS:
        need(time.monotonic() <= deadline, "CDF gate deadline")
        positive = cdf_reference(value, depth, pi, deadline)
        for sign in (1, -1):
            x = value if sign == 1 else "-" + value
            expected = positive if sign == 1 else (
                directed(1-F(positive[1]), ROUND_FLOOR), directed(1-F(positive[0]), ROUND_CEILING))
            reference[x] = expected
            actual, metadata = S.normal_cdf_details(x)
            contains(actual, *expected)
            rows.append({"x": x, "depth": depth, "actual": pairs(actual),
                         "reference": list(map(str, expected)), "metadata": metadata})
    actual, metadata = S.normal_cdf_details(0)
    contains(actual, F(1, 2), F(1, 2))
    rows.append({"x": "0", "depth": 0, "actual": pairs(actual), "metadata": metadata})
    for lower, upper in INTERVALS:
        actual, metadata = S.normal_cdf_details(S.from_bounds(lower, upper))
        contains(actual, reference[lower][0], reference[upper][1])
        rows.append({"interval": [lower, upper], "actual": pairs(actual), "metadata": metadata})
    need(len(rows) == 34 and sum(depth for _, depth in POINTS) == 427520, "fixed CDF counts")
    return {"rows": rows, "cases": 34, "positive_reference_calls": 14, "ratio_levels": 427520,
            "bbp_terms": 160, "bbp_pi": list(map(str, pi)), "machin_pi": list(map(str, machin))}


def vertices(boxes, mass):
    """Independent finite vertex enumeration: no sorted marginal allocation."""
    answer = set()
    for point in itertools.product(*boxes):
        if mass[0] <= sum(point) <= mass[1]:
            answer.add(tuple(point))
    for target in mass:
        for free in range(len(boxes)):
            others = [i for i in range(len(boxes)) if i != free]
            for endpoints in itertools.product(*(boxes[i] for i in others)):
                point = [F(0)] * len(boxes)
                for i, value in zip(others, endpoints):
                    point[i] = value
                point[free] = target - sum(endpoints)
                if boxes[free][0] <= point[free] <= boxes[free][1]:
                    answer.add(tuple(point))
    return sorted(answer)


def row_checks(S, R, deadline):
    fixtures = (
        ((("0","1/2"),("0","3/4")), (("1","2"),("3","4")), ("1/2","3/4")),
        ((("1/10","1/2"),("1/10","3/5"),("0","1/2")),
         (("0","1"),("2","3"),("5","7")), ("3/5","4/5")),
        ((("0","1"),("0","1"),("0","1")), (("2","2"),)*3, ("1/4","3/4")),
        ((("1/4","1/4"),("1/2","1/2")), (("3","4"),("1","2")), ("3/4","3/4")))
    records = []
    for probability, value, mass in fixtures:
        ps = [S.from_bounds(*x) for x in probability]
        vs = [S.from_bounds(*x) for x in value]
        ms = S.from_bounds(*mass)
        boxes = [(F(p.lo), F(p.hi)) for p in ps]
        points = vertices(boxes, (F(ms.lo), F(ms.hi)))
        need(points, "empty independent vertex fixture")
        lo = min(sum(p*F(v.lo) for p,v in zip(point, vs)) for point in points)
        hi = max(sum(p*F(v.hi) for p,v in zip(point, vs)) for point in points)
        actual = R.positive_row(ps, vs, ms)
        contains(actual, lo, hi)
        need(actual.lo == directed(lo, ROUND_FLOOR, 80)
             and actual.hi == directed(hi, ROUND_CEILING, 80), "row not the boxed LP extremum")
        records.append({"p": probability, "values": value, "mass": mass,
                        "vertices": [[str(x) for x in p] for p in points],
                        "extrema": [str(lo), str(hi)], "actual": pairs(actual)})
    work = R.Work(float(deadline))
    row = R.KernelRow(S.scalar(F(1,2)), (S.scalar(0),S.scalar(0)),
                      {"plus_one": [S.scalar(1)]*7}, work, full=True)
    constant_records = []
    for rho, upper in itertools.product((0,1), (15,29)):
        bins, mass = row.group_bins(rho, upper), row.group_mass(rho, upper)
        actual = R.positive_row(bins, [S.scalar(1)]*len(bins), mass)
        lo = max(sum((F(p.lo) for p in bins), F(0)), F(mass.lo))
        hi = min(sum((F(p.hi) for p in bins), F(0)), F(mass.hi))
        contains(actual, lo, hi)
        constant_records.append({"rho":rho, "upper":upper, "mass":pairs(mass), "actual":pairs(actual)})
    crossing = row.bin_mass(1, R.B/2, 3*R.B/2)
    need(0 <= crossing.lo <= crossing.hi <= 1, "cross-barrier bin domain")
    need(work.rows == 1 and work.cdf_calls == 83, "single noncohort row workload")
    return {"lp_cases": 4, "physical_rows": 1, "row_cdf_calls": 83, "vertices": records,
            "constant_children":constant_records, "crossing_bin":pairs(crossing),
            "row_audit":row.audit(), "summed_terms":work.summed_terms,
            "endpoint_branches":work.cdf_endpoint_branches}


def rejection_checks(S, R):
    cases = (
        ("float", lambda:S.scalar(0.5)), ("bool", lambda:S.scalar(True)),
        ("nan", lambda:S.scalar(D("NaN"))), ("infinity", lambda:S.scalar("Infinity")),
        ("unicode", lambda:S.scalar("１２")), ("huge_integer", lambda:S.scalar(1<<65536)),
        ("reversed_exact", lambda:S.from_bounds("1."+"0"*90+"1", "1")),
        ("reversed_decimal", lambda:S.Interval(D(2),D(1))),
        ("interval_bound", lambda:S.from_bounds(S.scalar(0),1)),
        ("zero_divisor", lambda:S.scalar(1)/S.from_bounds(-1,1)),
        ("log_zero", lambda:S.ln(S.from_bounds(0,1))),
        ("sqrt_negative", lambda:S.sqrt(S.from_bounds(-1,1))),
        ("empty_intersection", lambda:S.intersect(S.from_bounds(0,1),S.from_bounds(2,3))),
        ("empty_row", lambda:R.positive_row([],[],S.scalar(0))),
        ("negative_child", lambda:R.positive_row([S.scalar(1)],[S.scalar(-1)],S.scalar(1))),
        ("infeasible_mass", lambda:R.positive_row([S.scalar(1)],[S.scalar(1)],S.scalar(0))))
    records = []
    for name, call in cases:
        try:
            call()
        except (TypeError, ValueError, ArithmeticError) as error:
            records.append({"name":name,"error_type":type(error).__name__,"error":str(error)})
        else:
            raise AssertionError("invalid input accepted: "+name)
    return {"cases":len(records),"rejections":records}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--verifier-sha256", required=True)
    parser.add_argument("--deadline", required=True, type=float)
    args = parser.parse_args()
    out, source = Path(args.output), Path(args.source_dir)
    out.mkdir(mode=0o700)
    report = {"schema":"hepta.strict-intervals.engineering-verification.v1", "passed":False,
              "groups":[], "actual_scientific_trials":0, "rng_calls":0,
              "actual_training_artifacts_read":False, "statistical_acceptance":False}
    paths = {name:source/name for name in PINS}
    paths["verifier"] = Path(__file__)
    before = {}
    try:
        need(sys.platform == "darwin" and sys.version_info[:3] == (3,9,6)
             and sys.flags.isolated == 1 and sys.flags.optimize == 0, "fixed interpreter")
        need(math.isfinite(args.deadline) and START < args.deadline <= START+60, "parent deadline")
        own = Path(__file__).read_bytes()
        need(identity(own)["sha256"] == args.verifier_sha256, "verifier source")
        save(out/"started.json", {"cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),
             "core":list(resource.getrlimit(resource.RLIMIT_CORE)), "nice":os.getpriority(os.PRIO_PROCESS,0),
             "isolated":sys.flags.isolated, "optimize":sys.flags.optimize, "python":sys.version,
             "decimal_version":decimal.__version__, "libmpdec_version":decimal.__libmpdec_version__})
        raws = {name:path.read_bytes() for name,path in paths.items()}
        before = {name:identity(raw) for name,raw in raws.items()}
        need(all(before[name] == pin for name,pin in PINS.items()), "input pins")
        need(raws["verifier"] == own, "same verifier bytes")
        report["source_before"] = before
        modules = {}
        for name, filename in (("strict_intervals","strict_intervals.py"),
                               ("partition_rows","partition_rows.py")):
            module = types.ModuleType(name)
            module.__file__ = str(paths[filename])
            sys.modules[name] = module
            exec(compile(raws[filename], str(paths[filename]), "exec"), module.__dict__)
            modules[name] = module
        S, R = modules["strict_intervals"], modules["partition_rows"]
        calls = (lambda:arithmetic(S), lambda:transcendentals(S), lambda:cdf_checks(S,args.deadline),
                 lambda:row_checks(S,R,args.deadline), lambda:rejection_checks(S,R))
        for name, call in zip(GROUPS, calls):
            need(time.monotonic() <= args.deadline, "group deadline")
            value = call()
            save(out/(name+".json"), value)
            summary = {k:v for k,v in value.items() if type(v) is int}
            report["groups"].append(dict(name=name, passed=True, **summary))
        report["passed"] = True
    except BaseException as error:
        report["error_type"], report["error"] = type(error).__name__, str(error)
        report["traceback"] = traceback.format_exc()
    finally:
        try:
            after = {name:identity(path.read_bytes()) for name,path in paths.items()}
            report["source_after"] = after
            need(before == after, "source changed")
        except BaseException as error:
            report["passed"], report["source_error"] = False, str(error)
        report["elapsed_seconds_before_verification"] = time.monotonic()-START
        if time.monotonic() > args.deadline:
            report["passed"], report["late"] = False, True
        save(out/"verification.json", report)
    print(json.dumps({"passed":report["passed"],"completed_groups":len(report["groups"])}),flush=True)
    return 0 if report["passed"] and time.monotonic() <= args.deadline else 1


if __name__ == "__main__":
    raise SystemExit(main())
