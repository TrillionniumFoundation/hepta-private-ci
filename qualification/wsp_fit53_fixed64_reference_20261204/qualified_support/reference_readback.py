"""Independent full-state, policy-word, outward-probability and general-DP audit.

No candidate or network is rerun. No native graph/probability/quality label is
accepted as a proof input without reconstructing the corresponding obligation.
"""
import copy
import gzip
import hashlib
import json
from pathlib import Path
import struct
import sys
import time
import traceback
import types


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def legal(public, state):
    t = state["tick"]
    return [True, t < 6,
            t < 6 and state["budget"] > 0 and not state["broken"]
            and state["pending"] is None and t+public["read_delay"][t] <= 6,
            t < 6 and state["broken"], True, True]


def successor(public, state, action, completion):
    assert 1 <= action <= 3 and legal(public, state)[action]
    s = copy.deepcopy(state)
    t = s["tick"]
    if action == 2:
        s["budget"] -= 1
        s["charges"] += public["read_price"][t]
        s["pending"] = {"source_tick": t, "due_tick": t+public["read_delay"][t]}
    elif action == 3:
        s["broken"] = False
        s["charges"] += public["repair_price"]
    s["tick"] += 1
    s["elapsed"] += public["duration"][t]
    s["charges"] += public["latency_price"]*public["duration"][t]
    due = s["pending"] is not None and s["pending"]["due_tick"] == s["tick"]
    assert due == (completion is not None)
    if due:
        request = s["pending"]
        s["pending"] = None
        if completion == 0:
            s["broken"] = True
        else:
            y = completion-1
            r = public["reliability"][s["tick"]-1]
            s["history"].append({"source_tick": request["source_tick"],
                "observation_tick": s["tick"], "observation": y, "reliability": r})
            s["last_symbol"], s["last_reliability"] = 2*y-1, r
    return s


def graph(public, deadline):
    initial = {"tick": 0, "budget": 3, "pending": None, "broken": False,
               "last_symbol": 0, "last_reliability": .5, "history": [],
               "elapsed": 0., "charges": 0., "terminal": False, "submitted": None}
    states, index, edges = [initial], {d.state_key(initial): 0}, []
    cursor = 0
    while cursor < len(states):
        assert time.monotonic() < deadline and len(states) <= 20000
        state = states[cursor]
        row = []
        for action in (1, 2, 3):
            if not legal(public, state)[action]:
                continue
            pending = ({"due_tick": state["tick"]+public["read_delay"][state["tick"]]}
                       if action == 2 else state["pending"])
            due = pending is not None and pending["due_tick"] == state["tick"]+1
            completions = ([c for c in (0, 1, 2)
                            if (public["failure_probability"] > 0 if c == 0
                                else public["failure_probability"] < 1)] if due else [None])
            for completion in completions:
                following = successor(public, state, action, completion)
                key = d.state_key(following)
                if key not in index:
                    index[key] = len(states)
                    states.append(following)
                fee = following["charges"]-state["charges"]
                row.append((action, index[key], fee, completion))
        edges.append(row)
        cursor += 1
    return states, edges


def intersect(a, b):
    value = max(a[0], b[0]), min(a[1], b[1])
    assert value[0] <= value[1]
    return value


def native_quality_band(value):
    return d.point(value["lo"])[0], d.point(value["hi"])[1]


def probabilities(packet, public, audit, deadline):
    states, generated = graph(public, deadline)
    rows = audit["rows"]
    assert len(rows) == len(states)
    model = {"fit": 53, "head_dimensions": [85,48,4], "coordinates": packet["coordinates"],
             "confusion": packet["confusion"], "core": {"tables": packet["tables"]}}
    law = d.Law(model, public, deadline)
    endpoints, edges, cache = [], [], {}
    count = 0
    for i, (row, state, expected_edges) in enumerate(zip(rows, states, generated)):
        law.check()
        assert row["native_state_index"] == i
        assert d.state_key(row["state"]) == d.state_key(state)
        key = bytes.fromhex(row["state_key_hex"])
        assert d.state_key(json.loads(key)) == d.state_key(state)
        assert sha(key) == row["state_sha256"] and row["legal"] == legal(public,state)
        history = tuple((x["observation_tick"],x["observation"]) for x in state["history"])
        endpoint = law.endpoint(history)
        d.enclosed(endpoint,d.native_band(row["reference_endpoint_f64_le_hex"]))
        endpoints.append(endpoint)
        assert len(row["branches"]) == len(expected_edges)
        probability_edges = []
        for edge,(action,target,fee,completion) in zip(row["branches"],expected_edges):
            assert edge["action"] == action and edge["next_native_state_index"] == target
            assert edge["fee_f64_le_hex"] == d.fword(fee)
            if completion is None:
                band = d.ONE
            else:
                hkey = state["tick"],history
                if hkey not in cache:
                    cache[hkey] = law.branches(state)
                    total = d.total(cache[hkey])
                    assert total[0] <= 1 <= total[1]
                band = cache[hkey][completion]
            assert band[0] > 0, "every generated branch must have independent positive support"
            d.enclosed(band,d.native_band(edge["normalized_probability_f64_le_hex"]))
            probability_edges.append((action,target,band,d.point(fee)))
            count += 1
        edges.append(probability_edges)
    return {"states":states,"endpoints":endpoints,"edges":edges,
            "branch_count":count,"posterior_cache_entries":len(law.cache)}


def check_policy_words(actual, prior):
    assert len(actual["rows"]) == len(prior["rows"])
    old = {row["state_key_hex"]:row for row in prior["rows"]}
    assert len(old) == len(actual["rows"])
    for row in actual["rows"]:
        original = old[row["state_key_hex"]]
        for name in ("state_sha256","baseline_scores_f64_le_hex","candidate_scores_f64_le_hex",
                     "baseline_action","candidate_action","legal"):
            assert row[name] == original[name], name
        for who in ("baseline","candidate"):
            words = d.words(row[who+"_scores_f64_le_hex"],6)
            assert d.chosen(words,row["legal"]) == row[who+"_action"]


def dp(context, audit, quality, deadline):
    states, endpoints, edges = context["states"],context["endpoints"],context["edges"]
    n = len(states)
    baseline,candidate,delta = [[d.ZERO]*n for _ in range(3)]
    def terminal(action):
        return action in (0,4,5)
    def value(i,action,values):
        if action == 0:
            return d.ZERO
        if action in (4,5):
            positive=d.sub(d.mul(d.point(2),endpoints[i]),d.ONE)
            return positive if action==5 else d.sub(d.ZERO,positive)
        return d.total(d.mul(prob,d.sub(values[target],fee))
                       for act,target,prob,fee in edges[i] if act==action)
    def weighted(i,action):
        return d.total(d.mul(prob,delta[target]) for act,target,prob,fee in edges[i] if act==action)
    order=sorted(range(n),key=lambda i:states[i]["tick"],reverse=True)
    for i in order:
        assert time.monotonic() < deadline
        old,new=audit["rows"][i]["baseline_action"],audit["rows"][i]["candidate_action"]
        baseline[i]=value(i,old,baseline)
        candidate[i]=value(i,new,candidate)
        independent=d.sub(candidate[i],baseline[i])
        if old==new:
            coupled=d.ZERO if terminal(new) else weighted(i,new)
        elif terminal(old) and terminal(new):
            sign=lambda action: -1 if action==4 else 1 if action==5 else 0
            coupled=d.mul(d.point(sign(new)-sign(old)),d.sub(d.mul(d.point(2),endpoints[i]),d.ONE))
        else:
            advantage=d.sub(value(i,new,baseline),baseline[i])
            coupled=advantage if terminal(new) else d.add(advantage,weighted(i,new))
        delta[i]=intersect(coupled,independent)
    negative=[i for i,x in enumerate(delta) if x[1]<0]
    unresolved=[i for i,x in enumerate(delta) if x[0]<0<=x[1]]
    assert quality["states_enumerated"]==quality["states_checked"]==n
    assert quality["certified_negative_states"]==len(negative)
    assert quality["unresolved_states"]==len(unresolved)
    assert quality["all_state_gross_noninferiority"]==(not negative and not unresolved)
    d.enclosed(delta[0],native_quality_band(quality["root_gross_gain"]))
    if negative:
        witness=quality["counterexample_or_unresolved_state"]
        i=witness["native_state_index"]
        assert i in negative and witness["state_sha256"]==audit["rows"][i]["state_sha256"]
        assert d.state_key(witness["state"])==d.state_key(states[i])
    return {"states":n,"negative_states":len(negative),"unresolved_states":len(unresolved),
            "all_state_noninferiority":not negative and not unresolved,
            "root_baseline":d.encode_band(baseline[0]),"root_candidate":d.encode_band(candidate[0]),
            "root_delta":d.encode_band(delta[0])},delta[0]


def main():
    global d
    task=Path(sys.argv[1]);support=Path(__file__).resolve().parent
    start=time.monotonic();deadline=start+240
    raw=(support/"normalized_readback_original.py").read_bytes()
    assert sha(raw)=="81a1d78ff877c068b2ad9cbf4c1635b7e79050d4488062f50540c1f08f0d67a0"
    d=types.ModuleType("pinned_outward_decimal")
    exec(compile(raw,str(support/"normalized_readback_original.py"),"exec"),d.__dict__)
    result={"schema":"hepta.fit53-fixed-reference-independent-readback.v1","status":"RUNNING",
            "models":{},"new_model_forwards":0,"new_native_calls":0,"optimizer_calls":0,
            "probability_arithmetic":"100-digit outward Decimal from exact stored binary64 words",
            "graph_arithmetic":"independent BFS, full causal state with exact F64 charge words",
            "full_native_runtime_owner_qualified":False}
    path=task/"actual-v1/INDEPENDENT_READBACK_V1.json"
    try:
        report_raw=(task/"actual-v1/RESULT.json").read_bytes()
        assert sha(report_raw)=="6b59b477f74244ba2c85485c019ea7440f87847a30dbe92296e6c9e020921b86"
        report=json.loads(report_raw);assert report["status"]=="PASS"
        packet_raw=(task/"qualification/fit53-fixed-reference-20261204/ENVIRONMENT_REFERENCE.json").read_bytes()
        assert sha(packet_raw)=="776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7"
        packet=json.loads(packet_raw)
        prior_manifest=json.loads((support/"OLD_ANCHOR_RESPONSE_PINS.json").read_bytes())
        prior_root=Path(prior_manifest["root"])
        assert sha((prior_root/"output/RESULT.json").read_bytes())==prior_manifest["result_sha256"]
        prior_pins={Path(x["source_path"]).name.split('.response')[0]:x for x in prior_manifest["files"]}
        contexts=None;graphs=None
        for label,rec in report["models"].items():
            raw=(task/"actual-v1"/(label+".response.json")).read_bytes();assert sha(raw)==rec["response_sha256"]
            actual=json.loads(raw)
            assert actual["original_sha256"]=="608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937"
            pin=prior_pins[label];prior_bytes=(prior_root/pin["source_path"]).read_bytes()
            assert sha(prior_bytes)==pin["source_sha256"]
            prior_bytes=gzip.decompress(prior_bytes);assert sha(prior_bytes)==pin["sha256"]
            prior=json.loads(prior_bytes)
            assert prior["candidate_sha256"]==actual["candidate_sha256"]
            assert prior["original_sha256"]==actual["original_sha256"]
            if contexts is None:
                contexts=[];graphs=[]
                for world,name in zip(actual["worlds"],["world_0000_PUBLIC.json","world_0032_PUBLIC.json"]):
                    public_raw=(task/"inputs"/name).read_bytes();assert sha(public_raw)==world["public_sha256"]
                    contexts.append(probabilities(packet,json.loads(public_raw),world,deadline))
                    graphs.append([{k:row[k] for k in ("state_key_hex","state_sha256","legal","reference_endpoint_f64_le_hex","branches")} for row in world["rows"]])
            details=[];roots=[]
            for i,(world,old_world,quality,context) in enumerate(zip(actual["worlds"],prior["worlds"],actual["quality"]["worlds"],contexts)):
                assert [{k:row[k] for k in ("state_key_hex","state_sha256","legal","reference_endpoint_f64_le_hex","branches")} for row in world["rows"]]==graphs[i]
                check_policy_words(world,old_world)
                detail,root=dp(context,world,quality,deadline);details.append(detail);roots.append(root)
            mean=d.div(d.total(roots),d.point(2))
            d.enclosed(mean,native_quality_band(actual["quality"]["uniform_cohort_mean_gross_gain"]))
            all_state=all(x["all_state_noninferiority"] for x in details)
            assert actual["quality"]["all_state_gross_noninferiority"]==all_state
            assert actual["quality"]["accepted"]==(all_state and mean[0]>0)
            result["models"][label]={"worlds":details,"policy_score_and_action_words_equal_old_anchor":True,
                "all_state_noninferiority":all_state,"independent_mean_root_delta":d.encode_band(mean),
                "native_response_sha256":rec["response_sha256"],"prior_response_sha256":pin["sha256"]}
        result["independent_states"]=sum(len(x["states"]) for x in contexts)
        result["probability_bands_checked_once_shared_law"]=sum(x["branch_count"] for x in contexts)
        result["endpoint_bands_checked_once_shared_law"]=result["independent_states"]
        result["policy_rows_checked"]=sum(sum(w["states"] for w in x["worlds"]) for x in result["models"].values())
        result["status"]="PASS"
    except BaseException as error:
        result.update(status="FAIL",error=repr(error),traceback=traceback.format_exc())
    result["wall_seconds"]=time.monotonic()-start
    result["self_cpu_seconds"]=time.process_time()
    path.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k!="models"},sort_keys=True))
    if result["status"]!="PASS":
        raise SystemExit(1)


if __name__=="__main__":
    main()
