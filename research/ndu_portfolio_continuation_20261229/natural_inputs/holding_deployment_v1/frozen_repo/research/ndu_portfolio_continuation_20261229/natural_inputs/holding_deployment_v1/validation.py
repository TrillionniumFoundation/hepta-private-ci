"""Independent observations for the executed controller and malformed-result gates."""
from pathlib import Path

import torch

from contract import AXES, HORIZON, MAXIMUM_OWNER_OPERATIONS, MAX_PROGRESS, cleanup_operations, limits, spent
from native_codec import encode, parse


def validate_run(report, execution):
    if not report["passed"]:
        return dict(passed=False,error="execution failed; no successful-model value inferred")
    final = tuple(report["final_progress"])
    expected = spent(final)
    owner = report["owner"]["run"]
    observed = {axis:sum(row[axis] for row in report["observed_model_counters"].values())
                for axis in AXES[:3]}
    observed["output_bytes"] = sum(value.numel()*value.element_size()
        for values in execution.emissions.values() for value in values)
    reserved = {axis:owner["initial"][axis]-owner["remaining"][axis] for axis in AXES}
    if observed != dict(zip(AXES,expected)) or reserved != observed:
        raise ValueError("actual hooks, returned tensor sizes and shared debit disagree")
    if any(not 0 <= owner["remaining"][axis] <= limit for axis,limit in zip(AXES,limits(report["mac_budget"]))):
        raise ValueError("actual hard resource budget exceeded")
    if (len(report["slots"]) != HORIZON
            or owner["used_operations"] != 1+HORIZON+sum(final)+cleanup_operations(final)
            or owner["used_operations"] > MAXIMUM_OWNER_OPERATIONS):
        raise ValueError("actual horizon or shared owner-operation budget exceeded")
    for progress, maximum, kind in zip(final,MAX_PROGRESS,("text","image","speech")):
        if report["completed"][kind] != (progress == maximum):
            raise ValueError("cleanup stop was mistaken for task completion")
    return dict(passed=True,observed_cost=observed,reserved_cost=reserved,
        owner_operations=owner["used_operations"],same_horizon_slots=HORIZON,
        real_commitment_before_tensor_return=True)


def reference_comparison(execution, references):
    """Run only after all policies have closed; none of these values guide actions."""
    result = {}
    for kind, process in execution.processes.items():
        history = process.payload["history"]
        if kind == "text":
            if history != references[kind]["history"][:len(history)]:
                raise ValueError("scheduled own-token generation differs from source-direct reference")
            result[kind] = dict(emissions_checked=len(history),byte_prefix_exact=True)
        else:
            maximum = 0.0
            for emission in history:
                target = references[kind]["reconstruction"]
                if emission.shape != target.shape or emission.dtype != target.dtype:
                    raise ValueError("scheduled real reconstruction has wrong tensor contract")
                maximum = max(maximum,float((emission.double()-target.double()).abs().max()))
            if maximum != 0.0:
                raise ValueError("scheduled one-shot decoder differs from source-direct reference")
            result[kind] = dict(emissions_checked=len(history),maximum_absolute_error=maximum)
    return result


def rejected_output_cases(execution, include_contradictory_state=False):
    if execution.solution is None:
        return []
    path = Path(execution.public)/"native_plan"/"stdout.tsv"
    raw = path.read_bytes()
    input_raw = encode(execution.graph)
    lines = raw.decode("ascii").splitlines()
    bad = {}
    changed = lines.copy()
    parts = changed[1].split("\t")
    parts[1] = ("0" if parts[1][0] != "0" else "1") + parts[1][1:]
    changed[1] = "\t".join(parts)
    bad["immutable_objective"] = ("\n".join(changed)+"\n").encode()
    changed = lines.copy()
    parts = changed[2].split("\t")
    parts[1] = "0"*64
    changed[2] = "\t".join(parts)
    bad["exact_input_digest"] = ("\n".join(changed)+"\n").encode()
    bad["truncated_result"] = raw[:-30]
    changed = lines.copy()
    changed[6] = "AUTHORITY\tALLOW"
    bad["native_grants_authority"] = ("\n".join(changed)+"\n").encode()
    changed = lines.copy()
    parts = changed[5].split("\t")
    parts[-1] = "10000001"
    changed[5] = "\t".join(parts)
    bad["work_cap_exceeded"] = ("\n".join(changed)+"\n").encode()
    if include_contradictory_state:
        changed = lines.copy()
        found = False
        for index,line in enumerate(changed):
            parts = line.split("\t")
            if parts[0] == "STATE" and parts[1] != "0" and parts[3] != "-" and float(parts[5]) < 0:
                parts[6:8] = ["0.00000000000000000e0"]*2
                changed[index] = "\t".join(parts)
                found = True
                break
        if not found:
            raise ValueError("fixed graph lacks nonroot decision for contradiction probe")
        bad["optimal_policy_enclosures_contradict"] = ("\n".join(changed)+"\n").encode()
    rows = []
    for name, value in bad.items():
        try:
            parse(value,execution.graph,input_raw)
        except ValueError as error:
            rows.append(dict(name=name,rejected=True,reason=str(error)))
        else:
            raise ValueError("mutated native output was accepted: "+name)
    return rows
