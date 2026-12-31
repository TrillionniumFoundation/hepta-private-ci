"""Six incremental cache/schedule groups; no old suite, numeric library or real graph."""
import argparse
import copy
from fractions import Fraction as F
from pathlib import Path
import resource
import sys
import time

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import exact_async_core as core
import hcsn_io as io
from whole_observation_cache import WholeObservationCache, Rejected

def check(ok, message):
    if not ok:
        raise AssertionError(message)

def zero():
    return (F(0),) * 7

def identity(profile=None):
    profile = profile or {"synthetic_context": "coalesced-controls"}
    return {"context": core.digest(profile), "profile": profile,
        "graph": {"synthetic_source_sha256": "a"*64},
        "arithmetic": {"synthetic_source_sha256": "b"*64}, "precision": {"iv_dps": 80}}

def point(j):
    return (F(j, 1 << 48),) + (F(0),) * 6

def values():
    return [[F(j, 20), F(j, 20)] for j in range(7)]

def reference_round(value):
    scaled = value * (1 << 48)
    integer = scaled.numerator // scaled.denominator
    difference = scaled - integer
    if difference > F(1, 2) or (difference == F(1, 2) and integer % 2):
        integer += 1
    return F(integer, 1 << 48)

def run_cases():
    result = {"schema": "hepta.hcsn.coalesced.controls.v2", "attempted": 0, "passed": 0,
        "cases": [], "cache_instances": [], "core_runs": [], "stub_oracle_calls": 0,
        "core_run_attempts": 0, "old_suite_runs": 0, "real_graph_imports": 0,
        "real_graph_calls": 0, "Hessian_calls": 0, "old_target_solver_calls": 0,
        "TRUTHS_files_read": 0, "actual_runs": 0, "cloud_runs": 0}

    def make(label, oracle):
        trace = {}
        result["cache_instances"].append({"label": label, "trace": trace})
        def counted(x, purpose):
            result["stub_oracle_calls"] += 1
            return oracle(x, purpose)
        return WholeObservationCache(counted, trace), trace

    def expect(function, kind, message):
        try:
            function()
        except BaseException as error:
            check(isinstance(error, kind) and str(error) == message, "exact expected refusal: " + str(error))
        else:
            raise AssertionError("expected rejection not observed")

    def shared_input_and_immutable_payload():
        raw = values()
        cache, trace = make("same_point_new_purpose", lambda x, p: raw)
        first = cache.lookup(zero(), "first_request", identity())
        raw[0][0] = F(-100)
        raw[1] = [F(-100), F(100)]
        second = cache.lookup(zero(), "different_request_id", identity())
        check(first is second and type(second) is tuple and all(type(x) is tuple for x in second),
              "only immutable complete payload is reused")
        check(second[0] == (F(0), F(0)) and second[1] == (F(1, 20), F(1, 20)),
              "caller list mutation cannot alter accepted payload")
        c = trace["counts"]
        check(c["logical_attempted"] == c["logical_returned"] == 2 and c["hits"] == 1 and
              c["miss_evaluations_attempted"] == c["insertions_completed"] == 1,
              "same exact key computes once")
        check(trace["records"][0]["purpose"] != trace["records"][1]["purpose"] and
              trace["records"][1]["source_miss_index"] == 0, "fresh request metadata on a hit")

    def distinct_keys_never_reuse():
        cache, trace = make("separate_input_and_identity", lambda x, p: values())
        fixtures = [(zero(), identity()), (point(1), identity()),
                    (zero(), identity({"synthetic_context": "different"}))]
        for field in ("graph", "arithmetic", "precision"):
            changed = copy.deepcopy(identity())
            changed[field] = {"iv_dps": 81} if field == "precision" else {"synthetic_source_sha256": "c"*64}
            fixtures.append((zero(), changed))
        for j, (x, key) in enumerate(fixtures):
            cache.lookup(x, "request_" + str(j), key)
        check(trace["counts"]["hits"] == 0 and trace["retained_entries"] == 6 and
              trace["counts"]["miss_evaluations_attempted"] == 6, "exact identity/input keys remain separate")
        check(len({row["key_sha256"] for row in trace["records"]}) == 6, "six distinct tested key wires")

    def failed_miss_never_cached_or_retried():
        class OracleInterrupt(BaseException):
            pass
        cases = [
            ("incomplete", lambda x, p: values()[:6], ValueError, "complete seven interval payload"),
            ("reversed", lambda x, p: [[F(1), F(0)]] + values()[1:], ValueError, "ordered complete interval payload"),
            ("inexact_type", lambda x, p: [[0, F(0)]] + values()[1:], ValueError, "exact Fraction required")]
        def interrupted(x, p):
            raise OracleInterrupt("synthetic point interruption")
        cases.append(("primary_interruption", interrupted, OracleInterrupt, "synthetic point interruption"))
        for name, oracle, kind, message in cases:
            cache, trace = make(name, oracle)
            expect(lambda: cache.lookup(zero(), "first", identity()), kind, message)
            expect(lambda: cache.lookup(zero(), "forbidden_retry", identity()), Rejected,
                   "prior evaluated miss failed; no retry")
            c = trace["counts"]
            check(trace["retained_entries"] == 0 and c["insertions_completed"] == 0 and
                  c["miss_evaluations_attempted"] == c["misses_failed"] == 1 and
                  c["logical_returned"] == 0, "failed miss retains no entry and no second evaluation")

    def fixed_capacity_no_eviction():
        cache, trace = make("exact_capacity", lambda x, p: values())
        for j in range(28):
            cache.lookup(point(j), "fill_" + str(j), identity())
        old_bytes = trace["retained_wire_bytes"]
        expect(lambda: cache.lookup(point(28), "capacity_rejection", identity()), Rejected,
               "cache capacity; no eviction or evaluation")
        check(trace["retained_entries"] == 28 and trace["retained_wire_bytes"] == old_bytes and
              trace["evictions"] == 0 and trace["counts"]["miss_evaluations_attempted"] == 28,
              "capacity rejection occurs before evaluation and keeps old entries")
        cache.lookup(point(0), "still_present", identity())
        check(trace["counts"]["hits"] == 1 and trace["counts"]["miss_evaluations_attempted"] == 28,
              "first entry survives capacity refusal without eviction")

    def serial_single_producer_gate():
        box = {}
        def recursive(x, purpose):
            return box["cache"].lookup(x, "nested_request", identity())
        cache, trace = make("reentry_refused", recursive); box["cache"] = cache
        expect(lambda: cache.lookup(zero(), "outer_request", identity()), Rejected,
               "trusted serial cache forbids reentry or concurrent producers")
        expect(lambda: cache.lookup(zero(), "after_failed_outer", identity()), Rejected,
               "prior evaluated miss failed; no retry")
        check(trace["counts"]["miss_evaluations_attempted"] == 1 and trace["retained_entries"] == 0 and
              trace["counts"]["misses_failed"] == 1, "one producer attempt and no recursive fill")

    def one_coalesced_trajectory():
        point_calls = []
        def affine(x, purpose):
            point_calls.append({"input": x, "purpose": purpose})
            observations = tuple(F(4, 5)*x[j] + F(1, 20)*x[(j+1) % 7] for j in range(7))
            return tuple((value, value) for value in observations)
        cache, trace = make("one_coalesced_core", affine)
        trajectory = {}
        result["core_runs"].append(trajectory)
        matrix = tuple(tuple(F(int(i == j)) for j in range(7)) for i in range(7))
        reference_root = tuple(F(j-3, 10**7) for j in range(7))
        target = tuple(F(4, 5)*reference_root[j] + F(1, 20)*reference_root[(j+1) % 7]
                       for j in range(7))
        def logical(x, purpose):
            key = identity(trajectory["profile"])
            check(key["context"] == trajectory["context"], "full current core context")
            return cache.lookup(x, purpose, key)
        result["core_run_attempts"] += 1
        core.run(matrix, target, logical, {"mode": "only_new_coalesced_schedule_and_cache"}, trajectory)
        check(trajectory["status"] == "target_reached", "new coalesced stub reaches unchanged posterior gate")
        history = [zero()]
        for event in trajectory["events"]:
            k = event["event"]; source = 7*(k//7); owner = k % 7
            check(event["stamps"] == [source]*7 and k-source <= 6 and
                  event["input"] == history[source], "all seven inputs use same allowed old snapshot")
            expected = reference_round(F(1, 5)*history[source][owner] -
                                       F(1, 20)*history[source][(owner+1) % 7] + target[owner])
            updated = list(history[-1]); updated[owner] = expected; history.append(tuple(updated))
            check(event["stored"] == expected and trajectory["history"][k+1] == history[-1],
                  "independent synchronous-block scalar reference")
        check(all(len({e["owner"] for e in trajectory["events"][k:k+7]}) == 7
                  for k in range(len(trajectory["events"])-6)), "seven-owner fairness")
        for observation, record in zip(trajectory["observations"], trace["records"]):
            reply = io.parse_json(observation["reply_utf8"].encode())
            check(reply["observation_index"] == observation["index"] and
                  reply["context"] == trajectory["context"] and
                  reply["input_digest"] == record["input_digest"] == observation["input_digest"] and
                  len(reply["intervals"]) == 7 and record["purpose"] == observation["purpose"],
                  "every logical request keeps complete newly bound reply")
            check(point_calls[record["source_miss_index"]]["input"] == observation["input"],
                  "hit points to exact completed input")
        unique = {tuple(row["input"]) for row in trajectory["observations"]}
        calls = len(trajectory["observations"])
        check(calls == 1+len(trajectory["events"])+len(trajectory["diagnostics"]) <= 141 and
              trace["counts"]["logical_returned"] == calls and
              trace["counts"]["miss_evaluations_attempted"] == len(point_calls) == len(unique) <= 28 and
              trace["counts"]["hits"] == calls-len(point_calls), "actual prefix counts, not planned maxima")
        for diagnostic in trajectory["diagnostics"]:
            error = max(abs(a-b) for a, b in zip(diagnostic["state"], reference_root))
            check(error <= diagnostic["posterior_root_distance_upper"] and
                  error <= diagnostic["apriori_root_distance_upper"],
                  "independent affine root and unchanged 13-event bound")
        starts, diagnoses = set(range(0, 130, 7)), set(range(13, 131, 13))
        check(len(starts) == 19 and len(diagnoses) == 10 and starts & diagnoses == {91} and
              len(starts | diagnoses | {0}) == 28, "full-budget version-count theorem")
        result["full_budget_version_bound_only"] = 28
        result["coalesced_prefix"] = {"logical_requests": calls, "real_stub_point_calls": len(point_calls),
            "hits": trace["counts"]["hits"], "events": len(trajectory["events"])}

    cases = (
        ("shared_input_and_immutable_payload", shared_input_and_immutable_payload),
        ("distinct_exact_input_context_graph_arithmetic_precision", distinct_keys_never_reuse),
        ("failed_miss_no_cache_no_retry", failed_miss_never_cached_or_retried),
        ("capacity_28_no_eviction", fixed_capacity_no_eviction),
        ("serial_single_producer_gate", serial_single_producer_gate),
        ("one_coalesced_7D_trajectory_and_request_binding", one_coalesced_trajectory))
    for name, function in cases:
        row = {"name": name, "attempted": True, "completed": False, "passed": False}
        result["cases"].append(row); result["attempted"] += 1
        start, cpu = time.perf_counter(), time.process_time()
        try:
            function(); row.update(completed=True, passed=True); result["passed"] += 1
        except BaseException as error:
            row.update(error_type=type(error).__name__, error=str(error))
        finally:
            row.update(wall_seconds=time.perf_counter()-start, cpu_seconds=time.process_time()-cpu)
    result["cache_instances_created"] = len(result["cache_instances"])
    result["logical_cache_requests_attempted"] = sum(x["trace"]["counts"]["logical_attempted"]
                                                    for x in result["cache_instances"])
    result["real_numeric_library_imported"] = "mpmath" in sys.modules
    return result

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--source-freeze-sha256", required=True)
    args = parser.parse_args()
    start, cpu = time.perf_counter(), time.process_time()
    result = run_cases()
    result["source_freeze_sha256"] = args.source_freeze_sha256
    result["cost"] = {"cpu_seconds": time.process_time()-cpu, "wall_seconds": time.perf_counter()-start,
                      "self_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    io.write_json(args.out, "CACHE_CONTROLS.json", result)
    print(io.canonical({key: result[key] for key in ("attempted", "passed", "stub_oracle_calls",
                           "logical_cache_requests_attempted", "real_graph_calls")}).decode())
    return 0 if result["attempted"] == result["passed"] == 6 and not result["real_numeric_library_imported"] else 1

if __name__ == "__main__":
    raise SystemExit(main())

