"""Independent point/reference work starts only after all twenty sealed candidates."""
import importlib.util
from pathlib import Path
import sys
from time import monotonic_ns
from .actions_io import error_record
from .q_admission import REFERENCE_NAME, origins
from .q_bounds import inspect_result
from .q_capture import decode, encode
from .q_contract import CASE_IDS, MAX_POINTS, MAX_BACKUPS, MAX_REFERENCE_ROOTS
from .q_failure import Failure
from .q_points import require


def _call(store, clock, state, prefix, linked, operation):
    clock.check()
    state["current_reference"] = prefix
    store.write(prefix + "_ENTERED.json", dict(input_links=linked,
        ordinal=state["reference_attempts"], monotonic_ns=monotonic_ns()))
    failure, result, caught, returned = Failure(), None, None, False
    state["reference_attempts"] += 1
    try:
        result = operation()
        returned = True
        state["reference_returns"] += 1
    except BaseException as error:
        caught = error
        failure.remember("independent_reference", error)
    def retain():
        partial = result.get("work") if type(result) is dict else getattr(caught, "reference_work", None)
        return store.write(prefix + "_RETURNED.json", dict(
            returned=returned, original_return=encode(result),
            original_error=None if caught is None else error_record(caught, failure.tb),
            partial_reference_work=encode(partial),
            partial_reference_value=encode(getattr(caught, "reference_partial", None)),
            input_links=linked, observed_ns=monotonic_ns(), failure=failure.record()))
    saved = failure.attempt("retain_reference", retain)
    failure.attempt("post_reference_deadline", clock.check)
    if failure.primary is not None:
        def preserve_local():
            state["reference_observation_failure"] = dict(
                prefix=prefix, record=None, record_unavailable=True)
            state["reference_observation_failure"].update(
                record=failure.record(), record_unavailable=False)
        failure.attempt("reference_failure_state", preserve_local)
    failure.raise_first()
    return result, saved


def run(store, clock, state, bundle, source, seal_identity):
    seal = store.verify_seal(seal_identity)
    require(seal["candidate_count"] == 20 and seal["reference_imported"] is False
        and len(seal["files"]) == 84, "REFERENCE_REQUIRES_COMPLETE_SEAL")
    require(REFERENCE_NAME not in sys.modules, "REFERENCE_ALREADY_IMPORTED")
    clock.check()
    state["reference_load_started"] = True
    spec = importlib.util.spec_from_file_location(
        REFERENCE_NAME, Path(bundle) / "reference/independent_decimal.py")
    require(spec is not None and spec.loader is not None, "REFERENCE_SPEC")
    oracle = importlib.util.module_from_spec(spec)
    sys.modules[REFERENCE_NAME] = oracle
    spec.loader.exec_module(oracle)
    state["reference_import_completed"] = True
    origins(bundle, source, True)
    from .q_numeric import compare_point
    from .q_anchors import run as check_anchors
    total_points = total_backups = 0
    summaries, reference_pins, input_pins = [], [], []
    cases, point_rows, reference_rows, results, aggregate = {}, {}, {}, {}, {}
    state["reference_work_completed"] = aggregate
    def checkpoint():
        state["reference_checkpoints"] += 1
        clock.check()
    for name in CASE_IDS[:10]:
        clock.check()
        inp_name = "cases/" + name + "/INPUT.json"
        ret_name = "cases/" + name + "/RETURNED.json"
        case = decode(store.read(inp_name)["case"])
        raw = store.read(ret_name)
        require(raw["returned"], "POSITIVE_ORIGINAL_RETURN")
        result = decode(raw["original_return"])
        points, relations = inspect_result(case, result)
        internal = sum(not hasattr(n, "scenario_id") for n in case.problem.nodes)
        original_delta = store.read("cases/" + name + "/CHECK.json")["library_delta"]
        require(original_delta["elementary.inverse_calls"] == internal * len(points),
                "ACTUAL_BACKUP_COUNT")
        total_points += len(points)
        total_backups += internal * len(points)
        require(total_points <= MAX_POINTS and total_backups <= MAX_BACKUPS,
                "REFERENCE_PLAN_CAP")
        cases[name], point_rows[name], results[name] = case, points, result
        reference_rows[name] = []
        input_pins.append(store.identity(inp_name))
        for index, point in enumerate(points):
            prefix = "reference/" + name + "/point_%02d" % index
            linked = dict(candidate_input=store.identity(inp_name),
                candidate_return=store.identity(ret_name), point_index=index,
                candidate_seal=seal_identity)
            reference, reference_pin = _call(store, clock, state, prefix, linked,
                lambda p=point: oracle.evaluate(case.problem, p["mask"], p["weights"], checkpoint))
            state["point_reference_returns"] += 1
            check = compare_point(point, reference, case.problem, checkpoint)
            for key, value in reference["work"].items():
                aggregate[key] = aggregate.get(key, 0) + value
            reference_rows[name].append(reference)
            reference_pins.append(reference_pin)
            store.write(prefix + "_CHECK.json", dict(candidate_relations=relations,
                input_links=linked, reference=reference_pin, **check))
        summaries.append(dict(name=name, **relations))
    require(total_points == 11 and total_backups == 5
        and state["point_reference_returns"] == state["reference_attempts"]
        == state["reference_returns"] == 11, "EXACT_REFERENCE_CALL_COUNTS")
    expected = dict(root_attempts=5, roots=5, h_evaluations=1400, leaf_nodes=13,
        leaf_terms=29, leaf_log_attempts=28, leaf_logs=28, mixture_products=52,
        mean_terms=7, variance_pairs=11, directional_mean_terms=14,
        directional_variance_pairs=22)
    require(aggregate == expected and aggregate["roots"] <= MAX_REFERENCE_ROOTS,
            "EXACT_REFERENCE_WORK")
    clock.check()
    state["analytic_relation_calls"] += 1
    state["analytic_relation_returns"] = 0
    work = dict(log_attempts=0, logs=0, exp_attempts=0, exps=0,
                sqrt_attempts=0, sqrts=0, checks=0)
    state["analytic_relation_work"] = work
    anchors = check_anchors(cases, point_rows, reference_rows, results, checkpoint, work)
    state["analytic_relation_returns"] += 1
    anchor_pin = store.write("ANALYTIC_RELATIONS.json", dict(
        candidate_seal=seal_identity, candidate_inputs=input_pins,
        point_reference_returns=reference_pins, **anchors))
    clock.check()
    store.verify_seal(seal_identity)
    result = dict(completed_candidate_points=total_points, mathematical_backups=total_backups,
        reference_calls=state["reference_returns"], point_calls=total_points,
        analytic_relation_calls=state["analytic_relation_calls"],
        analytic_relation_returns=state["analytic_relation_returns"],
        analytic_relation=anchor_pin, analytic_work=dict(work),
        reference_roots=aggregate["roots"], reference_h_evaluations=aggregate["h_evaluations"],
        reference_work=dict(aggregate), finite_differences=0, decimal_tolerance="1e-65",
        outward_roundoff_proof=False, planned_points=11, planned_backups=5,
        planned_reference_roots=5, cases=summaries)
    store.write("REFERENCE_TOTALS.json", result)
    return result
