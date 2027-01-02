#!/usr/bin/env python3
"""Focused HOST checks; historical journal is not a current device proof.

Only the Start/journal/source bytes are actual inputs. Helper identities, wire
returns and private-read omissions are labelled HOST fixtures. Child processes
are disabled throughout the checks. This does not qualify Android recovery.
"""
import argparse
import copy
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback
import types


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def load(path, name):
    raw = path.read_bytes()
    value = types.ModuleType(name)
    value.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), value.__dict__)
    return value, raw


def rejection(work, text):
    try:
        work()
    except (ValueError, RuntimeError, AssertionError) as exc:
        assert text in str(exc), (text, str(exc))
        return str(exc)
    raise AssertionError("expected rejection: " + text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("driver", "activation", "origin-state", "journal", "guard", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    entry = Path(__file__).resolve(strict=True).parent / "recover_existing_task026.py"
    recovery, entry_raw = load(entry, "recovery_actual_source_for_host")
    paths = [entry, args.driver, args.activation, args.origin_state, args.journal, args.guard]
    before = {str(p.resolve()): pin(p.read_bytes()) for p in paths}
    fixture = args.out.resolve() / "HOST_ORIGINAL_SOURCE_LAYOUT"
    fixture.mkdir()
    original_driver = fixture / "ordinary_task_driver026.py"
    original_driver.write_bytes(args.driver.read_bytes())
    (fixture / "ordinary_activation_consumer.py").write_bytes(args.activation.read_bytes())
    journal_sha = pin(args.journal.read_bytes())["sha256"]
    rows, process_attempts = [], []
    original_popen = subprocess.Popen
    def forbid(*args, **kwargs):
        process_attempts.append(True)
        raise AssertionError("HOST qualification cannot start any process")
    subprocess.Popen = forbid
    def check(name, work):
        began = time.monotonic_ns()
        detail = work()
        rows.append({"name": name, "passed": True, "duration_ns": time.monotonic_ns() - began, "detail": detail})
    error = None
    try:
        context = recovery.Context(original_driver, args.origin_state.resolve(), args.journal.resolve(), journal_sha)
        original_phone = context.driver.Phone
        driver = recovery.install_route(context, "create")
        def prepare_actual():
            prior = sys.argv
            try:
                sys.argv = [str(entry), "prepare", "--source-driver", str(original_driver),
                    "--origin-state", str(args.origin_state.resolve()), "--journal", str(args.journal.resolve()),
                    "--journal-sha256", journal_sha, "--guard-source", str(args.guard.resolve()),
                    "--out", str(args.out / "actual-historical-scope-prepare")]
                assert recovery.main() == 0
            finally:
                sys.argv = prior
            result = json.loads((args.out / "actual-historical-scope-prepare/RESULT.json").read_text())
            assert result["source_inputs_verified"] and not result["phone_checks_run"]
            assert not result["old_helper_absence_verified"] and not result["old_task_cleanup_known"]
            return {"actual_origin_state": before[str(args.origin_state.resolve())],
                    "journal_input": before[str(args.journal.resolve())],
                    "typed_old_scope_joined": True, "fresh_phone_observation_claimed": False}
        check("actual_frozen_start_and_journal_join_without_device_claim", prepare_actual)
        state = {key: copy.deepcopy(context.origin[key]) for key in recovery.PRODUCT}
        state.update(schema=driver.SCHEMA, session_id="a" * 32,
                     remote="/data/local/tmp/hepta-vdisplay-profile-" + "b" * 32,
                     host_boot="HOST_FIXTURE_NEW_EPOCH_NOT_PHONE_OBSERVATION", phone_boot=None,
                     host_started_monotonic=time.monotonic(), status="CREATING_FRESH_ORDINARY_UI",
                     controller_entry_mode=driver.MAIN_VD_MODE, start_attempted=False,
                     released=False, hepta_ui_inputs=0, used_inspections=[], physical_change_latched=False)
        context.seed_or_require_state(state, True)
        calls = []
        phone = driver.Phone.__new__(driver.Phone)
        phone.state, phone.scripts, phone.outer_display = state, set(), None
        def wire(*a, **kw):
            calls.append({"argv_sha256": pin(recovery.encoded(a[0]))["sha256"], "label": a[1], "deadline": a[4]})
            return 0, b"HOST_WIRE_FIXTURE_NO_HELPER_LAUNCHED\n"
        phone.wire = wire
        started = time.monotonic()
        state["helper_launch_attempted"] = True
        state["helper_create_receipt_budget"] = {"schema": driver.SCHEMA + ".helper-create-receipt-budget.v1",
            "session_id": state["session_id"], "helper_dex_sha256": driver.DEX_SHA, "seconds": 25.0,
            "started_host_monotonic": started, "deadline_host_monotonic": started + 25.0}
        script = driver.owned_helper_script(state)
        phone.scripts.add(script)
        cmd = ["run-as", driver.PKG, "su", "-c", script]
        deadline = started + 25.0
        def helper_gate():
            old_error = rejection(lambda: original_phone.command(phone, cmd, "start-owned-helper", deadline=deadline),
                                  "deadline is not this original fresh helper creation")
            assert not calls
            assert phone.command(cmd, "start-owned-helper", deadline=deadline)[0] == 0 and len(calls) == 1
            bad_deadline = rejection(lambda: phone.command(cmd, "start-owned-helper", deadline=deadline + 1),
                                     "deadline is not this original fresh helper creation")
            bad_label = rejection(lambda: phone.command(cmd, "HOST_WRONG_HELPER_LABEL", deadline=deadline),
                                  "helper receipt deadline cannot authorize another command")
            state["recovery_ui_start_attempted"] = True
            try:
                bad_scope = rejection(lambda: phone.command(cmd, "start-owned-helper", deadline=deadline),
                                      "RECOVERY_ONLY_NEW_UI_DOMAIN")
            finally:
                state["recovery_ui_start_attempted"] = False
            assert len(calls) == 1 and state["start_attempted"] is True
            assert original_phone.command is driver.Phone.__mro__[2].command
            return {"original_refusal_reproduced": old_error, "fixed_host_wire_calls": len(calls),
                    "original_start_fact_preserved": True, "bad_deadline": bad_deadline,
                    "bad_label": bad_label, "new_start_flag": bad_scope,
                    "phone_wire_is_host_stub": True, "actual_helper_created": False}
        check("helper_budget_fixed_without_changing_original_start_fact", helper_gate)

        def marker_policy():
            raw = args.journal.read_bytes()
            context.allowed_marker(0, recovery.GENERAL_MARKER, raw)
            assert context.marker_summary(0, {recovery.GENERAL_MARKER: journal_sha})["markers_absent"] is False
            assert context.marker_summary(10, {})["markers_absent"] is True
            one = rejection(lambda: context.allowed_marker(10, recovery.GENERAL_MARKER, raw),
                            "ONLY_EXACT_ORIGINAL_USER0_RECOVERY_MARKER")
            two = rejection(lambda: context.allowed_marker(0, "files/explicit-agent.active.v1.json", raw),
                            "ONLY_EXACT_ORIGINAL_USER0_RECOVERY_MARKER")
            three = rejection(lambda: context.allowed_marker(0, recovery.GENERAL_MARKER, raw + b"\n"),
                              "ONLY_EXACT_ORIGINAL_USER0_RECOVERY_MARKER")
            four = rejection(lambda: context.marker_summary(0, {}), "EXACT_RECOVERY_MARKER_SET")
            return {"accepted_marker_reported_present": True, "wrong_user": one, "foreign_marker": two,
                    "changed_bytes": three, "missing_subject": four, "phone_absence_observed": False}
        check("one_exact_present_recovery_marker_never_becomes_absence", marker_policy)
        def closed_frontend():
            blank = {"session": fixture / "sessions/HOST_RECOVERY_ONLY", "dex": None,
                     "inspection": None, "frame_sha256": None, "x": None, "y": None}
            bad = rejection(lambda: recovery.build_argv(types.SimpleNamespace(command="start", **blank), context),
                            "NO_OTHER_OPERATION")
            request = types.SimpleNamespace(command="tap", **{**blank, "inspection": fixture / "HOST_INSPECTION",
                "frame_sha256": "c" * 64, "x": 120, "y": 220})
            argv = recovery.build_argv(request, context)
            assert argv[argv.index("--text") + 1] == recovery.BUTTON
            assert not set(argv) & {"--start-task", "--stop-task", "--owner-task-ui", "--business-seconds"}
            prior_argv, prior_stderr = sys.argv, sys.stderr
            stderr = io.StringIO()
            try:
                sys.argv = [str(entry), "tap", "--source-driver", str(original_driver),
                    "--origin-state", str(args.origin_state.resolve()), "--journal", str(args.journal.resolve()),
                    "--journal-sha256", journal_sha, "--start-task"]
                sys.stderr = stderr
                try:
                    recovery.main()
                except SystemExit as rejected:
                    assert rejected.code == 2
                else:
                    raise AssertionError("front end accepted --start-task")
            finally:
                sys.argv, sys.stderr = prior_argv, prior_stderr
            raw = stderr.getvalue().encode()
            assert b"unrecognized arguments: --start-task" in raw
            (args.out / "forbidden-start.stderr").write_bytes(raw)
            assert state["host_boot"] != context.origin["host_boot"]
            assert state["inherited_start_fact"]["original_host_boot"] == context.origin["host_boot"]
            original_expiry = context.binding["expires_elapsed_ms"]
            state["recovery_binding"]["expires_elapsed_ms"] += 1
            try:
                mutation = rejection(lambda: context.require_state(state), "RECOVERY_ONLY_NEW_UI_DOMAIN")
                assert context.binding["expires_elapsed_ms"] == original_expiry
            finally:
                state["recovery_binding"]["expires_elapsed_ms"] = original_expiry
            return {"unavailable_start_operation": bad, "start_flag_refused_by_parser": True,
                    "tap_targets_only_original_cleanup_label": True, "new_ui_epoch_is_host_fixture": True,
                    "old_host_epoch_retained_as_source": True, "original_deadline_mutation": mutation,
                    "wire_context_does_not_alias_original_binding": True}
        check("closed_cli_and_immutable_old_epoch_deadline_provenance", closed_frontend)

        def original_guard_body():
            raw = args.guard.read_bytes()
            assert (len(raw), recovery.sha(raw)) == recovery.SHARED_GUARD
            namespace = {"PKG": driver.PKG, "USERS": {0: 10481, 10: 1010481},
                "PREFERENCES": ("files/model/runtime-config.json", "shared_prefs/background-ui-choice-v1.xml",
                    "shared_prefs/background-auto-targets-v1.xml", "shared_prefs/general-app-ui-v1.xml")}
            exec(compile(raw, str(args.guard), "exec"), namespace)
            functions_before = {k: v for k, v in namespace.items() if isinstance(v, types.FunctionType)}
            recovery.install_marker_guard(context, namespace, raw, state)
            changed = [name for name, fn in functions_before.items() if namespace[name] is not fn]
            assert sorted(changed) == ["active_absent", "readonly_census"]
            for name in ("optional_private", "scoped_users", "require_additional_service_absence",
                         "additional_busy_domain_census", "background_create_census"):
                assert namespace[name] is functions_before[name]
            return {"original_guard_source": pin(raw), "changed_functions": sorted(changed),
                    "all_other_original_guard_functions_same_objects": True,
                    "physical_worker_service_algorithms_changed": False,
                    "live_census_executed": False, "transforms": context.transforms}
        check("only_declared_marker_exception_and_report_domain_replace_original_guard_functions", original_guard_body)
    except Exception as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    finally:
        subprocess.Popen = original_popen
    after = {str(p.resolve()): pin(p.read_bytes()) for p in paths}
    passed = error is None and len(rows) == 5 and before == after and not process_attempts
    result = {"schema": "hepta.recovery026-focused-host-qualification.v1", "scope": "HOST_GATES_WITH_EXPLICIT_WIRE_FIXTURE",
              "passed": passed, "checks": rows, "source_before": before, "source_after": after,
              "error": error, "subprocess_attempts": len(process_attempts), "phone_operations": 0,
              "actual_helper_created": False, "fresh_device_absence_qualified": False,
              "ordinary_app_recovery_qualified": False, "historical_cleanup_rewritten": False,
              "private_state_or_journal_contents_in_report": False}
    raw = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode()
    (args.out / "RESULT.json").write_bytes(raw)
    print(json.dumps({"passed": passed, "checks": len(rows), "result": pin(raw), "error": error}, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
