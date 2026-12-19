"""Pure data audit of actual stored JSON; no candidate imports or scientific execution."""
import json, hashlib
from pathlib import Path
from fractions import Fraction
P=Path("/tmp/hepta_ndu_722d298732ac/margin_actual_analysis_v1")
checks=[]
def ck(n,b):
    checks.append({"check":n,"passed":bool(b)})
    if not b: raise ValueError(n)
def pairs(rows):
    out={}
    for k,v in rows:
        if k in out: raise ValueError("duplicate JSON key")
        out[k]=v
    return out
def parse(s):
    return json.loads(s,object_pairs_hook=pairs,parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
def ident(r):
    return {"bytes":len(r),"sha256":hashlib.sha256(r).hexdigest(),"git_blob":hashlib.sha1(b"blob "+str(len(r)).encode()+b"\0"+r).hexdigest()}
def f(q):
    ck("rational exact pair",isinstance(q,list) and len(q)==2 and all(isinstance(x,str) for x in q) and int(q[1])>0)
    return Fraction(int(q[0]),int(q[1]))
def view(q):
    return {"exact":str(q),"approximate":float(q)}
def save(n,o):
    r=(json.dumps(o,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    (P/n).write_bytes(r)
    return ident(r)
inp=parse((P/"PRIMARY_INPUT.json").read_text());d={};ids={}
for row in inp["originals"]:
    r=row["raw"].encode();i=ident(r);ck("Git "+row["role"],i["git_blob"]==row["git_blob"])
    ids[row["role"]]=i;d[row["role"]]=parse(r)
p,ph,m,v=(d[k] for k in ("parent","phase","manifest","verification"))
ck("complete exact primary sizes",[ids[k]["bytes"] for k in ("parent","phase","manifest","verification")]==[10479,1247,73189,139501])
for x in inp["sources"]:
    i=ident(x["raw"].encode());name="neural_media_"+("codecs" if x["role"]=="codec" else x["role"])+".py"
    ck("source Git "+x["role"],i["git_blob"]==x["git_blob"])
    ck("actual source SHA "+x["role"],i["sha256"]==v["source_sha256"][name])
w=next(x["raw"] for x in inp["sources"] if x["role"]=="worker")
ck("pairwise source direction",'ordered[a] = {b: tree_api.improvement(final_eval[b], final_eval[a])' in w)
ck("successful parent and child",p["passed"] and p["child_started"] and p["group_absent"] and ph["exit_code"]==0 and ph["complete"] and ph["group_absent"] and not ph["timeout"])
files=dict(m["files"]);ck("489 exact listed",len(files)==489 and "ARTIFACT_MANIFEST.json" not in files)
for name,x in files.items():
    ck("manifest tuple "+name,set(x)=={"bytes","sha256"} and type(x["bytes"]) is int and 0<=x["bytes"]<=4194304 and len(x["sha256"])==64 and set(x["sha256"])<=set("0123456789abcdef") and not name.startswith("/") and all(a not in ("",".","..") for a in name.split("/")))
files["ARTIFACT_MANIFEST.json"]={k:ids["manifest"][k] for k in ("bytes","sha256")}
for role,name in (("parent","parent_receipt.json"),("phase","child_phase.json"),("verification","calculation/verification.json")):
    ck("primary binding "+role,files[name]=={k:ids[role][k] for k in ("bytes","sha256")})
ck("parent verification pin",p["child_result"]["verification"]==files["calculation/verification.json"])
child={k:x for k,x in files.items() if k.startswith("calculation/")}
ck("485 child files",len(child)==p["child_result"]["child_files"]==485)
ck("child bytes",sum(x["bytes"] for x in child.values())==p["child_result"]["child_output_bytes"]==76106582)
ck("483 prefix unique",len(v["artifact_prefix"])==len({r["name"] for r in v["artifact_prefix"]})==483)
for r in v["artifact_prefix"]:
    ck("prefix tuple "+r["name"],files["calculation/"+r["name"]]=={"bytes":r["bytes"],"sha256":r["sha256"]})
ck("prefix bytes",sum(x["bytes"] for x in v["artifact_prefix"])==v["artifact_bytes_before_final"])
for stream in ("stdout","stderr"): ck("log "+stream,ph["logs"][stream]==files["child."+stream])
ck("490 bytes and cap",len(files)==490 and sum(x["bytes"] for x in files.values())==76191937<96*(1<<20))
u={(x["bytes"],x["sha256"]) for x in files.values()};cp={k:x for k,x in files.items() if k.endswith(".f32le")}
ck("unique totals",len(u)==265 and sum(x[0] for x in u)==40422706)
ck("checkpoints",len(cp)==17 and all(x["bytes"]==3308492 for x in cp.values()) and v["full_checkpoint_bytes"]==17*3308492)
ck("XOR totals",len({x["sha256"] for x in cp.values()}-{v["initial_checkpoint"]["sha256"]})==8)
for k,n in {"actual_tree_count":224,"strict_batch_count":28,"oracle_count":4,"content_summary_count":28,"content_gate_count":16,"proposal_count_completed":16,"proposal_count_required":16,"proposal_lstsq_calls":400,"proposal_repairs_applied":16,"proposal_repairs_rejected":0,"proposal_root_initial_calls":256,"proposal_text_head_calls":256,"proposal_text_byte_decodes":256,"canonical_tree_head_emissions":17024,"canonical_tree_byte_decodes":17024,"actual_head_emissions":17280,"actual_byte_decodes":17280,"actual_policy_calls":2016,"exact_leaf_scores":16352,"strict_positive_atoms":16352,"large_encoder_new_forward_calls_in_worker":0,"extra_actual_tree_evaluations":0}.items():
    ck("reported counter "+k,v[k]==n)
for k in ("foundation_encoder_trained","full_neural_global_optimality_established","natural_population_improvement_established","deployment_accepted","missing_original_payloads_independently_rescorable","all_prefix_payloads_saved","all_gradient_arrays_saved"):
    ck("limit "+k,v[k] is False)
arms=("joint_gated","joint_ungated","static_gated","factorized_gated")
rows={a:[] for a in arms};rounds=[];margin=Fraction(1,1<<32)
def gate(g,n):
    lo=f(g["new_minus_old_quantized_ce_lower"]);required=f(g["required_unquantized_margin"]);corrected=f(g["unquantized_ce_gain_lower"])
    ck(n+" exact Q32 correction",required==margin and corrected==lo-margin)
    ck(n+" exact strict predicate",g["strictly_accepted"]==(lo>margin))
    return corrected
for r in v["rounds"]:
    a=r["arm"];rows[a].append(r);c=r["content_gate"]
    before,after,gain=(list(map(f,c[k])) for k in ("quality_before","quality_after","quality_gain"))
    ck(a+" exact quality difference",len(gain)==4 and gain==[y-x for x,y in zip(before,after)])
    ck(a+" quality in unit interval",all(0<=x<=1 for x in before+after))
    ck(a+" fixed mu",c["mu_denominator"]==584 and len(c["context_ids"])==8 and f(c["strict_per_modality_threshold"])==0 and not c["selection_uses_evaluation_targets"])
    complete=c["candidate_incomplete_path_count"]==0;positive=all(x>0 for x in gain)
    ck(a+" exact completion/content",c["all_candidate_paths_complete"]==complete and c["all_modalities_strictly_improved"]==positive and c["content_gate_passed"]==(complete and positive))
    lo=gate(r["gate"],a+" round "+str(r["round"]));both=r["gate"]["strictly_accepted"] and c["content_gate_passed"]
    ck(a+" strict intersection",r["ndu_and_content_passed"]==both)
    ck(a+" commit rule",r["ungated_control"]==(a=="joint_ungated") and r["committed"]==(a=="joint_ungated" or both) and not r["selection_used_evaluation_targets"])
    rounds.append({"arm":a,"round":r["round"],"committed":r["committed"],"ce_pass":r["gate"]["strictly_accepted"],"content_pass":c["content_gate_passed"],"quality_gains":list(map(view,gain)),"corrected_ce_lower":view(lo)})
for a in arms:
    ck(a+" four rounds",[r["round"] for r in rows[a]]==[1,2,3,4])
    current=v["initial_checkpoint"]["sha256"]
    for r in rows[a]:
        ck(a+" old checkpoint",r["old_checkpoint_sha256"]==current)
        current=r["proposed_checkpoint_sha256"] if r["committed"] else current
        ck(a+" retained checkpoint",r["retained_checkpoint_sha256"]==current)
        ck(a+" saved candidate pin",files["calculation/checkpoints/"+a+"_proposal_%02d.f32le"%r["round"]]["sha256"]==r["proposed_checkpoint_sha256"])
    ck(a+" final checkpoint",current==v["final_checkpoints"][a]["sha256"])
    ck(a+" commit pattern",[r["committed"] for r in rows[a]]==([True]*4 if a=="joint_ungated" else [True,False,False,False]))
evaluation=[]
for c in v["comparisons"]:
    b,a=c["evaluation_content_before"],c["evaluation_content_after"]
    ck(c["arm"]+" fixed eval distribution",b["context_ids"]==a["context_ids"]==c["held_out_participants"] and b["denominator"]==a["denominator"]==584 and not b["policy_counts_used_as_mu"] and not a["policy_counts_used_as_mu"] and not c["evaluation_content_used_for_selection"])
    before,after=list(map(f,b["quality_means"])),list(map(f,a["quality_means"]))
    ck(c["arm"]+" same heldout text",before[0]==0 and after[0]==Fraction(54839038931,226584758400))
    lo=gate(c["finite_evaluation_pairwise"],c["arm"]+" eval")
    evaluation.append({"arm":c["arm"],"before":list(map(view,before)),"after":list(map(view,after)),"quality_gains":[view(y-x) for x,y in zip(before,after)],"ce_pass":c["finite_evaluation_pairwise"]["strictly_accepted"],"corrected_ce_lower":view(lo)})
ordered=[]
for new,cs in v["final_arm_pairwise_comparisons"].items():
    for old,g in cs.items():
        lo=gate(g,new+" minus "+old)
        ordered.append({"new":new,"old":old,"ce_pass":g["strictly_accepted"],"corrected_ce_lower":view(lo)})
q=Fraction(54839038931,226584758400);bound=(8*q-1)/7;ck("other seven lower bound positive",bound>0)
br=inp["baseline_ab"]["raw"].encode();ck("baseline Git",ident(br)["git_blob"]==inp["baseline_ab"]["git_blob"]);base=parse(br)
ck("baseline 12 gated hold",all(not r["committed"] for r in base["rounds"] if not r["ungated_control"]))
result={"schema":"margin-actual-primary-independent-data-audit-v1","passed":True,"primary_identities":ids,
 "scope":"four complete primary originals and exact JSON/rational consistency; not full 490 payload reception or independent interval recomputation",
 "file_counts":{"listed":489,"including_manifest":490,"bytes":76191937,"unique_objects":265,"unique_bytes":40422706,"unique_checkpoint_xor_objects":8,"planned_zip_members":268},
 "rounds":rounds,"heldout":evaluation,"final_pairwise":ordered,"fixed_mu_text_overlap_sensitivity":{"observed_text_mu":view(q),"one_duplicate_context_max_weight":"1/8","remaining_seven_average_lower_bound":view(bound),"not_claimed":"each of seven improves, near-duplicate absence, unseen-test or population generalization"},
 "reported_resources":{"parent_wall":p["elapsed_before_publication"],"parent_aggregate_cpu":p["aggregate_cpu_seconds"],"phase_wall":ph["elapsed_seconds"],"worker":v["actual_cost"],"baseline_AB_worker":base["actual_cost"]},
 "cost_scope":"nested wall/CPU/RSS reports are not additive; 400 lstsq CPU not separately timed",
 "pending":["all 490 raw bodies","individual proposal rank/radius/logit words","all actual counterfactual payloads unavailable","individual heldout tree split/oracle bodies","normal H authentication remains ROOT provenance"],
 "candidate_execution":False,"H_calls":0,"ref_mutation":False}
resultid=save("ACTUAL_DATA_AUDIT.json",result);checksid=save("ACTUAL_DATA_CHECKS.json",checks)
print(json.dumps({"checks":len(checks),"all_passed":all(r["passed"] for r in checks),"result":resultid,"checklist":checksid,"heldout":evaluation,"pairwise":ordered,"bound":view(bound)},ensure_ascii=False))
