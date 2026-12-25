"""Two finite artificial accounting cases; execution needs a separate root GO.

Public entry: run_gross_qualification(output_root, references).
The original 20-case suite is independent and unchanged. This file neither runs
it nor treats synthetic structural placeholders as real scientific terminals.
"""
import pathlib
import sys
from types import SimpleNamespace

import bindings
import runtime_measure
import shared_costs
import study_terminal
import unit_envelope
import qualification_gross_cases as fixture
from bindings import require, checked_path, put_json, decode, pinned, pin

PINS = {
    "bindings": "ce14baab3dcb30962123ee8001324ea17b4808ac9c7c66ce72f2a9beb62f5210",
    "runtime_measure": "c2e432b4a7b8b6405520854809018bef3cd855c357296190863a4835af7c50bf",
    "unit_envelope": "0db32eda7491d0ed0ac6e91fe690904bf9a2520d952572406d38d76bbba59b0e",
    "study_terminal": "f916216f1d02529b3d52e351c849219f868e48b46f637334c4419c86aabeeae7",
    "shared_costs": "4b569da0fdb8d9632d70f76b7e4ab11aff9f036aa256daf354ef015ec9e154fd",
    "ledger_schema": "a0b963d8def47bcc63c1f30f8797b0fec779787d262092d9e9c1b6552b72f5ed",
    "cost_ledger": "50a11e01b34483f9d042b75f184c4a72fd991d59e786dbc0aa99ddb17c962b9b",
}


def source_guard(references):
    modules = {
        "bindings": bindings, "runtime_measure": runtime_measure,
        "unit_envelope": unit_envelope, "study_terminal": study_terminal,
        "shared_costs": shared_costs,
        "ledger_schema": references["ledger_schema"], "cost_ledger": references["cost_ledger"],
    }
    result = {}
    for name, module in modules.items():
        actual = pin(pathlib.Path(module.__file__), 65536)
        require(actual["sha256"] == PINS[name], "exact loaded accounting source: " + name)
        result[name] = actual
    result["qualification_gross_cases"] = pin(pathlib.Path(fixture.__file__), 65536)
    result["qualification_gross_boundaries"] = pin(pathlib.Path(__file__), 65536)
    return result


def _value(path):
    return decode(pinned(pin(path), 4 * 1048576))


def _budget_case(root, references, sources):
    second = fixture.SECOND
    known_config = fixture.prior_fixture(root / "known-prior")
    prior = shared_costs.admitted(known_config, references)
    require(prior["active_ns"] == 112 * second, "literal two 56-second original intervals")
    for config_row, duration in zip(known_config["prior_shared_science_receipts"],
                                    (56 * second, 56 * second)):
        original = decode(pinned(config_row))
        require(original["finished_ns"] - original["started_ns"] == duration,
                "independent literal prior endpoints")
    controls = []
    for gross, expected_within, expected_remaining in (
            (1197 * second, True, second), (1198 * second, True, 0),
            (1199 * second, False, 0)):
        actual = unit_envelope.allocated_budget(gross, prior["active_ns"])
        require(actual["within"] is expected_within
                and actual["remaining_ns_after_known_shared"] == expected_remaining
                and actual["integer_budget_lhs"] == 56 * gross + 112 * second
                and actual["integer_budget_rhs"] == 56 * 1200 * second,
                "literal integer budget controls, no division rounded down")
        controls.append(actual)
    invalid_duration = fixture.reject_unchanged(
        root, lambda: unit_envelope.allocated_budget(1199 * second, None),
        "known nonnegative original gross and shared durations")
    unknown_config = fixture.prior_fixture(root / "unknown-prior", unknown=True)
    unknown = fixture.reject_unchanged(
        root, lambda: shared_costs.admitted(unknown_config, references),
        "known original shared terminal")
    require(_value(root / "unknown-prior" / "ORIGINAL_prepare_data.json")["status"] == "UNKNOWN",
            "the rejected original unknown receipt was not rewritten")

    admission = root / "admission-negative"
    admission.mkdir()
    unit_root = admission / "unit"
    unit_root.mkdir()
    observer = fixture.SyntheticMeasure(admission, [fixture.observation(0), fixture.observation(0)])
    with fixture.synthetic_environment(observer):
        book = unit_envelope.EnvelopeBook(admission)
        book.bind_prior(prior)
        book.used[fixture.UNITS[0]] = 1199 * second
        refused = fixture.reject_unchanged(
            admission,
            lambda: book.begin(bindings.ARMS[0], bindings.SEEDS[0], unit_root, "blocked"),
            "no new work after any known whole-unit allocated budget violation")
        require(book.active is None and list(unit_root.iterdir()) == [],
                "no admitted BEGIN or scientific output after the known allocated violation")
    require(observer.cursor == 2, "only declared admission observations")
    admission_observations = observer.retain(admission)

    terminal_root = root / "final-budget-negative"
    terminal_root.mkdir()
    context = put_json(terminal_root / "ARTIFICIAL_CONTEXT.json", {
        "schema": "qualification.synthetic-structural-context.v1",
        "is_actual_execution_go": False, "is_actual_chain_result": False,
        "literal_gross_ns": {u: (1199 * second if i == 0 else 0)
                             for i, u in enumerate(fixture.UNITS)},
        "gross_values_are_fixture_inputs_not_measured_scientific_work": True,
        "two_real_learning_generations_established": False,
    }, 65536)
    records = prior["records"] + fixture.zero_model_unit_records(terminal_root / "artificial-units")
    observed = fixture.SyntheticMeasure(terminal_root, [
        fixture.observation(0), fixture.observation(0),
        fixture.observation(1), fixture.observation(2),
    ])
    with fixture.synthetic_environment(observed):
        book = unit_envelope.EnvelopeBook(terminal_root)
        book.bind_prior(prior)
        book.used = {u: (1199 * second if i == 0 else 0)
                     for i, u in enumerate(fixture.UNITS)}
        code = study_terminal.retain(
            terminal_root, book=book, records=records, chain=fixture.StructuralPlaceholder(),
            modules=references, error=None, config_pin=context, go_pin=context,
            source_manifest=sources)
    science = _value(terminal_root / "SCIENTIFIC_RESULT.json")
    terminal = _value(terminal_root / "CONTROLLER_TERMINAL.json")
    gross = _value(terminal_root / "GROSS_AND_SHARED_COST.json")
    row = gross["all_unit_budgets"][fixture.UNITS[0]]
    require(science["status"] == "RECORDED_PENDING_GROSS_BUDGET_AND_OUTER_TERMINAL",
            "synthetic preconditions reached the real final allocated-budget gate")
    require(code == 1 and terminal["status"] == "RETURNED_INCOMPLETE"
            and terminal["gross_plus_shared_science_budget_within"] is False,
            "1199 + 112/56 returns INCOMPLETE, never COMPLETE or exit zero")
    require(gross["total_shared_science_ns"] == 112 * second
            and len(gross["all_unit_budgets"]) == 56
            and row["within"] is False
            and row["integer_budget_lhs"] == 56 * 1199 * second + 112 * second
            and row["integer_budget_rhs"] == 56 * 1200 * second,
            "actual retained final budget binds the original shared costs and fixed denominator")
    require(row["integer_budget_lhs"] > row["integer_budget_rhs"],
            "independent literal 1201-second effective cost exceeds the 1200-second cap")
    require(science["structural_report"]["is_actual_chain_result"] is False
            and observed.cursor == 4, "no structural fixture promoted as a real study")
    return {
        "controls": controls, "unknown_duration": invalid_duration, "unknown_prior": unknown,
        "unknown_prior_projection": unknown_config["prior_shared_cost_projection"],
        "admission_refusal": refused, "admission_observations": admission_observations,
        "terminal_observations": observed.retain(terminal_root),
        "actual_terminal": pin(terminal_root / "CONTROLLER_TERMINAL.json"),
        "actual_gross_record": pin(terminal_root / "GROSS_AND_SHARED_COST.json"),
        "actual_scientific_record": pin(terminal_root / "SCIENTIFIC_RESULT.json"),
        "structural_placeholder_is_artificial": True, "original_prior": known_config,
    }


def _failed_prefix(root, prior):
    root.mkdir()
    unit_root = root / "unit"
    unit_root.mkdir()
    s = fixture.SECOND
    observer = fixture.SyntheticMeasure(root, [fixture.observation(0), fixture.observation(2 * s),
        fixture.observation(7 * s), fixture.observation(11 * s)])
    with fixture.synthetic_environment(observer):
        book = unit_envelope.EnvelopeBook(root)
        book.bind_prior(prior)
        envelope = book.begin(bindings.ARMS[0], bindings.SEEDS[0], unit_root, "known-prefix")
        failure = book.fail_active("ARTIFICIAL_FAILURE_NO_MODEL_WAS_DISPATCHED")
        gross = book.finish_shared("artificial_post_failure_retention")
    begin = decode(pinned(envelope["begin"]))
    saved_failure = _value(envelope["root"] / "FAILURE.json")
    start = begin["original_before"]["clock"]["monotonic_ns"]
    stop = saved_failure["actual_after"]["clock"]["monotonic_ns"]
    intervals = [(r["before"]["clock"]["monotonic_ns"], r["after"]["clock"]["monotonic_ns"])
                 for r in gross["shared_measurement_intervals"]]
    require((start, stop) == (fixture.BASE + 2 * s, fixture.BASE + 7 * s)
            and intervals == [(fixture.BASE, fixture.BASE + 2 * s),
                              (fixture.BASE + 7 * s, fixture.BASE + 11 * s)],
            "literal disjoint original failed-unit and shared intervals")
    require(sum(b - a for a, b in intervals) + stop - start == 11 * s
            and all(b <= start or a >= stop for a, b in intervals),
            "each observed nanosecond appears once, with no failed work assigned shared zero calls")
    require(book.used[fixture.UNITS[0]] == stop - start == 5 * s
            and failure == saved_failure and saved_failure["status"] == "UNKNOWN"
            and saved_failure["gross_active_ns_known_lower_bound"] == 5 * s,
            "original failed prefix charged to pure unit gross, not plus its prepaid shared charge")
    require(gross["total_shared_science_ns"] == prior["active_ns"] + 6 * s
            and observer.cursor == 4, "exact retained shared total and observation count")
    return {"original_begin": envelope["begin"], "original_failure": pin(envelope["root"] / "FAILURE.json"),
            "failed_interval": [start, stop], "shared_intervals": intervals,
            "unit_gross_ns": book.used[fixture.UNITS[0]], "gross": gross,
            "observations": observer.retain(root)}


def _sticky(root, prior, mode):
    root.mkdir()
    unit_root = root / "unit"
    unit_root.mkdir()
    s = fixture.SECOND
    sequence = [fixture.observation(0), fixture.observation(2 * s),
                fixture.observation(7 * s, False)]
    if mode == "close":
        sequence.append(fixture.observation(8 * s, True))
    sequence.append(fixture.observation(11 * s, True))
    observer = fixture.SyntheticMeasure(root, sequence)
    with fixture.synthetic_environment(observer):
        book = unit_envelope.EnvelopeBook(root)
        book.bind_prior(prior)
        envelope = book.begin(bindings.ARMS[0], bindings.SEEDS[0], unit_root, mode)
        if mode == "close":
            session = SimpleNamespace(identity=fixture.UNITS[0], inflight=None,
                                      root=unit_root, records=[], stopped=False)
            try:
                book.close(session, mode, lambda: put_json(unit_root / "ARTIFICIAL_RETENTION.json", {
                    "Reader_HIA_optimizer_calls": 0, "is_actual_science": False}))
            except ValueError as error:
                require("unknown or over-budget original unit cannot be replaced" in str(error),
                        "real close rejected its original UNKNOWN result")
            else:
                raise RuntimeError("close promoted first-nonquiescent/later-quiescent result")
            raw = pin(envelope["root"] / "END.json")
            original = decode(pinned(raw))
            require(original["status"] == "UNKNOWN"
                    and original["after_science_and_retention"]["quiescent"] is False
                    and book.events[-1]["actual_after_end_write"]["quiescent"] is True
                    and book.events[-1]["status"] == "UNKNOWN"
                    and session.stopped is True,
                    "real END and final event preserve both original samples and UNKNOWN")
            expected_used, consumed = 6 * s, 4
        else:
            book.fail_active("ARTIFICIAL_UNRESOLVED_CHILD_NO_MODEL_WAS_DISPATCHED")
            raw = pin(envelope["root"] / "FAILURE.json")
            original = decode(pinned(raw))
            require(original["status"] == "UNKNOWN" and original["actual_after"]["quiescent"] is False,
                    "the actual retained failure has the original nonquiescent sample")
            expected_used, consumed = 5 * s, 3
        require(book.active is None and book.unresolved_owner_tail is True
                and book.used[fixture.UNITS[0]] == expected_used,
                "sticky UNKNOWN remains after the actual failed envelope is closed")
        old_shared = list(book.shared)
        close_refusal = fixture.reject_unchanged(
            root, lambda: book.finish_shared("must-not-relabel-unknown-child"),
            "no unfinished scientific envelope or unresolved child tail")
        admission_refusal = fixture.reject_unchanged(
            root, lambda: book.begin(bindings.ARMS[0], bindings.SEEDS[0], unit_root, "forbidden"),
            "one active unit and no unresolved original child tail")
        require(book.shared == old_shared and observer.cursor == consumed
                and len(observer.sequence) - observer.cursor == 1,
                "later quiescence was not consulted to clear UNKNOWN or mint a shared zero-call interval")
        event = book.events[-1]
    return {"mode": mode, "original_begin": envelope["begin"], "original_unknown": raw,
            "retained_event": event, "known_gross_prefix_ns": expected_used,
            "finish_shared_refusal": close_refusal, "new_admission_refusal": admission_refusal,
            "sticky_unknown": True, "observations": observer.retain(root)}


def _failure_case(root, references, sources):
    del sources
    prior = shared_costs.admitted(fixture.prior_fixture(root / "known-prior"), references)
    return {"failed_prefix": _failed_prefix(root / "quiescent-failure", prior),
            "first_nonquiescent_then_quiescent": _sticky(root / "close-sticky", prior, "close"),
            "failed_child_cannot_later_be_shared": _sticky(root / "failure-sticky", prior, "fail")}


def run_gross_qualification(output_root, references):
    """Run the fixed two accounting cases once, with no numerical dispatch."""
    require(sys.flags.optimize == 0 and __debug__, "Python optimization disabled")
    root = checked_path(output_root)
    require(not root.exists() and root.parent.is_dir(), "new private qualification output directory")
    root.mkdir()
    begin = put_json(root / "BEGIN.json", {
        "schema": "hepta.learn.har.a4-gross-qualification-begin.v1",
        "status": "STARTED_NOT_TERMINAL", "specification": fixture.SPEC,
        "case_plan": [{"id": name, "purpose": purpose} for name, purpose in fixture.CASE_PLAN],
    })
    results = []
    try:
        require(len(fixture.CASE_PLAN) == fixture.SPEC["case_count"] == 2,
                "only the two authorized accounting counterexamples")
        before = source_guard(references)
        source_pin = put_json(root / "SOURCE_INPUTS.json", before)
        for (name, purpose), function in zip(fixture.CASE_PLAN, (_budget_case, _failure_case)):
            directory = root / name
            directory.mkdir()
            put_json(directory / "BEGIN.json", {
                "case": name, "purpose": purpose, "status": "STARTED_NOT_TERMINAL",
                "source_kind": fixture.SPEC["source_kind"],
            })
            try:
                actual = function(directory, references, source_pin)
            except Exception as error:
                failed = put_json(directory / "RESULT.json", {
                    "case": name, "status": "FAILED", "exception": type(error).__name__,
                    "message": str(error), "retained_artifacts": fixture.tree_snapshot(directory),
                    "automatic_retries": 0,
                }, 4 * 1048576)
                results.append({"case": name, "status": "FAILED", "result": failed})
                raise
            passed = put_json(directory / "RESULT.json", {
                "case": name, "status": "PASS", "observation": actual,
                "retained_artifacts": fixture.tree_snapshot(directory),
                "actual_Reader_HIA_optimizer_calls": 0, "official_data_reads": 0,
            }, 4 * 1048576)
            results.append({"case": name, "status": "PASS", "result": passed})
        after = source_guard(references)
        require(after == before and len(results) == 2
                and all(r["status"] == "PASS" for r in results),
                "whole fixed roster and loaded sources unchanged")
        return put_json(root / "RESULT.json", {
            "schema": "hepta.learn.har.a4-gross-qualification-result.v1", "status": "PASS",
            "begin": begin, "specification": fixture.SPEC, "cases": results,
            "planned": 2, "passed": 2, "failed": 0, "source_before": before, "source_after": after,
            "original_20_case_runs_performed_here": 0,
            "actual_Reader_HIA_optimizer_calls": 0, "official_data_reads": 0,
            "scientific_completion_or_real_runtime_authentication_established": False,
        }, 4 * 1048576)
    except Exception as error:
        put_json(root / "RESULT.json", {
            "schema": "hepta.learn.har.a4-gross-qualification-result.v1", "status": "FAILED",
            "begin": begin, "cases": results, "planned": 2,
            "completed_case_results": len(results), "exception": type(error).__name__,
            "message": str(error), "automatic_retries": 0,
            "actual_Reader_HIA_optimizer_calls": 0, "official_data_reads": 0,
        }, 4 * 1048576)
        raise
