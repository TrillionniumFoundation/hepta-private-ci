"""Post-run independent arithmetic only: no candidate imports, Stem calls or native calls."""
from pathlib import Path
from fractions import Fraction as F
import base64, collections, hashlib, json, math
import numpy as np
ROOT=Path(__file__).resolve().parent
RAW=ROOT/"raw"
REF=ROOT/"references"
CHECKS=[]
def ck(v,n):
    if not v: raise AssertionError(n)
    CHECKS.append(n)
def rd(n): return json.loads((RAW/n).read_text())
def nz(p):
    with np.load(p,allow_pickle=False) as a: return {k:a[k].copy() for k in a.files}
def rat(q): return {"numerator":str(q.numerator),"denominator":str(q.denominator)}
def frac(q): return F(int(q["numerator"]),int(q["denominator"]))
def sha(b): return hashlib.sha256(b).hexdigest()
def git(b): return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def same(a,b): return a.shape==b.shape and a.dtype==b.dtype and a.tobytes()==b.tobytes()
def margin(a): return a[:,9]-a[:,8]
def ah(a):
    a=np.ascontiguousarray(a,dtype="<f8")
    return sha(json.dumps(dict(shape=list(a.shape),dtype="<f8"),sort_keys=True).encode()+a.tobytes())
def acc(a,b,y):
    ac=np.where(a>0,1,-1)==y
    bc=np.where(b>0,1,-1)==y
    d=bc.astype(np.int64)-ac.astype(np.int64)
    return dict(parent_correct=int(ac.sum()),candidate_correct=int(bc.sum()),
                repairs=np.flatnonzero(~ac&bc).tolist(),regressions=np.flatnonzero(ac&~bc).tolist(),
                net_correct_change=int(d.sum()),mirror_pair_delta=d.reshape(-1,2).sum(1).tolist())
eb={p:base64.b64decode(o["content"]) if o["encoding"]=="base64" else o["content"].encode()
    for p,o in json.loads((ROOT/"expected_run_sources.json").read_text()).items()}
freeze=rd("SOURCE_FREEZE.json")["files"]
ck(len(freeze)==len(eb)==62 and len({x["path"] for x in freeze})==62,"62 unique source/input records")
for x in freeze:
    b=eb[x["path"]]
    ck(git(b)==x["git_blob"] and sha(b)==x["sha256"] and ("bytes" not in x or len(b)==x["bytes"]),"source "+x["path"])
pre=rd("PRE_EVALUATION_FREEZE.json")
ck(pre["source_files"]==freeze and pre["parent_model_calls"]==pre["candidate_readout_calls"]==0,"pre-evaluation freeze and zero counters")
ck(pre["new192_input_sha256"]==sha(eb["candidate/NEW192_INPUTS.npz"])
   and pre["old_panel_sha256"]==sha((RAW/"RECOVERED_FIXED_INPUTS.npz").read_bytes()),"pre-evaluation input identities")
ck(pre["protocol_sha256"]==sha(eb["candidate/PROTOCOL.json"]),"protocol identity")
(REF/"COLD_INPUTS.npy").write_bytes(eb["baseline/frozen_source/tools/hcsn/evidence_cell_20261230/results/COLD_INPUTS.npy"])
cold=np.load(REF/"COLD_INPUTS.npy",allow_pickle=False)
p=nz(REF/"frozen_inputs/LP_INPUT_ARRAYS.npz")
ret=nz(REF/"frozen_inputs/RETENTION_INPUTS.npz")
w=nz(REF/"frozen_inputs/EXACT_WITNESS_ARRAYS.npz")["verified_vector"]
oi=nz(RAW/"RECOVERED_FIXED_INPUTS.npz")
ni=nz(REF/"NEW192_INPUTS.npz")
mem=nz(REF/"MEMORY_PARAMETERS.npz")
meta=json.loads(eb["candidate/NEW192_EPISODES.json"])
prior=json.loads(eb["prior/frozen_inputs/NEW192_EPISODES.json"])
ck([(x["family"],x["pair"],x["mirror"]) for x in meta]==[(f,k,s) for f in ("static","markov","forced_switch") for k in range(512,544) for s in (1,-1)],"new192 generator metadata")
ck(all(ah(x)==m["input_hash"] for x,m in zip(ni["inputs"],meta)),"new192 preregistered array hashes")
known={ah(x) for x in oi["inputs"]}|{ah(cold)}|{x["input_hash"] for x in prior}
ck(not known & {x["input_hash"] for x in meta},"new192 distinct from old/COLD/exposed384..415")
ck(same(oi["truth"][:,-1],p["all_terminal_truth"]),"old terminal truth")
ck(same(mem["observations"][0],oi["inputs"][0,:64]) and same(mem["observations"][1],oi["inputs"][490,:64])
   and mem["responses"].tolist()==[1,-1],"two old supervised templates")
result=rd("RESULT.json")
finite=rd("FINITE_POLICY_RESULT.json")
fa=nz(RAW/"FINITE_POLICY_ARRAYS.npz")
R=F(1,8)
tau=F(float.fromhex("0x1.47b248p-6"))
ck(tau>=F(.020001) and F(float(np.nextafter(np.float32(float(tau)),np.float32(-np.inf))))<F(.020001)
   and F(float(R-tau))==R-tau,"exact tau ceiling and exact R-tau")
inactive=[k for k in range(28) if k not in (8,9,12,13,20,21)]
panels={}
arrays={}
inputs=[]
truths=[]
terminal={}
for name,n,x,y in [("old_panel",769,np.concatenate((oi["inputs"],cold[None])),np.r_[oi["truth"][:,-1],1]),
                   ("new192_panel",192,ni["inputs"],ni["truth"][:,-1])]:
    a=nz(RAW/name/"ACTUAL_ARRAYS.npz"); arrays[name]=a
    ck(all(len(v)==65*n for v in a.values()),name+" saved row count")
    ck(all(np.isfinite(a[k]).all() for k in ("outputs","parent_outputs","features")),name+" finite arrays")
    q=np.flatnonzero(a["query"])
    ck(np.array_equal(q,np.arange(64,65*n,65)),name+" explicit query positions")
    ck(np.array_equal(a["cursor"],np.tile(np.arange(1,66),n)) and
       np.array_equal(a["physical_time"],np.tile(np.arange(1.,66.),n)),name+" owner frontier/time")
    ck(same(a["outputs"][~a["query"]],a["parent_outputs"][~a["query"]]),name+" observations bitwise unchanged")
    ck(same(a["outputs"][:,inactive],a["parent_outputs"][:,inactive]),name+" inactive22 outputs bitwise unchanged")
    for out in (a["outputs"],a["parent_outputs"]):
        ck(same(out[:,8:10],out[:,12:14]) and same(out[:,8:10],out[:,20:22]),name+" declared pair equality")
    cm,pm=margin(a["outputs"]),margin(a["parent_outputs"])
    terminal[name]=(pm[q],cm[q],y)
    d=[F(float(z))-F(float(m)) for z,m in zip(cm[q],pm[q])]
    ck(max(map(abs,d))<=R,name+" all query displacements bounded exactly")
    mse=sum((v*v for v in d),F(0))/(n*65)
    ck(mse<F(1,10000),name+" exact event MSE gate")
    total=768 if name=="old_panel" else n
    report=acc(pm[q][:total],cm[q][:total],y[:total])
    rr=rd(name+"/PANEL_RESULT.json")
    ca=[v for v in rr.values() if isinstance(v,dict) and "parent_correct" in v and "candidate_correct" in v]
    ck(len(ca)==1,name+" one original accuracy report"); rr=ca[0]
    ck(report["parent_correct"]==rr["parent_correct"] and report["candidate_correct"]==rr["candidate_correct"]
       and report["repairs"]==rr["repaired_indices"] and report["regressions"]==rr["regression_indices"],
       name+" independent array accuracy matches saved report")
    report.update(actual_rows=65*n,query_rows=n,max_exact_query_displacement=rat(max(map(abs,d))),
                  exact_all_event_mse=rat(mse),all_event_rmse=math.sqrt(float(mse)))
    if name=="old_panel":
        ck(same(a["features"][ret["retention_row_ids"]],ret["retention_h"]) and
           same(a["features"][64],p["all_terminal_features"][0]),"all49985 frozen feature rows")
        ck(same(a["parent_outputs"][ret["retention_row_ids"],8:10],ret["actual_retention_teacher"]),"49984 frozen teacher pair rows")
        ck(same(pm[q][:768],p["all_terminal_native_margin"]) and pm[q][-1]==p["cold_native_margin"],"769 frozen native terminal margins")
        ck(same(fa["projected"],cm[q]) and same(fa["proposal"],a["proposal"][q]) and same(fa["parent_margin"],pm[q]),"finite versus replay terminal bytes")
        ids=np.r_[0,p["selected_old_correct_indices"],768]
        labs=np.r_[p["all_terminal_truth"][0],p["all_terminal_truth"][p["selected_old_correct_indices"]],1]
        ck(np.array_equal(fa["constraint_indices"],ids),"original639 row identity")
        slacks=[int(v)*F(float(z))-F(float(b)) for v,z,b in zip(labs,cm[q][ids],p["b"])]
        ck(len(slacks)==639 and min(slacks)>0,"all639 exact original strict inequalities")
        ck(same(cm[q][p["selected_old_correct_indices"]],pm[q][p["selected_old_correct_indices"]])
           and cm[q][-1]==pm[q][-1],"original637/COLD native margin retention")
        other=sum((v*v for v in d[1:768]),F(0))/(767*65)
        ck(other==frac(finite["exact_other767_mse"]) and other<=F(1,24544),"exact old event MSE and analytic bound")
        ck(d[-1]==0 and np.count_nonzero(cm[:64]-pm[:64])==0,"COLD/target-nonterminal no changes")
        report.update(strict639=True,min_exact_strict_slack=rat(min(slacks)),target_margin=float(cm[q][0]),
                      other767_exact_mse=rat(other),other767_rmse=math.sqrt(float(other)),
                      cold_rmse=0,target_nonterminal_rmse=0,features_byte_compared=49985,
                      teacher_headpairs_byte_compared=49984,whole_historical_state_arrays_byte_compared=False)
    else:
        report["per_family"]={}
        for k,f in enumerate(("static","markov","forced_switch")):
            s=slice(k*64,(k+1)*64)
            fr=acc(pm[q][s],cm[q][s],y[s])
            fmse=sum((v*v for v in d[s]),F(0))/(64*65)
            fr.update(exact_event_mse=rat(fmse),event_rmse=math.sqrt(float(fmse)))
            report["per_family"][f]=fr
    panels[name]=report
    inputs.extend(x);truths.extend(y.tolist())

component=rd("COMPONENT_REFERENCE_639.json")
ids=np.r_[0,p["selected_old_correct_indices"],768]
hh=arrays["old_panel"]["features"][np.flatnonzero(arrays["old_panel"]["query"])][ids]
labs=np.r_[p["all_terminal_truth"][0],p["all_terminal_truth"][p["selected_old_correct_indices"]],1]
wf=[F(float(v)) for v in w]
peak=F(0)
for k,(h,lab,b,r) in enumerate(zip(hh,labs,p["b"],component)):
    h=[F(float(v)) for v in h]
    phi=h+[h[i]*h[j] for i in range(11) for j in range(i,11)]
    exact=sum((u*v for u,v in zip(phi,wf)),F(0))
    slack=int(lab)*exact-F(float(b))
    err=abs(F(float(fa["proposal"][ids[k]]))-exact)
    ck(r["row"]==k and err==frac(r["error"]) and slack==frac(r["original_exact_slack"])
       and slack>0 and 4*err<=slack and r["precision_reserve_pass"],"exact polynomial639 row "+str(k))
    peak=max(peak,4*err/slack)

queries=rd("QUERY_RECEIPTS.json")["queries"]
ck(len(queries)==len(inputs)==961,"961 actual auxiliary receipts")
matches=[]; peak_bits=0; distance_count=0; reasons=collections.Counter(); bayes=[]
for k,(x,r) in enumerate(zip(inputs,queries)):
    j=[(F(1,6),F(1,6)) for _ in range(3)]
    for t,signal in enumerate(x[:64,0]):
        for family in range(3):
            a,b=j[family]
            if family==1 and t>0: a,b=(7*a+b)/8,(a+7*b)/8
            if family==2 and t==48: a,b=b,a
            prob=F(13,20) if family==0 else F(4,5)
            ea,eb=(prob,1-prob) if signal>0 else (1-prob,prob)
            j[family]=a*ea,b*eb
    likelihood=[v for pair in j for v in pair]
    weights=[int(v) for v in r["weights"]]
    ck(all(F(v,6*40**64)==u for v,u in zip(weights,likelihood)),"independent six-state likelihood "+str(k))
    signed=sum(weights[::2])-sum(weights[1::2]); total=sum(weights)
    ck(str(signed)==r["signed_mass"] and str(total)==r["total_mass"],"logged exact posterior "+str(k))
    bayes.append(1 if signed>0 else -1)
    peak_bits=max(peak_bits,*(v.bit_length() for v in weights))
    em=[]
    for index,template in enumerate(mem["observations"]):
        ds=F(0)
        for u,v in zip(x[:64].flat,template.flat):
            ds+=(F(float(u))-F(float(v)))**2;distance_count+=1
            if ds>R*R: break
        if ds<=R*R: em.append(index)
    match=r["memory_parameter_index"]
    ck(em==([] if match is None else [match]),"exact memory membership "+str(k))
    if match is not None: matches.append(dict(index=k,parameter=match))
    name="old_panel" if k<769 else "new192_panel"; ai=k if k<769 else k-769
    a=arrays[name]; row=65*ai+64
    pm=float(margin(a["parent_outputs"][row:row+1])[0])
    cm=float(margin(a["outputs"][row:row+1])[0]);prop=float(a["proposal"][row])
    ck(r["owner_cursor"]==65 and r["physical_time"]==65 and r["parent_margin"]==pm and r["margin"]==cm and r["proposal"]==prop,"receipt/actual output "+str(k))
    reasons[r["reason"]]+=1
    if match is None and cm!=pm:
        s=1 if cm>0 else -1
        ck(s*signed>0 and s*prop>0 and abs(F(pm))<=R-tau and F(cm)==s*tau,"nonlocal flip obeys exact Bayes/P3/budget "+str(k))
ck(matches==[dict(index=0,parameter=0),dict(index=490,parameter=1)],"only two old memory hits")
ck(sum(len(a["features"]) for a in arrays.values())==62465 and sum(int(a["query"].sum()) for a in arrays.values())==961,"actual saved step/query counts")
ck(result["counters"]["step_attempts"]==result["counters"]["step_returns"]==62465
   and result["counters"]["readout_attempts"]==961 and result["total_candidate_kernel_calls"]==962
   and result["total_candidate_kernel_rows"]==1730,"reported native/producer calls versus raw rows")
ck(result["auxiliary"]["belief_updates"]==61504 and finite["candidate_belief_updates"]==49216
   and result["reference_counts"]["posteriors"]==969 and result["reference_counts"]["emission_updates"]==62016,"distinct live/finite/reference count scopes")
refusals=rd("OWNER_REFUSALS.json")
ck(len(refusals)==len({r["name"] for r in refusals})==16 and all(r["rejected"] for r in refusals),"saved16 owner/profile refusals")
ck(all(result[k] for k in ("execution_complete","old_panel_qualified","new192_no_classification_regression","new192_event_rmse_le_001","new192_strict_same_family_gain","actual_call_accounting","source_and_inputs_unchanged")),"named scientific flags")
diagnostic={}
for name,b,n in [("old_panel",np.array(bayes[:768]),768),("new192_panel",np.array(bayes[769:]),192)]:
    pm,cm,y=terminal[name];pm,cm,y=pm[:n],cm[:n],y[:n]
    dx={"parent_to_bayes":acc(pm,b,y),"parent_to_candidate":acc(pm,cm,y),"candidate_to_bayes":acc(cm,b,y),"per_family":{}}
    block=n//3
    for k,f in enumerate(("static","markov","forced_switch")):
        s=slice(k*block,(k+1)*block)
        dx["per_family"][f]={"parent_to_bayes":acc(pm[s],b[s],y[s]),"parent_to_candidate":acc(pm[s],cm[s],y[s]),"candidate_to_bayes":acc(cm[s],b[s],y[s])}
    diagnostic[name]=dx
diagnostic.update(status="POST_HOC_DIAGNOSTIC_ONLY",model="fixed prior1/3 over families and1/2 initial sign; exact original transition/emission laws",
                  tie_break="posterior zero selects-1; not tuned",new_input_evaluations=0,Stem_calls=0,
                  standalone_Bayes_wall_time="not independently timed",
                  scope="Pure binary classifier shares causal signal observations; does not satisfy original hard target or event-output contract by itself.")
report={"schema":"hepta.hcsn.causal-belief.independent-array-audit.v1","passed":True,
        "source_commit":"9eb9fcdec4849dc40b50d3f82997d7a2f0d91d3e","run_id":53262601137,"job_id":164944795407,
        "audit_source_sha256":sha(Path(__file__).read_bytes()),"audit_model_calls":0,"audit_native_kernel_calls":0,
        "checks":len(CHECKS),"checked_source_files":62,"panels":panels,
        "component639":{"exact_polynomial_recomputed":639,"quarter_slack_reserves_pass":True,
                        "max_4error_over_slack":float(peak),"max_ratio_exact":rat(peak),
                        "original_software_bit_comparison_reported_pass":not finite["software_bit_mismatches"],
                        "software_kernel_not_rerun_by_this_audit":True},
        "causal_auxiliary":{"independent_joint_likelihoods":961,"independent_emission_updates":61504,
                            "peak_weight_bits":peak_bits,"exact_memory_matches":matches,
                            "independent_distance_coordinates":distance_count,"actual_reason_counts":dict(reasons)},
        "ci_call_accounting":{"producer_step_attempts":62465,"producer_step_returns":62465,"replay_query_native_calls":961,
            "finite_native_batch_calls":1,"finite_native_rows":769,"total_native_kernel_calls":962,"total_native_kernel_rows":1730,
            "live_belief_updates":61504,"finite_auxiliary_belief_updates":49216,"unit_exposed_updates":512,
            "independent_reference_posteriors":969,"independent_reference_emission_updates":62016,
            "live_distance_coordinates":7090,"finite_distance_coordinates":6493,"reference_distance_coordinates":17683,
            "live_pruned_templates":1920,"supervised_memory_examples":2},
        "costs_original":json.loads((ROOT/"STATUS.json").read_text()),
        "timing_scope":{"instrumented_parent_seconds":result["counters"]["parent_seconds"],
                        "instrumented_readout_seconds":result["counters"]["readout_seconds"],
                        "instrumented_auxiliary_seconds":result["auxiliary"]["seconds"],"qualification_seconds":result["seconds"],
                        "independent_speed_benchmark":False,"hardware_energy_measured":False},
        "post_hoc_same_information_bayes_baseline":diagnostic,
        "limits":["Same-family frozen finite panel only; no cross-task or population/statistical guarantee.",
                  "Two supervised templates are explicit memory; optimizer call count zero does not mean no learned information.",
                  "All observation outputs/inactive22 heads unchanged; fixed owner terminal-query contract.",
                  "Old feature/teacher byte references exist; full historical core-state arrays lack independent byte reference.",
                  "Full-model FP32, actual HIA/device, closed-loop cumulative benefit and live deployment remain unqualified.",
                  "Continuous ideal-mixture expectation theorem is distinct from finite-PRNG evidence.",
                  "Exit code alone does not require positive gain; actual saved gain flag and independently recomputed arrays do pass.",
                  "This audit reuses exact raw arrays; no producer/native consumer rerun."]}
(ROOT/"INDEPENDENT_ARRAY_AUDIT.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
(ROOT/"INDEPENDENT_ARRAY_CHECKS.json").write_text(json.dumps(CHECKS,indent=2)+"\n")
print(json.dumps(report,sort_keys=True))
