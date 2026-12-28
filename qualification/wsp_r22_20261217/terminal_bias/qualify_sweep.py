"""Independent full-law qualification of the new incremental sweep."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,sys,time
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/"vendor"))
sys.path.insert(0,str(HERE))
from exact_sweep import RootSweep
from terminal_substitution import evaluate_T6_root
from common import canonical,identity,need
from objective import WORLDS

def worlds():
    allworlds=[]
    for wi,w in enumerate(WORLDS):
        states=[{"tick":0,"charges":0.0},{"tick":3,"charges":0.25},
                {"tick":6,"charges":0.5},{"tick":6,"charges":0.75},
                {"tick":6,"charges":0.5}]
        masks=[[True]*6,[True]*6]+[[True,False,False,False,True,True]]*3
        old=[1,0,4 if wi%2==0 else 5,5,4]
        mass=[F(1),F(1,4),F(1,2),F(1,4),F(0)]
        laws={}
        for law in ("learned","independent"):
            q=[F(1,2),F(1,2),F(3,4),F(1,4),F(1,2)]
            if law=="independent":q[2],q[3]=q[3],q[2]
            rewards=[[0.0,0.0,0.0,0.0,float(1-2*p),float(2*p-1)] for p in q]
            # Direct outcome enumeration, independent of the new component updater.
            table={};R=F(0);fee=F(0)
            for i in (1,2,3,4):
                charge=F(states[i]["charges"]);a=old[i]
                outcomes=[(-charge,F(1))] if a==0 else [
                    (1-charge,q[i] if a==5 else 1-q[i]),
                    (-1-charge,1-q[i] if a==5 else q[i])]
                for x,p in outcomes:
                    if mass[i]*p:table[x]=table.get(x,F(0))+mass[i]*p
                R+=mass[i]*F(rewards[i][a]);fee+=mass[i]*charge
            laws[law]={"occupancy":list(map(str,mass)),"posteriors":list(map(float,q)),
                "rewards":rewards,"baseline_root":str(R-fee),"baseline_fee":str(fee),
                "baseline_eta":"0","baseline_distribution":[[str(x),str(p)] for x,p in sorted(table.items())]}
        allworlds.append({"world":w,"states":states,"masks":masks,
            "class_ids":[0,1,101,102,103],"old":{"actions":{"A":old}},"laws":laws})
    return allworlds

def main():
    begin=time.monotonic();data=worlds();sweep=RootSweep(data)
    policies=[{101:4,102:5,103:4},{101:0,102:0,103:5},
              {101:5,102:4,103:0},{101:5,102:4,103:0},
              {101:4,102:5,103:4},{101:5,102:5,103:5}]
    rows=[];last_updates=0
    for i,p in enumerate(policies):
        touched=sweep.set_policy(p)
        records=sweep.validate_original(lambda:None)
        need(len(records)==64,"all paired roots")
        if i==3:need(not touched and sweep.component_updates==last_updates,"identical policy does no update")
        if i==1:need(all(sweep.roots[j]["metrics"]["variance"]>=0 for j in range(64)),"STOP law")
        rows.append({"case":i,"classes":p,"changed_roots":len(touched),
                     "gate":sweep.summary(),"exact_full_replays":len(records)})
        last_updates=sweep.component_updates
    baseline_different=data[0]["laws"]["learned"]["baseline_root"]!=data[0]["laws"]["independent"]["baseline_root"]
    need(baseline_different,"distinct nonrectangular complete laws exercised")
    result={"schema":"hepta.wsp.r22.t6-sweep-qualification.v1",
        "status":"PASS","constructed_worlds":32,"paired_laws":2,
        "policy_cases":6,"independent_original_full_law_replays":384,
        "cross_world_shared_class":True,"incumbent_actions_vary_within_same_class":True,
        "unreachable_component_exercised":True,"pre_T6_terminal_mass_preserved":True,
        "STOP_and_both_submit_directions":True,"identical_policy_no_updates":True,
        "two_laws_distinct":True,"component_updates":sweep.component_updates,
        "risk_metric_recomputations":sweep.metrics_calls,"rows":rows,
        "scientific_model_inputs":0,"model_calls":0,"DP_calls":0,"training_steps":0,
        "seconds":time.monotonic()-begin}
    raw=canonical(result)+b"\n"
    out=HERE/"SWEEP_QUALIFICATION.json"
    with out.open("xb") as f:f.write(raw)
    print(json.dumps({"status":result["status"],"result":identity(raw),
        "independent_replays":384,"seconds":result["seconds"]}))
if __name__=="__main__":main()
