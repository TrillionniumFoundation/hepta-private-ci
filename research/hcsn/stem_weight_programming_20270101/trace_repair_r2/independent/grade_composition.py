"""Offline world/effect/attempt grading; no model, Session or solver imports."""
import argparse
from fractions import Fraction
import hashlib
import itertools
import json
import math
from pathlib import Path
import traceback


def need(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def grade(raw, protocol):
    trials, current = {}, None
    expected = {(s, a, b, k, arm) for s, a, b, k, arm in itertools.product(
        protocol["geometry_name_seeds"], protocol["suppressed_attempts_per_stage"],
        protocol["suppressed_attempts_per_stage"], protocol["workflow_attempt_budgets"], protocol["arms"])}
    for line, raw_line in enumerate(raw.splitlines(), 1):
        row = json.loads(raw_line); op = row["operation"]
        if op == "trial_start":
            key = (row["seed"], *row["suppressed"], row["budget"], row["arm"])
            need(current is None and key in expected and key not in trials, f"trial matrix at line {line}")
            current = dict(key=key, trial=row["trial"], targets=row["targets"], model=row["model_id"],
                world=0, spent=0, attempts=[0,0], stage=None, sessions=set(), pending=None,
                dispatch=None, blocked=False, owner=None, last_revision=0, stages=[])
            continue
        c = current
        need(c is not None and row["trial"] == c["trial"], "mixed trial records")
        budget, suppressed = c["key"][3], c["key"][1:3]
        if op == "stage_start":
            need(c["stage"] is None and not c["blocked"] and c["pending"] is None and row["stage"] == c["world"] < 2, "stage restart or false dependency")
            remaining = budget-c["spent"]
            need(remaining > 0 and row["remaining"] == remaining and row["cap"] == min(2,remaining), "shared budget refreshed")
            owner = row["owner"]
            need(owner["session_id"] not in c["sessions"] and owner["attempts"] == 0 and owner["pending"] is None, "fresh session boundary")
            c.update(stage=row["stage"], cap=row["cap"], owner=owner)
            c["sessions"].add(owner["session_id"])
        elif op in ("observe", "pending_observe"):
            need(row["stage"] == c["stage"], "observation stage")
            frame, owner, proposal = row["frame"], row["owner"], row["proposal"]
            need(frame["revision"] > c["last_revision"] and frame["observed_ns"] == frame["revision"]*protocol["frame_tick_ns"], "synthetic clock frontier")
            c["last_revision"] = frame["revision"]
            need(owner["session_id"] == c["owner"]["session_id"], "owner changed within stage")
            if op == "pending_observe":
                need(proposal is None and c["pending"] is not None and owner["pending"] == c["pending"] and not owner["state"][2] and not owner["state"][3], "pending duplicated or prematurely ended")
            elif proposal is not None:
                need(c["pending"] is None and c["world"] == c["stage"] and proposal["frame"] == frame and owner["pending"] == proposal, "proposal context")
                stage = c["stage"]; target = c["targets"][stage]
                need(proposal["node"] == target and frame["nodes"].count(target) == 1 and proposal["model_id"] == c["model"], "independent target uid/frame")
                x0,y0,x1,y1 = target["bounds"]; x,y = proposal["point"]
                need(all(type(z) in (int,float) and math.isfinite(z) for z in (x,y)) and x0<x<x1 and y0<y<y1, "independent target geometry")
                c["attempts"][stage] += 1; c["spent"] += 1
                need(c["attempts"][stage] <= c["cap"] and c["spent"] <= budget and proposal["ordinal"] == c["attempts"][stage] == owner["attempts"], "attempt ledger")
                need(proposal["session_id"] == owner["session_id"], "proposal session")
                c["pending"] = proposal
            else:
                need(owner["pending"] is None and owner["attempts"] == c["attempts"][c["stage"]], "nonproposal spent an attempt")
            c["owner"] = owner
        elif op == "dispatch":
            stage = c["stage"]
            need(c["pending"] == row["proposal"] and c["pending"] is not None and c["dispatch"] is None and row["stage_before"] == stage == c["world"], "dispatch without unique pending")
            actual_effect = c["attempts"][stage] > suppressed[stage]
            need(row["dispatched"] is actual_effect and row["explicit_suppression"] is (not actual_effect) and row["world_changed"] is actual_effect, "effect differs from environment schedule")
            c["world"] += int(actual_effect)
            need(row["stage_after"] == c["world"] and row["stage_attempt"] == c["attempts"][stage] and row["total_spent"] == c["spent"], "world transition ledger")
            c["dispatch"] = row
        elif op == "feedback":
            need(c["pending"] is not None and c["dispatch"] is not None and row["stage"] == c["stage"], "feedback without effect receipt")
            effect = c["dispatch"]["world_changed"]
            owner = row["owner"]
            need(row["outcome"] == ("verified" if effect else "no_effect") and row["observed_revision"] == c["last_revision"] > c["pending"]["frame"]["revision"], "feedback causal truth")
            need(owner["pending"] is None and owner["session_id"] == c["pending"]["session_id"] and owner["attempts"] == c["attempts"][c["stage"]], "feedback lost task identity or attempts")
            need(bool(owner["state"][2]) == effect and "act" not in owner["output"], "false completion or action in feedback")
            c.update(pending=None, dispatch=None, owner=owner)
        elif op == "stage_end":
            owner = c["owner"]
            need(row["stage"] == c["stage"] and c["pending"] is None and row["cap"] == c["cap"] and row["attempts"] == c["attempts"][c["stage"]] and row["completed"] == bool(owner["state"][2]) and row["failed"] == bool(owner["state"][3]) and row["pending"] is False, "stage terminal mismatch")
            need(not row["completed"] or c["world"] == c["stage"]+1, "stage completed without effect")
            c["stages"].append({k:row[k] for k in ("stage","cap","attempts","completed","failed","pending")})
            c["blocked"] = not row["completed"]; c["stage"] = None
        elif op == "trial_end":
            result = row["result"]
            need(c["stage"] is None and c["pending"] is None and result["attempts"] == c["spent"] and result["completed_stages"] == c["world"] and result["completed"] == (c["world"] == 2), "trial result contradicts actual world")
            need(result["native_calls"] == 0, "unexpected native declaration")
            trials[c["key"]] = dict(completed=c["world"]==2, completed_stages=c["world"], attempts=c["spent"], stages=c["stages"])
            current = None
        else:
            raise ValueError("undeclared trace operation")
    need(current is None and set(trials) == expected, "incomplete frozen matrix")
    totals = {arm:dict(workflows=0, completed=0, attempts=0) for arm in protocol["arms"]}
    for key,value in trials.items():
        total = totals[key[-1]]; total["workflows"] += 1
        total["completed"] += int(value["completed"]); total["attempts"] += value["attempts"]
    regressions, differences = [], []
    for key in trials:
        if key[-1] != "candidate":
            continue
        parent, candidate, direct = (trials[key[:-1]+(arm,)] for arm in ("parent","candidate","direct"))
        if parent["completed"] and not candidate["completed"]: regressions.append(list(key[:-1]))
        if candidate != direct: differences.append(list(key[:-1]))
    gain = totals["candidate"]["completed"]-totals["parent"]["completed"]
    cost = totals["candidate"]["attempts"]-totals["parent"]["attempts"]
    return dict(status="verified", totals=totals, candidate_success_regressions=regressions,
        candidate_direct_behavior_differences=differences, delta_completed=gain, delta_attempts=cost,
        finite_panel_utility_expression=f"({gain} - c*{cost}) / {totals['parent']['workflows']}",
        positive_gain_cost_threshold=str(Fraction(gain,cost)) if cost>0 else None,
        net_utility_certified=False, application_runs=0, model_imports=0, solver_imports=0,
        declared_contracts=protocol["logical_contracts"], geometry_variants=protocol["geometry_name_variants_per_contract"])


def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--trace",required=True); parser.add_argument("--output",required=True)
    args=parser.parse_args(); output=Path(args.output); output.mkdir(parents=True,exist_ok=False)
    paths=dict(trace=Path(args.trace), protocol=Path(__file__).with_name("COMPOSITION_PROTOCOL.json"), script=Path(__file__))
    raw={k:p.read_bytes() for k,p in paths.items()}; before={k:digest(v) for k,v in raw.items()}
    try: report=grade(raw["trace"],json.loads(raw["protocol"]))
    except Exception: report=dict(status="failed",failure=traceback.format_exc())
    report.update(before_sha256=before,after_sha256={k:digest(p.read_bytes()) for k,p in paths.items()})
    if report["after_sha256"]!=before: report.update(status="failed",failure="grading inputs changed")
    (output/"RESULT.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    print(json.dumps(report,sort_keys=True)); return 0 if report["status"]=="verified" else 1


if __name__=="__main__":
    raise SystemExit(main())
