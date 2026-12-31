"""Eight finite stub groups; real graph, old solver, Hessian and cloud calls stay zero."""
import argparse
import copy
from fractions import Fraction as F
import itertools
from pathlib import Path
import resource
import sys
import time

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import exact_async_core as core
import exact_endpoint_codec as codec
import hcsn_io as io
from observed_point import ObservedPoint
from stub_support import identity_matrix, zeros, AffineOracle, fake_centered, FakeInterval

def check(ok, text):
    if not ok:
        raise AssertionError(text)

def run_cases():
    result = {"schema": "hepta.hcsn.async.stub-controls.v1", "attempted": 0, "passed": 0,
        "cases": [], "core_runs": [], "observer_double_runs": [], "direct_rejections": 0,
        "core_run_attempts": 0, "stub_oracle_calls": 0, "real_graph_imports": 0,
        "real_graph_calls": 0, "Hessian_calls": 0, "old_target_solver_calls": 0,
        "TRUTHS_files_read": 0, "actual_runs": 0, "cloud_runs": 0}

    def rejects(function, expected=(ValueError,)):
        try:
            function()
        except expected:
            result["direct_rejections"] += 1
        else:
            raise AssertionError("expected rejection not received")

    def invoke(label, target, oracle, journal=lambda value: None):
        progress = {}
        result["core_runs"].append({"label": label, "progress": progress})
        result["core_run_attempts"] += 1

        def counted(x, purpose):
            result["stub_oracle_calls"] += 1
            return oracle(x, purpose)

        return core.run(identity_matrix(), target, counted,
                        {"mode": "synthetic_7D_stub", "case": label}, progress, journal)

    def exact_codecs():
        conversions = {}
        finite = [((0, 0, 0, 0), F(0)), ((0, 3, -2, 2), F(3, 4)),
                  ((1, 5, -3, 3), F(-5, 8)), ((0, 1, -1074, 1), F(1, 1 << 1074))]
        for raw, expected in finite:
            check(codec.mpi_endpoint(raw, conversions) == expected, "exact binary tuple")
        invalid = [(0, 0, -456, -2), (1, 0, -789, -3), (0, 0, -123, -1),
                   (0, 2, -1, 2), (False, 1, 0, 1), (0, 1.0, 0, 1)]
        for raw in invalid:
            rejects(lambda value=raw: codec.mpi_endpoint(value, conversions))
        rejects(lambda: codec.mpi_interval(FakeInterval(((0, 3, -2, 2), (0, 1, -1, 1)))))
        for value in (F(0), F(1, 100000), F(-1, 100000), F(1, 1 << 48), F(-3, 1 << 48)):
            text = codec.exact_decimal(value, conversions)
            check(codec.decimal_fraction(text, conversions) == value, "exact finite decimal")
        for text in ("nan", "inf", "1e1000000"):
            rejects(lambda value=text: codec.decimal_fraction(value, conversions))
        rejects(lambda: codec.exact_decimal(F(1, 3), conversions))
        inside = F((1 << 48) // 100000, 1 << 48)
        outside = inside + F(1, 1 << 48)
        check(all(F(x) == inside for x in codec.grid_input((inside,) * 7, conversions)),
              "largest positive in-box grid coordinate")
        rejects(lambda: codec.grid_input((outside,) * 7, conversions))
        rejects(lambda: codec.grid_input((core.RHO,) * 7, conversions))
        result["codec_trace"] = conversions

    def rounding_and_signed_intervals():
        work = core.Arithmetic()
        for k in (0, 1, -1, -2):
            value = F(2*k + 1, 1 << 49)
            expected = F(k + (k % 2), 1 << 48)
            check(work.quantize(value) == expected, "positive/negative nearest-even tie")
        coefficients = (F(1), F(-2), F(0), F(3), F(-1), F(1, 2), F(-1, 2))
        target = tuple(F(j + 1, 10) for j in range(7))
        observed = tuple((F(j, 20)-F(1, 100), F(j, 20)+F(1, 50)) for j in range(7))
        got = core.residual_row(coefficients, target, observed, work)
        corners = [sum((a*(y-pair[bit]) for a, y, pair, bit in
                        zip(coefficients, target, observed, bits)), F(0))
                   for bits in itertools.product((0, 1), repeat=7)]
        check(got == (min(corners), max(corners)), "independent 128-corner linear interval oracle")
        rejects(lambda: work.number(F(1 << 8192)), (core.Rejected,))
        result["rounding_interval_work"] = work.counts
        result["independent_linear_corner_count"] = len(corners)

    def query_and_complete_observations():
        history = [zeros() for _ in range(8)]
        packet = {"schema": "hepta.hcsn.async.query.v1", "context": "c" * 64, "event": 7,
                  "owner": 0, "reads": [{"coordinate": j, "state_index": 7-j, "value": F(0)}
                                       for j in range(7)]}
        check(core.validate_query(core.canonical(packet), "c"*64, 7, 0, history,
                                  core.Arithmetic()) == zeros(), "valid complete query")
        for kind in ("context", "owner", "old_read", "missing", "wrong_history"):
            bad = copy.deepcopy(packet)
            if kind == "context": bad["context"] = "d" * 64
            elif kind == "owner": bad["owner"] = 1
            elif kind == "old_read": bad["reads"][6]["state_index"] = 0
            elif kind == "missing": bad["reads"].pop()
            else: bad["reads"][3]["value"] = F(1, 1 << 48)
            rejects(lambda value=bad: core.validate_query(core.canonical(value), "c"*64, 7, 0,
                    history, core.Arithmetic()), (core.Rejected,))
        bad_oracles = (lambda x, p: [(F(0), F(0))] * 6,
                       lambda x, p: [(F(1), F(-1))] * 7)
        for index, oracle in enumerate(bad_oracles):
            try:
                invoke("bad_seven_vector_" + str(index), zeros(), oracle)
            except core.Rejected:
                pass
            else:
                raise AssertionError("invalid complete-vector observation accepted")
            progress = result["core_runs"][-1]["progress"]
            check(progress["counts"]["oracle_attempted"] == progress["counts"]["oracle_returned"] == 1 and
                  progress["counts"]["observations_completed"] == 0 and
                  progress["counts"]["events_committed"] == 0, "invalid observer partial counts")

    def affine_trajectory():
        target = tuple(F(j-3, 10**7) for j in range(7))
        oracle = AffineOracle()
        journal = []
        progress = invoke("one_positive_affine_7D", target, oracle, journal.append)
        check(progress["status"] == "target_reached" and progress["root_tolerance_met"],
              "finite affine stub reaches posterior target")
        reference_root = tuple(F(10, 7) * y for y in target)
        for diagnostic in progress["diagnostics"]:
            error = max(abs(x-y) for x, y in zip(diagnostic["state"], reference_root))
            check(error == diagnostic["posterior_root_distance_upper"] and
                  error <= diagnostic["apriori_root_distance_upper"], "independent affine root")
            m = diagnostic["epoch"]
            expected = core.Q**m * core.E0 + core.EPS * (1-core.Q**m)/(1-core.Q)
            check(diagnostic["apriori_root_distance_upper"] == expected and
                  diagnostic["committed"] == 13*m, "exact epoch recurrence")
        count = progress["counts"]["events_committed"]
        check(0 < count <= 130 and count % 13 == 0 and
              len(oracle.calls) == 1 + count + count//13 <= 141, "fixed finite observation work")
        for event in progress["events"]:
            k = event["event"]
            check(event["owner"] == k % 7 and event["stamps"] ==
                  [max(0, k-((k+j) % 7)) for j in range(7)], "fixed partial-asynchronous schedule")
            check(event["total_error_upper"] <= core.EPS, "every stored-coordinate error gate")
        check(all(len({e["owner"] for e in progress["events"][k:k+7]}) == 7
                  for k in range(count-6)), "all complete fairness windows")
        check(progress["diagnostics"][-1]["posterior_root_distance_upper"] <= core.ROOT_TOL,
              "final strict posterior gate")
        result["positive_stub_journal_entries"] = len(journal)

    def wide_interval_rejection():
        calls = []
        def oracle(x, purpose):
            calls.append(purpose)
            return [(F(0), F(0))] * 7 if purpose == "center_admission" else [(F(-1), F(1))] * 7
        try:
            invoke("wide_interval_before_commit", zeros(), oracle)
        except core.Rejected as error:
            check(str(error) == "total coordinate error gate", "specific wide-interval gate")
        else:
            raise AssertionError("wide interval admitted")
        p = result["core_runs"][-1]["progress"]
        check(len(calls) == 2 and p["counts"]["observations_completed"] == 2 and
              p["counts"]["events_attempted"] == 1 and p["counts"]["events_committed"] == 0 and
              len(p["history"]) == 1, "no commit after an overwide interval")

    def observer_instrumentation():
        for fail in (None, "90"):
            graph = fake_centered(fail)
            original = graph.REF.ClosedHX
            progress = {}
            observer = ObservedPoint(graph, progress)
            result["observer_double_runs"].append(progress)
            try:
                answer = observer(zeros(), "synthetic_control_flow")
            except RuntimeError as error:
                check(fail == "90" and str(error).startswith("synthetic first-hit failure"),
                      "only planned fake-asset failure")
            else:
                check(fail is None and len(answer) == 7, "complete fake interval vector")
            check(graph.REF.ClosedHX is original, "original class restored after both paths")
            row = progress["points"][0]
            if fail is None:
                check(progress["counts"]["observer_returned"] == 1 and
                      row["asset_cache_blocks_completed"] == 4 and
                      row["selected_intervals_decoded"] == 7, "observed normal fake point")
            else:
                check(progress["counts"]["equity_completed"] == 2 and
                      progress["counts"]["first_hit_attempted"] == 2 and
                      progress["counts"]["first_hit_completed"] == 1 and
                      row["asset_cache_blocks_completed"] is None and
                      row["selected_values_returned"] is None, "no invented four-block completion")

    def journal_start_failure():
        class JournalFailure(RuntimeError): pass
        before = result["stub_oracle_calls"]
        def journal(value):
            if value["kind"] == "observation_started":
                raise JournalFailure("synthetic start-log failure")
        try:
            invoke("journal_start_zero_oracle", zeros(), AffineOracle(), journal)
        except JournalFailure:
            pass
        else:
            raise AssertionError("start-journal failure was ignored")
        p = result["core_runs"][-1]["progress"]
        check(result["stub_oracle_calls"] == before and p["counts"]["oracle_attempted"] == 0 and
              p["observations"][0]["status"] == "failed" and "wall_seconds" in p["observations"][0],
              "start journal failure has no oracle work and a final record")

    def primary_and_secondary_failure():
        class OracleInterrupt(BaseException): pass
        class JournalFailure(RuntimeError): pass
        def oracle(x, purpose):
            raise OracleInterrupt("synthetic primary oracle interruption")
        def journal(value):
            if value["kind"] == "observation_finished":
                raise JournalFailure("synthetic secondary final-log failure")
        try:
            invoke("primary_oracle_secondary_journal", zeros(), oracle, journal)
        except OracleInterrupt:
            pass
        else:
            raise AssertionError("primary interruption not preserved")
        p = result["core_runs"][-1]["progress"]
        check(p["status"] == "failed" and p["error_type"] == "OracleInterrupt" and
              p["counts"]["oracle_attempted"] == 1 and p["counts"]["oracle_returned"] == 0 and
              p["journal_errors"][0]["error_type"] == "JournalFailure" and
              p["journal_errors"][0]["primary_exception_already_active"] is True,
              "primary and secondary failures both retained")

    cases = (("exact_binary_and_decimal_codecs", exact_codecs),
        ("nearest_even_and_signed_interval_oracle", rounding_and_signed_intervals),
        ("query_and_complete_seven_observations", query_and_complete_observations),
        ("one_positive_7D_affine_trajectory", affine_trajectory),
        ("overwide_interval_no_commit", wide_interval_rejection),
        ("observed_asset_prefix_and_class_restore", observer_instrumentation),
        ("journal_start_zero_oracle", journal_start_failure),
        ("primary_oracle_secondary_journal", primary_and_secondary_failure))
    for name, function in cases:
        row = {"name": name, "attempted": True, "completed": False, "passed": False}
        result["cases"].append(row); result["attempted"] += 1
        t, c = time.perf_counter(), time.process_time()
        try:
            function(); row.update(completed=True, passed=True); result["passed"] += 1
        except BaseException as error:
            row.update(error_type=type(error).__name__, error=str(error))
        finally:
            row.update(wall_seconds=time.perf_counter()-t, cpu_seconds=time.process_time()-c)
    result["real_numeric_library_imported"] = "mpmath" in sys.modules
    check(not result["real_numeric_library_imported"], "stub qualification imported mpmath")
    return result

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--source-freeze-sha256", required=True)
    args = parser.parse_args()
    start, cpu = time.perf_counter(), time.process_time()
    result = run_cases()
    result["source_freeze_sha256"] = args.source_freeze_sha256
    result["cost"] = {"wall_seconds": time.perf_counter()-start, "self_cpu_seconds": time.process_time()-cpu,
                      "self_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    result["resource_limits"] = {"affinity": sorted(__import__("os").sched_getaffinity(0)),
        "address_space": list(resource.getrlimit(resource.RLIMIT_AS)),
        "cpu_seconds": list(resource.getrlimit(resource.RLIMIT_CPU)),
        "file_bytes": list(resource.getrlimit(resource.RLIMIT_FSIZE))}
    io.write_json(args.out, "STUB_CONTROLS.json", result)
    print(io.canonical({"attempted": result["attempted"], "passed": result["passed"],
                       "stub_oracle_calls": result["stub_oracle_calls"],
                       "real_graph_calls": 0}).decode())
    return 0 if result["attempted"] == result["passed"] == 8 else 1

if __name__ == "__main__":
    raise SystemExit(main())

