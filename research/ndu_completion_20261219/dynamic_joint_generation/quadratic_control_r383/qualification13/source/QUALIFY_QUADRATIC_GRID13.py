"""SOURCE_ONLY: fixed 8 normal and 5 refusal quadratic-grid qualifications."""
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time
import traceback
from fractions import Fraction as Q
from types import ModuleType

ROOT = Path(__file__).resolve().parent
FROZEN = {
    "quadratic_grid_selector.py": (11821, "f9a42b93d2f42acc3085ff9b26d18fa5ea8b1b0a44a8d63e7f682d88f8c6a70f"),
    "direct_quadratic_reference.py": (10678, "145c92249849928a491c1d07280c9bb5d807eef80153e5fe1d328c5b3362c70e"),
    "FIXED_EXECUTION_SPEC.json": (20067, "2c356fa629425326fa49bf0399c978edcdf21a279a6fb52f82c7ecbb1079a372"),
}
SOURCE_LIMIT = 131072
OUTPUT_LIMIT = 2*1048576
SUMMARY_RESERVE = 65536
WALL_SOFT = 35
checks = 0
emitted_bytes = 0
emitted_records = 0


def need(ok, label):
    global checks
    checks += 1
    if not ok:
        raise AssertionError(label)


def pin(raw):
    return len(raw), hashlib.sha256(raw).hexdigest()


def signature(value):
    names = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size",
             "st_mtime_ns", "st_ctime_ns")
    return {name: str(getattr(value, name)) for name in names}


def read_fixed(name, expected):
    path = ROOT / name
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    primary = None
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
             "single-link regular source")
        need(0 < before.st_size <= SOURCE_LIMIT, "source read cap")
        blocks, count = [], 0
        while count <= SOURCE_LIMIT:
            part = os.read(fd, min(65536, SOURCE_LIMIT+1-count))
            if not part:
                break
            blocks.append(part)
            count += len(part)
        after, named = os.fstat(fd), path.lstat()
        raw = b"".join(blocks)
        need(signature(before) == signature(after) == signature(named)
             and len(raw) == before.st_size, "unchanged whole source read")
        need(pin(raw) == expected, "exact frozen source pin")
        return raw, {"bytes": len(raw), "sha256": pin(raw)[1],
                     "signature": signature(before)}
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if primary is None:
                raise
            primary.add_note("additional source close failure: " + repr(error))


def encode(value):
    def exact(x):
        if type(x) is Q:
            return {"numerator": str(x.numerator), "denominator": str(x.denominator)}
        raise TypeError(type(x).__name__)
    return (json.dumps(value, default=exact, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("utf-8")


def error_row(error):
    return {"type": type(error).__name__, "message": str(error)[:4096],
            "traceback": traceback.format_exc()[-8192:]}


def write_all(stream, raw):
    offset = 0
    while offset < len(raw):
        count = stream.write(raw[offset:offset+65536])
        if type(count) is not int or not 0 < count <= min(65536, len(raw)-offset):
            raise OSError("exact stream write made invalid progress")
        offset += count
    stream.flush()
    os.fsync(stream.fileno())


def emit(record, final=False):
    global emitted_bytes, emitted_records
    raw = encode(dict(record, stream_index=emitted_records))
    limit = OUTPUT_LIMIT if final else OUTPUT_LIMIT-SUMMARY_RESERVE
    if emitted_bytes+len(raw) > limit:
        raise OSError("complete journal exceeds fixed stdout capacity")
    write_all(sys.stdout.buffer, raw)
    emitted_bytes += len(raw)
    emitted_records += 1


def load_module(name, raw):
    need(name not in sys.modules, "no module replacement")
    module = ModuleType(name)
    module.__file__ = str(ROOT / (name+".py"))
    sys.modules[name] = module
    exec(compile(raw, module.__file__, "exec"), module.__dict__)
    return module


def unpack(value):
    if type(value) is dict:
        if set(value) == {"numerator", "denominator"}:
            n, d = value["numerator"], value["denominator"]
            need(type(n) is str and type(d) is str and len(n) <= 128 and len(d) <= 128,
                 "bounded rational wire strings")
            a, b = int(n), int(d)
            need(b > 0 and str(a) == n and str(b) == d, "canonical integer wire")
            result = Q(a, b)
            need(str(result.numerator) == n and str(result.denominator) == d,
                 "canonical reduced rational wire")
            return result
        return {k: unpack(v) for k, v in value.items()}
    if type(value) is list:
        return [unpack(v) for v in value]
    return value


def check_normal(case, result, journal, reference, work, ref_journal):
    n, bits = 1 << case["grid_bits"], case["grid_bits"]
    need(result is journal["result"] and journal["status"] == "QUALIFIED_DECLARED_REAL_LAW",
         "same complete result object")
    need(journal["candidate_returned"] is True and journal["first_error"] is None,
         "candidate success journal")
    need(result["grid_index"] == case["expected_grid_index"]
         and result["grid_denominator"] == n, "frozen independently expected grid index")
    need(result["port_weight_numerator"] == result["grid_index"] << (16-bits)
         and result["port_weight_denominator"] == 65536, "actual port grid mapping")
    need(result["global_declared_grid_optimum"] is True
         and result["actual_machine_optimum_established"] is False
         and result["learned_actor_or_generalization"] is False
         and result["H_gap_requires_complete_inverse_domain_lower_bound"] is True,
         "declared real-law scope only")
    smooth = 2*max(e["a"] for e in case["events"]) + case["beta"]*max(
        max(abs(e["b"]), abs(e["b"]-2*e["a"])) for e in case["events"])**2
    need(smooth == case["expected_smoothness"] == result["smoothness_upper"],
         "independent event slope and curvature bound")
    need(result["RHS_continuous_gap_upper"] == smooth/(8*n*n), "quadratic grid gap units")
    if "same_event_random_cost" in case:
        need([c-k for c, k in zip(case["event_base_c"], case["same_event_random_cost"])]
             == [e["c"] for e in case["events"]], "same-event cost inside each payoff")
    coefficient_checks = ref_journal["coefficient_checks"] = []
    coefficients = journal["coefficients"]
    need(len(coefficients["mu"]) == 3 and len(coefficients["variance"]) == 5,
         "candidate polynomial degrees")
    for t in (Q(0), Q(1, 4), Q(1, 2), Q(3, 4), Q(1)):
        direct = reference.direct_moments(case, t, work)
        coefficient_checks.append(direct)
        need(sum((v*t**i for i, v in enumerate(coefficients["mu"])), Q(0))
             == direct["mean"], "mean polynomial versus direct event values")
        need(sum((v*t**i for i, v in enumerate(coefficients["variance"])), Q(0))
             == direct["variance"], "variance polynomial versus centered event squares")
    queries = journal["derivative_queries"]
    need(1 <= len(queries) <= bits+2 and len(queries) == result["derivative_query_count"],
         "finite derivative query count")
    ref_derivatives = ref_journal["derivatives"] = []
    left, right, nearest = 0, n, None
    for i, row in enumerate(queries):
        direct = reference.derivative(case, row["t"], work, ref_journal, "derivative:"+str(i))
        ref_derivatives.append(direct)
        need((row["mu_prime"], row["beta_var_prime_over_two"], row["variance"],
              row["radical"], row["sign"]) ==
             (direct["mean_prime"], direct["beta_variance_prime_over_two"],
              direct["variance"], direct["radical"], direct["derivative_sign"]),
             "full derivative row versus independent interval sign")
        a, b, c = direct["mean_prime"], direct["beta_variance_prime_over_two"], direct["radical"]
        branch = ("ZERO_MEAN_DERIVATIVE" if a == 0 else "ZERO_VARIANCE_DERIVATIVE"
                  if b == 0 else "OPPOSITE_SIGNS" if (a > 0) != (b > 0)
                  else "SAME_SIGN_SQUARED_COMPARISON")
        need(row["branch"] == branch, "source derivative branch metadata")
        need(row["discriminant"] == (a*a*c-b*b if branch ==
             "SAME_SIGN_SQUARED_COMPARISON" else None), "saved squared discriminant")
        direction = direct["derivative_sign"]
        if i < len(queries)-1:
            need(nearest is None and left < right, "search prefix remains live")
            k = (left+right)//2
            need(row["t"] == Q(2*k+1, 2*n), "exact next Voronoi midpoint")
            if direction == 0:
                nearest = k
                need(i == len(queries)-2, "plateau terminates midpoint search")
            elif direction > 0:
                left = k+1
            else:
                right = k
        else:
            if nearest is None:
                need(left == right, "complete bisection prefix")
                nearest = left
            need(row["t"] == Q(nearest, n) and result["nearest_cell_index"] == nearest,
                 "final point derivative at selected cell")
    adjacent = min(n, max(0, nearest+ref_derivatives[-1]["derivative_sign"]))
    comparisons = journal["comparisons"]
    need(len(comparisons) == int(adjacent != nearest) == result["exact_comparisons"],
         "at most one required neighboring comparison")
    ref_comparisons = ref_journal["comparisons"] = []
    choice = nearest
    for row in comparisons:
        need(row["left_t"] == Q(nearest, n) and row["right_t"] == Q(adjacent, n),
             "exact adjacent pair")
        a = reference.score(case, row["left_t"], work, ref_journal, "compare:left")
        b = reference.score(case, row["right_t"], work, ref_journal, "compare:right")
        relation = reference.compare_rows(a, b)
        ref_comparisons.append(dict(left=a, right=b, relation=relation))
        need(row["sign"] == relation["sign"], "independent strict value-band comparison")
        need(row["mean_difference"] == a["mean"]-b["mean"]
             and row["left_variance"] == a["variance"]
             and row["right_variance"] == b["variance"]
             and row["left_radical"] == a["radical"]
             and row["right_radical"] == b["radical"], "all saved comparison moments")
        if relation["sign"] < 0 or relation["sign"] == 0 and adjacent < nearest:
            choice = adjacent
    need(choice == result["grid_index"], "candidate local tie convention")
    reference.global_check(case, work, ref_journal)
    need(ref_journal["global_check"]["status"] == "COMPLETE", "independent global check")

    if "analytic_optimum" in case:
        global_row = ref_journal["global_check"]
        point = next(r for r in global_row["points"] if r["t"] == case["analytic_maximizer"])
        lo, hi = point["value_interval"]
        need(lo <= case["analytic_optimum"] <= hi, "frozen analytic optimum in strict reference band")
    if "common_quadratic_peak" in case:
        need(all(e["b"] == 2*e["a"]*case["common_quadratic_peak"] for e in case["events"]),
             "same-event quadratic peak geometry")


def observed_work(records, reference_work):
    journals = [r["journal"] for r in records if r["candidate_entered"]]
    work = [j["rational_work"] for j in journals if "rational_work" in j]
    return dict(
        candidate_work_records=len(work),
        candidate_rational_operations=sum(w["operations"] for w in work),
        candidate_maximum_checked_integer_bits=max((w["maximum_integer_bits"] for w in work), default=0),
        candidate_derivative_queries=sum(len(j.get("derivative_queries", [])) for j in journals),
        candidate_value_comparisons=sum(len(j.get("comparisons", [])) for j in journals),
        candidate_partial_work_unknown=len(journals) != len(work),
        reference=reference_work.counts() if reference_work is not None else None)


def main():
    begun = time.monotonic()
    report = dict(schema="hepta.quadratic-grid13.fixed.summary.v1", status="STARTED",
                  cases_started=0, cases_completed=0, normal_passed=0, refusals_passed=0,
                  candidate_calls_entered=0, candidate_calls_returned=0,
                  current_case=None, first_error=None, integrity_errors=[], stream_errors=[],
                  source_before={}, source_after={}, module_loads_started=0, module_loads_completed=0,
                  candidate_sqrt_calls=0, candidate_H_calls=0, model_calls=0, Torch_calls=0,
                  training_calls=0, provider_calls=0, parameter_writes=0,
                  actual_machine_optimum_established=False, learned_actor_or_generalization=False)
    expected, records, reference_work = {}, [], None
    current, current_retained, retained_case_ids = None, False, []
    try:
        need(sys.version_info >= (3, 11) and sys.platform == "linux", "Linux Python>=3.11")
        need(sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.dont_write_bytecode,
             "require -I -S -B")
        need(len(sys.argv) == 3 and len(sys.argv[1]) == 64
             and all(c in "0123456789abcdef" for c in sys.argv[1]), "exact self hash/bytes")
        self_size = int(sys.argv[2])
        need(0 < self_size <= SOURCE_LIMIT, "bounded self source")
        expected = dict(FROZEN, **{"QUALIFY_QUADRATIC_GRID13.py": (self_size, sys.argv[1])})
        resource.setrlimit(resource.RLIMIT_CPU, (25, 30))
        resource.setrlimit(resource.RLIMIT_AS, (256*1048576, 256*1048576))
        resource.setrlimit(resource.RLIMIT_FSIZE, (OUTPUT_LIMIT, OUTPUT_LIMIT))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        u = os.uname()
        report["environment"] = dict(
            python=".".join(map(str, sys.version_info[:3])),
            uname={k: getattr(u, k) for k in ("sysname", "nodename", "release", "version", "machine")},
            allowed_cpu=list(os.sched_getaffinity(0)),
            limits=dict(CPU=[25, 30], AS=256*1048576, FSIZE=OUTPUT_LIMIT, NOFILE=64, CORE=0))
        raw = {}
        for name, target in expected.items():
            raw[name], report["source_before"][name] = read_fixed(name, target)
        spec = unpack(json.loads(raw["FIXED_EXECUTION_SPEC.json"]))
        need(spec["schema"] == "hepta.quadratic-grid13.fixed-spec.v1", "fixed specification")
        need(len(spec["cases"]) == 13 and [c["kind"] for c in spec["cases"]]
             == ["NORMAL"]*8+["REFUSAL"]*5, "unchanged 8+5 ordered menu")
        need(spec["counts"]["candidate_entered"] == 13 and spec["counts"]["candidate_returned"] == 8
             and spec["counts"]["reference_isqrt_upper"] == 170
             and spec["counts"]["reference_moment_calls_upper"] == 226,
             "declared exact candidate counts and reference caps")
        item = spec["candidate"]
        need((item["bytes"], item["sha256"]) == FROZEN[item["name"]], "unchanged candidate pin")
        emit(dict(schema="hepta.quadratic-grid13.fixed.start.v1",
                  case_order=[c["id"] for c in spec["cases"]], counts=spec["counts"],
                  source_before=report["source_before"], environment=report["environment"]))
        modules = {}
        for name in ("quadratic_grid_selector", "direct_quadratic_reference"):
            report["module_loads_started"] += 1
            modules[name] = load_module(name, raw[name+".py"])
            report["module_loads_completed"] += 1
        candidate, reference = modules["quadratic_grid_selector"], modules["direct_quadratic_reference"]
        reference_work = reference.ReferenceWork()
        need(reference.PRECISION == 160 and reference.MAX_MOMENT_CALLS == 226
             and reference.MAX_ISQRT_CALLS == 170, "fixed independent reference limits")
        for case in spec["cases"]:
            need(time.monotonic()-begun < WALL_SOFT, "bounded menu wall prefix")
            report["current_case"] = case["id"]
            report["cases_started"] += 1
            current_retained = False
            current = dict(schema="hepta.quadratic-grid13.fixed.case.v1", id=case["id"],
                           kind=case["kind"], status="STARTED", input=case,
                           candidate_entered=False, candidate_returned=False,
                           candidate_exception=None, first_error=None, journal={},
                           reference_journal={"radicals": []})
            records.append(current)
            current["reference_work_before"] = reference_work.counts()
            if case["kind"] == "REFUSAL":
                current["reference_journal"]["admission_fact"] = reference.refusal_fact(case)
            events = tuple(candidate.QuadraticEvent(e["probability"], e["a"], e["b"], e["c"])
                           for e in case["events"])
            current["candidate_entered"] = True
            report["candidate_calls_entered"] += 1
            answer = None
            try:
                answer = candidate.select_dyadic_control(
                    events, case["beta"], case["delta"], case["lower"], case["upper"],
                    current["journal"], grid_bits=case["grid_bits"])
                current["candidate_returned"] = True
                report["candidate_calls_returned"] += 1
            except BaseException as error:
                current["candidate_exception"] = error_row(error)
                if (case["kind"] != "REFUSAL" or type(error) is not candidate.SelectionRefusal
                        or str(error) != case["expected_exception_message"]):
                    raise
            journal = current["journal"]
            need(all(journal[k] == 0 for k in ("model_calls", "H_calls", "sqrt_calls")),
                 "unchanged zero-model/H/sqrt candidate scope")
            if case["kind"] == "NORMAL":
                need(current["candidate_returned"] and current["candidate_exception"] is None,
                     "normal call truly returned")
                check_normal(case, answer, journal, reference, reference_work,
                             current["reference_journal"])
                report["normal_passed"] += 1
                current["status"] = "PASS_NORMAL"
            else:
                need(not current["candidate_returned"] and current["candidate_exception"] is not None,
                     "refusal truly raised")
                need(journal["status"] == "FAILED_OR_REFUSED" and journal["candidate_returned"] is False
                     and journal["first_error"] == dict(type=case["expected_exception_type"],
                         message=case["expected_exception_message"]), "exact refusal journal")
                need(journal["derivative_queries"] == [] and journal["comparisons"] == [],
                     "admission refusal before selection queries")
                if case["refusal_fact"] == "BOOL_GRID":
                    need(journal["rational_work"]["operations"] == 0
                         and journal["rational_work"]["maximum_integer_bits"] == 0,
                         "bool rejected before rational constructor")
                report["refusals_passed"] += 1
                current["status"] = "PASS_EXPECTED_REFUSAL"
            current["reference_work_after"] = reference_work.counts()
            emit(current)
            current_retained = True
            retained_case_ids.append(current["id"])
            report["cases_completed"] += 1

        work = observed_work(records, reference_work)
        need(work["candidate_derivative_queries"] <= 107
             and work["candidate_value_comparisons"] <= 8
             and not work["candidate_partial_work_unknown"], "complete bounded candidate work")
        need(reference_work.moment_calls == reference_work.moment_completed <= 226
             and reference_work.isqrt_started == reference_work.isqrt_completed <= 170,
             "complete bounded independent reference work")
        need(time.monotonic()-begun < WALL_SOFT, "bounded complete menu")
    except BaseException as error:
        report["first_error"] = error_row(error)
        if current is not None:
            current.update(status="FAILED", first_error=report["first_error"])
    finally:
        for name, target in expected.items():
            try:
                _, report["source_after"][name] = read_fixed(name, target)
            except BaseException as error:
                report["integrity_errors"].append({"file": name, **error_row(error)})
    report["source_identity_equal"] = (bool(expected)
        and report["source_before"] == report["source_after"] and not report["integrity_errors"])
    report["work"] = observed_work(records, reference_work)
    if current is not None and not current_retained:
        current["reference_work_after"] = reference_work.counts() if reference_work else None
        try:
            emit(current)
            retained_case_ids.append(current["id"])
        except BaseException as error:
            report["stream_errors"].append({"stage": "current_case_prefix", **error_row(error)})
    report["retained_case_ids"] = retained_case_ids
    report["status"] = "QUALIFIED_FIXED_13" if (
        report["cases_started"] == report["cases_completed"] == 13
        and report["normal_passed"] == 8 and report["refusals_passed"] == 5
        and report["candidate_calls_entered"] == 13 and report["candidate_calls_returned"] == 8
        and len(retained_case_ids) == 13 and report["source_identity_equal"]
        and not report["first_error"] and not report["stream_errors"]
        and time.monotonic()-begun < WALL_SOFT) else "FAILED"
    report["worker_predicates"] = checks
    report["wall_elapsed_seconds"] = time.monotonic()-begun
    report["records_before_summary"] = emitted_records
    report["stdout_bytes_before_summary"] = emitted_bytes
    try:
        emit(report, final=True)
    except BaseException as error:
        fallback = dict(schema="hepta.quadratic-grid13.stream-failure.v1", status="FAILED",
                        first_error=report["first_error"], final_write_error=error_row(error),
                        cases_started=report["cases_started"], cases_completed=report["cases_completed"],
                        candidate_calls_entered=report["candidate_calls_entered"],
                        candidate_calls_returned=report["candidate_calls_returned"],
                        current_case=report["current_case"], work=report["work"],
                        records_retained=emitted_records,
                        complete_current_journal_emission_not_assumed=True)
        try:
            data = encode(fallback)
            if len(data) <= 65536:
                write_all(sys.stderr.buffer, data)
        except BaseException:
            pass
        return 1
    return 0 if report["status"] == "QUALIFIED_FIXED_13" else 1


if __name__ == "__main__":
    raise SystemExit(main())
