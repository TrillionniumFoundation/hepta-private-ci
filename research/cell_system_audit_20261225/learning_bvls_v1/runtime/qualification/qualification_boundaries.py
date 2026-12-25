"""Finite A4 intake qualification; run only after the separate root execution GO.

Public entry: run_boundary_qualification(output_root, references).
references must contain the frozen ledger_schema and cost_ledger modules.  The
reviewed intake source directory and this directory must already be on sys.path.
The existing outer_before_terminal case also invokes the actual settlement core
with artificial observations and checks hot/cold refusals before runtime I/O.
This is an artificial boundary suite, not A2 numerical or HAR scientific work.
"""
from dataclasses import replace
import pathlib
import bindings
import curator_inputs
import training_binding
import partial_projection
import cost_projection
import invocations
import schedule_bridge
import phase as phase_runtime
import phase_finalize
import session_runtime
import runtime_measure
import runtime_owner
from bindings import require, decode, pinned, pin, put, put_json, checked_path
from qualification_boundary_cases import (
    CASE_PLAN, SPEC, INTAKE_FILES, make_fixture, invocation_kwargs, admit,
    synthetic_originals, outer_observation,
)
SETTLEMENT_SOURCE_PINS = {
    "phase": "bd98958cc6f25e3be1cb6f5d92fe2929e92ad826fb2df7fd33911326502efca5",
    "phase_finalize": "9e90d27431d927640e588d7e15d6eacbb5d049bcede7bb63071c6f97ba274f0b",
    "session_runtime": "b91abdec80f28b4a99bd8b056c7a7e44009aa9be173cfe68b84de4fe80fffb11",
    "runtime_measure": "c2e432b4a7b8b6405520854809018bef3cd855c357296190863a4835af7c50bf",
    "runtime_owner": "37b197a22ba6f144278e8826fd4ee6f626bd7a64f38c300d71b45a2c21c81b58",
}
def _snapshot(root):
    root = pathlib.Path(root)
    result = []
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), "qualification output contains no symlink")
        if path.is_dir():
            result.append({"path": str(path.relative_to(root)), "kind": "directory"})
        else:
            record = pin(path)
            result.append({"path": str(path.relative_to(root)), "kind": "file",
                           "bytes": record["bytes"], "sha256": record["sha256"]})
    return result
def _expect_rejection(root, operation, expected_message):
    before = _snapshot(root)
    try:
        operation()
    except ValueError as error:
        require(expected_message in str(error), "rejection came from the intended boundary: " + str(error))
        result = {"exception": type(error).__name__, "message": str(error)}
    else:
        raise RuntimeError("expected ValueError was not raised: " + expected_message)
    require(_snapshot(root) == before, "rejected/read-only operation changed retained artifacts")
    return dict(result, retained_artifacts_unchanged=True)
def _source_guard(references):
    require(type(references) is dict and {"ledger_schema", "cost_ledger"} <= set(references),
            "the two actual frozen reference modules are supplied")
    modules = {
        "bindings": bindings, "curator_inputs": curator_inputs, "training_binding": training_binding,
        "partial_projection": partial_projection, "cost_projection": cost_projection,
        "invocations": invocations, "schedule_bridge": schedule_bridge,
        "ledger_schema": references["ledger_schema"], "cost_ledger": references["cost_ledger"],
        "phase": phase_runtime, "phase_finalize": phase_finalize,
        "session_runtime": session_runtime, "runtime_measure": runtime_measure,
        "runtime_owner": runtime_owner,
    }
    expected = {**INTAKE_FILES, **SETTLEMENT_SOURCE_PINS}
    result = {}
    for name, module in modules.items():
        record = pin(pathlib.Path(module.__file__), 65536)
        require(record["sha256"] == expected[name], "frozen loaded module source: " + name)
        result[name] = record
    return result
def _partial_counts(value):
    return {name: value[name] for name in
            ("lower", "upper", "exact", "head_decodes_lower", "verified_result", "errors")}
def _check_partial(value, *, lower, upper, exact, verified, error_message=None):
    require(value["lower"] == lower and value["upper"] == upper and value["exact"] == exact,
            "exact expected conservative count interval")
    require(value["verified_result"] is verified, "expected terminal-structure binding status")
    if error_message is None:
        require(value["errors"] == [], "positive original structure has no hidden errors")
    else:
        require(any(error_message in error for error in value["errors"]),
                "mixed artifact is identified at its intended boundary")
        require(value["result"] is None, "unbound result is not promoted as an original terminal")
def _project(case_root, input_pin, references, *, mutation=None, status="FAILED"):
    outer = outer_observation(case_root, input_pin, mutation=mutation, status=status)
    # Deliberately no invented verified object. This is partial/failed accounting;
    # a complete real A2 verifier is outside this suite.
    value = cost_projection.phase(input_pin, outer, references)
    audit = references["cost_ledger"].audit([value["cost_record"]])
    record = value["cost_record"]
    counts = record["counts"]["reader_calls"]
    bound = value["bound_partial_originals"]
    require(counts == {"reserved": 16, "lower": bound["lower"], "upper": bound["upper"],
                       "exact": bound["exact"]}, "cost projection preserves original interval")
    require(record["counts"]["native_calls"] == {"reserved": 0, "lower": 0, "upper": 0, "exact": 0},
            "fixture projection invents no native calls")
    require(record["counts"]["source_rows"] == 16 * bound["lower"]
            and record["counts"]["attention_pairs"] == 136 * bound["lower"],
            "declared logical lower counts follow the bound prefix")
    require(value["scientific_completion_or_adoption_authority"] is False
            and value["scalar_counts_are_lower_bounds_if_not_complete"] is True
            and audit["scientific_completion_established"] is False,
            "partial projections confer no completion or adoption authority")
    return {"projection": value, "unit_costs": audit["units"][record["unit"]],
            "fixed_cost_allocation_denominator": audit["shared_allocation_denominator"]}
def _blocked_replacement(case_root, fixture, kwargs, cost_record):
    generation = kwargs["training_batch"].role.generation
    later = fixture.batches[generation][1]
    attempt = dict(kwargs, training_batch=later, windows=list(later.windows),
                   ordinal=later.step, original_cost_records=[cost_record])
    return _expect_rejection(
        case_root, lambda: invocations.assemble(**attempt),
        "no replacement work after unknown original work",
    )


def _batch_view(batch):
    if batch is None:
        return None
    role = batch.role
    return {
        "generation": role.generation, "role": role.role,
        "curator_result": role.curator_result, "whole_role_file": role.role_file,
        "whole_role_order": [
            {"id": row.original["id"], "line_sha256": row.original_line_sha256}
            for row in role.windows
        ],
        "arm": batch.arm, "seed": batch.seed, "epoch": batch.epoch, "batch": batch.batch,
        "schedule": batch.schedule, "original_indices": list(batch.original_indices),
        "batch_order": [
            {"id": row.original["id"], "line_sha256": row.original_line_sha256}
            for row in batch.windows
        ],
    }


def _save_candidate(case_root, kwargs):
    return put_json(pathlib.Path(case_root) / "CANDIDATE_BINDING.json", {
        "generation_argument": kwargs["generation"], "stage": kwargs["stage"],
        "ordinal": kwargs["ordinal"], "training_batch": _batch_view(kwargs["training_batch"]),
        "input_window_order": [row.original["id"] for row in kwargs["windows"]],
        "is_artificial_qualification_input": True,
    })


def _positive(name, case_root, fixture, references):
    generation = 2 if name == "positive_g2_g2" else 1
    kwargs, admitted = admit(fixture, case_root, references, generation=generation)
    binding = decode(pinned(admitted["training_binding"], 65536))
    expected_role = "T1" if generation == 1 else "G2"
    require(binding["role"] == expected_role and binding["learning_generation"] == generation
            and binding["whole_role_file"] == fixture.roles[generation].role_file,
            "actual invocation retains the correct complete original training file")
    invocation = decode(pinned(admitted["input"], 1048576))
    require(all(set(row) == {"window_id", "source_sha256", "numeric_le_sha256", "values_q24"}
                for row in invocation["windows"]), "labels are absent from synthetic A2 input")
    require(binding["ordered_windows"] == [
        {key: row[key] for key in ("window_id", "source_sha256", "numeric_le_sha256")}
        for row in invocation["windows"]
    ], "original bound batch and actual admitted A2 order agree")
    pending = name == "positive_one_outstanding"
    synthetic_originals(fixture, admitted["input"], completed=1 if pending else 2, pending=pending)
    partial = partial_projection.observe(admitted["input"])
    _check_partial(partial, lower=1 if pending else 2, upper=2,
                   exact=None if pending else 2, verified=True)
    projected = _project(case_root, admitted["input"], references)
    rejection = None
    if pending:
        rejection = _blocked_replacement(case_root, fixture, kwargs, projected["projection"]["cost_record"])
        require(projected["unit_costs"]["unresolved_phases"] == [],
                "physical failed terminal is distinct from unknown numerical call count")
        require(projected["unit_costs"]["counts"]["reader_calls"]["exact"] is None,
                "unknown calls still block replacement after physical terminal")
    return {"admission": admitted, "partial": _partial_counts(partial),
            "retained_projection": projected, "replacement_rejection": rejection}


def _durable_outer_failure(case_root, input_pin, references):
    """Exercise real settlement with explicitly artificial observations, no runtime I/O."""
    invocation = decode(pinned(input_pin, 1048576))
    original_root = pathlib.Path(invocation["output_directory"])
    original_before = _snapshot(original_root)
    caller = invocation["clock"]["caller_monotonic_ns"]
    clock = {"kind": "CLOCK_MONOTONIC", "monotonic_ns": caller - 5,
             "unix_ns": 1_700_000_000_000_000_000,
             "boot_id": invocation["clock"]["boot_id"],
             "time_namespace": invocation["clock"]["time_namespace"]}
    owner = {
        "kind": "ARTIFICIAL_BOUNDARY_FIXTURE_NOT_RUNTIME_AUTHENTICATION",
        "controller_pid": 91002, "supervisor_pid": 91001,
        "allowed_owner_pids": [91001, 91002], "boot_id": clock["boot_id"],
        "cgroup": "/synthetic/a4-boundary-owned",
    }
    before = {
        "clock": clock, "clock_id": runtime_measure.identity(clock),
        "cgroup": owner["cgroup"], "pids": [91001, 91002], "controller_pid": 91002,
        "owner_binding": owner, "quiescent": True, "cpu_max": ["100000", "100000"],
        "memory_max_bytes": 2 * 1024**3, "cpu_usage_ns": 0, "cpu_resolution_ns": 1000,
        "cgroup_memory_peak_bytes": 4096, "retained_unit_output_bytes": 0,
        "physical_bytes_written": None, "rss_basis": "TREE_PEAK_UPPER_BOUND",
        "scope": "ARTIFICIAL OBSERVATION; no runtime_owner.configure or snapshot call",
    }
    after = dict(before, clock=dict(clock, monotonic_ns=caller + 500),
                 cpu_usage_ns=1000, retained_unit_output_bytes=1000)
    # Bypass only construction's actual runtime observation. The core below is
    # exactly the one production finish() calls; no verifier is fabricated.
    session = session_runtime.UnitSession.__new__(session_runtime.UnitSession)
    session.arm, session.seed = invocation["arm"], invocation["seed"]
    session.identity = invocation["unit_id"]
    session.root = pathlib.Path(invocation["unit_output_directory"])
    session.transport = pathlib.Path("/tmp/a4-boundary-no-transport")
    session.source_root = pathlib.Path(phase_finalize.__file__).parent.parent
    session.config_pin, session.go_pin, session.config = {}, {}, {}
    session.references, session.records = references, []
    session.last = before
    session.deadline_ns = invocation["clock"]["deadline_monotonic_ns"]
    session.stopped, session.inflight = False, invocation["invocation_id"]
    phase = phase_runtime.Phase.__new__(phase_runtime.Phase)
    phase.session, phase.phase_id = session, invocation["invocation_id"]
    phase.generation, phase.stage = invocation["learning_generation"], invocation["phase"]
    phase.before, phase.deadline_ns = before, session.deadline_ns
    phase.root = session.root / ("phase." + phase.phase_id)
    phase.root.mkdir()
    phase.counts = phase_runtime.counts(reader_cap=len(invocation["windows"]))
    phase.attempted, phase.failed = 0, False
    phase.intent = put_json(phase.root / "PHASE_BEGIN.json", {
        "schema": "hepta.learn.har.a4-phase-begin.v2", "unit": session.identity,
        "phase_id": phase.phase_id, "learning_generation": phase.generation, "stage": phase.stage,
        "actual_before": before, "original_resume_deadline_ns": phase.deadline_ns,
        "native_reserved": 0, "reader_reserved": 16, "automatic_retries": 0,
    }, 65536)
    phase.receipts = [phase.intent]
    intent_before = dict(phase.intent)
    try:
        phase_finalize._finish_observed(session, phase, "FAILED", after, input_pin=input_pin)
    except phase_runtime.WorkFailure as error:
        projection = error.projection
    else:
        raise RuntimeError("invalid outer interval did not stop the actual settlement core")
    record = projection["cost_record"]
    require(record["status"] == "UNKNOWN"
            and record["counts"]["reader_calls"] ==
            {"reserved": 16, "lower": 0, "upper": 16, "exact": None},
            "failed projection retains the whole original reservation as UNKNOWN")
    failure = decode(pinned(projection["projection_failure"], 4 * 1048576))
    require("outer interval contains the original A2 terminal" in failure["error"],
            "actual finish failed at intended terminal coverage, not an earlier identity boundary")
    require(failure["original_admission"] == intent_before
            and failure["original_reservations"] == {"native_reserved": 0, "reader_reserved": 16}
            and failure["zero_cost_inference"] is False,
            "original prepaid admission retained without a zero-work inference")
    cost_pin = pin(phase.root / "COST_PROJECTION.json", 8 * 1048576)
    require(decode(pinned(cost_pin, 8 * 1048576)) == projection
            and session.records == [record] and session.stopped
            and session.inflight is None and pin(phase.root / "PHASE_BEGIN.json") == intent_before,
            "same retained cost, stopped hot state and original intent after settlement")
    require(_snapshot(original_root) == original_before,
            "invalid outer projection cannot alter its original A2 prefix or terminal")
    hot = _expect_rejection(case_root, session.before,
                            "no replacement for original unfinished phase")

    def reopen(unit_root, records):
        return session_runtime.UnitSession(
            arm=session.arm, seed=session.seed, unit_root=unit_root,
            transport_root=session.transport, source_root=session.source_root,
            config_pin={}, go_pin={}, config={}, references=references, records=records, envelope={})

    # All three cold failures occur before UnitSession obtains any real snapshot.
    cold_omitted = _expect_rejection(
        case_root, lambda: reopen(session.root, []),
        "every prior original admission has its same retained cost record")
    cold_unknown = _expect_rejection(
        case_root, lambda: reopen(session.root, [record]),
        "no resumed session after unknown original work")
    # A separate artificial pre-cost-stop fixture; never delete or alter the
    # already retained original intent or projection above.
    unclosed_root = pathlib.Path(case_root) / "unclosed-unit"
    unclosed_root.mkdir()
    unclosed_phase = unclosed_root / ("phase." + phase.phase_id)
    unclosed_phase.mkdir()
    unclosed_intent = put(unclosed_phase / "PHASE_BEGIN.json", pinned(intent_before, 65536), 65536)
    missing_before = _snapshot(case_root)
    try:
        reopen(unclosed_root, [])
    except FileNotFoundError as error:
        require("COST_PROJECTION.json" in str(error),
                "cold admission fails on missing original cost, not another file")
        cold_missing = {"exception": type(error).__name__, "message": str(error)}
    else:
        raise RuntimeError("cold admission silently skipped a prepaid phase without its cost")
    require(_snapshot(case_root) == missing_before,
            "missing-cost cold rejection changed original artifacts")
    cold_missing["retained_artifacts_unchanged"] = True
    return {
        "fixture_kind": "ARTIFICIAL_PHASE_AND_OWNER_OBSERVATIONS_NOT_RUNTIME_AUTHENTICATION",
        "actual_settlement_entry": "phase_finalize._finish_observed",
        "same_core_called_by_production_finish": True,
        "original_admission": intent_before, "retained_cost": cost_pin,
        "projection_failure": projection["projection_failure"], "cost_record": record,
        "hot_refusal": hot, "cold_omitted_record_refusal": cold_omitted,
        "cold_unknown_record_refusal": cold_unknown, "cold_missing_record_refusal": cold_missing,
        "separate_unclosed_intent": unclosed_intent, "original_A2_fragments_unchanged": True,
        "new_case_count": 0, "actual_runtime_observations": 0,
        "actual_process_Reader_HIA_optimizer_calls": 0,
    }


def _clock_case(name, case_root, fixture, references):
    _, admitted = admit(fixture, case_root, references)
    synthetic_originals(fixture, admitted["input"])
    invocation = decode(pinned(admitted["input"], 1048576))
    caller = invocation["clock"]["caller_monotonic_ns"]
    mutation = {
        "foreign_clock_kind": {"clock_kind": "CLOCK_BOOTTIME"},
        "foreign_boot": {"boot_id": "00000000-0000-0000-0000-000000000099"},
        "foreign_namespace": {"time_namespace": "time:[4026533999]"},
        "foreign_clock_id": {"clock_id": "CLOCK_MONOTONIC|unrelated|unrelated"},
        "outer_before_terminal": {"finished_ns": caller + 500, "observed_through_ns": caller + 500},
    }[name]
    outer = outer_observation(case_root, admitted["input"], mutation=mutation)
    expected = ("outer interval contains the original A2 terminal"
                if name == "outer_before_terminal" else "same actual monotonic clock/boot/namespace")
    rejection = _expect_rejection(
        case_root, lambda: cost_projection.phase(admitted["input"], outer, references), expected,
    )
    durable_failure = (_durable_outer_failure(case_root, admitted["input"], references)
                       if name == "outer_before_terminal" else None)
    return {"admission": admitted, "outer_pin": outer,
            "single_clock_or_interval_mutation": mutation, "rejection": rejection,
            "durable_failure_path": durable_failure}


def _partial_case(name, case_root, fixture, references):
    kwargs, admitted = admit(fixture, case_root, references)
    donor = None
    if name != "missing_terminal":
        donor_root = pathlib.Path(case_root) / "donor"
        donor_root.mkdir()
        _, donor_admitted = admit(fixture, donor_root, references, batch_number=1, sample_offset=10000)
        donor = synthetic_originals(fixture, donor_admitted["input"])
        own = decode(pinned(admitted["input"], 1048576))
        require(own["invocation_id"] != donor["invocation"]["invocation_id"]
                and len(own["windows"]) == len(donor["invocation"]["windows"]) == 16,
                "explicit different-operation donor with the same original reservation")
    variants = {
        "foreign_admitted_invocation": ("foreign_invocation", 0, "same original admitted invocation"),
        "foreign_terminal_result": ("foreign_result", 0, "actual start/end belongs to original BEGIN"),
        "foreign_second_receipt": ("foreign_second_receipt", 1, "same-directory ordered original receipt"),
        "missing_terminal": ("normal", 0, None),
    }
    variant, lower, error = variants[name]
    synthetic_originals(fixture, admitted["input"], variant=variant, donor=donor,
                        terminal=name != "missing_terminal")
    partial = partial_projection.observe(admitted["input"])
    _check_partial(partial, lower=lower, upper=16, exact=None, verified=False, error_message=error)
    if name == "missing_terminal":
        require(partial.get("missing_terminal") is True and partial.get("admitted_original") is True,
                "missing terminal preserves admitted original and unknown reservation")
    projected = _project(case_root, admitted["input"], references,
                         status="UNKNOWN" if name == "missing_terminal" else "FAILED")
    rejection = None
    if name == "foreign_second_receipt":
        rejection = _blocked_replacement(case_root, fixture, kwargs, projected["projection"]["cost_record"])
    return {
        "admission": admitted, "donor_result_pin": None if donor is None else donor["result_pin"],
        "partial": _partial_counts(partial), "retained_projection": projected,
        "replacement_rejection": rejection,
    }


def _training_case(name, case_root, fixture, references):
    generation = 2 if name in ("generation2_wrong_t1", "wrong_generation_argument") else 1
    kwargs = invocation_kwargs(fixture, case_root, references, generation=generation)
    batch = kwargs["training_batch"]
    if name == "generation1_wrong_t2":
        wrong_role = replace(batch.role, role_file=fixture.curator.result["outputs"]["train/T2.jsonl"],
                             windows=tuple(fixture.curator.rows("T2")))
        kwargs["training_batch"] = replace(batch, role=wrong_role)
        expected = "actual complete original role pin"
    elif name == "generation2_wrong_t1":
        wrong_role = replace(batch.role, role_file=fixture.curator.result["outputs"]["train/T1.jsonl"],
                             windows=fixture.roles[1].windows)
        kwargs["training_batch"] = replace(batch, role=wrong_role)
        expected = "actual complete original role pin"
    elif name == "reordered_whole_role":
        rows = list(batch.role.windows)
        rows[0], rows[1] = rows[1], rows[0]
        kwargs["training_batch"] = replace(batch, role=replace(batch.role, windows=tuple(rows)))
        expected = "unaltered original file order and labels"
    elif name == "reordered_scheduled_batch":
        rows, indices = list(batch.windows), list(batch.original_indices)
        rows[0], rows[1] = rows[1], rows[0]
        indices[0], indices[1] = indices[1], indices[0]
        kwargs["training_batch"] = replace(batch, windows=tuple(rows), original_indices=tuple(indices))
        kwargs["windows"] = rows
        expected = "batch is derived from original whole file"
    elif name == "wrong_generation_argument":
        kwargs["generation"] = 1
        expected = "exact original unit and scheduled rows"
    elif name == "train_without_binding":
        kwargs["training_batch"] = None
        expected = "actual complete role and original schedule binding"
    elif name == "nontrain_with_binding":
        kwargs["stage"] = "validation_parent"
        expected = "training binding cannot relabel another scientific phase"
    elif name == "naked_rows_schedule":
        expected = "whole original T1/G2 file, not naked row list"
    else:
        raise RuntimeError("unexpected frozen training case: " + name)
    candidate = _save_candidate(case_root, kwargs)
    if name == "naked_rows_schedule":
        operation = lambda: schedule_bridge.training_batches(
            list(batch.role.windows), fixture.schedule, batch.seed, 1, 0, batch.arm)
    else:
        operation = lambda: invocations.assemble(**kwargs)
    rejection = _expect_rejection(case_root, operation, expected)
    require(list(pathlib.Path(kwargs["unit_root"]).iterdir()) == [],
            "training admission rejection wrote neither input nor binding")
    return {"retained_candidate": candidate, "rejection": rejection,
            "admitted_input_files": 0, "admitted_training_binding_files": 0}


def run_boundary_qualification(output_root, references):
    """Run exactly the declared 20 artificial cases once; no retry or hidden input."""
    root = checked_path(output_root)
    require(not root.exists() and root.parent.is_dir(), "new private qualification output directory")
    root.mkdir()
    begin = put_json(root / "BEGIN.json", {
        "schema": "hepta.learn.har.a4-boundary-qualification-begin.v3",
        "status": "STARTED_NOT_TERMINAL", "specification": SPEC,
        "case_plan": [{"id": name, "group": group, "purpose": purpose}
                      for name, group, purpose in CASE_PLAN],
    })
    results = []
    try:
        require(len(CASE_PLAN) == SPEC["case_count"] == 20
                and len({row[0] for row in CASE_PLAN}) == 20, "fixed unique case roster")
        source_before = _source_guard(references)
        put_json(root / "SOURCE_INPUTS.json", source_before)
        fixture = make_fixture(root / "artificial-fixture")
        for name, group, purpose in CASE_PLAN:
            case_root = root / name
            case_root.mkdir()
            put_json(case_root / "BEGIN.json", {"case": name, "group": group, "purpose": purpose,
                                              "status": "STARTED_NOT_TERMINAL",
                                              "artificial_only": True})
            try:
                if name.startswith("positive_"):
                    observation = _positive(name, case_root, fixture, references)
                elif group == "clock":
                    observation = _clock_case(name, case_root, fixture, references)
                elif group == "partial":
                    observation = _partial_case(name, case_root, fixture, references)
                else:
                    observation = _training_case(name, case_root, fixture, references)
            except Exception as error:
                failed = put_json(case_root / "RESULT.json", {
                    "case": name, "status": "FAILED", "exception": type(error).__name__,
                    "message": str(error), "retained_artifacts": _snapshot(case_root),
                    "new_automatic_attempts": 0,
                })
                results.append({"case": name, "status": "FAILED", "result": failed})
                raise
            result = put_json(case_root / "RESULT.json", {
                "case": name, "status": "PASS", "observation": observation,
                "retained_artifacts": _snapshot(case_root),
                "actual_A2_Reader_HIA_optimizer_calls": 0,
            })
            results.append({"case": name, "status": "PASS", "result": result})
        source_after = _source_guard(references)
        require(source_after == source_before, "loaded frozen sources unchanged throughout qualification")
        require([row["case"] for row in results] == [row[0] for row in CASE_PLAN]
                and all(row["status"] == "PASS" for row in results), "whole fixed roster completed once")
        result = {
            "schema": "hepta.learn.har.a4-boundary-qualification-result.v3", "status": "PASS",
            "begin": begin, "specification": SPEC, "cases": results,
            "case_count": 20, "passed": 20, "failed": 0,
            "source_before": source_before, "source_after": source_after,
            "real_numerical_calls": SPEC["real_numerical_calls"], "official_dataset_reads": 0,
            "scientific_utility_or_adoption_established": False,
            "unknown_prefixes_preserved_and_replacement_refused": True,
        }
        return put_json(root / "RESULT.json", result)
    except Exception as error:
        put_json(root / "RESULT.json", {
            "schema": "hepta.learn.har.a4-boundary-qualification-result.v3", "status": "FAILED",
            "begin": begin, "cases": results, "planned": len(CASE_PLAN),
            "completed_case_results": len(results), "exception": type(error).__name__,
            "message": str(error), "new_automatic_attempts": 0,
            "actual_A2_Reader_HIA_optimizer_calls": 0, "official_dataset_reads": 0,
        })
        raise
