"""Independent read-only transport and actual-result review. No graph calls."""
from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal,localcontext
import hashlib,json,sys,time

ROOT=Path(__file__).resolve().parents[2]
LOCAL=ROOT/"hcsn_local_v2"
OLD=ROOT/"prior/PFT_HCSN_Async_Prepared_Source_V1"
SRC=LOCAL/"source"
RUN=LOCAL/"pft971240_hcsn_async_cells_v1"
R=RUN/"result"
def need(ok,label):
    if not ok:raise AssertionError(label)
def read(p):return json.loads(p.read_text())
def ident(p):
    b=p.read_bytes();return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def pair(x):
    need(type(x)is list and len(x)==2 and all(type(y)is str for y in x),"rational encoding")
    v=F(int(x[0]),int(x[1]));need([str(v.numerator),str(v.denominator)]==x,"canonical fraction");return v
def iv(x):
    v=tuple(map(pair,x));need(len(v)==2 and v[0]<=v[1],"interval order");return v
def enc(x):return [str(x.numerator),str(x.denominator)]
def dec(x):
    with localcontext()as c:c.prec=40;return str(Decimal(x.numerator)/Decimal(x.denominator))
def mag(x):return max(abs(x[0]),abs(x[1]))
def residuals(A,target,values):
    result=[]
    for row in A:
        lo=hi=F(0)
        for a,y,(left,right)in zip(row,target,values):
            x,z=a*(y-right),a*(y-left);lo+=min(x,z);hi+=max(x,z)
        result.append((lo,hi))
    return result

def transport():
    old,new=read(OLD/"SOURCE_FREEZE_V1.json"),read(SRC/"SOURCE_FREEZE_V1.json")
    transition=read(LOCAL/"SOURCE_TRANSITION.json")
    oh,nh=ident(OLD/"SOURCE_FREEZE_V1.json")["sha256"],ident(SRC/"SOURCE_FREEZE_V1.json")["sha256"]
    need(oh==transition["prior_freeze_sha256"]=="f2cdc7492e20a7627d72f1293be1a7c1ce4432ae105ac556abe95bb039dc2523","prior freeze")
    need(nh==transition["local_freeze_sha256"]=="bc6d0ebf61f393af037321ec4d5e09aa92a864491b9a9790306bab190faa9671","local freeze")
    need(set(old["files"])==set(new["files"]) and len(new["files"])==33,"same 33 files")
    need({k:v for k,v in old.items()if k!="files"}=={k:v for k,v in new.items()if k!="files"},"freeze metadata unchanged")
    for base,manifest in((OLD,old),(SRC,new)):
        need(all(ident(base/k)==v for k,v in manifest["files"].items()),"all frozen bytes/hash "+str(base))
    changed=sorted(k for k in new["files"]if new["files"][k]!=old["files"][k])
    need(changed==["PROTOCOL_V1.json","run_contract.py"],"only two files changed")
    p0,p1=read(OLD/"PROTOCOL_V1.json"),read(SRC/"PROTOCOL_V1.json")
    need({k:v for k,v in p0.items()if k!="provider_policy"}=={k:v for k,v in p1.items()if k!="provider_policy"},"only policy field changed")
    old_policy,new_policy=p0["provider_policy"],p1["provider_policy"]
    need("bounded local CPU task" in new_policy,"explicit local provider")
    text0,text1=(OLD/"run_contract.py").read_text(),(SRC/"run_contract.py").read_text()
    need(text0.count(old_policy)==1 and text1==text0.replace(old_policy,new_policy),"contract changes exactly policy string")
    need((SRC/"PROTOCOL_V1.json").read_text()==(OLD/"PROTOCOL_V1.json").read_text().replace(old_policy,new_policy),"protocol changes exactly policy string")
    qual=read(LOCAL/"qualification/STUB_OPERATOR_RECEIPT.json")
    need(ident(LOCAL/"qualification/STUB_OPERATOR_RECEIPT.json")["sha256"]=="ba0005b031492233e5ebecc5ab0594fa9a169cf327c1fc9d980f8889b8034e0c","qualification receipt")
    need(qual["status"]=="passed"and qual["source_unchanged"]is True and qual["source_freeze_sha256"]==nh,"new freeze qualified")
    need(qual["control_summary"]["attempted"]==qual["control_summary"]["passed"]==8 and qual["control_summary"]["stub_oracle_calls"]==62,"8 controls 62 stub calls")
    need(qual["actual_runs"]==qual["real_graph_calls"]==qual["old_test_suite_runs"]==0,"qualification scope")
    auth=read(LOCAL/"bundle/ACTUAL_AUTHORIZATION_V1.json")
    need(auth["request_id"]==transition["local_request"]=="pft-hcsn-async-debb7f791085-20261231-local-v2","local request")
    need(auth["source_freeze_sha256"]==nh and auth["actual_runs_authorized"]==1,"local authorization binding")
    for k,v in auth["qualification"].items():need(ident(RUN/"source"/k)==v,"packaged qualification identity")
    return dict(status="passed",prior_freeze=oh,local_freeze=nh,changed_files=changed,unchanged_files=31,
                provider="local CPU",qualification_receipt=ident(LOCAL/"qualification/STUB_OPERATOR_RECEIPT.json"),
                qualification_reruns_by_this_review=0,cloud_execution_claimed_by_this_review=False)

def actual():
    pub,bundle=read(R/"HCSN_PUBLIC_RESULTS.json"),read(R/"BUNDLE_EXECUTION.json")
    core=read(R/"CORE_TRAJECTORY.json");observer=read(R/"OBSERVER_TRACE.json")
    freeze=read(SRC/"SOURCE_FREEZE_V1.json");freeze_hash=ident(SRC/"SOURCE_FREEZE_V1.json")["sha256"]
    for k,v in bundle["artifacts"].items():need(ident(RUN/k)==v,"actual artifact "+k)
    need(bundle["source_before"]==bundle["source_after"],"full bundle source before/after")
    for k,v in bundle["source_before"].items():need(ident(RUN/"source"/k)==v,"unpacked source "+k)
    for k,v in freeze["files"].items():
        need(v==pub["source_before"][k]==pub["source_after"][k]==bundle["source_before"][k],"frozen source "+k)
    need(bundle["source_freeze_sha256"]==pub["source_freeze_sha256"]==freeze_hash,"actual freeze")
    need(pub["source_unchanged"]is bundle["source_unchanged"]is True,"unchanged flags")
    need(pub["request_id"]==bundle["request_id"]=="pft-hcsn-async-debb7f791085-20261231-local-v2","local request")
    need(pub["status"]==core["status"]=="target_reached"and bundle["status"]=="passed","terminal status")
    need(pub["goal_success"]is bundle["goal_success"]is core["root_tolerance_met"]is True,"success fields")
    need(not pub["errors"]and not bundle["errors"],"no actual errors")
    counts=core["counts"]
    need(counts==pub["core_counts"]==bundle["child_claim"]["core_counts"],"counts bindings")
    need(counts["events_attempted"]==counts["events_committed"]==len(core["events"])==26,"26 events")
    need(counts["oracle_attempted"]==counts["oracle_returned"]==counts["observation_attempts"]==counts["observations_completed"]==len(core["observations"])==29,"29 observations")
    need(pub["real_graph_point_calls_attempted"]==pub["real_graph_point_calls_returned"]==29,"graph count")
    need(observer["counts"]==pub["observed_counts"]and len(observer["points"])==29,"observer count")
    need(observer["counts"]["point_attempted"]==observer["counts"]["point_returned"]==29 and observer["whole_point_cache_hits"]==0,"point completion")
    prof=core["profile"];q,rho,eps,tol=map(pair,(prof["q"],prof["rho"],prof["epsilon"],prof["root_tolerance"]))
    need((q,rho,eps,tol)==(F(3,10),F(1,10**5),F(1,10**14),F(1,10**10)),"exact constants")
    d=read(SRC/"fixture_root/tools/hcsn/feature_window_inverse_20261230_r2/DESIGN.json")
    A=[[pair(x)for x in row]for row in prof["matrix"]]
    need(A==[[F(x)for x in row]for row in d["preconditioner"]],"exact original A")
    target=list(map(pair,prof["target"]))
    selected=[x for x in read(SRC/"TARGETS_ORIGINAL.json")["targets"]if x["name"]=="clean_d2"]
    need(len(selected)==1 and target==list(map(F,selected[0]["target"])),"exact clean_d2")
    binary=read(ROOT/"analysis/q_binary_recheck/result/BINARY_Q_RESULT.json")
    peer=read(ROOT/"analysis/q_binary_review/FRACTION_PEER_REVIEW.json")
    need(peer["status"]=="passed"and pair(binary["q_exact_upper"])==pair(peer["q"])<q,"new binary q")
    for k,v in binary["sources_after"].items():need(v==ident(SRC/"fixture_root"/k),"q same graph")
    hist=[list(map(pair,x))for x in core["history"]]
    need(len(hist)==27 and hist[0]==[F(0)]*7 and hist[-1]==list(map(pair,core["final_state"])),"history")
    need(all(len(x)==7 and max(map(abs,x))<=rho for x in hist),"committed states in box")
    observations=core["observations"]
    for i,o in enumerate(observations):
        need(o["index"]==i and o["status"]=="completed","completed observation")
        need(max(map(abs,map(pair,o["input"])))<=rho and len(o["intervals"])==7,"observer domain/shape")
        list(map(iv,o["intervals"]))
    initial=residuals(A,target,list(map(iv,observations[0]["intervals"])))
    center=max(map(mag,initial))
    need(initial==list(map(iv,core["center_admission"]["transformed_intervals"])),"center residual")
    need(center==pair(core["center_admission"]["upper"])<=F(5,10**6),"center admission")
    need(center+q*rho<rho and center/(1-q)<=pair(prof["initial_envelope"]),"self-map/initial bound")
    for k,e in enumerate(core["events"]):
        owner=k%7;stamps=[max(0,k-((k+j)%7))for j in range(7)]
        mixed=[hist[stamps[j]][j]for j in range(7)]
        need(e["event"]==k and e["owner"]==owner and e["stamps"]==stamps and e["status"]=="committed","schedule")
        need(list(map(pair,e["input"]))==mixed,"mixed history")
        o=observations[e["observation_index"]]
        need(list(map(pair,o["input"]))==mixed and o["purpose"]=="coordinate_"+str(k),"event observer")
        rr=residuals([A[owner]],target,list(map(iv,o["intervals"])))[0]
        interval=(mixed[owner]+rr[0],mixed[owner]+rr[1])
        stored=pair(e["stored"]);mid=(interval[0]+interval[1])/2
        need(iv(e["T_interval"])==interval and pair(e["midpoint"])==mid,"update interval")
        need(stored==F(round(mid*2**48),2**48),"exact grid rounding")
        error=max(abs(stored-v)for v in interval)
        need(error==pair(e["total_error_upper"])<=eps and mag(interval)<=rho,"actual error/box")
        expect=hist[k].copy();expect[owner]=stored;need(expect==hist[k+1],"single owned update")

    envelope=pair(prof["initial_envelope"]);posteriors=[]
    for diagnostic in core["diagnostics"]:
        k=diagnostic["committed"];o=observations[diagnostic["observation_index"]]
        need(list(map(pair,o["input"]))==hist[k]==list(map(pair,diagnostic["state"])),"diagnostic state")
        values=list(map(iv,o["intervals"]));transformed=residuals(A,target,values)
        need(transformed==list(map(iv,diagnostic["transformed_intervals"])),"transformed residual")
        raw=[(lo-y,hi-y)for y,(lo,hi)in zip(target,values)]
        need(raw==list(map(iv,diagnostic["raw_observation_residuals"])),"raw residual")
        norm=max(map(mag,transformed));post=norm/(1-q)
        need(norm==pair(diagnostic["transformed_residual_upper"])and post==pair(diagnostic["posterior_root_distance_upper"]),"posterior formula")
        need(diagnostic["root_tolerance_met"]==(post<=tol),"exact tolerance")
        envelope=q*envelope+eps;need(envelope==pair(diagnostic["apriori_root_distance_upper"]),"epoch envelope")
        posteriors.append(dict(epoch=diagnostic["epoch"],committed=k,posterior=enc(post),diagnostic=dec(post),passes=post<=tol))
    need(len(posteriors)==2 and not posteriors[0]["passes"]and posteriors[1]["passes"],"two-epoch decision")
    last=core["diagnostics"][-1]
    need(all(last[k]==v for k,v in pub["final_bounds"].items()),"public final bounds")
    post=pair(last["posterior_root_distance_upper"])
    need([F(s)*post for s in d["coordinate_scales"]]==list(map(pair,pub["physical_parameter_distance_upper_by_coordinate"])),"physical distance bounds")
    process=bundle["process"]
    need(process["child_exit_code"]==0 and process["known_successful_exit"]is True and process["child_terminal_received"]is True,"clean exit")
    need(process["complete_child_cost_available"]is True and process["terminal_unknown"]is False and not process["errors"]and not process["cleanup_errors"],"complete cost/cleanup")
    need(process["process_started"]==1 and process["scientific_retry_performed"]is False and bundle["automatic_retries"]==0,"single child no retry")
    usage=process["observed_wait4_usage"]
    need(abs(process["whole_child_tree_cpu_seconds"]-usage["cpu_user_seconds"]-usage["cpu_system_seconds"])<1e-9,"CPU sum")
    need(pub["physical_workers"]==bundle["physical_workers"]==1 and pub["physical_network_measured"]is bundle["physical_network_measured"]is False and pub["new_LLM_weights"]==0,"scientific scope")
    journal=(R/"HCSN_JOURNAL.jsonl").read_text().splitlines()
    need(len(journal)==pub["journal"]["entries_completed"]==85,"journal completion")
    need(core["logical_encoded_bytes"]==core["initial_distribution"]["total_bytes"]+sum(counts[k]for k in("query_bytes","reply_bytes","commit_bytes")),"logical bytes")
    return dict(status="passed",provider="local CPU",events=26,point_calls=29,posteriors=posteriors,
                final_tolerance=enc(tol),new_binary_q_support=ident(ROOT/"analysis/q_binary_recheck/result/BINARY_Q_RESULT.json"),
                selfmap_center_upper=enc(center),historical_display_guard_metadata_preserved=True,
                source_freeze=freeze_hash,complete_child_wall_seconds=process["whole_child_tree_wall_seconds"],
                complete_child_cpu_seconds=process["whole_child_tree_cpu_seconds"],complete_child_peak_rss_kib=process["waited_process_peak_rss_kib"],
                parent_cost_reported_separately=bundle["operator_cost_before_receipt_write"],physical_workers=1,logical_owners=7,
                physical_network_measured=False,new_LLM_weights=0,new_graph_calls_by_review=0,qualification_reruns_by_review=0,
                scope="this local-v2 run only; not a claim of first actual execution in the repository",
                result_artifacts=bundle["artifacts"])
start,cpu=time.perf_counter(),time.process_time()
try:report=dict(status="passed",transport=transport(),actual=actual())
except Exception as exc:report=dict(status="failed",error_type=type(exc).__name__,error=str(exc))
report.update(schema="hepta.hcsn.local-transport-actual-independent-review.v1",
              reviewer_identity=ident(Path(__file__)),wall_seconds=time.perf_counter()-start,cpu_seconds=time.process_time()-cpu)
Path(__file__).with_name("ACTUAL_TRANSPORT_REVIEW.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
print(json.dumps({k:v for k,v in report.items()if k in("status","error","error_type")}))
if report["status"]=="passed":print(json.dumps([{k:r[k]for k in("epoch","committed","diagnostic","passes")}for r in report["actual"]["posteriors"]]))
sys.exit(0 if report["status"]=="passed"else 1)



