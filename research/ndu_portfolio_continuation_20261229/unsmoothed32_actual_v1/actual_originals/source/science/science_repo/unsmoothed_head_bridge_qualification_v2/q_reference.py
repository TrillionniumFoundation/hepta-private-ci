"""Post-seal readers, eight exact row references and two independent Decimal points."""
from pathlib import Path
from time import monotonic_ns
from .actions_io import error_record
from .q_admission import REFERENCE_NAMES, origins
from .q_capture import encode
from .q_contract import ROW_IDS, POINT_IDS, BATCH_IDS
from .q_failure import Failure
from .q_modules import load_exact
from .q_points import require


def _call(store, clock, state, name, linked, operation, external_work=None):
    prefix = "reference/" + name + "/"
    clock.check()
    state["current_reference"] = name
    store.write(prefix + "ENTERED.json", dict(input_links=linked,
        ordinal=state["reference_attempts"], observed_ns=monotonic_ns()))
    failure, result, caught, returned = Failure(), None, None, False
    state["reference_attempts"] += 1
    try:
        result = operation()
        returned = True
        state["reference_returns"] += 1
    except BaseException as error:
        caught = error
        failure.remember("independent_reference", error)
    actual_work = external_work
    if actual_work is None:
        actual_work = result["work"] if returned else getattr(caught, "reference_work", None)
    state["current_reference_work"] = actual_work
    saved = failure.attempt("retain_reference", lambda: store.write(prefix + "RETURNED.json",
        dict(input_links=linked, returned=returned, original_return=encode(result),
            original_work=encode(actual_work),
            original_error=None if caught is None else error_record(caught, failure.tb),
            original_partial=encode(getattr(caught, "reference_partial", None)),
            failure=failure.record(), observed_ns=monotonic_ns())))
    failure.attempt("post_reference_clock", clock.check)
    if failure.primary is not None:
        def preserve():
            state["reference_observation_failure"] = dict(
                name=name, record=None, record_unavailable=True)
            state["reference_observation_failure"].update(record=failure.record(), record_unavailable=False)
            return store.write(prefix + "OBSERVATION_FAILURE.json", state["reference_observation_failure"])
        failure.attempt("reference_failure_state", preserve)
    failure.raise_first()
    return result, actual_work, saved


def run(store, clock, state, bundle, source, seal_identity):
    seal = store.verify_seal(seal_identity)
    require(seal["candidate_count"] == 32 and len(seal["files"]) == 135
        and seal["reference_imported"] is False, "ALL32_ORIGINALS_BEFORE_REFERENCE")
    from .q_checks import read_all
    from .q_rows import match_reference, anchors
    from .q_solver import inspect
    from .q_numeric import compare_point
    records, cumulative = read_all(store, clock)
    state["reference_load_started"] = True
    root = Path(bundle) / "parent_source" / "reference"
    row_oracle = load_exact(REFERENCE_NAMES[0], root / "exact_row_reference_v1.py")
    point_oracle = load_exact(REFERENCE_NAMES[1], root / "independent_decimal.py")
    state["reference_import_completed"] = True
    store.write("IMPORTS_REFERENCE.json", origins(bundle, source, True))
    row_results, row_total, point_total = {}, {}, {}
    row_checks = []
    def row_checkpoint():
        state["row_reference_checkpoints"] += 1
        clock.check()
    def point_checkpoint():
        state["point_reference_checkpoints"] += 1
        clock.check()
    def links(name):
        return dict(candidate_seal=seal_identity,
            input=store.identity("cases/" + name + "/INPUT.json"),
            result=store.identity("cases/" + name + "/RETURNED.json"),
            work=store.identity("cases/" + name + "/WORK.json"))
    for name in ROW_IDS[:8]:
        clock.check()
        item, reference_work = records[name], {}
        reference, work, pin = _call(store, clock, state, name, links(name),
            lambda: row_oracle.rebuild(item["case"].words, work=reference_work,
                                      checkpoint=row_checkpoint), reference_work)
        state["row_reference_returns"] += 1
        record = item["work"]["completed_rows"][0]
        checked = match_reference(record, reference)
        anchors(name, record)
        for key in ("decodes", "normalization_terms", "divisions", "sorted_rows", "increments"):
            row_total[key] = row_total.get(key, 0) + work[key]
        require(work["entered"] == 1 and work["completed"] is True, "EXACT_ROW_REFERENCE_COMPLETE")
        row_results[name] = reference
        row_checks.append(dict(name=name, labels=len(reference["counts"]), passed=True))
        store.write("reference/" + name + "/CHECK.json", dict(
            input_links=links(name), reference=pin, **checked))
    checked_batch_rows = 0
    for name in BATCH_IDS:
        for index, record in enumerate(records[name]["work"]["completed_rows"]):
            clock.check()
            require(record["source_binary64_words"] == records[name]["case"].rows[index],
                    "BATCH_ROW_INPUT_AXIS")
            match_reference(record, row_results[ROW_IDS[0]])
            checked_batch_rows += 1
    partial = records["R15_final_checkpoint"]["work"]["active_row"]
    require(partial["counts_partial"] == row_results["P07_three_labels"]["counts"],
            "FINAL_CALLBACK_PARTIAL_VS_INDEPENDENT_REFERENCE")
    require(checked_batch_rows == 68 and row_total["decodes"] == 1540
        and row_total["normalization_terms"] == 1540 and row_total["divisions"] == 1540
        and row_total["sorted_rows"] == 8 and row_total["increments"] <= 1532
        and state["row_reference_checkpoints"] == 4636, "EXACT_ROW_REFERENCE_LEDGER")
    store.write("ROW_RELATIONS.json", dict(passed=True, seal=seal_identity,
        fixed_row_checks=row_checks, completed_batch_rows_checked=checked_batch_rows,
        independent_reference_reused_only_when_source_words_equal=True,
        partial_R15_counts_checked=True, extra_reference_calls=0))
    point_summaries = []
    for name in POINT_IDS[:2]:
        clock.check()
        item = records[name]
        point = inspect(item["case"], item["value"])
        reference, work, pin = _call(store, clock, state, name, links(name),
            lambda: point_oracle.evaluate(item["case"].problem, 3, item["case"].weights,
                                          point_checkpoint))
        state["point_reference_returns"] += 1
        checked = compare_point(point, reference, item["case"].problem, clock.check)
        for key, value in work.items():
            point_total[key] = point_total.get(key, 0) + value
        store.write("reference/" + name + "/CHECK.json", dict(
            input_links=links(name), reference=pin, **checked))
        point_summaries.append(dict(name=name, values=len(point["values"]),
                                   gradient_coordinates=sum(map(len, point["node_gradients"]))))
    expected = dict(root_attempts=1, roots=1, h_evaluations=280, leaf_nodes=3,
        leaf_terms=6, leaf_log_attempts=6, leaf_logs=6, mixture_products=12,
        mean_terms=2, variance_pairs=4, directional_mean_terms=4, directional_variance_pairs=8)
    require(point_total == expected and state["point_reference_checkpoints"] == 304,
            "EXACT_POINT_REFERENCE_LEDGER")
    require(state["reference_attempts"] == state["reference_returns"] == 10
        and state["row_reference_returns"] == 8 and state["point_reference_returns"] == 2,
        "EXACT_REFERENCE_COUNTS")
    clock.check()
    store.verify_seal(seal_identity)
    state["current_reference"] = state["current_reference_work"] = None
    result = dict(reference_calls=10, row_calls=8, point_calls=2, row_work=row_total,
        point_work=point_total, point_summary=point_summaries, candidate_work=cumulative,
        batch_rows_checked=68, source_word_reference_authentication=False,
        decimal_tolerance="1e-40", outward_roundoff_proof=False,
        finite_difference_calls=0, natural_calibration_error=None)
    store.write("REFERENCE_TOTALS.json", result)
    return result
