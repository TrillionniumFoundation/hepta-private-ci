"""One fixed candidate cohort; all originals precede independent reference import."""
from fractions import Fraction
import time
import numpy as np
from direct13_candidate_checks import check_case
from direct13_records import exception_record, RunDeadline


def _build(spec, core):
    modalities = tuple(core.Modality(m["modality_id"], tuple(m["label_ids"]),
        tuple(m["context_ids"]), np.asarray(m["features"], dtype=np.float64),
        np.asarray(m["baseline_mass"], dtype=np.float64)) for m in spec["modalities"])
    nodes = tuple(core.JointLeaf(tuple(n["contexts"]), tuple(n["outcomes"]))
        if n["kind"] == "leaf" else core.Chance(tuple(n["children"]),
            tuple(Fraction(a, b) for a, b in n["probabilities"])) for n in spec["nodes"])
    problem = core.Problem(spec["task_id"], spec["law_id"], spec["utility_id"],
        tuple(spec["model_ids"]), modalities, tuple(Fraction(a, b) for a, b in spec["eta"]),
        nodes, tuple(Fraction(a, b) for a, b in spec["fees"]),
        Fraction(*spec["epsilon"]), Fraction(*spec["root_edit_rate"]))
    theta = tuple(np.asarray(a, dtype=np.float64) for a in spec["theta"])
    weights = np.asarray(spec["weights"], dtype=np.float64)
    return problem, theta, weights


def _planned_fault(spec, event, payload):
    code = spec["fault"]
    return ((code == "DOMAIN_AT_RETURN_1" and event == "evaluation_return"
             and payload["index"] == 1)
        or (code == "BUDGET_AT_ITERATION" and event == "iteration")
        or (code == "BUDGET_AT_FAILURE_2" and event == "evaluation_failure"
            and payload["index"] == 2))


def run_one(spec, core, contract, writer, clock, ledger, context):
    clock.check()
    case_id = spec["case_id"]
    active = dict(case_id=case_id, phase="BUILD", events=[], work=None)
    context["active_case"] = active
    problem, theta, weights = _build(spec, core)
    original = dict(case_id=case_id, specification=spec,
                    problem=problem, theta=theta, weights=weights)
    input_pin = writer.save(case_id + "_INPUT.json", original)
    active.update(phase="PREPARE", input=input_pin)
    ledger["prepare_calls"] += 1
    prepared = core.prepare(problem)
    active["prepared"] = prepared
    prepared_pin = writer.save(case_id + "_PREPARED.json", prepared)
    work = core.Work(spec["cap"], clock.deadline_ns)
    events, injected = [], []
    result, error = None, None

    def record(event, payload):
        clock.check()
        if len(events) >= 128:
            raise RuntimeError("per-case event bound")
        if event == "evaluation_intent":
            if ledger["evaluation_entries"] + work.attempts >= 79:
                raise RuntimeError("global evaluation entry cap before science")
        number = len(events)
        active.update(phase=event, work=work.record(), pending_event=payload)
        pin = writer.save(case_id + "_E" + str(number).zfill(3) + "_" + event + ".json",
                          dict(case_id=case_id, event=event, payload=payload))
        events.append(dict(event=event, payload=payload, pin=pin))
        active["events"] = [dict(event=e["event"], pin=e["pin"]) for e in events]
        active["pending_event"] = None
        if _planned_fault(spec, event, payload):
            if injected:
                raise AssertionError("fixed recorder fault repeated")
            fault_type = (contract.DomainViolation if spec["fault"] == "DOMAIN_AT_RETURN_1"
                          else contract.BudgetStop)
            fault = fault_type("predeclared direct13 recorder fault " + case_id)
            fault_pin = writer.save(case_id + "_FAULT_INTENT.json",
                dict(case_id=case_id, event=event, fault=spec["fault"],
                     exception_type=type(fault).__name__, science_work=work.record()))
            active["fault_intent"] = fault_pin
            injected.append(fault)
            raise fault

    active["phase"] = "PUBLIC_CALL"
    active["work"] = work.record()
    call_pin = writer.save(case_id + "_CALL_INTENT.json", dict(api=spec["api"],
        mode=spec["mode"], cap=spec["cap"], deadline_ns=clock.deadline_ns,
        input=input_pin, prepared=prepared_pin))
    try:
        if spec["api"] == "optimize":
            ledger["public_calls"] += 1
            result = core.optimize(prepared, theta, weights, work, mode=spec["mode"],
                steps=spec["steps"], step_size=spec["step_size"], record=record)
        else:
            if ledger["evaluation_entries"] + work.attempts >= 79:
                raise RuntimeError("global evaluation entry cap before direct call")
            ledger["public_calls"] += 1
            result = core.evaluate(prepared, theta, weights, work)
            record("direct_return", dict(result=result))
    except BaseException as caught:
        error = caught
        active["error"] = exception_record(caught)
        active["work"] = work.record()
        planned_retention = bool(injected) and (caught is injected[0]
            or getattr(caught, "ndu_retention_secondary", None) is injected[0])
        if (clock.expired or work.expired or time.monotonic_ns() >= clock.deadline_ns
                or isinstance(caught, RunDeadline) or not isinstance(caught, Exception)):
            clock.expired = True
            raise
        if (writer.first_error is not None
                or (getattr(caught, "ndu_retention_failure", False) and not planned_retention)):
            raise
    finally:
        snapshot = work.record()
        active["work"] = snapshot
        ledger["evaluation_entries"] += snapshot["attempts"]
        ledger["evaluation_completed"] += snapshot["completed"]
        ledger["inverse_steps"] += snapshot["inverse_steps"]
        ledger["logit_macs"] += snapshot["logit_macs"]
    clock.check()
    if ledger["evaluation_entries"] > 79:
        raise AssertionError("global evaluation cap")
    checks = check_case(spec, prepared, theta, weights, result, error,
                        work.record(), events, injected)
    outcome = dict(case_id=case_id, returned=error is None, result=result,
        error=None if error is None else exception_record(error), work=work.record(),
        checks=checks, passed=all(c["passed"] for c in checks),
        input=input_pin, prepared=prepared_pin, public_call_intent=call_pin,
        events=[dict(event=e["event"], index=e["payload"].get("index"), pin=e["pin"])
                for e in events], injected_faults=len(injected),
        source_scope="SYNTHETIC_BINARY64_DIAGNOSTIC_ONLY")
    output_pin = writer.save(case_id + "_OUTCOME.json", outcome)
    active.update(phase="RETAINED", outcome=output_pin)
    if not outcome["passed"] and "first_failed_case" not in context:
        context["first_failed_case"] = dict(case_id=case_id, outcome=output_pin)
    return dict(case_id=case_id, input=input_pin, prepared=prepared_pin,
                outcome=output_pin, events=outcome["events"], passed=outcome["passed"])


def run_candidates(specs, core, contract, writer, clock, context):
    ledger = dict(public_calls=0, prepare_calls=0, evaluation_entries=0,
                  evaluation_completed=0, inverse_steps=0, logit_macs=0)
    context["candidate_ledger"] = ledger
    rows = []
    context["candidate_cases"] = rows
    for spec in specs:
        clock.check()
        rows.append(run_one(spec, core, contract, writer, clock, ledger, context))
    checks = [
        dict(name="fourteen_public_calls", passed=ledger["public_calls"] == 14),
        dict(name="fourteen_preparations", passed=ledger["prepare_calls"] == 14),
        dict(name="twenty_four_entries", passed=ledger["evaluation_entries"] == 24),
        dict(name="twenty_one_completed", passed=ledger["evaluation_completed"] == 21),
        dict(name="hard_global_cap", passed=ledger["evaluation_entries"] <= 79)]
    pair = {}
    for row in rows:
        if row["case_id"] in ("C06A", "C06B"):
            saved = writer.read(row["outcome"])
            value = saved.get("result")
            if type(value) is dict and value.get("kind") == "dataclass":
                encoded = value["fields"]["value"]
                pair[row["case_id"]] = float.fromhex(encoded["float_hex"])
    risk_gap = (pair["C06B"] - pair["C06A"] if set(pair) == {"C06A", "C06B"} else None)
    checks.append(dict(name="paired_joint_risk_difference",
        passed=risk_gap is not None and risk_gap > 1e-4, observed_gap=risk_gap))
    inventory = dict(cases=rows, ledger=ledger, checks=checks,
        passed=all(r["passed"] for r in rows) and all(c["passed"] for c in checks),
        candidate_originals=[dict(p) for p in writer.saved],
        reference_loaded=False, fixed_reference_targets=13,
        all_originals_complete_words=True, exact_global_gap=None,
        natural_model_claim=False, execution_permission="DENY_ALL")
    seal = writer.save("CANDIDATE_ORIGINALS_SEAL.json", inventory)
    for pin in inventory["candidate_originals"]:
        writer.read(pin)
    context["active_case"] = None
    context["candidate_seal"] = seal
    return inventory, seal
