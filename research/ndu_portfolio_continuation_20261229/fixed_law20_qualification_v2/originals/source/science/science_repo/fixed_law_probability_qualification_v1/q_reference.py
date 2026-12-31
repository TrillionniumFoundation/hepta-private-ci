"""Load the independent oracle only after the complete candidate seal."""
import importlib.util
from pathlib import Path
import sys
from time import monotonic_ns
from .actions_io import error_record
from .q_admission import REFERENCE_NAME, origins
from .q_bounds import inspect_result
from .q_capture import decode, encode
from .q_contract import CASE_IDS, ANCHORS, MAX_POINTS, MAX_BACKUPS, MAX_REFERENCE_ROOTS
from .q_failure import Failure
from .q_points import require


def _call(store, clock, state, prefix, linked, operation):
    clock.check()
    store.write(prefix + "_ENTERED.json", dict(input_links=linked,
        ordinal=state["reference_attempts"], monotonic_ns=monotonic_ns()))
    failure, result = Failure(), None
    state["reference_attempts"] += 1
    try:
        result = operation()
        state["reference_returns"] += 1
    except BaseException as error:
        failure.remember("independent_reference", error)
    saved = failure.attempt("retain_reference", lambda: store.write(prefix + "_RETURNED.json",
        dict(returned=result is not None, original_return=encode(result),
             original_error=None if failure.primary is None else error_record(failure.primary, failure.tb),
             partial_reference_work=None if result is None else result["work"],
             observed_ns=monotonic_ns())))
    failure.attempt("post_reference_deadline", clock.check)
    failure.raise_first()
    return result, saved


def run(store, clock, state, bundle, source, seal_identity):
    seal = store.verify_seal(seal_identity)
    require(seal["candidate_count"] == 20 and seal["reference_imported"] is False,
            "REFERENCE_REQUIRES_COMPLETE_SEAL")
    require(REFERENCE_NAME not in sys.modules, "REFERENCE_ALREADY_IMPORTED")
    clock.check()
    state["reference_load_started"] = True
    spec = importlib.util.spec_from_file_location(REFERENCE_NAME,
        Path(bundle) / "parent_source/reference/independent_decimal.py")
    oracle = importlib.util.module_from_spec(spec)
    sys.modules[REFERENCE_NAME] = oracle
    spec.loader.exec_module(oracle)
    state["reference_import_completed"] = True
    origins(bundle, source, True)
    from .q_numeric import compare_point, compare_anchor
    total_points = total_backups = roots = h_calls = 0
    summaries = []
    def checkpoint():
        state["reference_checkpoints"] += 1
        clock.check()
    for name in CASE_IDS[:10]:
        clock.check()
        inp_name, ret_name = "cases/" + name + "/INPUT.json", "cases/" + name + "/RETURNED.json"
        case = decode(store.read(inp_name)["case"])
        raw = store.read(ret_name)
        require(raw["returned"], "POSITIVE_ORIGINAL_RETURN")
        result = decode(raw["original_return"])
        points, relations = inspect_result(case, result)
        # These checks use only sealed records, not new candidate evaluations.
        internal = sum(not hasattr(n, "context") for n in case.problem.nodes)
        original_delta = store.read("cases/" + name + "/CHECK.json")["library_delta"]
        require(original_delta["elementary.inverse_calls"] == internal * len(points),
                "ACTUAL_BACKUP_COUNT")
        total_points += len(points)
        total_backups += internal * len(points)
        require(total_points <= MAX_POINTS and total_backups <= MAX_BACKUPS,
                "REFERENCE_PLAN_CAP")
        for index, point in enumerate(points):
            prefix = "reference/" + name + "/point_%02d" % index
            linked = dict(candidate_input=store.identity(inp_name),
                candidate_return=store.identity(ret_name), point_index=index, candidate_seal=seal_identity)
            reference, reference_pin = _call(store, clock, state, prefix, linked,
                lambda p=point: oracle.evaluate(case.problem, p["mask"], p["weights"], checkpoint))
            state["point_reference_returns"] += 1
            roots += reference["work"]["roots"]
            h_calls += reference["work"]["h_evaluations"]
            check = compare_point(point, reference, case.problem, checkpoint)
            store.write(prefix + "_CHECK.json", dict(candidate_relations=relations,
                input_links=linked, reference=reference_pin, **check))
        if name in ANCHORS:
            prefix = "anchors/" + name
            linked = dict(candidate_input=store.identity(inp_name),
                          candidate_return=store.identity(ret_name), candidate_seal=seal_identity)
            reference, reference_pin = _call(store, clock, state, prefix, linked,
                lambda: oracle.analytic_optimum(name, checkpoint))
            state["anchor_returns"] += 1
            roots += reference["work"]["roots"]
            h_calls += reference["work"]["h_evaluations"]
            check = compare_anchor(case, result, reference, checkpoint)
            store.write(prefix + "_CHECK.json", dict(input_links=linked,
                reference=reference_pin, **check))
        summaries.append(dict(name=name, **relations))
    require(state["point_reference_returns"] == total_points and state["anchor_returns"] == 5
        and state["reference_attempts"] == state["reference_returns"] == total_points + 5,
        "EXACT_REFERENCE_CALL_COUNTS")
    require(roots == total_backups + 5 <= MAX_REFERENCE_ROOTS and h_calls == roots * 280 <= 7560,
            "REFERENCE_ROOT_AND_H_BOUNDS")
    store.verify_seal(seal_identity)
    result = dict(completed_candidate_points=total_points, mathematical_backups=total_backups,
        reference_calls=state["reference_returns"], point_calls=total_points,
        analytic_calls=5, reference_roots=roots, reference_h_evaluations=h_calls,
        finite_differences=0, decimal_tolerance="1e-65", outward_roundoff_proof=False,
        planned_max_points=20, planned_max_backups=22, planned_max_roots=27,
        cases=summaries)
    store.write("REFERENCE_TOTALS.json", result)
    return result
