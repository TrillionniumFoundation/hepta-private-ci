"""Reconcile evidence from the frozen Hepta commit without rerunning inference."""
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys

HEAD = "24bc6b3d7f50cb6fad647b50b2218c488c79b545"
FILES = {
    "experiments/multimodal_output_portfolio/baseline_policy_guard_20261229/actual/exact/results/QUALIFICATION.json": "46dfebdee992a253bd58be2da2d970a10aacea42",
    "experiments/multimodal_output_portfolio/baseline_policy_guard_20261229/actual/replay/results/REPLAY_QUALIFICATION.json": "465f735a94497fc21d092f34002696346123265a",
    "research/ndu_portfolio_continuation_20261229/natural_inputs/forward_process_interface_v1/actual_rog_v1/results/BEFORE_RESUME.json": "d882c437cbb8c0e594628be5c2856dc2ff39cd31",
    "research/ndu_portfolio_continuation_20261229/natural_inputs/forward_process_interface_v1/actual_rog_v1/results/QUALIFICATION.json": "8728d786a03de26f1888a412d4851f5b5f980691",
    "research/ndu_portfolio_continuation_20261229/natural_inputs/forward_process_interface_v1/actual_rog_v1/results/RESUME_PROCESS_RECEIPT.json": "bce1fb72ced48f7ccd77f79713b1e0d68a675f84",
    "research/ndu_portfolio_continuation_20261229/natural_inputs/forward_process_interface_v1/actual_rog_v1/results/resume.stderr.log": "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
    "research/ndu_portfolio_continuation_20261229/natural_inputs/forward_process_interface_v1/actual_rog_v1/results/resume.stdout.log": "aaf76791d031da94cc627c74f3dbfac5283d2722",
    "research/ndu_portfolio_continuation_20261229/natural_inputs/forward_process_interface_v1/actual_rog_v1/results/resume_child/QUALIFICATION.json": "b4f97aafc7b0ee03983cefc9f367532e893518d5"
}
MODES = {"image", "speech", "text"}
KEYS = ("dense_macs","events","neural_calls","output_bytes")
LIMITS = dict(zip(KEYS,(2532864,171,20,19536)))


def need(ok, key):
    if not ok:
        raise ValueError(key)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def cost(trace):
    return {k: sum(rec["observed_cost"][k] for rec in trace) for k in KEYS}


def replay(j, records, label, scope, restored, partial):
    run = j["run"]
    need(run["run_id"]==label and run["objective"]==scope["objective_digest"], "identity")
    need(run["initial"]==LIMITS and run["used_operations"]==len(records), "initial")
    op = {x["operation_id"]:x for x in j["operations"]}
    need(len(records)==len(op)==len(j["operations"]), "operation count")
    budget = LIMITS.copy()
    frontier = {}
    seen = set()
    restores = set()
    pending = None
    steps = 0
    events = j["events"]
    gaps = []
    for ix, event in enumerate(events):
        kind, pid, item = event["kind"], event["process_id"], event["payload"]
        need(event["run_id"]==label and type(event["sequence"]) is int, "event id")
        if ix:
            prev_seq=events[ix-1]["sequence"]
            need(event["sequence"]>prev_seq, "order")
            if event["sequence"]!=prev_seq+1:
                gaps.append([prev_seq+1,event["sequence"]-1])
        if kind=="create_run":
            need(ix==0 and item["limits"]==LIMITS, "opening")
        elif kind=="register":
            need(pid in MODES and pid not in frontier and ix in (1,2,3), "registration")
            need(item["revision"]==item["epoch"]==0 and item["process_id"]==pid, "start")
            frontier[pid] = item
        elif kind=="restore":
            need(restored and pid not in restores and steps==12 and pending is None, "restore")
            need(item==dict(frontier[pid],epoch=1), "restored identity")
            restores.add(pid)
            frontier[pid] = item
        else:
            record = records[steps]
            oid = record["operation_id"]
            need(item["operation_id"]==oid and pid==record["process_id"]==op[oid]["process_id"], "order")
            need(op[oid]["run_id"]==label and op[oid]["outcome"]==record["outcome"], "ownership")
            if kind=="admit":
                prev = frontier[pid]
                need(oid not in seen and pending is None, "once")
                need(oid==f"{pid}:{prev['revision']:03}" and item["frontier"]==
                     dict(prev,revision=prev["revision"]+1), "revision")
                need(item==op[oid]["ticket"] and item["action"]==record["action"], "ticket")
                need(item["cost"]==record["observed_cost"]==record["quoted_cost"] and
                     set(item["cost"])==set(KEYS), "cost")
                for k,v in item["cost"].items():
                    need(type(v) is int and 0<=v<=budget[k], "budget")
                    budget[k]-=v
                pending = oid
            else:
                need(kind=="complete" and pending==oid and item["outcome"]==record["outcome"], "completion")
                expected = dict(op[oid]["ticket"]["frontier"],state_digest=record["state_digest"])
                need(item["frontier"]==expected and op[oid]["result_digest"]==record["state_digest"], "digest")
                seen.add(oid)
                pending = None
                frontier[pid] = expected
                steps += 1
    need(gaps==([[105,107]] if restored else []), "projected sequence gaps")
    need(steps==len(records) and pending is None and budget==run["remaining"], "remaining")
    need(restores==(MODES if restored else set()), "epochs")
    need(set(frontier)=={x["process_id"] for x in j["processes"]}==MODES, "processes")
    for p in j["processes"]:
        need(p["pending_operation"] is None and p["status"]==("active" if partial else "stopped"), "state")
        need(p["binding"]["model_generation"]==scope["model_generation"] and
             p["binding"]["objective_digest"]==run["objective"], "model")
        f = frontier[p["process_id"]]
        need(all(p[k]==v for k,v in f.items()), "frontier")
    if not partial:
        need(not any(budget.values()) and cost(records)==LIMITS, "full drain")
    return frontier, dict(step_count=steps,events=len(events),restores=len(restores),unobserved_ranges=gaps,
                          spent=cost(records),remaining=budget)


def run(root):
    raw=[]
    for name,oid in FILES.items():
        b=(root/name).read_bytes()
        need(hashlib.sha1(b"blob %d\0"%len(b)+b).hexdigest()==oid, name)
        raw.append(b)
    exact, guard, before, j, receipt = map(json.loads,raw[:5])
    child = json.loads(raw[7])
    need(dict(receipt,report_sha256=sha(raw[7]))==j["child_receipt"], "child receipt")
    need(receipt["exit_code"]==0 and receipt["timed_out"] is False and
         receipt["stderr_sha256"]==sha(raw[5]) and receipt["stdout_sha256"]==sha(raw[6]), "logs")
    need(child==j["child_report"] and child["passed"] and j["passed"] and
         all(j["gates"].values()) and all(child["gates"].values()), "reported")
    need(child["raw_inputs_absent"] and not child["raw_input_loader_invoked"]
         and not j["original_models_retrained"] and
         not any(x["external_delivery_acknowledged"] for x in (j,child)), "scope")
    need(child["model_generation"]==j["model_generation"] and
         child["checkpoint_sha256"]==j["selected_checkpoint_sha256"], "parent")
    need(before["snapshots"]==j["snapshots"] and before["input_digests"]==j["input_digests"], "snapshot")
    a,b = j["uninterrupted_physical_records"],j["resumed_physical_records"]
    need(len(a)==len(b)==36 and b[12:]==child["physical_records"], "child actions")
    for x,y in zip(a,b):
        need(len(x)==len(y)==9 and dict(x,numerical_kernel_seconds=0)==
             dict(y,numerical_kernel_seconds=0), "physical trace")
    jf = j["main_budget_observations"]
    jb = before["budget_observation"]
    need(jb["events"]==jf["resumed"]["events"][:len(jb["events"])], "prefix")
    _,initial = replay(jb,b[:12],"resumed",j,False,True)
    fa,left = replay(jf["uninterrupted"],a,"uninterrupted",j,False,False)
    fb,right = replay(jf["resumed"],b,"resumed",j,True,False)
    need(fb==child["frontiers"], "child frontiers")
    remaining = cost(b[12:])
    need(remaining==initial["remaining"] and right["remaining"]==child["remaining"], "child budget")
    for p in MODES:
        need(fa[p]["state_digest"]==fb[p]["state_digest"]==child["final_payloads"]["state_digests"][p],"end")
        sub = cost([x for x in b[12:] if x["process_id"]==p])
        sub.pop("output_bytes")
        need(sub==child["measured_model_forwards"][p], "forward counts")
    need(exact["all_passed"] and len(exact["cases"])==160 and all(x["passed"] for x in exact["cases"]), "suite")
    grid = [x["details"]["decision"] for x in exact["cases"] if x["name"].startswith("grid_")]
    need(len(grid)==144 and all(sum(a!=b for a,b in zip(d["baseline"],d["policy"]))==d["replacements"]
                                for d in grid), "synthetic")
    expect = {(i,j) for i in range(18) for j in range(3)}
    need(guard["all_passed"] and guard["training_steps"]==guard["natural_model_calls"]==
         guard["replaced_states"]==0 and not guard["natural_quality_improvement_claimed"], "replay scope")
    for d in guard["comparisons"]:
        expect.remove((d["model_id"],d["case"]))
        need(d["passed"] and all(d["checks"].values()) and d["replacements"]==0, "replay case")
        for k in ("observed_value_changes","selected_gain_lowers"):
            need(list(map(Fraction,d[k]))==[0]*4, k)
    need(not expect and guard["cases_without_replacement"]==54, "replay coverage")
    return dict(commit=HEAD, source_bytes=sum(map(len,raw)), uninterrupted=left,resumed=right,
                before=initial,child=remaining,per_mode={p:cost([r for r in b if r["process_id"]==p])
                for p in MODES},equal_actions=36,non_timing_fields_per_action=8,
                grid_cases_by_replacements=dict(Counter(x["replacements"] for x in grid)),
                replay_cases=54,replay_zero_changes=216, retrained=False, external_acceptance=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2))
