"""Cross-check separately recorded one-step decisions, trace hashes and finite certificates."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent
HEAD="a809850338fd53a8474991415adb501df5b9981e"
FILES={
    "research/cell_system_review_20261229/continuation_7ecbb/cloud_graph/RESULT.json": [
        "1beb2ce10225f84f06245a545c65b12dcf23a313",
        24137
    ],
    "research/ndu_portfolio_continuation_20261229/rust_moment_ndu/actual_policy_interval_v1/gates_v1/qualification_v1/QUALIFICATION.json": [
        "a7fc6181d536a8bbb9ab527032c21ba8831a89bd",
        41235
    ],
    "research/ndu_portfolio_continuation_20261229/rust_moment_ndu/actual_policy_interval_v1/gates_v1/qualification_v1/PROBE_INPUT.tsv": [
        "2c0be9fb264025004dfa13134f8ef5ac81bdb533",
        15774
    ],
    "research/cell_system_review_20261229/continuation_7ecbb/graph_gain/hia_fixed_gain/SUMMARY.json": [
        "4b75207639155646b3f505f9511a9ff1ad1e9982",
        3491
    ],
    "research/ndu_portfolio_continuation_20261229/rust_moment_ndu/actual_policy_interval_v1/gates_v1/qualification_v1/COMPARISONS.partial.jsonl": [
        "a989572351d67f06d925704407c8e4e4f14f416f",
        31242
    ]
}


def need(x):
    if not x:
        raise ValueError("reference mismatch")


def run(source):
    raw=[]
    for n,(oid,size) in FILES.items():
        b=(source/n).read_bytes()
        need(len(b)==size and hashlib.sha1(b"blob %d\0"%size+b).hexdigest()==oid)
        raw.append(b)
    graph,receipt=json.loads(raw[0]),json.loads(raw[1])
    need(receipt["comparisons"]==[json.loads(x) for x in raw[4].splitlines()])
    hia=json.loads(raw[3])
    need(not hia["adopted"] and hia["native_cases_executed"]==0 and hia["case_count"]==512)
    local=json.loads((ROOT.parent/"work533/results533.json").read_bytes())
    need([r["trace_sha256"] for r in graph["results"]]==local["trace_sha256"] and
         sum(r["trace_bytes"] for r in graph["results"])==local["raw_bytes"] and
         graph["runs"]==32 and graph["all_checked"])
    for row,our in zip(graph["results"],local["measurements"],strict=True):
        need([row["seed"],row["max_delay"],1 if row["schedule"]=="synchronous" else 7,
              int(row["check"]["final_normalized_error"])]==our[:4])
    data=json.loads((ROOT.parent/"work531/models531.json").read_bytes())
    result=json.loads((ROOT/"results536.json").read_bytes())
    need(receipt["passed"] and receipt["precision_target_met"] and
         receipt["natural_model_calls"]==receipt["training_steps"]==0)
    need(len(receipt["comparisons"])==54)
    positive=still=changes=final=0
    for i,(line,r) in enumerate(zip(raw[2].splitlines(),receipt["comparisons"],strict=True)):
        t=line.decode().split()
        index,case=divmod(i,3)
        m=data[index]
        sol=result["models"][index]
        need(m["id"]==sol["id"]==index==r["model_id"] and case==r["case"])
        need([int(t[0]),int(t[1])]==[index,case] and len(t)==52)
        need(list(map(float,t[2:8]))==m["parameters"])
        for j in range(8):
            s,a=divmod(j,2)
            k=8+5*j
            need(float(t[k])==m["rewards"][s][a] and list(map(int,t[k+1:k+5]))==m["counts"][s][a])
        base=list(map(int,t[-4:]))
        need(base==([1-x for x in sol["optimal"]] if case==1 else sol["optimal"]))
        need(r["passed"] and all(r["checks"].values()))
        lowers=list(map(F,r["selected_gain_lowers"]))
        values=list(map(F,r["observed_value_changes"]))
        need(len(lowers)==len(values)==4 and all(0<=g<=v for g,v in zip(lowers,values)))
        chosen=[a if g==0 else 1-a for a,g in zip(base,lowers)]
        target=sol["transitions"][int("".join(map(str,base)),2)]
        need(int("".join(map(str,chosen)),2)==target)
        need(sum(g>0 for g in lowers)==r["replacements"])
        changes+=r["replacements"]
        if case==1:
            positive+=sum(x>0 for x in values)
            still+=sum(x!=y for x,y in zip(chosen,sol["optimal"]))
            final+=int(chosen==sol["optimal"])
        else:
            need(chosen==base and not any(values))
    need(changes==receipt["replaced_states"]==result["first_changed"] and positive==72)
    return dict(head=HEAD,receipts=54,state_choices=216,observed_replacements=changes,
                reversed_positive_reported_values=positive,still_different=still,
                reversed_already_optimal_after_one=final,matched_trace_ids=32,
                matching_trace_bytes_declared=local["raw_bytes"],fixed_gain_native_executed=0,
                natural_quality_inferred=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
