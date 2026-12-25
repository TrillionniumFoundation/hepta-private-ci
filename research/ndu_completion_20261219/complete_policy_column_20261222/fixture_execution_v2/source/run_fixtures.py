"""One bounded, create-only stdlib execution of the 40 frozen synthetic cases (original 32 plus 8 new information cases)."""
import time
START_NS, START_CPU_NS = time.monotonic_ns(), time.process_time_ns()
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import stat
import sys

ROOT = Path("/home/qian-qi/.cache/ndu-complete-policy-column-source-282018167c22-v1/fixture_execution_v2")
CANDIDATE = ROOT.parent/"candidate_v3"
OVERLAY = ROOT.parent/"candidate_v3_fixture_revision_01"
OVERLAY_MF = (2030, "570464d0b23eb9987bc818e8a7d620ec8bd4972e6087f56fb11dba1f46c79f66")
OUT = Path("/home/qian-qi/.cache/ndu-complete-policy-column-v3-fixture-result-282018167c22-v1")
PYTHON = (Path("/usr/bin/python3.14"), 7477160,
          "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41")
CANDIDATE_MF = (4118, "368d92362eb90e1b6461c860fa6b7165ef095dcf6ed10cbee454b54cf39c010e")
OWN_NAMES = {"source/run_fixtures.py", "source/policy_column_fixtures_observed.py",
             "FIXTURE_PROGRESS.patch", "SOURCE_BINDINGS.json", "CASE_ORACLE.json",
             "PROTOCOL_ZH.md", "PRODUCER_EVENT_CONTRACT_ZH.md"}
ORDER = ["policy_column_math", "policy_column_law", "policy_column_trace", "policy_column_information",
         "policy_column_export", "policy_column_information_fixtures", "policy_column_fixtures_observed"]
CASE_NAMES = (
    "exact_full_policy_same_physical_law", "interval160_original_words_preserved",
    "exact_reference_solver_adapter", "drop_positive_joint_branch", "break_pairing",
    "reward_moment_binding", "physical_tail_over_budget_mean_still_feasible", "tilted_cost",
    "owner_pending", "decoder_false", "decoder_output_mismatch", "missing_actual_path_records",
    "trace_before_mismatch", "wrong_refinement_index", "false_integer_snapshot", "f64_as_moment",
    "average_conditional_ce", "interval_cannot_enter_exact_solver", "zero_width_interval_still_interval",
    "interval_scale_changed", "interval_inverted", "root_weight_mass", "context_source_mismatch",
    "target_mismatch", "reused_decoder_receipt", "extra_unreachable_node", "nonfinite_json",
    "legacy_GenerationExecutionSessionV1", "legacy_JointEntropicEstimateV1",
    "legacy_mean_conditional_ce", "source_sha", "derived_bit_failure_is_incomplete",
    "hidden_atom_same_observation_policy_rejected", "distinct_revealed_observations_policy_admitted",
    "same_visible_initial_input_context_label_not_information", "missing_information_contract_is_unsupported",
    "missing_action_catalog_is_unsupported", "action_index_frozen_identity_mismatch",
    "policy_cannot_forge_revealed_event", "perfect_recall_retains_earlier_revealed_event")
READ_CAP, WRITE_CAP, FAILURE_RESERVE = 32 << 20, 4 << 20, 512 << 10

def require(ok, code):
    if not ok:
        raise ValueError(code)

def failure(error):
    return {"type": type(error).__name__, "message": str(error),
            "notes": list(getattr(error, "__notes__", ()))}

def json_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def metadata(value):
    return {"dev": value.st_dev, "ino": value.st_ino, "mode": value.st_mode,
            "uid": value.st_uid, "gid": value.st_gid, "nlink": value.st_nlink,
            "size": value.st_size, "mtime_ns": value.st_mtime_ns, "ctime_ns": value.st_ctime_ns}

def main():
    fees = dict(read_attempts=0, read_reserved_bytes=0, read_calls=0, read_requested_bytes=0,
                read_returned_bytes=0, write_attempts=0, write_reserved_bytes=0, write_calls=0,
                write_returned_bytes=0, source_compiles_attempted=0, source_compiles_returned=0,
                modules_attempted=0, modules_returned=0, case_start_callbacks=0, case_return_callbacks=0,
                capture_attempted_bytes=0, capture_returned_bytes=0)
    rows = [{"name": name, "status": "not_run"} for name in CASE_NAMES]
    before, after, expected, read_events, write_events, cleanup = {}, {}, {}, [], [], []
    primary = None
    work_ok = source_admitted = False
    created = False
    original_stdout, original_path = sys.stdout, list(sys.path)
    stdout_parts, returned_rows, loaded = [], [], []
    original_report = None
    work_end_ns = None
    phase = "work"
    active = None
    def checkpoint():
        limit = 20 if phase == "work" else 27
        if time.monotonic_ns() - START_NS >= limit * 1_000_000_000:
            raise TimeoutError(phase + "_deadline")
    def alarm(_signum, _frame):
        raise TimeoutError(phase + "_deadline")
    def arm():
        checkpoint()
        limit = 20 if phase == "work" else 27
        signal.setitimer(signal.ITIMER_REAL,
                        max(0.000001, limit - (time.monotonic_ns() - START_NS) / 1e9))
    def close(fd, event, prior):
        event["close_attempted"] = True
        try:
            os.close(fd)
            event["close_returned"] = True
        except BaseException as error:
            item = {"phase": "close", "path": event["path"], "error": failure(error)}
            cleanup.append(item)
            event["close_error"] = item["error"]
            if prior is None:
                raise
            prior.add_note("close failure: " + repr(item["error"]))
    def read(path, size, sha):
        checkpoint()
        require(type(size) is int and 0 < size <= 8 << 20, "regular_file_size_cap")
        require(fees["read_attempts"] < 128 and fees["read_reserved_bytes"] + size + 1 <= READ_CAP,
                "read_reservation_cap")
        fees["read_attempts"] += 1
        fees["read_reserved_bytes"] += size + 1
        event = {"path": str(path), "requested": 0, "returned": 0, "eof": False, "complete": False}
        read_events.append(event)
        fd, prior, chunks = None, None, []
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
            first = os.fstat(fd)
            require(stat.S_ISREG(first.st_mode) and first.st_nlink == 1
                    and first.st_size == size, "regular_single_link_fixed_size")
            remaining = size + 1
            while remaining:
                checkpoint()
                amount = min(65536, remaining)
                require(fees["read_calls"] < 2048 and fees["read_requested_bytes"] + amount <= READ_CAP,
                        "read_call_and_requested_byte_cap")
                event["requested"] += amount
                fees["read_requested_bytes"] += amount
                fees["read_calls"] += 1
                block = os.read(fd, amount)
                event["returned"] += len(block)
                fees["read_returned_bytes"] += len(block)
                require(len(block) <= amount and fees["read_returned_bytes"] <= READ_CAP,
                        "actual_read_extent")
                if not block:
                    event["eof"] = True
                    break
                chunks.append(block)
                remaining -= len(block)
            last = os.fstat(fd)
            require(metadata(first) == metadata(last) == metadata(os.lstat(path)),
                    "input_identity_changed")
            raw = b"".join(chunks)
            require(event["eof"] and pin(raw) == {"bytes": size, "sha256": sha},
                    "whole_input_EOF_bytes_SHA")
            event["identity"] = metadata(last)
        except BaseException as error:
            prior = error
            event["error"] = failure(error)
            raise
        finally:
            if fd is not None:
                close(fd, event, prior)
        event["complete"] = True
        checkpoint()
        return raw, event["identity"]
    def put(name, value, emergency=False):
        if not emergency:
            checkpoint()
        raw = json_bytes(value)
        ceiling = WRITE_CAP if emergency else WRITE_CAP - FAILURE_RESERVE
        require(fees["write_attempts"] < 6 and fees["write_reserved_bytes"] + len(raw) <= ceiling,
                "output_reservation_cap")
        fees["write_attempts"] += 1
        fees["write_reserved_bytes"] += len(raw)
        event = {"path": str(OUT/name), "bytes": len(raw), "returned": 0, "complete": False}
        write_events.append(event)
        fd, prior = None, None
        try:
            fd = os.open(OUT/name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            view = memoryview(raw)
            while view:
                if not emergency:
                    checkpoint()
                require(fees["write_calls"] < 4096, "write_call_cap")
                fees["write_calls"] += 1
                amount = os.write(fd, view)
                event["returned"] += amount
                fees["write_returned_bytes"] += amount
                require(0 < amount <= len(view) and fees["write_returned_bytes"] <= WRITE_CAP,
                        "actual_output_extent")
                view = view[amount:]
            os.fsync(fd)
            value_stat = os.fstat(fd)
            require(stat.S_ISREG(value_stat.st_mode) and value_stat.st_nlink == 1
                    and value_stat.st_uid == os.geteuid() and value_stat.st_size == len(raw),
                    "created_output_identity")
        except BaseException as error:
            prior = error
            event["error"] = failure(error)
            raise
        finally:
            if fd is not None:
                close(fd, event, prior)
        event["complete"] = True
        return pin(raw)
    def admitted(path, identity):
        key = str(path)
        expected[key] = identity
        raw, meta = read(path, identity["bytes"], identity["sha256"])
        before[key] = {"pin": identity, "metadata": meta}
        return raw
    def progress(kind, value):
        nonlocal active
        checkpoint()
        index = len(returned_rows)
        require(index < 40 and value["name"] == CASE_NAMES[index], "fixed_case_order")
        if kind == "start":
            require(active is None and rows[index]["status"] == "not_run", "one_case_start")
            active = index
            rows[index]["status"] = "started"
            fees["case_start_callbacks"] += 1
        else:
            require(kind == "return" and active == index, "case_return_matches_start")
            require(value == oracle[index], "exact_declared_case_outcome")
            rows[index].update(status="passed", actual=value)
            returned_rows.append(value)
            active = None
            fees["case_return_callbacks"] += 1
        checkpoint()
    class Capture:
        def write(self, text):
            raw = text.encode("utf-8")
            fees["capture_attempted_bytes"] += len(raw)
            require(fees["capture_attempted_bytes"] <= 65536, "fixture_stdout_cap")
            stdout_parts.append(text)
            fees["capture_returned_bytes"] += len(raw)
            return len(text)
        def flush(self):
            checkpoint()
    def module_origins():
        result = {}
        allowed = {str(ROOT/"source/run_fixtures.py"), str(ROOT/"source/policy_column_fixtures_observed.py")}
        allowed.update(str(CANDIDATE/"source"/(name + ".py")) for name in ORDER[:-1])
        allowed.add(str(OVERLAY/"source/policy_column_information_fixtures.py"))
        for name, module in tuple(sys.modules.items()):
            origin = getattr(module, "__file__", None)
            if origin is None:
                continue
            path = os.path.realpath(origin)
            if path.endswith(".pyc"):
                path = importlib.util.source_from_cache(path)
            require(path in allowed or Path(path).is_relative_to(Path("/usr/lib/python3.14")),
                    "module_outside_stdlib_and_frozen_source:" + name)
            result[name] = path
        return result
    modules_before, modules_after = {}, {}
    try:
        require(OUT.parent.resolve(strict=True) == OUT.parent, "owned_output_parent")
        OUT.mkdir(mode=0o700)
        created = True
        require(stat.S_ISDIR(os.lstat(OUT).st_mode)
                and os.lstat(OUT).st_uid == os.geteuid(), "new_owned_output")
        signal.signal(signal.SIGALRM, alarm)
        arm()
        require(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == 1
                and sys.flags.no_site == 1 and sys.flags.dont_write_bytecode == 1,
                "isolated_unoptimized_no_site_no_bytecode")
        require(len(sys.argv) == 3 and sys.argv[1] == "--freeze-sha256"
                and len(sys.argv[2]) == 64, "fixed_CLI")
        require(sys.executable == str(PYTHON[0]) and PYTHON[0].resolve(strict=True) == PYTHON[0]
                and tuple(sys.version_info[:3]) == (3, 14, 4), "frozen_interpreter")
        admitted(PYTHON[0], {"bytes": PYTHON[1], "sha256": PYTHON[2]})
        size = os.lstat(ROOT/"SOURCE_FREEZE.json").st_size
        require(0 < size <= 65536, "freeze_size_cap")
        freeze = json.loads(admitted(ROOT/"SOURCE_FREEZE.json", {"bytes": size, "sha256": sys.argv[2]}))
        require(freeze["schema"] == "hepta.policy-column.fixture-entry-freeze.v1"
                and freeze["root"] == str(ROOT) and set(freeze["files"]) == OWN_NAMES,
                "exact_entry_source_set")
        own = {name: admitted(ROOT/name, identity) for name, identity in freeze["files"].items()}
        require(Path(__file__).absolute() == ROOT/"source/run_fixtures.py", "exact_entry_path")
        cmf_raw = admitted(CANDIDATE/"SOURCE_MANIFEST.json",
                           {"bytes": CANDIDATE_MF[0], "sha256": CANDIDATE_MF[1]})
        cmf = json.loads(cmf_raw)
        require(cmf["root"] == str(CANDIDATE) and len(cmf["files"]) == 13
                and len(cmf["reused_rust_materialized_files"]) == 5, "complete_candidate_declared_files")
        candidate = {}
        for item in cmf["files"]:
            relative = Path(item["path"])
            require(not relative.is_absolute() and ".." not in relative.parts
                    and item["path"] not in candidate, "fixed_candidate_relative_path")
            candidate[item["path"]] = admitted(CANDIDATE/relative,
                {"bytes": item["bytes"], "sha256": item["sha256"]})
        parent = cmf["parent_manifest"]
        require(parent == {"path": str(ROOT.parent/"candidate_v2/SOURCE_MANIFEST.json"),
                           "bytes": 3900, "sha256": "58e4941f8503aafc6a2bde07dea5fcf93d85d8b1169815ddf1a2b78b02d0e5fd"},
                "fixed_v2_rust_dependency_manifest")
        parent_doc = json.loads(admitted(Path(parent["path"]),
                                  {"bytes": parent["bytes"], "sha256": parent["sha256"]}))
        rust_expected = [{"path": str(ROOT.parent/"candidate_v2"/item["path"]),
                          "bytes": item["bytes"], "sha256": item["sha256"]}
                         for item in parent_doc["local_materialized_files"]]
        require(cmf["reused_rust_materialized_files"] == rust_expected, "unchanged_rust_text_map")
        for item in rust_expected:
            admitted(Path(item["path"]), {"bytes": item["bytes"], "sha256": item["sha256"]})
        overlay_doc = json.loads(admitted(OVERLAY/"SOURCE_MANIFEST.json",
                             {"bytes": OVERLAY_MF[0], "sha256": OVERLAY_MF[1]}))
        require(overlay_doc["root"] == str(OVERLAY) and len(overlay_doc["files"]) == 6
                and overlay_doc["parent_manifest"] == {
                    "path": str(CANDIDATE/"SOURCE_MANIFEST.json"),
                    "bytes": CANDIDATE_MF[0], "sha256": CANDIDATE_MF[1]}, "final_fixture_overlay")
        overlay = {}
        for item in overlay_doc["files"]:
            relative = Path(item["path"])
            require(not relative.is_absolute() and ".." not in relative.parts
                    and item["path"] not in overlay, "overlay_relative_path")
            overlay[item["path"]] = admitted(OVERLAY/relative,
                {"bytes": item["bytes"], "sha256": item["sha256"]})
        oracle = json.loads(own["CASE_ORACLE.json"])["cases"]
        require([row["name"] for row in oracle] == list(CASE_NAMES)
                and [row["outcome"] for row in oracle[:32]] == ["return"] * 3 + ["specified_reject"] * 29
                and [row["outcome"] for row in oracle[32:]] ==
                    ["specified_reject", "return"] + ["specified_reject"] * 5 + ["return"],
                "original_32_plus_8_case_plan")
        plan = json.loads(candidate["CASE_PLAN.json"])
        require(plan["original_cases"] + plan["new_cases"] == oracle and plan["total"] == 40,
                "unchanged_original_cases_and_separate_new_cases")
        amended_plan = json.loads(overlay["CASE_PLAN.json"])
        require(amended_plan["original_cases"] + amended_plan["new_cases"] == oracle
                and amended_plan["fixture_amendment"]["old_trace_validator_calls"] == 3,
                "same_40_outcomes_with_self_consistent_index_regression")
        source_admitted = True
        modules_before = module_origins()
        for name in ORDER:
            checkpoint()
            require(name not in sys.modules, "no_preloaded_candidate_module")
            path = (ROOT/"source/policy_column_fixtures_observed.py" if name == ORDER[-1]
                    else CANDIDATE/"source"/(name + ".py"))
            raw = own["source/policy_column_fixtures_observed.py"] if name == ORDER[-1] else candidate["source/" + name + ".py"]
            if name == "policy_column_information_fixtures":
                path = OVERLAY/"source/policy_column_information_fixtures.py"
                raw = overlay["source/policy_column_information_fixtures.py"]
            module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader=None))
            module.__file__ = str(path)
            sys.modules[name] = module
            loaded.append(name)
            fees["source_compiles_attempted"] += 1
            code = compile(raw, str(path), "exec")
            fees["source_compiles_returned"] += 1
            fees["modules_attempted"] += 1
            exec(code, module.__dict__)
            fees["modules_returned"] += 1
        sys.stdout = Capture()
        returned = sys.modules[ORDER[-1]].run(progress)
        sys.stdout = original_stdout
        checkpoint()
        original_report = json.loads("".join(stdout_parts))
        require(returned == 0 and type(returned) is int and active is None
                and returned_rows == oracle and original_report == {
                    "schema": "hepta.policy-column.semantic-fixtures.v1", "synthetic_only": True,
                    "model_or_decoder_runs": 0, "cases": oracle, "complete": True},
                "complete_original_fixture_report")
        work_ok = True
    except BaseException as error:
        primary = failure(error)
        if active is not None:
            rows[active].update(status="failed", first_error=primary)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        sys.stdout = original_stdout
        sys.path[:] = original_path
        work_end_ns = time.monotonic_ns()
    if not created:
        print(json.dumps({"schema": "hepta.policy-column.fixture-create-failed.v1",
                          "first_error": primary, "cases": rows, "output_created": False},
                         sort_keys=True), flush=True)
        return 1
    phase = "final"
    artifacts = {}
    try:
        arm()
        for path, identity in expected.items():
            try:
                _, meta = read(Path(path), identity["bytes"], identity["sha256"])
                after[path] = {"pin": identity, "metadata": meta}
            except BaseException as error:
                if primary is None:
                    primary = failure(error)
                cleanup.append({"phase": "final_input", "path": path, "error": failure(error)})
        try:
            modules_after = module_origins()
        except BaseException as error:
            if primary is None:
                primary = failure(error)
            cleanup.append({"phase": "final_module_scope", "error": failure(error)})
        checkpoint()
        final_inputs_ok = source_admitted and len(before) == 36 and before == after
        ok = work_ok and primary is None and not cleanup and final_inputs_ok
        fixture = {"schema": "hepta.policy-column.fixture-observation.v1", "synthetic_only": True,
                   "cases": rows, "complete_40_with_expected_outcomes": work_ok,
                   "first_error": primary, "cleanup_errors_before_results": list(cleanup),
                   "original_fixture_stdout_utf8": "".join(stdout_parts),
                   "original_complete_report": original_report, "model_or_decoder_runs": 0,
                   "rust_materialized_text_is_compile_evidence": False,
                   "actual_H_terminal_and_finalization_are_separate": True}
        artifacts["FIXTURE_RESULT.json"] = put("FIXTURE_RESULT.json", fixture)
        result = {"schema": "hepta.policy-column.fixture-execution.v1",
                  "pre_finalization_ok": ok, "cases": rows, "first_error": primary,
                  "cleanup_errors_before_result": list(cleanup), "source_admitted": source_admitted,
                  "source_and_interpreter_before": before, "source_and_interpreter_after": after,
                  "module_origins_before": modules_before, "module_origins_after": modules_after,
                  "runtime_scope": "Fixed interpreter SHA and stdlib path containment; not full stdlib-file attestation.",
                  "IO_before_result": dict(fees), "read_events": read_events,
                  "write_events_before_result": list(write_events),
                  "work_elapsed_ns": work_end_ns - START_NS,
                  "elapsed_before_result_ns": time.monotonic_ns() - START_NS,
                  "cpu_before_result_ns": time.process_time_ns() - START_CPU_NS,
                  "limits": {"work_seconds": 20, "final_seconds": 27, "outer_H_seconds": 30,
                             "read_bytes": READ_CAP, "write_bytes": WRITE_CAP,
                             "outer_memory_bytes": 512 << 20, "outer_CPU_percent": 100},
                  "adaptedness_scope": "Only frozen catalog finite-support semantics are tested; real producer/disclosure authentication remains false.",
                  "fraction_accounting": "Original per-export Work caps apply unchanged; no aggregate Fraction count is claimed.",
                  "zero_work": ["model", "decoder", "Rust build", "LP", "exp/log", "subprocess", "network"],
                  "success_requires_external_H_exit_0_and_complete_EOF": True}
        artifacts["RESULT.json"] = put("RESULT.json", result)
        artifacts["OUTPUT_MANIFEST.json"] = put("OUTPUT_MANIFEST.json", artifacts.copy())
        for name, identity in artifacts.items():
            read(OUT/name, identity["bytes"], identity["sha256"])
        names = sorted(p.name for p in OUT.iterdir())
        require(names == sorted(artifacts) and sum(os.lstat(OUT/n).st_size for n in names) <= WRITE_CAP,
                "closed_final_output_inventory")
        checkpoint()
        print(json.dumps({"pre_stdout_ok": ok, "cases_passed": sum(r["status"] == "passed" for r in rows),
                          "not_run": sum(r["status"] == "not_run" for r in rows),
                          "artifacts": artifacts, "IO_after_full_readback": dict(fees),
                          "wall_ns": time.monotonic_ns() - START_NS,
                          "CPU_ns": time.process_time_ns() - START_CPU_NS,
                          "external_H_exit_0_is_required": True}, sort_keys=True), flush=True)
        checkpoint()
        return 0 if ok else 1
    except BaseException as error:
        signal.setitimer(signal.ITIMER_REAL, 0)
        late = failure(error)
        if primary is None:
            primary = late
        note = {"schema": "hepta.policy-column.fixture-finalization-failed.v1",
                "first_error": primary, "late_error": late, "cases": rows,
                "prior_closed_artifacts": artifacts, "cleanup_errors": cleanup,
                "actual_IO_before_failure_record": dict(fees),
                "wall_ns": time.monotonic_ns() - START_NS,
                "actual_outer_exit_must_be_nonzero": True}
        if created:
            # Failure records use the reserved 512 KiB, never overwrite partial files,
            # and never convert a final-deadline violation into success.
            for name, document in (
                ("FIXTURE_RESULT.json", {"schema": "hepta.policy-column.fixture-observation.v1",
                    "synthetic_only": True, "cases": rows, "complete_40_with_expected_outcomes": work_ok,
                    "first_error": primary, "late_error": late,
                    "original_fixture_stdout_utf8": "".join(stdout_parts),
                    "original_complete_report": original_report, "model_or_decoder_runs": 0,
                    "rust_materialized_text_is_compile_evidence": False}),
                ("RESULT.json", {"schema": "hepta.policy-column.fixture-execution.v1",
                    "pre_finalization_ok": False, "cases": rows, "first_error": primary,
                    "late_error": late, "source_admitted": source_admitted,
                    "source_and_interpreter_before": before, "source_and_interpreter_after": after,
                    "IO_before_failure_result": dict(fees), "read_events": read_events,
                    "cleanup_errors": cleanup, "actual_outer_exit_must_be_nonzero": True})):
                if name not in artifacts:
                    try:
                        artifacts[name] = put(name, document, emergency=True)
                    except BaseException as save_error:
                        note.setdefault("failure_record_errors", []).append(
                            {"name": name, "error": failure(save_error)})
            try:
                note["prior_closed_artifacts"] = artifacts.copy()
                put("FINALIZATION_FAILED.json", note, emergency=True)
            except BaseException as save_error:
                note["failure_record_error"] = failure(save_error)
        print(json.dumps(note, sort_keys=True), flush=True)
        return 1
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)

if __name__ == "__main__":
    raise SystemExit(main())
