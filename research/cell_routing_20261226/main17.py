"""V6 aggregate reconciliation only. No raw model, test, environment or rerun."""
from fractions import Fraction as F
from hashlib import sha1,sha256
import json
from pathlib import Path
import sys

from prefix import HERE,require

BASE = Path("research/wsp_continuation_20261226_e044/safe_action_margin_v6/execution_result")
E6 = "da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d"
RISK = F(1,4)
PRICE = F(1,100)
FIELDS = ("mean","cvar","calls")


def quality(s):
    m,r,c = (F(s[k]) for k in FIELDS)
    j = m-RISK*r-PRICE*c
    require(j==F(s["J"]),"objective")
    return j


def check_pair(s,summary,split):
    a,b = s["baseline"],s["candidate"]
    gain = quality(b)-quality(a)
    require(gain==F(s["actual_J_gain"])==F(summary[split+"_J_gain_exact"]),"difference")
    for k in ("all","reachable"):
        count = s["unsafe_"+k+"_states"]
        require(type(count) is int and 0<=count==summary[split+"_unsafe_"+k+"_states"]
                and s["safe_"+k+"_states"]==(count==0),"violations")
    require(s["unsafe_reachable_states"]<=s["unsafe_all_states"],"reachable")
    return gain,[F(b[k])-F(a[k]) for k in FIELDS]


def dominates(a,b):
    return a!=b and a[0]>=b[0] and a[1]<=b[1] and a[2]<=b[2]


def frontier(values):
    return sorted(k for k,v in values.items() if not any(dominates(u,v) for u in values.values()))


def review(root):
    manifest = json.loads((HERE/"main_files17.json").read_bytes())
    digests = {}
    def read(p):
        raw = (root/BASE/(p+".json")).read_bytes()
        key = sha256(str(BASE/(p+".json")).encode()).hexdigest()
        require(sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==manifest[key],"source")
        digests[p] = dict(bytes=len(raw),sha256=sha256(raw).hexdigest())
        return json.loads(raw)
    def item(name):
        return read("result/"+name)
    summary = read("ALL20_RAW_SUMMARY")
    train = item("TRAIN_VALIDATION")
    select = item("CANDIDATES_SEALED")
    output = item("FULL_MATERIALIZATION")
    final = item("NO_DIFFERENCE_TERMINAL")
    pipe = item("PIPELINE_RESULT")
    audit = read("independent_audit/v6_direct_dual_q1")
    require(select["training_validation"]==digests["result/TRAIN_VALIDATION"]
            and final["seal"]==output["seal"]==digests["result/CANDIDATES_SEALED"]
            and final["materialization"]==digests["result/FULL_MATERIALIZATION"],"lineage")
    require(pipe["status"]=="exact_no_difference" and pipe["stages_completed"]==
            pipe["stage_attempts"]==len(pipe["stage_records"])==27,"pipeline")
    cpu = sum(F(str(x["child_total_CPU_seconds"])) for x in pipe["stage_records"])
    require(abs(float(cpu)-pipe["completed_science_child_CPU_seconds"])<1e-8,"cpu sum")
    require(final["test_worlds_generated"]==0 and final["test_entropy_generated"] is False
            and final["production_adoption"] is False,"no test")
    require(output["base"]==dict(bytes=172222,sha256=E6) and len(select["selected"])==5,"origin")
    for key,alias in select["selected"].items():
        checkpoint = output["full_checkpoints"][key]
        require(alias=="e6" and checkpoint["identity"]==checkpoint["edit"]["edited"]==output["base"]
                and checkpoint["edit"]["changed_saved_coordinates"]==0,"selection")
    expected = {f"{family}_{slot}" for slot in ("read","wait","repair","terminal")
                for family in ("direct","adam","apg","direct_old_occupancy","direct_no_safety")}
    require(len(summary["rows"])==20 and {r["label"] for r in summary["rows"]}==
            set(train["gates"])==set(select["gates"])==expected,"coverage")
    receipt = set()
    rows,delta = {},{"e6":[F(0)]*3}
    direct_gaps = {}
    for row in summary["rows"]:
        k = row["label"]
        fit = item("FIT_"+k)
        h = digests["result/FIT_"+k]
        require(k==fit["label"] and h==train["fit_receipts"][k]==select["fit_receipts"][k]
                and fit["candidate"]==train["candidate_entries"][k]==select["candidate_entries"][k],
                "candidate link")
        edit = fit["candidate"]["edit"]
        p = edit["protected_network_words"]
        receipt.add(p["sha256"])
        require(edit["editable_coordinates"]==147 and p["bytes"]==4177*8
                and p==row["protected_4177_word_receipt"]
                and F(edit["actual_norm_squared"])==F(row["saved_norm_squared_exact"])
                and F(edit["actual_norm_squared"])<=F(edit["radius_squared"]),"receipt")
        cert = fit["realized_certificate"]
        primal,lower,gap = (F(cert[a]) for a in ("objective","lower_bound","gap_upper_bound"))
        require(primal-lower==gap>=0 and cert["feasible"] is True,"gap arithmetic")
        if k in audit["candidates"]:
            d = audit["candidates"][k]
            require(d["fit"]==h and d["constraints"]==5742 and
                    (primal,lower,gap)==tuple(F(d[j]) for j in ("primal","dual","gap")),"dual")
            direct_gaps[k] = float(gap)
        u,v = train["summaries"][k],select["summaries"][k]
        t,_ = check_pair(u,row,"train")
        g,delta[k] = check_pair(v,row,"selection")
        clean = u["safe_all_states"] and t>0
        require(train["gates"][k]==dict(available=True,J_strictly_improves=t>0,
                    safe_all_states=u["safe_all_states"]) and select["gates"][k]==
                dict(available=True,train_safe_and_improves=clean,selection_safe_all_states=
                     v["safe_all_states"],selection_J_strictly_improves=g>0),"acceptance")
        rows[k] = dict(train_pass=clean,train_gain=float(t),selection_gain=str(g),
                       changes=list(map(str,delta[k])),unsafe_all=v["unsafe_all_states"],
                       unsafe_reachable=v["unsafe_reachable_states"],
                       objective_reduced=primal<F(row["base_objective_exact"]),
                       edited=edit["changed_saved_coordinates"])
    require(len(receipt)==1 and len(direct_gaps)==3,"coverage")
    require(all(v[0]-RISK*v[1]-PRICE*v[2]<=0 for v in delta.values()),"ordering")
    viable = {k for k,r in rows.items() if r["train_pass"] and not r["unsafe_all"]}
    return dict(commit="8d24b8251f8479faa90508191fabe05ff6869b4f",files_read=len(digests),
                diagnosis="Published receipts only. No new Actor, policy, model, PMF or test.",
                stages=27,child_cpu_seconds=float(cpu),rows=rows,dual_cross_checks=direct_gaps,
                pareto=frontier(delta),strictly_better=sum(F(r["selection_gain"])>0 for r in rows.values()),
                train_pass=sum(r["train_pass"] for r in rows.values()),eligible_before_gain=sorted(viable),
                ties=sum(F(r["selection_gain"])==0 for r in rows.values()),
                unchanged_selections=5,new_test_worlds=0)


if __name__=="__main__":
    print(json.dumps(review(Path(sys.argv[1])),indent=2,sort_keys=True))
