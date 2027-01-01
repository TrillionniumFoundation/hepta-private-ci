"""Pending one-request worker: two frozen Newton encodings, no root search.

An owning Linux wrapper supplies the real resource handshake and frozen
manifest. Import performs no science; --execute is mandatory.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import resource
import signal
import sys
import time
import traceback
import uuid

import completion_contract as contract
from verify_completion import validate_final, validate_proposals

EXPECTED_CHECKS = (
    "source_resource_and_fixed_inputs_preflight", "fixed_target_inside_original_small_domain",
    "ten_arithmetic_controls_without_oracle", "two_saved_encodings_two_actual_strict_queries",
    "F64_independent_clock_and_interval_identity", "F64_joint_target_gate",
    "actual_F64_normalized_residual_1e_minus_10", "F32_independent_clock_and_interval_identity",
    "F32_joint_target_gate", "write_attempts_and_completions_separate",
    "stored_pair_bytes_and_qualified_prefix", "exact_cost_identities",
    "no_search_or_other_new_training_oracle", "runtime_not_adopted",
    "original_global_limits_unchanged", "source_identity_before_after",
    "inputs_identity_after", "scientific_180_seconds")


def bootstrap_save(path, value):
    """Only used before the pinned original qualifier/save helper is loaded."""
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def bounded_budget(editor, hook, began):
    class TwoPointBudget(editor.EditBudget):
        def __init__(self):
            super().__init__(hook)
            self.started = began

        def tick(self, key, amount=1):
            contract.require(type(amount) is int and amount >= 0 and key in contract.COUNTS,
                             "Unknown two-point budget operation")
            if self.counts[key] + amount > contract.COUNTS[key]:
                self.rejections.append(dict(operation=key, amount=amount,
                    previous=self.counts[key], request_limit=contract.COUNTS[key],
                    elapsed=time.perf_counter() - self.started))
                raise RuntimeError("Two-point request limit: " + key)
            super().tick(key, amount)

        def snapshot(self):
            result = super().snapshot()
            result["request_limits"] = dict(contract.COUNTS)
            return result

    return TwoPointBudget()


def execute(args):
    contract.require(args.execute and args.request_id == contract.REQUEST_ID
        and args.source_commit == contract.UPSTREAM_COMMIT, "Frozen new-request identity required")
    root, output = Path(args.root).resolve(), Path(args.output).resolve()
    contract.require(not output.exists(), "Fresh output directory required; no automatic retry")
    output.mkdir(parents=True)
    began = time.perf_counter()
    result = dict(schema="hepta.hcsn.saved-newton-two-point-qualification.v1",
        request_id=args.request_id, execution_id=str(uuid.uuid4()),
        source_commit=args.source_commit, source_commit_scope="upstream originals only",
        driver_identity="new overlay bytes bound by execution manifest",
        utc=datetime.now(timezone.utc).isoformat(), accepted=False, status="preflight",
        provider=os.environ.get("HCSN_EXECUTION_PROVIDER", "unspecified owned Linux CPU"),
        checks={}, edit=None, runtime_adopted=False, parameter_fields_valid_for_use=False,
        scope="One fixed target in the original small domain; no generalization or production adoption",
        prior_R12_failure_unchanged=True,
        historical_costs=dict(R11_execution="8a0b0201-0ab9-41a2-a4cb-fc9592e2377a",
            R11_result_sha256=contract.ORIGINAL_SHA,
            R11_initialization_and_derivative_costs_required=True,
            new_request_is_not_end_to_end_total=True,
            historical_numeric_total_reconstructed=False,
            saved_newton_execution=contract.NEWTON_EXECUTION,
            saved_newton_new_ODE_solves=0, saved_newton_analytic_proposals=1,
            saved_newton_encoded_bounds=2,
            current_points_include_four_states="r,z,w,t and their exact initial conditions"))
    save, journal, before = bootstrap_save, None, None
    editor = core = budget = science_started = None
    raw_field = raw_domain = raw_newton = None
    original_editor_limits = original_core_limits = None

    def persist():
        save(output / "RESULTS.json", result)

    def terminated(signum, frame):
        raise TimeoutError("Owned worker termination signal " + str(signum))

    for name in ("SIGTERM", "SIGXCPU", "SIGXFSZ"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), terminated)
    try:
        contract.pinned(root / contract.QUALIFY_PATH, contract.QUALIFY_SHA, 21661)
        qualifier = contract.load_module(root / contract.QUALIFY_PATH, "_newton_original_qualifier")
        save = qualifier.save
        before = contract.snapshot(root, args.manifest, args.manifest_sha256)
        result["source_sha256_before"] = before
        result["manifest_sha256"] = args.manifest_sha256
        result["resources"] = contract.resource_admission(args.handshake, args.manifest_sha256)
        raw_field = contract.pinned(args.field, contract.FIELD_SHA, 6858811)
        raw_domain = contract.pinned(args.finite_domain, contract.DOMAIN_SHA, 87413)
        raw_newton = contract.pinned(args.saved_newton, contract.NEWTON_SHA, 597456)
        result["inputs"] = dict(field_sha256=contract.FIELD_SHA,
            finite_domain_sha256=contract.DOMAIN_SHA, saved_newton_sha256=contract.NEWTON_SHA,
            reconstructed_inputs=0, domain_is_original_small_box=True)
        result["environment"] = dict(python=sys.version, implementation=sys.implementation.name,
            platform=platform.platform(), byteorder=sys.byteorder, float_mant_dig=53)
        result["checks"]["source_resource_and_fixed_inputs_preflight"] = True
        result["preflight_seconds"] = time.perf_counter() - began
        persist()

        science_started = time.perf_counter()
        editor = contract.load_module(root / contract.EDITOR_PATH, "_newton_original_editor")
        original_editor_limits = dict(editor.LIMITS)
        journal = qualifier.Journal(output / "STEP_EVENTS.jsonl.gz")

        def event(kind, record):
            journal.append(kind, record)
            if kind in ("edit_point_started", "edit_point_completed", "edit_point_failed",
                        "parameter_write_started", "parameter_write_completed",
                        "parameter_write_failed", "newton_completion_terminal"):
                save(output / "LAST_PROGRESS.json", dict(last_event=kind,
                    events=journal.events, record=record))

        budget = bounded_budget(editor, event, science_started)
        edit = dict(status="started", accepted=False, point_calls=[], formats=[], parameter_files=[],
            target_candidates=1, new_analytic_proposals=0, new_root_search_calls=0,
            new_raw_HX_calls=0, new_HX_field_builds=0, new_stochastic_paths=0,
            finite_difference_calls=0, backprop_calls=0, gradient_descent_calls=0,
            runtime_adopted=False, field_preparation_attempts=0, field_preparation_completed=0)
        result["edit"] = edit
        result["status"] = "two_point_worker_active"
        domain = editor.bind_domain(raw_domain)
        targets = editor.fixed_target(domain)
        candidates, provenance = contract.bind_saved_newton(raw_newton, domain, targets)
        edit["domain"] = dict(drift=domain.drift, rates=domain.rates, normalized=domain.normalized,
            clock=domain.clock, point_C=domain.point_C, derivative_lower=domain.derivative_lower,
            sign=domain.sign)
        edit["targets"] = dict(zip(("rate", "normalized", "fano"), targets))
        edit["saved_proposal_provenance"] = provenance
        budget.emit("newton_completion_started", dict(targets=edit["targets"],
            saved_result_sha256=contract.NEWTON_SHA, candidates=candidates,
            original_small_domain=edit["domain"], request_limits=contract.COUNTS))
        edit["controls"] = editor.arithmetic_controls(domain, budget)
        core, core_path, core_source = editor.load_frozen_core(root)
        original_core_limits = dict(core.LIMITS)
        edit["field_preparation_attempts"] = 1
        field = core.financial_field(raw_field, budget)
        edit["field_preparation_completed"] = 1
        parameters = output / "edit"
        parameters.mkdir()
        persist()
        # Each encoding receives its own original strict solve/query.
        # No bisect, replacement function, neighboring search or retargeting.
        for specification in editor.FORMATS:
            editor.store_format(core, field, domain, candidates[specification[0]],
                                targets, budget, edit, parameters, specification)
        edit["independent_proposal_verification"] = validate_proposals(
            edit, raw_domain, parameters, result["checks"])
        for row in edit["formats"]:
            raw = (parameters / row["storage"]["path"]).read_bytes()
            contract.require(contract.sha(raw) == row["storage"]["sha256"],
                             "Proposal changed before qualified copy")
            row["qualified_storage"] = editor.write_bytes(
                parameters / ("QUALIFIED_" + row["format"] + ".bin"), raw,
                budget, edit["parameter_files"], "qualified_copy")
        budget.tick("solves", 0)
        edit["budget"] = budget.snapshot()
        validate_final(edit, parameters, result["checks"])
        result["status"] = "scientific_checks_completed"
    except BaseException as error:
        result.update(status="failed", failure=dict(type=type(error).__name__,
            message=str(error), traceback=traceback.format_exc()))
    finally:
        edit = result.get("edit")
        if budget is not None:
            if edit is not None:
                edit["budget"] = budget.snapshot()
            try:
                budget.emit("newton_completion_terminal", dict(status=result["status"],
                    counts=dict(budget.counts), failure=result.get("failure"),
                    outer_admission_pending=True))
            except BaseException as error:
                result.update(status="failed", terminal_event_error=str(error))
        if journal is not None:
            try:
                journal.close()
                path = output / "STEP_EVENTS.jsonl.gz"
                result["journal"] = dict(events=journal.events, closed=True,
                    bytes=path.stat().st_size, sha256=qualifier.digest(path))
            except BaseException as error:
                result.update(status="failed", journal=dict(events=journal.events,
                    closed=False, error=type(error).__name__ + ": " + str(error)))
        try:
            after = contract.snapshot(root, args.manifest, args.manifest_sha256)
            result["source_sha256_after"] = after
            result["checks"]["source_identity_before_after"] = before is not None and before == after
            result["checks"]["inputs_identity_after"] = (
                contract.pinned(args.field, contract.FIELD_SHA, 6858811) == raw_field
                and contract.pinned(args.finite_domain, contract.DOMAIN_SHA, 87413) == raw_domain
                and contract.pinned(args.saved_newton, contract.NEWTON_SHA, 597456) == raw_newton)
        except BaseException as error:
            result["checks"]["source_identity_before_after"] = False
            result["final_source_error"] = type(error).__name__ + ": " + str(error)
        result["checks"]["original_global_limits_unchanged"] = (
            editor is not None and core is not None and editor.LIMITS == original_editor_limits
            and core.LIMITS == original_core_limits)
        if science_started is not None:
            elapsed = time.perf_counter() - science_started
            result["scientific_seconds_through_final_checks"] = elapsed
            result["checks"]["scientific_180_seconds"] = elapsed <= contract.SCIENCE_SECONDS
        result["accepted"] = (result["status"] == "scientific_checks_completed"
            and all(result["checks"].get(key) is True for key in EXPECTED_CHECKS)
            and result.get("journal", {}).get("closed") is True)
        result["status"] = "completed" if result["accepted"] else "failed"
        result["parameter_fields_valid_for_use"] = result["accepted"]
        result["runtime_adopted"] = False
        files = edit.get("parameter_files", []) if edit is not None else []
        result["whole_request_file_admission"] = {
            row["path"]: bool(result["accepted"] and row["verified_complete"]
                              and row["purpose"] == "qualified_copy") for row in files}
        result["admission_rule"] = (
            "A local scientific candidate requires this RESULTS.accepted AND the owning wrapper's "
            "science_accepted. Any failed outer check rejects every prefix. This is not production adoption.")
        if edit is not None:
            edit.update(accepted=result["accepted"], status=result["status"],
                        parameter_fields_valid_for_use=result["accepted"])
            for row in files:
                row["eligible_for_use"] = result["whole_request_file_admission"][row["path"]]
            save(output / "EDIT_RESULTS.json", edit)
        use = resource.getrusage(resource.RUSAGE_SELF)
        result["worker_observed_seconds"] = time.perf_counter() - began
        result["worker_rusage"] = dict(user_cpu_seconds=use.ru_utime,
            system_cpu_seconds=use.ru_stime, maximum_rss_bytes=use.ru_maxrss * 1024)
        persist()
        summary_keys = ("schema", "request_id", "execution_id", "source_commit", "accepted", "status",
            "checks", "failure", "runtime_adopted", "parameter_fields_valid_for_use",
            "whole_request_file_admission", "scientific_seconds_through_final_checks", "worker_rusage")
        save(output / "SUMMARY.json", {key: result.get(key) for key in summary_keys})
        print(json.dumps({key: result.get(key) for key in
            ("request_id", "execution_id", "accepted", "status", "checks", "failure")}, allow_nan=False))
    return 0 if result["accepted"] else 1


def main():
    sys.set_int_max_str_digits(30000)
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "field", "finite-domain", "saved-newton", "manifest",
                 "manifest-sha256", "handshake", "output", "source-commit", "request-id"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--execute", action="store_true", required=True)
    return execute(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
