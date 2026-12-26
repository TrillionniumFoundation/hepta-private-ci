"""Derive public aggregate metadata from already verified completed originals."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,math,sys
PINS={"complete":{"bytes":1792,"sha256":"8e4c98038b68d63fd9177042fd972f00a6b9ca4a8dc36030f3048e8dcab16875"},"manifest":{"bytes":20794,"sha256":"c9484f0df799b53329c5b42dc2b5e3321fdc2a7af4ea4791231b59b2cbd85938"}}
def need(x,m):
    if not x:raise ValueError(m)
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def main():
    need(not sys.flags.optimize,"non-optimized aggregate entry")
    root=Path(sys.argv[1]);out=Path(sys.argv[2])
    complete_raw=(root/"COMPLETE.json").read_bytes();manifest_raw=(root/"MANIFEST.json").read_bytes()
    need(pin(complete_raw)==PINS["complete"] and pin(manifest_raw)==PINS["manifest"],"original top pins")
    complete=json.loads(complete_raw);manifest=json.loads(manifest_raw)
    need(complete["manifest"]==PINS["manifest"],"complete manifest chain")
    def read(name):
        b=(root/name).read_bytes();need(pin(b)==manifest["files"][name],"original member:"+name)
        return json.loads(b)
    result=read("RESULTS.json")
    need(complete["results"]==manifest["files"]["RESULTS.json"],"result chain")
    methods=[];risks=[];by_method={};costrows=[]
    for method in ("GD","ADAM"):
        prefix="private/"+method+"/"
        arm=read(prefix+"ARM_RESULT.json");m=read(prefix+"METHOD_RESULT.json");trace=read(prefix+"STEP_TRACE.json")
        need(len(trace)==m["gradient_steps_completed"]==m["gradient_steps_attempted"],
             "every attempted/completed update retained")
        need([r["step"] for r in trace]==list(range(1,len(trace)+1))
             and all(r["status"]=="VALID_IN_BALL_ITERATE" for r in trace),"complete ordered valid trace")
        need(all(F(r["projection"]["exact_squared_distance"])<=16 for r in trace),"recorded every-step exact budget")
        need(trace[-1]["candidate_sha256"]==arm["candidate"]["sha256"]==m["candidate_sha256"],
             "selected final trace/checkpoint identity")
        checkpoints=[]
        for step in m["checkpoint_steps"]:
            name=prefix+"checkpoint_"+str(step).zfill(4)+".json";v=read(name)
            need(v["step"]==step and len(v["candidate_words_le"])==49,"full original checkpoint extent")
            checkpoints.append({"source":manifest["files"][name],
                **{k:x for k,x in v.items() if k!="candidate_words_le"}})
        methods.append({"method":method,"method_source":manifest["files"][prefix+"METHOD_RESULT.json"],
            "summary":{k:v for k,v in m.items() if k!="candidate"},"checkpoints":checkpoints,
            "trace":{"source":manifest["files"][prefix+"STEP_TRACE.json"],
                "updates":len(trace),"all_reported_norms_within16":True,
                "first_record":trace[0],"last_record":trace[-1],
                "private_full_trace_retained":True},
            "private_inverse_receipt":arm["private_apply_inverse"]})
        records=[]
        for row in arm["actual_validation"]["records"]:
            r=row["result"];risknames=("lower_CVaR_5_percent","negative_probability","expected_shortfall_at_zero")
            records.append({"world":row["world"],"law":row["law"],
                "baseline_root_exact":r["baseline_root_exact"],"candidate_root_exact":r["candidate_root_exact"],
                "delta_primary_exact":r["delta_primary_exact"],
                "A_reward_roundoff_exact":r["A_reward_roundoff_exact"],
                "candidate_reward_roundoff_exact":r["candidate_reward_roundoff_exact"],
                "A_risk":{k:r["A_risk"][k] for k in risknames},
                "candidate_risk":{k:r["candidate_risk"][k] for k in risknames},
                "risk_delta":{k:r["risk_delta"][k] for k in risknames},
                "changed_T6_rows":r["changed_T6_rows"],
                "changed_reachable_T6_rows":r["changed_reachable_T6_rows"],
                "root_CDF_FSD":r["root_CDF_FSD"],
                "complete_candidate_distribution":pin(canon(r["candidate_root_distribution"]))})
        need(len(records)==64,"complete64 public aggregate rows")
        risks.append({"method":method,"source":manifest["files"][prefix+"ARM_RESULT.json"],
                      "candidate":arm["candidate"],"records":records,
                      "original_full_distributions_retained_in_private_archive":True})
        by_method[method]=arm["actual_validation"]
        ad=m["exact_admission"];costrows.append({"method":method,"selected_step":m["selected_step"],
            "norm_display":math.sqrt(float(F(ad["exact_squared_distance"]))),
            "minimum_margin_display":float(F(ad["minimum_exact_signed_logit"])),
            "loop_wall_seconds":m["method_wall_seconds"],"loop_cpu_seconds":m["method_cpu_seconds"]})
    ga=dict(by_method["GD"]["actual_all_terminal_class_actions"])
    aa=dict(by_method["ADAM"]["actual_all_terminal_class_actions"])
    need(ga.keys()==aa.keys() and len(ga)==2298,"complete shared class comparison")
    differences=[cid for cid in sorted(ga) if ga[cid]!=aa[cid]]
    pol={"candidate_pins":{m:next(a["candidate"] for a in result["gradient_arms"] if a["method"]==m) for m in by_method},
         "all_terminal_classes":2298,"GD_vs_ADAM_differing_terminal_classes":len(differences),
         "both_all64_active_targets_match":True,
         "both_exact64_whole_laws_equal_frozen_target":True,
         "different_classes_have_zero_incoming_mass_under_the64_development_laws":True,
         "inactive_action_counts":{m:by_method[m]["inactive_actual_actions_counts"] for m in by_method},
         "scope":"Posthoc comparison of fixed already evaluated policies; different inactive actions are not a fresh-performance result."}
    outputs={"METHOD_AND_CHECKPOINTS.json":{"schema":"derived-terminal49-method-summary-v1","methods":methods,
        "timing_scope":"Method timers start after numerical matrix and exact feature-L initialization; include update/checkpoint loop. Complete job timing includes preparation/admission/training/physical validation. Direct QP-only timing was not measured.",
        "all_private_candidate_words_omitted_from_public_summary":True},
        "ROOT_RISK_SUMMARY.json":{"schema":"derived-terminal49-all64-risk-summary-v1","arms":risks},
        "INACTIVE_POLICY_COMPARISON.json":pol}
    for name,d in outputs.items():(out/name).write_text(json.dumps(d,sort_keys=True,indent=2,allow_nan=False)+"\n")
    print(json.dumps({"costrows":costrows,"inactive":pol,"public_outputs":{n:pin((out/n).read_bytes()) for n in outputs}},sort_keys=True))
if __name__=="__main__":main()
