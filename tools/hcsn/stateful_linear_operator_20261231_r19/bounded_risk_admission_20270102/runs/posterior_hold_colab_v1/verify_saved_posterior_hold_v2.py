"""Inspect original posterior-hold records without importing scientific code."""
import argparse
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
import hashlib, io, json, math, posixpath, traceback, zipfile
from pathlib import Path

ARTIFACT_SHA="c3857ba648d0071315dff5f1a63fdd2b3edb50ba8ec6d3041c64fa90c63118be"
SOURCE_SHA="d012c4518dcb7c6494c2013e8fc7ab8d02fb9ce5e876313a609c70520f5152e6"
FREEZE_SHA="430e6e9b3ab8cb0f280b7d88c326f2903ba4d29a8e09f195dbb52c4d5d4228d9"
WRAPPER_SHA="197e5a6a4037c2dc25b70daa2220bfc72079438961e793c71d7fb0429cb8b538"
BASE="partial_observation/posterior_qualification"
checks=[];stats=Counter();max_width=F(0);max_difference=F(0)
def ck(ok,label):
    checks.append({"id":label,"passed":bool(ok)})
    if not ok:raise AssertionError(label)
def sha(b):return hashlib.sha256(b).hexdigest()
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)
def dump(p,x):p.write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False)+"\n")
def close_decimal(a,b,dps,label):
    ck(abs(a-b)<=F(1,10**(dps-6))*max(abs(b),F(1,10**dps)),label)

def model_contract(p):
    m=p["model"];r={k+"_exact":list(map(lambda x:str(F(x)),m[k])) for k in ("diffusion","reset","refractory","caps")}
    states=[]
    for s in m["initial_states"]:
        active=s["phase"]=="active"
        states.append(dict(phase=s["phase"],distance_exact=str(F(s["distance"])) if active else "0",
            age_exact="0" if active else str(F(s["age"])),future_count=0))
    r.update(beta_by_environment_exact=[[str(F(v)) for v in row] for row in m["beta_by_environment"]],
        prior_one_exact=str(F(m["prior_one"])),absolute_start_exact=str(F(m["absolute_start"])),
        absolute_deadline_exact=str(F(m["absolute_deadline"])),initial_states=states)
    return r

def posterior(s,label):
    global max_width
    o=s["observation"];m=o["model_contract"];p=o["posterior"]
    score=sum((-(F(b1)-F(b0))*F(x)/(2*F(d))-(F(b1)**2-F(b0)**2)*F(t)/(4*F(d))
        for b0,b1,d,x,t in zip(*m["beta_by_environment_exact"],m["diffusion_exact"],
                               o["displacement_exact"],o["active_time_exact"])),F(0))
    ck(p["prior_one_exact"]==m["prior_one_exact"] and p["precision"]==100
       and p["numerical_status"]=="enclosed" and F(p["log_likelihood_ratio_exact"])==score,
       label+":exact_score_prior")
    lo,hi=map(F,p["posterior_one"]);ck(0<=lo<=hi<=1 and hi-lo<=F("1e-60"),label+":posterior_interval")
    prior=F(m["prior_one_exact"])
    if prior in (0,1) or score==0:ck(lo<=prior<=hi,label+":structural_posterior")
    max_width=max(max_width,hi-lo)
    return score

def snapshot(s,initial,label):
    ck(s["root_contract"]==initial["root_contract"] and
       s["observation"]["model_contract"]==initial["observation"]["model_contract"],
       label+":immutable_root_identity")
    c=s["root_contract"];o=s["observation"];bal=F(s["balance_exact"]);init=F(s["initial_balance_exact"])
    used=c["resource_initial"]+sum(w*x["future_count"] for w,x in zip(c["resource_weights"],o["states"]))
    ck(init==F(c["epsilon_exact"])-F(c["minimum_risk_interval"][1]) and 0<=bal<=init
       and F(s["prepaid_spent_exact"])==init-bal,label+":nonreplenishing_balance")
    ck(0<=s["closed_segments"]<=s["issued_segments"]<=c["max_segments"]
       and s["issued_segments"]-s["closed_segments"]==int(s["pending"] is not None),
       label+":single_finite_pending")
    ck(s["observed_resource"]==used and s["observed_resource_exceeds_budget"]==(used>c["resource_budget"]),
       label+":observed_resource")
    now=F(o["observed_through_exact"]);end=F(c["absolute_deadline_exact"])
    ck(F(c["absolute_start_exact"])<=now<=end and o["completed"]==(now==end)
       and s["completed"]==(now==end and s["pending"] is None),label+":original_deadline")
    ck(s["physical_observations_proved"] is False and s["physical_execution_observed"] is False
       and s["owner_writes"]==0 and o["physical_observations_proved"] is False and o["owner_executions"]==0,
       label+":scope")
    posterior(s,label)

def saved_references(ev,post,prior,ids,label):
    global max_difference
    refs=ev["references"];ck([r["dps"] for r in refs]==[200,240],label+":fixed_precisions")
    points=[]
    for r in refs:
        tag=label+":"+str(r["dps"]);dps=r["dps"];rows=r["density_records"]
        ck(r["source"]=="killed_image_difference_and_first_hit_density" and r["candidate_imports"]==0
           and r["candidate_score_calls"]==0 and r["rigorous_reference_interval"] is False,tag+":scope")
        ck([(x["window"],x["cell"],x["record"],x["kind"]) for x in rows]==ids,tag+":complete_density_records")
        product=[F(1),F(1)]
        for row in rows:
            ck(len(row["density_by_environment"])==2 and all(F(x)>0 for x in row["density_by_environment"]),tag+":positive_density")
            if row["kind"]=="wait":ck(all(F(x)==1 for x in row["density_by_environment"]),tag+":unit_wait_likelihood")
            for t in (0,1):product[t]*=F(row["density_by_environment"][t])
        likelihood=list(map(F,r["likelihood_by_environment"]));weighted=list(map(F,r["unnormalized_posterior"]))
        for t in (0,1):close_decimal(likelihood[t],product[t],dps,tag+":saved_product:"+str(t))
        close_decimal(weighted[0],(1-prior)*likelihood[0],dps,tag+":prior_zero")
        close_decimal(weighted[1],prior*likelihood[1],dps,tag+":prior_one")
        ck(sum(weighted)>0,tag+":normalizer")
        point=F(r["posterior_one"]);close_decimal(point,weighted[1]/sum(weighted),dps,tag+":Bayes")
        points.append(point);stats["density_references_read"]+=1
    diff=abs(points[0]-points[1]);max_difference=max(max_difference,diff)
    ck(F(ev["precision_difference_exact"])==diff and diff<=F("1e-180"),label+":original_precision_gate")
    lo,hi=map(F,post["posterior_one"]);contained=[lo<=x<=hi for x in points]
    ck(ev["raw_reference_points_contained"]==contained and ev["reference_interval_is_rigorous"] is False,
       label+":reference_flags")
    structural=prior in (0,1) or F(post["log_likelihood_ratio_exact"])==0
    ck(all(contained) or (structural and all(abs(x-prior)<=F("1e-180") for x in points)),
       label+":original_point_enclosure_or_exact_boundary_gate")

def prepare(rec):
    label=rec["id"];b=rec["before"];r=rec["returned"];req=rec["request"];c=b["root_contract"]
    o=b["observation"];m=o["model_contract"];caps=list(map(F,m["caps_exact"]));n=len(caps)
    now=F(o["observed_through_exact"]);latest=F(req["latest"]);nom=list(map(F,req["nominal"]))
    allowance=F(req["allowance"]);balance=F(b["balance_exact"]);plan=r["planned_coefficients"]
    ck(b["pending"] is None and b["issued_segments"]<c["max_segments"] and
       now<latest<=F(c["absolute_deadline_exact"]) and 0<=allowance<=balance,label+":prepare_domain")
    ck(type(r["segment"]) is int and r["segment"]==b["issued_segments"]
       and r["start_exact"]==str(now) and r["latest_stop_exact"]==str(latest)
       and r["nominal_exact"]==list(map(str,nom)) and F(r["allowance_exact"])==allowance,
       label+":request_identity")
    ck(plan["posterior"]==o["posterior"] and plan["absolute_start_exact"]==str(now)
       and plan["absolute_end_exact"]==str(latest) and plan["absolute_deadline_exact"]==c["absolute_deadline_exact"]
       and plan["resource_weights"]==c["resource_weights"],label+":plan_identity")
    ck(plan["bound_semantics"]=="conditional_expected_drift_prepayment" and plan["pathwise_drift_bound"] is False
       and plan["debited"] is False and plan["owner_executions"]==0 and plan["physical_observations_proved"] is False,
       label+":conditional_prepayment_scope")
    lo,hi=map(F,plan["posterior"]["posterior_one"]);coefs=[]
    ck(len(plan["environment_coefficients"])==n,label+":coefficient_shape")
    for i,pair in enumerate(plan["environment_coefficients"]):
        ck(len(pair)==2 and all(0<=F(p["interval"][0])<=F(p["interval"][1]) for p in pair),label+":shared_intervals:"+str(i))
        x,y=[F(p["interval"][1]) for p in pair];coefs.append(max((1-lo)*x+lo*y,(1-hi)*x+hi*y))
        if c["resource_weights"][i]==0:ck(x==y==coefs[-1]==0,label+":zero_weight:"+str(i))
        stats["gradient_primitive_records_read"]+=2
    ck(plan["coefficient_upper_exact"]==list(map(str,coefs)),label+":exact_posterior_robust_maxima")
    p=r["projection"];raw=list(map(F,p["action"]));eta=F(p["multiplier"])
    metric=[1/(2*F(x)) for x in m["diffusion_exact"]]
    minimum=-sum((x*u for x,u in zip(coefs,caps)),F(0));bound=allowance+minimum
    dot=-sum((x*a for x,a in zip(coefs,raw)),F(0))
    objective=sum((h*(a-v)**2/2 for h,a,v in zip(metric,raw,nom)),F(0))
    ck(len(raw)==n and p["status"]=="optimal" and p["exact_kkt_verified"] is True and
       eta>=0 and dot<=bound and eta*(dot-bound)==0,label+":exact_QP_duality")
    ck(raw==[min(u,max(-u,v+eta*x/h)) for u,v,x,h in zip(caps,nom,coefs,metric)],label+":exact_QP_stationarity")
    ck(F(p["risk_dot"])==dot and F(p["bound"])==bound and F(p["minimum_dot"])==minimum
       and F(p["objective"])==objective,label+":exact_QP_arithmetic")
    ck(len(r["action"])==n,label+":stored_action_shape");actual=[]
    for i,(u,x,v) in enumerate(zip(caps,raw,r["action"])):
        ck(type(v) is float and math.isfinite(v),label+":finite_binary64:"+str(i));a=F.from_float(v)
        previous=math.nextafter(v,-math.inf)
        ck(-u<=x<=a<=u and (not math.isfinite(previous) or F.from_float(previous)<x),
           label+":minimal_upward_binary64:"+str(i));actual.append(a)
    charge=sum((x*(u-a) for x,u,a in zip(coefs,caps,actual)),F(0))
    ck(r["action_exact"]==list(map(str,actual)) and 0<=charge<=allowance and F(r["charge_exact"])==charge
       and F(r["balance_before_exact"])==balance and F(r["balance_after_exact"])==balance-charge,
       label+":actual_action_debit")
    ck(r["early_close_refund_exact"]=="0" and r["physical_execution_observed"] is False and r["owner_writes"]==0
       and r["execution_semantics"]=="constant while active; refractory gated; +U in observed gaps",
       label+":held_action_contract")
    e=deepcopy(b);e.update(balance_exact=str(balance-charge),prepaid_spent_exact=str(F(b["prepaid_spent_exact"])+charge),
        issued_segments=b["issued_segments"]+1,pending=deepcopy(r))
    ck(rec["after"]==e,label+":complete_prepare_transition")
    stats["prepares"]+=1;stats["actual_differs_from_nominal"]+=actual!=nom;stats["positive_charges"]+=charge>0

def observation(rec,actions,end,ret,memory):
    label=rec["id"];before=rec["before"]["observation"];m=before["model_contract"]
    n=len(actions);start=F(before["observed_through_exact"]);end=F(end)
    records=rec["request"]["records"];ck(start<end<=F(m["absolute_deadline_exact"]) and len(records)==n,label+":whole_window")
    expected=deepcopy(before);states=expected["states"];ss=list(map(F,before["displacement_exact"]))
    aa=list(map(F,before["active_time_exact"]));normalized=[]
    for i,cell in enumerate(records):
        elapsed=F(0);norm=[]
        for j,item in enumerate(cell):
            kind=item["kind"];dt=F(item["duration"]);s=states[i];elapsed+=dt
            ck(dt>0,label+":positive_record:"+str(i)+":"+str(j))
            part=dict(kind=kind,duration_exact=str(dt))
            if kind=="wait":
                ck(set(item)=={"kind","duration"} and s["phase"]=="refractory",label+":wait_phase:"+str(i)+":"+str(j))
                age=F(s["age_exact"])+dt;r=F(m["refractory_exact"][i])
                ck(age<=r,label+":wait_release:"+str(i)+":"+str(j))
                if age==r:s.update(phase="active",distance_exact=m["reset_exact"][i],age_exact="0")
                else:s["age_exact"]=str(age)
            else:
                ck(kind in ("hit","nohit") and s["phase"]=="active",label+":active_phase:"+str(i)+":"+str(j))
                ck(set(item)==({"kind","duration"} if kind=="hit" else {"kind","duration","end_distance"}),
                   label+":record_contract:"+str(i)+":"+str(j))
                x=F(s["distance_exact"]);y=F(0) if kind=="hit" else F(item["end_distance"])
                ck(x>0 and (kind=="hit" or y>0),label+":active_positions:"+str(i)+":"+str(j))
                dx=y-x;ss[i]+=dx-actions[i]*dt;aa[i]+=dt;d=F(m["diffusion_exact"][i])
                for theta in (0,1):
                    drift=F(m["beta_by_environment_exact"][theta][i])-actions[i]
                    memory["tilt"][theta]+=-drift*dx/(2*d)-drift**2*dt/(4*d)
                part.update(start_distance_exact=str(x),end_distance_exact=str(y))
                if kind=="hit":
                    s.update(phase="refractory",distance_exact="0",age_exact="0")
                    s["future_count"]+=1;stats["hit_records"]+=1
                else:s["distance_exact"]=str(y)
            memory["density_ids"].append((before["windows"],i,j,kind))
            norm.append(part)
        ck(elapsed==end-start,label+":complete_tail:"+str(i));normalized.append(norm)
    ev=rec["independent_observation"]
    ck(ev["window_index"]==before["windows"] and ev["actual_actions_exact"]==list(map(str,actions))
       and ev["displacement_exact"]==list(map(str,ss)) and ev["active_time_exact"]==list(map(str,aa))
       and ev["exact_kernel_tilt_by_environment"]==list(map(str,memory["tilt"])),label+":independent_statistics")
    ck(ev["exact_equal_likelihood"]==(memory["tilt"][0]==memory["tilt"][1])
       and F(ret["posterior"]["log_likelihood_ratio_exact"])==memory["tilt"][1]-memory["tilt"][0],
       label+":independent_gaussian_exponents")
    saved_references(ev,ret["posterior"],F(m["prior_one_exact"]),memory["density_ids"],label)
    row=dict(window=before["windows"],absolute_start_exact=str(start),absolute_end_exact=str(end),
        actions_exact=list(map(str,actions)),records=normalized,displacement_exact=list(map(str,ss)),
        active_time_exact=list(map(str,aa)),posterior=ret["posterior"],
        physical_observations_proved=False,owner_executions=0)
    ck(ret==row,label+":complete_observation_return")
    expected.update(observed_through_exact=str(end),windows=before["windows"]+1,
        displacement_exact=list(map(str,ss)),active_time_exact=list(map(str,aa)),
        posterior=ret["posterior"],completed=end==F(m["absolute_deadline_exact"]))
    stats["observation_windows"]+=1
    return expected

def finish_observation(rec,memory):
    label=rec["id"];b=rec["before"];req=rec["request"];r=rec["returned"];op=rec["operation"];e=deepcopy(b)
    if op=="close":
        p=b["pending"]
        ck(p is not None and type(req["segment"]) is int and req["segment"]==p["segment"],label+":pending_id")
        start=F(p["start_exact"]);stop=F(req["stop"]);latest=F(p["latest_stop_exact"])
        ck(start==F(b["observation"]["observed_through_exact"]) and start<=stop<=latest,label+":prepaid_stop")
        if start==stop:
            n=len(p["action_exact"])
            ck(req["records"]==[[] for _ in range(n)] and r["observation"] is None
               and rec["independent_observation"]=={} and r["posterior"]==b["observation"]["posterior"],
               label+":zero_time_no_observation")
            stats["zero_time_closes"]+=1;stats["positive_prepaid_zero_closes"]+=F(p["charge_exact"])>0
        else:
            e["observation"]=observation(rec,list(map(F,p["action_exact"])),stop,r["observation"],memory)
            ck(r["posterior"]==e["observation"]["posterior"],label+":close_same_updated_posterior")
        expected=dict(segment=req["segment"],start_exact=str(start),stop_exact=str(stop),
            latest_stop_exact=str(latest),action_exact=p["action_exact"],charge_exact=p["charge_exact"],
            refund_exact="0",balance_exact=b["balance_exact"],early_stop=stop<latest,
            observation=r["observation"],posterior=r["posterior"],physical_observations_proved=False,
            physical_execution_observed=False,owner_writes=0)
        ck(r==expected,label+":complete_close_no_refund")
        e.update(pending=None,closed_segments=b["closed_segments"]+1)
        stats["closes"]+=1;stats["early_closes"]+=stop<latest
    else:
        ck(op=="upper" and b["pending"] is None,label+":idle_upper_gap")
        actions=list(map(F,b["observation"]["model_contract"]["caps_exact"]))
        e["observation"]=observation(rec,actions,req["end"],r["observation"],memory)
        expected=dict(action_exact=list(map(str,actions)),observation=r["observation"],charge_exact="0",
            refund_exact="0",balance_exact=b["balance_exact"],physical_observations_proved=False,
            physical_execution_observed=False,owner_writes=0)
        ck(r==expected,label+":complete_upper_no_replenishment");stats["upper_gaps"]+=1
    c=e["root_contract"]
    used=c["resource_initial"]+sum(w*s["future_count"] for w,s in zip(c["resource_weights"],e["observation"]["states"]))
    e.update(observed_resource=used,observed_resource_exceeds_budget=used>c["resource_budget"],
             completed=e["observation"]["completed"] and e["pending"] is None)
    ck(rec["after"]==e,label+":complete_observation_ledger_transition")

def load_original(path):
    raw=path.read_bytes();ck(len(raw)==497785 and sha(raw)==ARTIFACT_SHA,"original_zip_identity")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist()
        ck(len(names)==len(set(names))==18 and z.testzip() is None,"original_zip_members_crc")
        ck(all(n==Path(n).name and n not in ("",".","..") for n in names),"safe_result_members")
        files={n:z.read(n) for n in names}
    manifest=json.loads(files["MANIFEST.json"])
    ck(set(files)==set(manifest["files"])|{"MANIFEST.json"},"complete_original_manifest")
    for n,m in manifest["files"].items():ck(len(files[n])==m["bytes"] and sha(files[n])==m["sha256"],"member:"+n)
    ck(files["SOURCE_INPUT.zip"]==files["SOURCE_AFTER.zip"] and sha(files["SOURCE_INPUT.zip"])==SOURCE_SHA,
       "byte_identical_source_archives")
    ck(sha(files["RUN_FROZEN_V1.py"])==WRAPPER_SHA,"wrapper_hash")
    with zipfile.ZipFile(io.BytesIO(files["SOURCE_INPUT.zip"])) as z:
        ck(len(z.namelist())==len(set(z.namelist()))==22 and z.testzip() is None,"source_archive_members_crc")
        src={n:z.read(n) for n in z.namelist()}
    ck(sha(src[BASE+"/POSTERIOR_HOLD_SOURCE_FREEZE.json"])==FREEZE_SHA,"freeze_identity")
    freeze=json.loads(src[BASE+"/POSTERIOR_HOLD_SOURCE_FREEZE.json"]);expected=freeze["sha256"]
    ck(len(expected)==freeze["source_count"]==21,"twenty_one_sources")
    mapped=[]
    for rel,h in expected.items():
        n=posixpath.normpath(posixpath.join(BASE,rel));mapped.append(n)
        ck(not n.startswith(("../","/")) and n in src and sha(src[n])==h,"frozen:"+rel)
    ck(len(set(mapped))==21 and set(src)==set(mapped)|{BASE+"/POSTERIOR_HOLD_SOURCE_FREEZE.json"},"preserved_layout")
    for n in ("SOURCE_BEFORE.json","SOURCE_AFTER.json"):ck(json.loads(files[n])==expected,n)
    for n in ("WRAPPER_SOURCE_BEFORE.json","WRAPPER_SOURCE_AFTER.json"):
        ck(json.loads(files[n])=={k:sha(v) for k,v in src.items()},n)
    w=json.loads(files["WRAPPER_RECEIPT.json"]);lim=json.loads(files["CHILD_LIMITS.json"]);env=json.loads(files["REFERENCE_ENVIRONMENT.json"])
    ck(w["science_entries"]==w["science_process_submissions"]==1 and w["exit_code"]==0 and w["completed"]
       and not w["child_timed_out"] and not w["directory_limit_exceeded"],"one_bounded_entry")
    for n,v in (("cpu_seconds",180),("address_space_bytes",1073741824),("file_size_bytes",67108864)):
        ck(lim["observed_"+n]==lim["observed_"+n+"_after"]==w["wrapper_observed_"+n]==[v,v],"actual_limits:"+n)
    ck(w["requested_child_wall_seconds"]==210 and w["requested_provider_wall_seconds"]==240
       and w["provider_artifact_aggregate_limit_bytes"]==33554432 and w["directory_budget_bytes"]==536870912
       and lim["cgroup_enforced"] is False,"distinct_limit_scopes")
    ck(env["distribution_version"]==env["imported_version"]==env["version_after"]=="1.3.0"
       and env["package_installations"]==env["package_switches"]==0
       and env["source_hashes_before"]==env["source_hashes_after"]
       and len(env["source_hashes_before"])==env["source_file_count"]==87,"reference_package_identity")
    result=json.loads(files["SUMMARY.json"]);oldchecks=json.loads(files["CHECKS.json"])
    ck(result["assertions"]==result["passed"]==len(oldchecks)==4383
       and all(x["passed"] is True for x in oldchecks)
       and result["status"]=="qualified_finite_posterior_hold_panel","original_science_checks")
    for k in ("physical_observations_proved","physical_execution_observed","original_cost_improvement_claim","posterior_reference_is_rigorous_interval"):
        ck(result[k] is False,"scope:"+k)
    for k in ("owner_writes","simulated_paths","density_mass_rechecks","old_gradient_quadrature_rechecks","optimizer_calls"):
        ck(result[k]==0,"zero_scope:"+k)
    return files,src,result,oldchecks,lim

def fixture_records(obs,end,pattern):
    duration=F(end)-F(obs["observed_through_exact"]);m=obs["model_contract"];n=len(obs["states"])
    if pattern=="empty_zero_time":
        ck(duration==0,"fixture:zero_time");return [[] for _ in range(n)]
    ck(duration>0,"fixture:positive_time");all_records=[]
    for i,s in enumerate(obs["states"]):
        if pattern=="first_cell_hit" and i==0:
            all_records.append([dict(kind="hit",duration="1/20"),dict(kind="wait",duration=str(duration-F(1,20)))])
        elif pattern=="others_hit" and i>0:
            all_records.append([dict(kind="hit",duration="1/10"),dict(kind="wait",duration=str(duration-F(1,10)))])
        else:
            row=[];left=duration;distance=F(s["distance_exact"])
            if s["phase"]=="refractory":
                dt=min(left,F(m["refractory_exact"][i])-F(s["age_exact"]))
                row.append(dict(kind="wait",duration=str(dt)));left-=dt;distance=F(m["reset_exact"][i])
            if left:
                dx=F(1,10) if pattern=="others_hit" and i==0 else F(1,20)
                row.append(dict(kind="nohit",duration=str(left),end_distance=str(distance+dx)))
            all_records.append(row)
    return all_records

def verify(path):
    files,src,summary,oldchecks,lim=load_original(path)
    protocol=json.loads(src[BASE+"/POSTERIOR_HOLD_PROTOCOL.json"])
    profiles=json.loads(files["PROFILES.json"]);ops=json.loads(files["OPERATIONS.json"]);rejects=json.loads(files["REJECTIONS.json"])
    ck(len(profiles)==12 and len(ops)==90 and len(rejects)==58,"all_original_record_counts")
    cases={"profile:"+p["name"]:p for p in protocol["profiles"]};base=cases["profile:shared_pair"]
    cases.update(guards=base,finite_zero_time=base,alias=base)
    ck(len({p["id"] for p in profiles})==12 and {p["id"] for p in profiles}==set(cases),"all_profile_identities")
    memory={};snapshots=set()
    for p in profiles:
        key=p["id"];profile=cases[key];m=profile["model"];initial=p["initial"];o=initial["observation"]
        ck(p["source_profile"]==profile and o["model_contract"]==model_contract(profile),key+":original_physics_profile")
        floors=p["root_reference"]["conditional_floors"];prior=F(m["prior_one"])
        ck(len(floors)==2,key+":both_environment_root_floors")
        for theta,f in enumerate(floors):
            ck(0<=F(f["risk_minimum"][0])<=F(f["risk_minimum"][1])<=1 and f["precision"]==100
               and f["upper_actions_exact"]==list(map(lambda x:str(F(x)),m["caps"]))
               and f["counters"]["sampled_paths"]==0 and f["counters"]["owner_writes"]==0,key+":floor_record:"+str(theta))
        mix=[(1-prior)*F(floors[0]["risk_minimum"][i])+prior*F(floors[1]["risk_minimum"][i]) for i in (0,1)]
        reported=initial["root_contract"]["minimum_risk_interval"];lo,hi=map(F,reported)
        ck(p["root_reference"]["exact_mixture_of_interval_endpoints"]==list(map(str,mix)) and
           0<=lo<=mix[0]<=mix[1]<=hi<=F(profile["epsilon"])<=1 and hi-lo<=F("1e-60"),
           key+":root_joint_then_prior_mixture")
        segments=2 if key=="finite_zero_time" else 3 if key=="alias" else 8
        expected=dict(resource_weights=profile["weights"],resource_initial=profile["initial"],
            resource_budget=profile["budget"],epsilon_exact=str(F(profile["epsilon"])),root_delta_exact=str(F(profile["delta"])),
            minimum_risk_interval=reported,environment_minimum_risk_intervals=[f["risk_minimum"] for f in floors],
            absolute_start_exact=str(F(m["absolute_start"])),absolute_deadline_exact=str(F(m["absolute_deadline"])),
            max_segments=segments,precision=100,risk_semantics="original_root_mixture_probability",
            charge_semantics="conditional_expected_drift_prepayment")
        ck(initial["root_contract"]==expected,key+":complete_root_contract")
        ck(o["observed_through_exact"]==str(F(m["absolute_start"])) and o["windows"]==0
           and o["states"]==model_contract(profile)["initial_states"]
           and o["displacement_exact"]==o["active_time_exact"]==["0"]*len(m["caps"])
           and initial["pending"] is None and initial["issued_segments"]==initial["closed_segments"]==0
           and initial["prepaid_spent_exact"]=="0",key+":complete_initial_state")
        snapshot(initial,initial,key+":initial")
        memory[key]=dict(initial=initial,last=initial,tilt=[F(0),F(0)],density_ids=[],counts=Counter())
        snapshots.add(canon(initial));stats["floor_primitive_records_read"]+=2
    ck(len({r["id"] for r in ops})==90,"unique_successful_ids")
    for r in ops:
        label=r["id"];parts=label.split(":");op=r["operation"]
        key="finite_zero_time" if parts[0]=="finite" else ":".join(parts[:2]) if parts[0]=="profile" else parts[0]
        ck(key in memory and op in ("prepare","close","upper"),label+":controller_and_operation")
        mem=memory[key];ck(r["before"]==mem["last"],label+":full_controller_chain")
        snapshot(r["before"],mem["initial"],label+":before")
        if parts[0]=="profile":
            j=int(parts[2]);spec=protocol["schedule"][j];start=F(cases[key]["model"]["absolute_start"])
            req=r["request"];obs=r["before"]["observation"];caps=list(map(F,obs["model_contract"]["caps_exact"]))
            if op=="prepare":
                nominal=[-u for u in caps] if spec["nominal"]=="negative_caps" else \
                    [F(1,4)]+[F(-1,2)]*(len(caps)-1) if spec["nominal"]=="mixed_positive_first" else \
                    [F(-1,4)]+[F(1,4)]*(len(caps)-1)
                ck(F(req["latest"])==start+F(spec["latest_offset"]) and list(map(F,req["nominal"]))==nominal
                   and F(req["allowance"])==F(r["before"]["balance_exact"])/spec["allowance_divisor"],
                   label+":frozen_prepare_fixture")
            else:
                end=start+F(spec["end_offset"] if op=="upper" else spec["stop_offset"])
                ck(F(req["end"] if op=="upper" else req["stop"])==end
                   and req["records"]==fixture_records(obs,end,spec["records"]),label+":frozen_observation_fixture")
        if op=="prepare":prepare(r)
        else:finish_observation(r,mem)
        snapshot(r["after"],mem["initial"],label+":after")
        mem["last"]=r["after"];mem["counts"][op]+=1
        snapshots.update([canon(r["before"]),canon(r["after"])])
    for key,mem in memory.items():
        last=mem["last"];o=last["observation"]
        if key.startswith("profile:"):
            if key=="profile:zero_horizon":
                ck(not mem["counts"] and o["windows"]==last["issued_segments"]==last["closed_segments"]==0
                   and last["completed"],key+":no_fabricated_observation")
            else:
                ck(mem["counts"]==Counter(prepare=4,close=4,upper=2) and o["windows"]==5
                   and last["issued_segments"]==last["closed_segments"]==4 and last["completed"],key+":complete_original_schedule")
            if key=="profile:zero_caps":
                ck(F(last["initial_balance_exact"])>0 and last["balance_exact"]==last["initial_balance_exact"]
                   and F(last["prepaid_spent_exact"])==0,key+":positive_balance_zero_caps")
            if key=="profile:structural_zero_balance":
                ck(F(last["balance_exact"])==F(last["initial_balance_exact"])==F(last["prepaid_spent_exact"])==0,
                   key+":zero_balance")
                ck(all(r["returned"]["action_exact"]==r["before"]["observation"]["model_contract"]["caps_exact"]
                       for r in ops if r["id"].startswith(key+":") and r["operation"]=="prepare"),key+":upper_actions_preserved")
        elif key=="finite_zero_time":
            ck(mem["counts"]==Counter(prepare=2,close=2,upper=1) and o["windows"]==1
               and last["issued_segments"]==last["closed_segments"]==2 and F(last["prepaid_spent_exact"])>0,
               key+":segment_exhaustion_then_upper")
    expected_ids=set()
    for prefix,field in [("constructor","constructor_rejections"),("idle","idle_prepare_rejections"),
                        ("gap","idle_gap_rejections"),("close","pending_close_rejections"),("other","additional_rejections")]:
        expected_ids.update(prefix+":"+x for x in protocol[field])
    ck(len(expected_ids)==len({r["id"] for r in rejects})==58 and {r["id"] for r in rejects}==expected_ids,
       "frozen_rejection_ids_exactly_once")
    for r in rejects:
        ck(r["status"]=="rejected" and isinstance(r["exception"],str) and bool(r["exception"]),r["id"]+":ordinary_rejection")
        if r["operation"]=="constructor":
            ck(r["before"] is None and r["after"] is None,r["id"]+":no_constructed_state");stats["constructor_rejections"]+=1
        else:
            ck(r["before"]==r["after"] and canon(r["before"]) in snapshots,r["id"]+":atomic_known_complete_state")
            stats["atomic_state_rejections"]+=1
    admitted=Counter(r["operation"] for r in ops);rejected=Counter(r["operation"] for r in rejects)
    ck(admitted==Counter(prepare=36,close=36,upper=18) and rejected==Counter(constructor=22,prepare=12,close=15,upper=9),
       "operation_and_rejection_counts")
    counts=dict(constructor_attempts=12+rejected["constructor"],accepted_constructors=12,
        prepare_attempts=admitted["prepare"]+rejected["prepare"],accepted_prepares=admitted["prepare"],
        close_attempts=admitted["close"]+rejected["close"],accepted_closes=admitted["close"],
        upper_attempts=admitted["upper"]+rejected["upper"],accepted_upper=admitted["upper"],
        density_reference_calls=stats["density_references_read"],shared_floor_reference_calls=stats["floor_primitive_records_read"],
        shared_gradient_reference_calls=stats["gradient_primitive_records_read"],
        prepares_where_actual_differs_from_nominal=stats["actual_differs_from_nominal"])
    declared=protocol["expected_total"].copy();declared.pop("rejection_cases");declared.pop("successful_operation_records")
    ck(counts==summary["counters"] and {k:v for k,v in counts.items() if k!="prepares_where_actual_differs_from_nominal"}==declared
       and stats["actual_differs_from_nominal"]==34 and stats["observation_windows"]==44,
       "counts_reconstructed_without_calls")
    ids={r["id"] for r in oldchecks}
    ck({"alias:physical_inputs_and_snapshot_isolated","alias:deep_prepare_return_isolated",
        "alias:deep_close_return_isolated","alias:deep_upper_return_isolated"}<=ids,"original_alias_assertions_retained")
    return dict(status="verified_saved_records_without_scientific_replay",original_scientific_assertions=4383,
        original_artifact_sha256=ARTIFACT_SHA,source_freeze_sha256=FREEZE_SHA,scientific_replays=0,candidate_imports=0,
        density_recomputations=0,floor_recomputations=0,gradient_recomputations=0,optimizer_calls=0,owner_writes=0,
        readback_counts=dict(stats),maximum_posterior_width_exact=str(max_width),maximum_200_240_difference_exact=str(max_difference),
        reference_arithmetic_scope="Serialized original density products and Bayes checked using exact rationals with relative 10^(-dps+6) serialization allowance. Original posterior and precision gates unchanged.",
        primitive_trust_boundary="Recorded frozen floor/gradient intervals and original density evaluations are not recomputed.",
        alias_scope="Original four mutation assertions retained and later records consistent; mutation experiment not replayed.",
        actual_science_wall_seconds=summary["elapsed_seconds"],actual_science_cpu_seconds=summary["cpu_seconds"],
        actual_peak_rss_kib=lim["peak_rss_kib_linux"],physical_observations_proved=False,
        physical_execution_observed=False,original_cost_improvement_claim=False)

def main():
    p=argparse.ArgumentParser();p.add_argument("--artifact",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();a.output.mkdir(exist_ok=False,parents=True);result=None;failure=None
    try:result=verify(a.artifact)
    except Exception:failure=traceback.format_exc()
    finally:
        dump(a.output/"CHECKS.json",checks)
        if failure:dump(a.output/"FAILURE.json",dict(traceback=failure))
        if result is None:result=dict(status="saved_readback_failed",scientific_replays=0,candidate_imports=0)
        result.update(assertions=len(checks),passed=sum(x["passed"] for x in checks))
        dump(a.output/"READBACK_VERIFICATION.json",result);print(json.dumps(result,ensure_ascii=False))
    return 1 if failure else 0
if __name__=="__main__":raise SystemExit(main())
