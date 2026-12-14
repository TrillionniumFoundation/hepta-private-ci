"""Read pinned historical result JSON. No benchmark, training or array replay."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
from statistics import median

HERE=Path(__file__).resolve().parent
PROTOCOL_SHA="d8af70f4ad56160262cf5a9aa935e00c9f082f826fa41a38979e21cdb73f6d6e"

def sha(b):
    return hashlib.sha256(b).hexdigest()

def rat(x):
    x=F(x)
    return {"numerator":x.numerator,"denominator":x.denominator}

def metric(b,c,bn,cn):
    assert len(b)==len(c)==3
    assert all(type(v) is int and v>0 for v in b+c)
    pairs=[F(x,y) for x,y in zip(b,c)]
    mb,mc=median(b),median(c)
    return {"baseline_arm":bn,"candidate_arm":cn,
            "baseline_ns_by_repeat":b,"candidate_ns_by_repeat":c,
            "baseline_median_ns":mb,"candidate_median_ns":mc,
            "ratio_of_medians":rat(F(mb,mc)),
            "paired_ratios":[rat(x) for x in pairs],
            "median_paired_ratio":rat(median(pairs)),
            "all_pairs_improve":all(x>1 for x in pairs),
            "all_pairs_worsen":all(x<1 for x in pairs)}

def run(input_root,input_map):
    assert sha((HERE/"PROTOCOL.md").read_bytes())==PROTOCOL_SHA
    spec=json.loads((HERE/"INPUTS.json").read_bytes())["files"]
    mapping=({k:v["source_path"] for k,v in spec.items()} if input_map is None
             else json.loads(input_map.read_bytes()))
    assert set(mapping)==set(spec)
    data={}
    identities={}
    for key,v in sorted(spec.items()):
        p=Path(mapping[key])
        if not p.is_absolute():
            p=input_root/p
        b=p.read_bytes()
        if len(b)!=v["bytes"] or sha(b)!=v["sha256"]:
            raise ValueError("input identity mismatch: "+key)
        data[key]=json.loads(b)
        identities[key]={"sha256":v["sha256"],"bytes":len(b)}
    panels=[]
    fast=data["r17_fast"]
    assert fast["completed_mode"]=="full" and len(fast["timing_runs"])==24
    for w in ("8","256"):
        s=fast["summary"][w]
        p=sorted(s["paired_repeats"],key=lambda x:x["repeat"])
        assert [x["repeat"] for x in p]==[0,1,2]
        a={k:[x["cpu_ns"][k] for x in p]
           for k in ("r16_q24","q24_i64","q24_exact_blas","float_resolve")}
        assert all(median(x)==s["cpu_median_ns"][k] for k,x in a.items())
        panels.append({"source_id":"r17_fast","environment":"original_Kaggle",
            "width":int(w),"boundary":"original online CPU loop",
            "primary":metric(a["r16_q24"],a["q24_i64"],"R16_Q24","INTEGER_A"),
            "integer_over_float":metric(a["q24_i64"],a["float_resolve"],
                                       "INTEGER_A","FLOAT_RESOLVE"),
            "all_arm_cpu_ns":a,"conditional_B_is_primary":False})
    for key in ("r17_direct_colab","r17_direct_local"):
        d=data[key]
        assert d["all_18_runs_retained"] and d["runs_verified"]==18
        assert not d["cross_host_time_ratios_computed"]
        for w in ("8","256"):
            s=d["summary"][w]
            a={k:s["arms"][k]["cpu_ns_by_repeat"]
               for k in ("RLS_A","DIRECT_A","FLOAT_RESOLVE")}
            assert all(median(x)==s["arms"][k]["cpu_median_ns"] for k,x in a.items())
            m=metric(a["RLS_A"],a["DIRECT_A"],"RLS_A","DIRECT_A")
            assert m["all_pairs_improve"]==s["all_paired_runs_direct_faster"]
            panels.append({"source_id":key,"environment":d["environment_label"],
                "width":int(w),"boundary":"original online CPU loop","primary":m,
                "integer_over_float":metric(a["DIRECT_A"],a["FLOAT_RESOLVE"],
                                           "DIRECT_A","FLOAT_RESOLVE"),
                "all_arm_cpu_ns":a})
    sparse,gate=data["r18_sparse"],data["r18_gate"]
    assert sparse["complete"] and len(sparse["runs"])==12
    assert len(gate["runs"])==12 and gate["array_differences"]==0
    for key,d,bn,cn,names in (
        ("r18_sparse",sparse,"DENSE","VECTOR",
         ("cpu_ns","wall_ns","outer_run_and_diagnostic_cpu_ns",
          "outer_run_and_diagnostic_wall_ns")),
        ("r18_gate",gate,"DIRECT_A","TIERED_GATE",
         ("cpu_ns","wall_ns","boundary_cpu_ns","boundary_wall_ns"))):
        seen=[(r["width"],r["arm"],r["repeat"]) for r in d["runs"]]
        expected={(w,a,r) for w in (8,256) for a in (bn,cn) for r in range(3)}
        assert len(set(seen))==len(seen) and set(seen)==expected
        for w in (8,256):
            arms={a:sorted([r for r in d["runs"] if r["width"]==w and r["arm"]==a],
                           key=lambda r:r["repeat"]) for a in (bn,cn)}
            metrics={}
            for name in names:
                get=(lambda r:r["metrics"][name]) if key=="r18_gate" else (lambda r:r[name])
                m=metric([get(r) for r in arms[bn]],[get(r) for r in arms[cn]],bn,cn)
                orig=d["summary"][str(w)]
                if key=="r18_gate":
                    orig=orig["metrics"][name]
                    assert m["baseline_median_ns"]==orig["arms"][bn]["median_ns"]
                    assert m["candidate_median_ns"]==orig["arms"][cn]["median_ns"]
                    assert m["all_pairs_improve"]==orig["all_three_pairs_improve"]
                else:
                    assert m["baseline_median_ns"]==orig[name]["median_ns"][bn]
                    assert m["candidate_median_ns"]==orig[name]["median_ns"][cn]
                metrics[name]=m
            panels.append({"source_id":key,"environment":"original_Colab_task",
                "width":w,"metrics":metrics,
                "boundary":"original online plus separately retained full driver/diagnostic boundary",
                "run_identities":{a:[r["identity"] for r in arms[a]] for a in arms},
                "not_production_deployment_cost":True})
    costs=data["r18_gate_cost"]
    assert costs["analysis_sha256"]==identities["r18_gate"]["sha256"]
    return {
        "schema":"hepta-r19-prior-measurement-extraction-v1",
        "protocol_sha256":PROTOCOL_SHA,
        "extractor_sha256":sha((HERE/"empirical_extract.py").read_bytes()),
        "input_spec_sha256":sha((HERE/"INPUTS.json").read_bytes()),
        "source_identities":identities,"panels":panels,
        "r18_gate_lifecycle_as_recorded":costs["observed_lifecycle"],
        "scope":{"new_training_runs":0,"new_timing_runs":0,
                 "native_execution_or_array_replay":False,
                 "cross_host_ratios":False,"all_three_pairs_retained":True,
                 "float_resolve_is_BP":False,
                 "widths_fitted_as_common_setup_query_curve":False,
                 "numeric_rate_used_as_full_quality_admission":False,
                 "hypothetical_positive_payoff_fitted":False,
                 "full_quality_matched_BP_break_even_identified":False},
        "unidentified_parameters":[
            "full admission event under task/retention/assurance/currentness contract",
            "complete eligible BP baseline cost",
            "acceptance and actual fallback cost joint distribution",
            "all program discovery and failed-candidate work",
            "compatible target and snapshot invalidation/installation rates",
            "differential fresh protection policy and valid remaining risk budget",
            "actual compile/cache, network, deployment, withdrawal and rebuild cost",
            "task outcomes, interacting model states and physical capacity at scale"]
    }

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--input-root",type=Path,default=HERE.parent)
    ap.add_argument("--input-map",type=Path)
    ap.add_argument("--output",type=Path,required=True)
    args=ap.parse_args()
    result=run(args.input_root,args.input_map)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open("x",encoding="utf-8") as f:
        json.dump(result,f,ensure_ascii=False,sort_keys=True,indent=2)
        f.write("\n")
    print(json.dumps({"output":str(args.output),"sha256":sha(args.output.read_bytes()),
                      "sources_verified":len(result["source_identities"]),
                      "panels":len(result["panels"]),
                      "new_training_runs":0,"new_timing_runs":0},sort_keys=True))

if __name__=="__main__":
    main()
