#!/usr/bin/env python3
"""Independent saved-output algebra. No candidate imports, optimizer, risk or roots."""
from fractions import Fraction as Q
import hashlib,io,json,os,pathlib,sys,traceback,zipfile
INPUTS=json.loads("{\"PORTFOLIO_ARCHIVE.part000.zipchunk\":{\"path\":\"/home/qian-qi/.local/state/hepta-compute/jobs/522d935cc72d9ec768316a29abea42dafb7a98cafa5fca82c9fb445052951274/outputs/artifacts/PORTFOLIO_ARCHIVE.part000.zipchunk\",\"bytes\":1327254,\"sha256\":\"eb3e8c7a300d96a542f8b0ff7763a5339b5fdd566a0e5e6acd63b3187d46bd26\"},\"PORTFOLIO_ARCHIVE.part001.zipchunk\":{\"path\":\"/home/qian-qi/.local/state/hepta-compute/jobs/522d935cc72d9ec768316a29abea42dafb7a98cafa5fca82c9fb445052951274/outputs/artifacts/PORTFOLIO_ARCHIVE.part001.zipchunk\",\"bytes\":0,\"sha256\":\"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855\"},\"PORTFOLIO_ARCHIVE.part002.zipchunk\":{\"path\":\"/home/qian-qi/.local/state/hepta-compute/jobs/522d935cc72d9ec768316a29abea42dafb7a98cafa5fca82c9fb445052951274/outputs/artifacts/PORTFOLIO_ARCHIVE.part002.zipchunk\",\"bytes\":0,\"sha256\":\"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855\"},\"PORTFOLIO_ARCHIVE.part003.zipchunk\":{\"path\":\"/home/qian-qi/.local/state/hepta-compute/jobs/522d935cc72d9ec768316a29abea42dafb7a98cafa5fca82c9fb445052951274/outputs/artifacts/PORTFOLIO_ARCHIVE.part003.zipchunk\",\"bytes\":0,\"sha256\":\"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855\"},\"PORTFOLIO_ARCHIVE.part004.zipchunk\":{\"path\":\"/home/qian-qi/.local/state/hepta-compute/jobs/522d935cc72d9ec768316a29abea42dafb7a98cafa5fca82c9fb445052951274/outputs/artifacts/PORTFOLIO_ARCHIVE.part004.zipchunk\",\"bytes\":0,\"sha256\":\"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855\"},\"PORTFOLIO_ARCHIVE.part005.zipchunk\":{\"path\":\"/home/qian-qi/.local/state/hepta-compute/jobs/522d935cc72d9ec768316a29abea42dafb7a98cafa5fca82c9fb445052951274/outputs/artifacts/PORTFOLIO_ARCHIVE.part005.zipchunk\",\"bytes\":0,\"sha256\":\"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855\"},\"PORTFOLIO_ARCHIVE.part006.zipchunk\":{\"path\":\"/home/qian-qi/.local/state/hepta-compute/jobs/522d935cc72d9ec768316a29abea42dafb7a98cafa5fca82c9fb445052951274/outputs/artifacts/PORTFOLIO_ARCHIVE.part006.zipchunk\",\"bytes\":0,\"sha256\":\"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855\"},\"PORTFOLIO_CHILD.stderr\":{\"path\":\"/home/qian-qi/.local/state/hepta-compute/jobs/522d935cc72d9ec768316a29abea42dafb7a98cafa5fca82c9fb445052951274/outputs/artifacts/PORTFOLIO_CHILD.stderr\",\"bytes\":0,\"sha256\":\"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855\"},\"PORTFOLIO_CHILD.stdout\":{\"path\":\"/home/qian-qi/.local/state/hepta-compute/jobs/522d935cc72d9ec768316a29abea42dafb7a98cafa5fca82c9fb445052951274/outputs/artifacts/PORTFOLIO_CHILD.stdout\",\"bytes\":9349,\"sha256\":\"5b9c8ca22c8d5e63a3cd362f5f178563f70cc7eb70b1ce4e97d6c6777c302d4e\"},\"PORTFOLIO_OWNER.json\":{\"path\":\"/home/qian-qi/.local/state/hepta-compute/jobs/522d935cc72d9ec768316a29abea42dafb7a98cafa5fca82c9fb445052951274/outputs/artifacts/PORTFOLIO_OWNER.json\",\"bytes\":19768,\"sha256\":\"142267b89feafa2ed1b98e6430cbd8f7755c2798a74845eff9bd25e81d84bec9\"},\"PORTFOLIO_PARTS.json\":{\"path\":\"/home/qian-qi/.local/state/hepta-compute/jobs/522d935cc72d9ec768316a29abea42dafb7a98cafa5fca82c9fb445052951274/outputs/artifacts/PORTFOLIO_PARTS.json\",\"bytes\":3088,\"sha256\":\"0f6a5eb709d0caab7d5239146337211939391a2b64998dca5c7ea5aa6e9e2db9\"},\"stderr\":{\"path\":\"/home/qian-qi/.local/state/hepta-compute/jobs/522d935cc72d9ec768316a29abea42dafb7a98cafa5fca82c9fb445052951274/outputs/logs/stderr.log\",\"bytes\":0,\"sha256\":\"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855\"},\"stdout\":{\"path\":\"/home/qian-qi/.local/state/hepta-compute/jobs/522d935cc72d9ec768316a29abea42dafb7a98cafa5fca82c9fb445052951274/outputs/logs/stdout.log\",\"bytes\":1581,\"sha256\":\"256f6e4768ddaf34e7760cd2a567e7e31414f547645f24c285b2fadcda26fd0f\"}}")
OUTPUT="/home/qian-qi/ndu-quality-gate-r376-282018-v1/PORTFOLIO_ROOT_SAVED_AUDIT.json"
R={"schema":"hepta.ndu.joint-portfolio.saved-root-audit.v1","status":"STARTED","checks":0,"failures":[],"cases":[],"new_risk_calls":0,"new_isqrt_calls":0,"new_optimizer_calls":0,"candidate_imports":0,"model_calls":0,"training_updates":0,"original_inputs":INPUTS}
def ck(name,ok):
    R["checks"]+=1
    if not ok:R["failures"].append(name)
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def atom(r):return Q(r["constant"]),Q(r["root_coefficient"])
def add(a,b):return a[0]+b[0],a[1]+b[1]
def sc(a,t):return a[0]*t,a[1]*t
def sub(a,b):return add(a,sc(b,-1))
def mul(a,b,h):return a[0]*b[0]+a[1]*b[1]*h,a[0]*b[1]+a[1]*b[0]
def total(a):return tuple(map(sum,zip(*a))) if a else (Q(0),Q(0))
def sign(a,h):
    x,y=a
    if not y or not h:return (x>0)-(x<0)
    if not x:return (y>0)-(y<0)
    if (x>0)==(y>0):return (x>0)-(x<0)
    d=x*x-y*y*h
    return ((d>0)-(d<0))*((x>0)-(x<0))
def eq(a,b,h):return sign(sub(a,b),h)==0
def risk(d,p,y,beta,delta,label):
    check=lambda name,ok:ck(label+name,ok)
    n=len(p);mu=sum(a*b for a,b in zip(p,y));v=sum(p[i]*(y[i]-mu)**2 for i in range(n))
    h=Q(d["radical_squared"]);lo,hi=map(Q,d["radical_interval"])
    qs=[atom(x) for x in d["q"]];value=atom(d["value"]);act=d["active_indices"]
    check("same_net_law",list(map(Q,d["p"]))==p and list(map(Q,d["y"]))==y and Q(d["beta"])==beta and Q(d["delta"])==delta)
    check("moments",Q(d["mean"])==mu and Q(d["variance"])==v)
    check("root_enclosure",0<=lo<=hi and lo*lo<=h<=hi*hi and hi-lo<=Q(1,1<<112))
    check("work_precision",d["bits"]==112 and d["isqrt_calls"]==int(beta>0) and d["root_bisections"]==d["model_calls"]==0)
    check("q_length",len(qs)==n);check("q_normalization",eq(total(qs),(Q(1),Q(0)),h))
    for i,q in enumerate(qs):check("q_nonnegative_"+str(i),sign(q,h)>=0)
    check("positive_support",[i for i in range(n) if sign(qs[i],h)>0]==act)
    for name,x in [("value",d["value"])]+[("q"+str(i),q) for i,q in enumerate(d["q"])]+([] if d["threshold"] is None else [("tau",d["threshold"])]):
        a,b=atom(x);check("interval_"+name,list(map(Q,x["interval"]))==sorted((a+b*lo,a+b*hi)))
    free=all(y[i]<=mu or beta*beta*(y[i]-mu)**2<=1+v/delta for i in range(n))
    check("free_original_flag",d["original_free_probability_nonnegative"]==free and d["equal_to_original_by_theorem"]==free)
    if beta==0:
        check("beta0",d["branch"]=="zero-beta" and h==0 and d["threshold"] is None and qs==[(pi,Q(0)) for pi in p] and value==(mu,Q(0)))
    else:
        P=sum(p[i] for i in act);am=sum(p[i]*y[i] for i in act)/P
        D=sum(p[i]*(y[i]-am)**2 for i in act);k=1+beta*beta*delta
        check("active_mass",P>0 and k*P>1 and Q(d["active_mass"])==P)
        check("active_moments",Q(d["active_mean"])==am and Q(d["active_centered_mass_moment"])==D)
        check("radical_formula",h==(k*P-1)/(P*(D+delta)))
        tau=(am,1/(P*h));check("tau_formula",eq(atom(d["threshold"]),tau,h))
        for i in range(n):
            want=(p[i]/P,p[i]*(am-y[i])) if i in act else (Q(0),Q(0))
            check("q_KKT_"+str(i),eq(qs[i],want,h))
            check("support_KKT_"+str(i),(sign(sub(tau,(y[i],Q(0))),h)>0)==(i in act))
        chi=total([sc(mul(sub(qs[i],(p[i],Q(0))),sub(qs[i],(p[i],Q(0))),h),1/p[i]) for i in range(n)])
        check("chi_exact",eq(chi,(Q(d["chi_squared"]),Q(0)),h))
        slack=beta*beta*delta-Q(d["chi_squared"])
        check("norm_slack",slack==delta*h==Q(d["norm_slack"]) and slack>0 and d["norm_strictly_interior"] is True)
        check("dual_value",eq(value,add(total([sc(qs[i],y[i]) for i in range(n)]),(beta*delta,-delta)),h))
        check("closed_value",eq(value,(am+beta*delta,-(D+delta)),h))
        cap=[(y[i],Q(0)) if sign(sub(tau,(y[i],Q(0))),h)>=0 else tau for i in range(n)]
        cm=total([sc(cap[i],p[i]) for i in range(n)])
        cv=total([sc(mul(sub(cap[i],cm),sub(cap[i],cm),h),p[i]) for i in range(n)])
        check("cap_risk_identity",eq(sc(add(cv,(delta,Q(0))),h),(beta*beta*delta,Q(0)),h))
        check("cap_primal_dual",eq(add(cm,(beta*delta,-beta*beta*delta/h)),value,h))
        for i in range(n):check("cap_density_"+str(i),eq(sc(sub((Q(1),Q(0)),mul((Q(0),Q(1)),sub(cap[i],cm),h)),p[i]),qs[i],h))
    return free
def audit():
    raw={}
    for name,p in INPUTS.items():
        raw[name]=pathlib.Path(p["path"]).read_bytes();ck("input:"+name,pin(raw[name])=={k:p[k] for k in ("bytes","sha256")})
    if R["failures"]:raise ValueError("input identity")
    arc=b"".join(raw["PORTFOLIO_ARCHIVE.part%03d.zipchunk"%i] for i in range(7))
    parts=json.loads(raw["PORTFOLIO_PARTS.json"]);owner=json.loads(raw["PORTFOLIO_OWNER.json"]);footer=json.loads(raw["stdout"]);child=json.loads(raw["PORTFOLIO_CHILD.stdout"])
    ck("parts_whole",parts["complete"] and parts["transport_complete"] and parts["logical_zip_crc_and_members_verified"] and parts["logical_expected"]==pin(arc)==parts["logical_concatenation_readback"])
    for i,part in enumerate(parts["parts"]):
        b=raw["PORTFOLIO_ARCHIVE.part%03d.zipchunk"%i];ck("parts:"+str(i),part["index"]==i and part["expected"]==pin(b)==part["observed"] and part["full_expected_bytes_readback"])
    with zipfile.ZipFile(io.BytesIO(arc)) as z:
        names=z.namelist();ck("archive_36_unique",len(names)==len(set(names))==36);ck("archive_crc",z.testzip() is None)
        ck("archive_stored",all(m.compress_type==zipfile.ZIP_STORED for m in z.infolist()));members={name:z.read(name) for name in names}
    idx=json.loads(members["ARCHIVE_INDEX.json"]);ck("archive_complete_index",set(x["name"] for x in idx["members"])==set(members)-{"ARCHIVE_INDEX.json"})
    for f in idx["members"]:ck("archive_member:"+f["name"],pin(members[f["name"]])=={k:f[k] for k in ("bytes","sha256")})
    packet=json.loads(members["control/RUNTIME_PACKET.original.json"])
    for f in packet["members"]:ck("source:"+f["path"],members["source/"+f["path"]]==f["text"].encode() and pin(members["source/"+f["path"]])=={k:f[k] for k in ("bytes","sha256")})
    ck("owner_entry_pin",pin(members["control/OWNER_SOURCE.original.py"])=={"bytes":121159,"sha256":"ff6aff14a94256704e1d13f7c1060add149f886dba65c803f02d54c76bfcb0af"})
    ck("metadata_unchanged",owner["source_before"]==owner["source_after"] and owner["owner_source_before"]==owner["owner_source_after"])
    ck("owner_terminal",owner["status_before_final_stream"]==footer["status"]=="PASS" and owner["errors"]==footer["errors_after_owner_write"]=={"primary":None,"secondary":[],"cleanup":[]} and footer["owner"]==pin(raw["PORTFOLIO_OWNER.json"]))
    ck("child_complete",owner["child"]["returncode"]==0 and owner["child"]["reaped"] and all(x["eof"] and not x["overflow_byte_retained"] for x in owner["child"]["streams"].values()) and raw["stderr"]==raw["PORTFOLIO_CHILD.stderr"]==b"")
    menu=json.loads(members["source/FIXED_PORTFOLIOS.json"]);result=json.loads(members["result/RESULT.json"]);final=json.loads(members["result/FINAL.json"])
    ck("science_header",result["passed"] and result["status"]=="PASS_FINITE_JOINT_PORTFOLIOS" and result["case_started"]==result["case_completed"]==6 and result["primary_error"] is None and result["integrity_errors"]==result["retention_errors"]==[])
    ck("science_sources",result["source_before"]==result["source_after"] and all(pin(members["source/"+name])==p for name,p in result["source_before"].items()))
    summaries=result["cases"];ck("case_order",[x["id"] for x in summaries]==[x["id"] for x in menu["cases"]])
    risk_count=roots=updates=predicates=0;finals={}
    for case,summary in zip(menu["cases"],summaries):
        before=R["checks"];name=case["id"];check=lambda label,ok:ck(name+":"+label,ok)
        rb=members["result/"+name+".result.json"];ab=members["result/"+name+".audit.json"];d=json.loads(rb);a=json.loads(ab)
        check("saved_originals",summary["result"]==pin(rb) and summary["audit"]==pin(ab) and d["problem"]==case and d["id"]==name)
        p=list(map(Q,case["p"]));x=[list(map(Q,row)) for row in case["quality"]];cost=list(map(Q,case["random_cost"]))
        beta,delta,kappa=[Q(case[k]) for k in ("beta","delta","kappa")];n=len(p);m=len(case["initial"])
        check("law_and_fee_domain",sum(p)==1 and min(p)>0 and beta>=0 and delta>0 and kappa>0)
        means=[sum(p[i]*x[i][j] for i in range(n)) for j in range(m)];L=beta*sum(p[i]*(x[i][j]-means[j])**2 for i in range(n) for j in range(m))+kappa
        check("fixed_method",Q(d["lipschitz_upper"])==L and d["maximum_updates"]==128 and d["risk_bits"]==112 and d["grid_bits"]==40 and Q(d["gap_tolerance"])==Q(1,1<<20))
        ev=d["evaluations"];moves=d["moves"];check("success_chain",1<=len(ev)<=129 and len(moves)==len(ev)-1==d["accepted_updates"]==summary["accepted_updates"])
        rebuilt=[]
        for j,row in enumerate(ev):
            label="eval:"+str(j)+":";alpha=list(map(Q,row["alpha"]));y=[sum(x[i][k]*alpha[k] for k in range(m))-cost[i] for i in range(n)]
            check(label+"simplex",len(alpha)==m and min(alpha)>=0 and sum(alpha)==1)
            check(label+"net_identity",row["index"]==j and row["status"]=="COMPLETE" and list(map(Q,row["y"]))==y)
            free=risk(row["risk"],p,y,beta,delta,name+":"+label+"risk:")
            fee=kappa*sum(v*v for v in alpha)/2;vi=tuple(v-fee for v in map(Q,row["risk"]["value"]["interval"]))
            check(label+"value_fee",Q(row["quadratic_fee"])==fee and tuple(map(Q,row["value_interval"]))==vi)
            grad=[]
            for k in range(m):
                terms=[sorted(x[i][k]*q for q in map(Q,row["risk"]["q"][i]["interval"])) for i in range(n)]
                grad.append((sum(t[0] for t in terms)-kappa*alpha[k],sum(t[1] for t in terms)-kappa*alpha[k]))
            check(label+"gradient",list(map(lambda t:tuple(map(Q,t)),row["gradient_intervals"]))==grad)
            gap=max(t[1] for t in grad)-sum(alpha[k]*grad[k][0] for k in range(m))
            check(label+"global_gap",Q(row["global_value_gap_upper"])==gap>=0)
            check(label+"distance",Q(row["optimal_alpha_distance_squared_upper"])==2*gap/kappa)
            if "alpha" in case["expect"]:check(label+"closed_optimizer_distance",sum((u-Q(v))**2 for u,v in zip(alpha,case["expect"]["alpha"]))<=2*gap/kappa)
            if "value" in case["expect"]:
                value0=Q(case["expect"]["value"]);h=Q(row["risk"]["radical_squared"])
                check(label+"closed_optimal_upper",sign(sub(atom(row["risk"]["value"]),(fee+value0,Q(0))),h)<=0)
                check(label+"closed_value_gap",value0-vi[0]<=gap+vi[1]-vi[0])
            rebuilt.append((alpha,grad,vi,gap,free))
        check("initial",rebuilt[0][0]==list(map(Q,case["initial"])) and d["initial_evaluation"]==0)
        for j,move in enumerate(moves):
            alpha,grad,vi,gap,_=rebuilt[j];new=rebuilt[j+1];mids=[(l+u)/2 for l,u in grad];z=[alpha[k]+mids[k]/L for k in range(m)]
            projected=list(map(Q,move["projected"]));pos=[k for k,t in enumerate(projected) if t>0]
            check("move:"+str(j)+":chain",move["step"]==move["from_evaluation"]==j and move["to_evaluation"]==j+1 and move["accepted"] is True and move["status"]=="ACCEPTED_STRICT_VALUE_GAIN")
            check("move:"+str(j)+":needed",gap>Q(1,1<<20))
            check("move:"+str(j)+":gradient_step",list(map(Q,move["gradient_midpoints"]))==mids and list(map(Q,move["unprojected"]))==z)
            check("move:"+str(j)+":projection_simplex",len(projected)==m and min(projected)>=0 and sum(projected)==1 and bool(pos))
            lam=z[pos[0]]-projected[pos[0]]
            check("move:"+str(j)+":projection_KKT",all(z[k]-projected[k]==lam if projected[k]>0 else z[k]<=lam for k in range(m)))
            proposed=list(map(Q,move["proposed"]));check("move:"+str(j)+":grid",proposed==new[0] and min(proposed)>=0 and sum(proposed)==1 and all((a*(1<<40)).denominator==1 for a in proposed) and max(abs(a-b) for a,b in zip(proposed,projected))<=Q(1,1<<40))
            check("move:"+str(j)+":strict_gain",Q(move["strict_value_gain_lower"])==new[2][0]-vi[1]>0)
        last=rebuilt[-1];check("final_success",d["final_evaluation"]==len(ev)-1 and d["status"]==summary["status"]=="GLOBAL_GAP_REACHED" and d["global_value_gap_reached"] and last[3]<=Q(1,1<<20))
        for field,want in (("alpha",ev[-1]["alpha"]),("value_interval",ev[-1]["value_interval"]),("gap_upper",ev[-1]["global_value_gap_upper"]),("distance_squared_upper",ev[-1]["optimal_alpha_distance_squared_upper"])):check("summary:"+field,summary[field]==want)
        I=(20+3*n) if beta==0 else (27+6*n);extra=int("alpha" in case["expect"])+2*int("value" in case["expect"]);count=15+len(ev)*(I+8+extra)+11*len(moves)
        check("original_full_predicates",a["passed"] and not a["failures"] and len(a["checks"])==a["check_count"]==summary["checks"]==count and len({c["name"] for c in a["checks"]})==count and all(c["passed"] is True for c in a["checks"]))
        check("actual_work",len(ev)==d["completed_risk_calls"]==summary["risk_calls"] and (0 if beta==0 else len(ev))==d["returned_isqrt_calls"]==summary["returned_isqrt_calls"])
        check("original_objective_terminal_equality",last[4] is True)
        finals[name]=last;risk_count+=len(ev);roots+=d["returned_isqrt_calls"];updates+=len(moves);predicates+=count
        R["cases"].append({"id":name,"checks":R["checks"]-before,"accepted_updates":len(moves),"risk_calls":len(ev),"original_predicates":count,"alpha":list(map(str,last[0])),"alpha_display":list(map(float,last[0])),"value_interval":list(map(str,last[2])),"gap_upper":str(last[3]),"gap_display":float(last[3]),"original_objective_terminal_equality":last[4],"same_original_static_gap_follows":last[4] and last[3]<=Q(1,1<<20)})
    ck("total_work",risk_count==103==result["risk_calls_in_completed_cases"] and roots==101==result["isqrt_calls_in_completed_cases"] and updates==97 and predicates==7154)
    A=finals["P04_random_cost_orientation_a"];B=finals["P05_random_cost_orientation_b"];kappa=Q(menu["cases"][4]["kappa"])
    dist=sum((a-b)**2 for a,b in zip(A[0],reversed(B[0])));bound=4*(A[3]+B[3])/kappa
    ck("cost_orientation",A[0][0]>A[0][1] and B[0][0]<B[0][1]);ck("mirror_gap_bound",dist<=bound and Q(result["cross_case_checks"]["mirror_distance_squared"])==dist and Q(result["cross_case_checks"]["mirror_bound"])==bound)
    A=finals["P02_four_output_active_face"];norm=sum((x-Q(1,4))**2 for x in A[0]);ck("P02_transfer_margin",norm<=16*A[3]<=Q(1,1<<16) and max(9*16*(x-Q(1,4))**2 for x in A[0])<=Q(9,4096))
    c=menu["cases"][3];p=list(map(Q,c["p"]));x=[list(map(Q,row)) for row in c["quality"]];cost=list(map(Q,c["random_cost"]));means=[sum(p[i]*x[i][j] for i in range(4)) for j in range(4)];mc=sum(pi*ci for pi,ci in zip(p,cost));table=[[x[i][j]-means[j]-cost[i]+mc for j in range(4)] for i in range(4)]
    expected=[["-33/20","41/20","19/20","-17/20"],["3/20","-3/20","7/4","-41/20"],["29/20","-37/20","1/20","1/4"],["-3/4","19/20","-23/20","21/20"]]
    ck("P03_exact_vertex_table",table==[list(map(Q,row)) for row in expected]);ck("P03_uniform_domain",max(abs(t) for row in table for t in row)==Q(41,20) and min(pi/(1-pi) for pi in p)==Q(1,9) and (Q(1,4)-Q(1,9))*Q(41,20)**2==Q(1681,2880)<1)
    all_pins={name.removeprefix("result/"):pin(b) for name,b in members.items() if name.startswith("result/")}
    stages=[(result["retention_before_result"],{k:v for k,v in all_pins.items() if k not in ("RESULT.json","FINAL.json")}),(final["retention_before_final"],{k:v for k,v in all_pins.items() if k!="FINAL.json"}),(child["retention_after_final"],all_pins)]
    for i,(snap,expected) in enumerate(stages):
        ck("retention_set:"+str(i),snap["successful_files"]==expected and set(snap["attempts"])==set(expected) and len(expected)==13+i)
        for name,pin0 in expected.items():
            a=snap["attempts"][name];ck("retention_attempt:"+str(i)+":"+name,a["status"]=="COMPLETE" and a["expected_bytes"]==a["write_return_bytes"]==a["observed_file_size"]==pin0["bytes"] and a["expected_sha256"]==pin0["sha256"] and a["readback_matches"] and a["close_returned"] and a["errors"]==[])
        total_bytes=sum(x["bytes"] for x in expected.values());ck("retention_count:"+str(i),snap["all_files_reserved_upper_bytes"]==snap["observed_write_return_bytes"]==total_bytes<=24*(1<<20))
    ck("retention_immutable_prefix",all(stages[0][0]["attempts"][name]==stages[1][0]["attempts"][name]==stages[2][0]["attempts"][name] for name in stages[0][1]))
    ck("retention_result_unchanged",stages[1][0]["attempts"]["RESULT.json"]==stages[2][0]["attempts"]["RESULT.json"])
    ck("final_source_scope",result["model_calls"]==result["training_updates"]==result["scientific_retries"]==0)
    for name,p in INPUTS.items():ck("input_unchanged:"+name,pin(pathlib.Path(p["path"]).read_bytes())=={k:p[k] for k in ("bytes","sha256")})
    R.update(original_risk_calls=103,original_isqrt_calls=101,original_accepted_updates=97,original_predicates=7154,original_scientific_elapsed_seconds=result["elapsed_seconds"],archive_members=36,all_six_original_static_gap_transfer=True)
try:audit();R["status"]="PASS" if not R["failures"] else "FAILED"
except BaseException as exc:R["status"]="FAILED_EXCEPTION";R["exception"]={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
raw=(json.dumps(R,sort_keys=True,separators=(",",":"))+"\n").encode()
with open(OUTPUT,"xb") as stream:
    if stream.write(raw)!=len(raw):raise OSError("audit short write")
    stream.flush();os.fsync(stream.fileno())
if pathlib.Path(OUTPUT).read_bytes()!=raw:raise OSError("audit full readback")
print(json.dumps({"status":R["status"],"checks":R["checks"],"failures":R["failures"],"exception":R.get("exception"),"path":OUTPUT,**pin(raw)},sort_keys=True),flush=True)
sys.exit(0 if R["status"]=="PASS" else 1)
