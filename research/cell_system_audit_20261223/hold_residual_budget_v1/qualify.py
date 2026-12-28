"""First-run lifecycle qualification; fixed roster, no parameter search."""
import argparse
import dataclasses
from fractions import Fraction as F
import gzip
import hashlib
import importlib
import json
from pathlib import Path
import platform
import shutil
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
AUDIT = HERE.parent
SOURCES = ("counted_hold.py", "residual_budget.py", "qualify.py", "PROTOCOL.json",
           "THEORY_ZH.md", "REFERENCE_PINS.json", "BASELINE_RECORDS.json")
PROJECTION = ("status", "action", "candidate", "lower", "upper", "candidate_gap_upper",
              "normalized_regret_upper", "repeated_regret_upper", "positive_mass", "semantic_context")


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def encode(value):
    if type(value) is F:
        return str(value)
    if dataclasses.is_dataclass(value):
        return encode(dataclasses.asdict(value))
    if isinstance(value, dict):
        return {str(key): encode(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(item) for item in value]
    return value


def write_json(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(encode(value), stream, sort_keys=True, indent=2)
        stream.write("\n")


def identities(root, names):
    return {name: dict(bytes=(root/name).stat().st_size,
                       sha256=hashlib.sha256((root/name).read_bytes()).hexdigest()) for name in names}


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    (output/"base").mkdir()
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    protocol = json.loads((HERE/"PROTOCOL.json").read_bytes())
    pins = json.loads((HERE/"REFERENCE_PINS.json").read_bytes())
    source_before, refs_before = identities(HERE, SOURCES), identities(AUDIT, pins["files"])
    write_json(output/"SOURCE_BEFORE.json", source_before)
    write_json(output/"REFERENCES_BEFORE.json", refs_before)
    shutil.copyfile(HERE/"PROTOCOL.json", output/"PROTOCOL_AT_START.json")
    for name in SOURCES:
        target = output/"source_snapshot"/name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(HERE/name, target)
    report = dict(schema="hepta.hold-residual-budget.qualification.v1", status="FAIL",
                  planned=protocol["planned"], native_calls=0, training=0, T_D_E_reads=0,
                  owner_calls=0, new_reference_oracle_calls=0, automatic_retry=False)
    counts = dict(roster_rows=0, generic_calls=0, generic_completed=0, generic_rejected=0,
                  claimed_optional_attempts=0, reused_claim_rejections=0, hold_attempts=0,
                  merge_attempts=0, natural_complete_merges=0)
    active, completed_by_name, sequence = None, {}, 0
    tested, original_merge = None, None
    with gzip.open(output/"RECORDS.jsonl.gz", "xt", encoding="utf-8") as stream:
        def record(kind, **values):
            nonlocal sequence
            sequence += 1
            row = dict(sequence=sequence, kind=kind, **values)
            stream.write(json.dumps(encode(row), sort_keys=True)+"\n")
            stream.flush()

        def progress(row, phase):
            nonlocal active
            active = dict(row=row, phase=phase, counts=dict(counts))
            (output/"PROGRESS.json").write_text(json.dumps(encode(active), sort_keys=True, indent=2)+"\n")
            record("progress", **active)

        try:
            require(__debug__, "qualification refuses optimized mode")
            require(refs_before == pins["files"], "exact old seven source identities")
            require(source_before["BASELINE_RECORDS.json"]["sha256"] == pins["baseline_record_sha256"],
                    "unchanged original retained rows")
            baseline = json.loads((HERE/"BASELINE_RECORDS.json").read_bytes())
            old = {(row["fixture"], row["params"]["max_work"]): row for row in baseline["rows"]}
            require(len(old) == 7 and len(protocol["roster"]) == 20, "fixed small roster")
            sys.path.insert(0, str(HERE.parents[2]))
            prefix = "research.cell_system_audit_20261223."
            tested = importlib.import_module(prefix+"hold_residual_budget_v1.residual_budget")
            cases = importlib.import_module(prefix+"discounted_tail_v1.qualification_cases")
            finite = importlib.import_module(prefix+"finite_future_v1.finite_future")
            moments = importlib.import_module(prefix+"moment_future_v1.moment_future")
            for module, relative in ((tested, "hold_residual_budget_v1/residual_budget.py"),
                                     (cases, "discounted_tail_v1/qualification_cases.py"),
                                     (finite, "finite_future_v1/finite_future.py"),
                                     (moments, "moment_future_v1/moment_future.py")):
                require(Path(module.__file__).resolve() == (AUDIT/relative).resolve(), "module source identity")
            original_merge = tested._merge
            require(tested.KAPPA == 6 and tested.POST_RESERVE == 64
                    and tested.FAILURE_TRIGGER_RESERVE == 1, "frozen reservations")
            fixtures = cases.fixtures()
            record("preflight", source=source_before, references=refs_before, python=sys.version,
                   platform=platform.platform(), scientific_inputs_unchanged=True)
            for row in protocol["roster"]:
                progress(row, "before_generic_or_interface")
                kind, name = row["kind"], row["name"]
                if kind in ("repeat", "foreign"):
                    retained = completed_by_name[row["reuse"]]
                    details = []
                    calls = ((lambda: tested.try_hold_refinement(retained), ValueError),) if kind == "repeat" else (
                        (lambda: tested.CompletedGeneric(), TypeError),
                        (lambda: tested.try_hold_refinement(retained.result), ValueError))
                    for call, error_type in calls:
                        try:
                            call()
                        except error_type as error:
                            details.append(dict(type=type(error).__name__, message=str(error)))
                        else:
                            raise AssertionError("unowned or already claimed completion accepted")
                    if kind == "repeat":
                        counts["reused_claim_rejections"] += 1
                    record("interface_rejection", name=name, outcome=row["expected"],
                           exceptions=details, extra_generic_calls=0)
                    counts["roster_rows"] += 1
                    continue
                params = dict(protocol["common"], **row.get("overrides", {}))
                params["max_work"] = row["max_work"]
                for key in ("discount", "cost", "root_mass", "epsilon"):
                    params[key] = F(1, 1 << 2045) if params[key] == "1/(2**2045)" else F(params[key])
                if kind in ("cycle_work", "cycle_bits"):
                    cycle = protocol["cycle"]
                    params.update(model=finite.Model(tuple(finite.Edge(*edge[:-1], F(edge[-1]))
                                                           for edge in cycle["edges"]), cycle["payload_scale"]),
                                  belief=moments.MomentBelief(1, (moments.TagMoments(
                                      0, tuple(F(value) for value in cycle["initial_moments"]["values"])),)),
                                  memory=finite.Memory(), payload=0)
                else:
                    params.update(cases.inputs(fixtures[row["fixture"]]))
                request = tested.Request(**params)
                counts["generic_calls"] += 1
                try:
                    completed = tested.complete_generic(request)
                except (finite.BudgetExceeded, ValueError) as error:
                    require(kind in ("generic_reject", "zero_gamma_reject"), "unexpected generic rejection")
                    if kind == "generic_reject":
                        expected = old[0, 128]["attempts"][0]
                        require(type(error).__name__ == expected["exception_type"]
                                and str(error) == expected["exception"], "original B128 failure retained")
                    else:
                        require(type(error) is ValueError and "discount below one" in str(error),
                                "gamma=1 rejected even with zero mass")
                    counts["generic_rejected"] += 1
                    record("generic_rejection", name=name, params=request, outcome=row["expected"],
                           exception_type=type(error).__name__, message=str(error),
                           partial_work_units=None, generic_completed=False, hold_started=False,
                           traceback=traceback.format_exc())
                    counts["roster_rows"] += 1
                    continue
                require(kind not in ("generic_reject", "zero_gamma_reject"), "expected generic rejection returned")
                counts["generic_completed"] += 1
                completed_by_name[name] = completed
                base_encoded = encode(completed.result)
                # Close this independent evidence file before any optional attempt.
                write_json(output/"base"/(name+".json"), dict(request=request, base=completed.result,
                    contract=completed.contract, generic_work_units=completed.generic_work_units,
                    call_timing=completed.generic_timing))
                progress(row, "base_saved_before_optional")
                if kind == "original":
                    require(base_encoded == old[row["fixture"], row["max_work"]]["attempts"][0]["result"],
                            "exact original generic value and counters")
                if kind in ("context_fault", "epsilon_fault"):
                    changed = dataclasses.replace(request, **({"payload": 1} if kind == "context_fault"
                                                               else {"epsilon": F(1)}))
                    object.__setattr__(completed, "request", changed)  # Explicit host corruption fixture.
                if kind == "merge_bits_fault":
                    def injected(current, hold, meter):
                        normal, calls = meter.checked, 0
                        def checked(value):
                            nonlocal calls
                            returned = normal(value)
                            calls += 1
                            if calls == 3:
                                normal(F(1 << 4096))
                            return returned
                        meter.checked = checked
                        return original_merge(current, hold, meter)
                    tested._merge = injected
                elif kind in ("merge_internal_fault", "merge_work_fault"):
                    def injected(current, hold, meter):
                        for _ in range(65 if kind == "merge_work_fault" else 1):
                            meter.charge("comparisons")
                        raise ArithmeticError("declared host-only internal merge fault")
                    tested._merge = injected
                wall = time.perf_counter_ns()
                try:
                    outcome = tested.try_hold_refinement(completed)
                finally:
                    tested._merge = original_merge
                counts["claimed_optional_attempts"] += 1
                if outcome.hold_receipt is not None:
                    counts["hold_attempts"] += 1
                if outcome.merge_receipt is not None:
                    counts["merge_attempts"] += 1
                record("refinement_returned", name=name, original_request=request, outcome=outcome,
                       total_optional_call_wall_ns=time.perf_counter_ns()-wall,
                       base_saved_before_optional=True, fixture=row.get("host_fixture"),
                       base_object_retained=outcome.base is completed.result,
                       selected_is_base=outcome.selected is completed.result)
                require(outcome.base is completed.result and encode(outcome.base) == base_encoded,
                        "original independently completed generic untouched")
                require(outcome.refinement_status == row["expected"], "frozen refinement outcome")
                account = dict(outcome.accounting)
                require(account["total_work_units"] == sum(account[key] for key in (
                    "generic_work_units", "orchestration_work_units", "hold_work_units", "merge_work_units")),
                    "complete cost includes all charged optional work")
                require(account["budget_respected"] and account["total_work_units"] <= request.max_work,
                        "original shared numeric budget")
                require(account["orchestration_work_units"] == len(outcome.admission_checkpoints)
                        and outcome.admission_checkpoints == tested.ADMISSION_CHECKPOINTS[:len(outcome.admission_checkpoints)],
                        "explicit kappa prefix")
                if outcome.refinement_status != "complete":
                    require(outcome.selected is outcome.base, "failure/skip cannot replace base")
                else:
                    counts["natural_complete_merges"] += 1
                    require(outcome.selected.lower == outcome.base.lower
                            and all(lo <= new <= old for lo, new, old in
                                    zip(outcome.base.lower, outcome.selected.upper, outcome.base.upper, strict=True)),
                            "complete interval inclusion")
                    require(outcome.selected.candidate_gap_upper <= outcome.base.candidate_gap_upper,
                            "same-base gap cannot increase")
                if "selected_status" in row:
                    require(outcome.selected.status == row["selected_status"], "selected outer status")
                if "selected_action" in row:
                    require(outcome.selected.action == row["selected_action"], "actual selected action or no action")
                if outcome.selected.status == "unresolved":
                    require(outcome.selected.action is None, "unresolved cannot become an executable action")
                if kind == "original" and row["max_work"] == 512:
                    previous = old[row["fixture"], 512]["attempts"][1]["result"]
                    require({key: encode(getattr(outcome.selected, key)) for key in PROJECTION}
                            == {key: previous[key] for key in PROJECTION},
                            "original completed refinement semantic parity")
                    require(encode(outcome.hold_receipt.value) == previous["hold"],
                            "all HOLD moments/costs/success counters unchanged")
                if kind in ("cycle_work", "cycle_bits"):
                    require(outcome.base.status == "unresolved" and outcome.base.action is None
                            and completed.generic_work_units == 42, "fixed cycle base completed")
                    failed = dict(outcome.hold_receipt.counters)
                    require(outcome.hold_receipt.value is None and outcome.merge_receipt is None,
                            "partial HOLD never consumed")
                    if kind == "cycle_work":
                        require(account["hold_cap"] == 143 and failed["work_units"] == 144,
                                "HOLD work refusal includes the +1 triggering checkpoint")
                    else:
                        require(failed["peak_checked_scalar_bits"] == 6136
                                and failed["work_units"] <= account["hold_cap"],
                                "fixed paper gamma creates the declared checked-bit failure")
                if kind in ("context_fault", "epsilon_fault"):
                    require(outcome.hold_receipt is None and outcome.merge_receipt is None,
                            "bad binding has no optional numerical work")
                if kind == "epsilon_preserved":
                    require(outcome.base.status == "epsilon_action" and outcome.base.action == 0
                            and completed.contract[1] == F(1), "original epsilon actually used and bound")
                if kind.startswith("merge_"):
                    require(outcome.hold_receipt.status == "complete" and outcome.merge_receipt.value is None,
                            "only the deliberately incomplete merge was rejected")
                    partial = dict(outcome.merge_receipt.counters)
                    if kind == "merge_bits_fault":
                        require(partial["work_units"] == 9 and partial["peak_checked_scalar_bits"] == 4097,
                                "partial merge checked-bit cost retained")
                    elif kind == "merge_work_fault":
                        require(partial["work_units"] == 65, "merge trigger +1 consumes failure reserve")
                    else:
                        require(partial["work_units"] == 1 and outcome.merge_receipt.error_type == "ArithmeticError",
                                "internal error is distinct from resource exhaustion")
                counts["roster_rows"] += 1
            for key, actual in counts.items():
                require(actual == protocol["planned"][key], "frozen aggregate count: " + key)
            report["status"] = "PASS"
        except BaseException:
            report["error"] = traceback.format_exc()
            record("qualification_failure", active=active, counts=counts, traceback=report["error"])
        finally:
            if tested is not None and original_merge is not None:
                tested._merge = original_merge
            source_after, refs_after = identities(HERE, SOURCES), identities(AUDIT, pins["files"])
            write_json(output/"SOURCE_AFTER.json", source_after)
            write_json(output/"REFERENCES_AFTER.json", refs_after)
            report["identity_unchanged"] = source_before == source_after and refs_before == refs_after
            if not report["identity_unchanged"]:
                report["status"] = "FAIL"
            report.update(counts=counts, last_active=active, records_before_terminal=sequence)
            record("terminal", status=report["status"], counts=counts,
                   identity_unchanged=report["identity_unchanged"])
    report.update(wall_ns=time.perf_counter_ns()-started, process_cpu_ns=time.process_time_ns()-cpu,
                  timing_endpoint="after raw stream close, before RESULT serialization",
                  raw_record_count=sequence)
    write_json(output/"RESULT.json", report)
    print(json.dumps({key: report[key] for key in ("status", "counts", "identity_unchanged")}, sort_keys=True))
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    run(parser.parse_args().output)



