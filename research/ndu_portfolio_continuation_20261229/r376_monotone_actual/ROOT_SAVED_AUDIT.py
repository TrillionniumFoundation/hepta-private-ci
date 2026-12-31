#!/usr/bin/env python3
"""Independently audit saved rational output; never import or rerun a candidate."""
from fractions import Fraction as Q
import hashlib,json,os,pathlib,sys,traceback,zipfile,io

INPUTS = {"MONOTONE_CHILD.stderr":{"path":"/home/qian-qi/.local/state/hepta-compute/jobs/1ceaf5e88639f89ccf109b0e10484c033ec3e07edaf06db6a02be7cb585954de/outputs/artifacts/MONOTONE_CHILD.stderr","bytes":0,"sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"},"MONOTONE_CHILD.stdout":{"path":"/home/qian-qi/.local/state/hepta-compute/jobs/1ceaf5e88639f89ccf109b0e10484c033ec3e07edaf06db6a02be7cb585954de/outputs/artifacts/MONOTONE_CHILD.stdout","bytes":302,"sha256":"8f8c43b5ea9bc96c8a597f5ec4f61c2f5d781bd4e6cba29a1fb12b95e964a1fb"},"MONOTONE_OWNER.json":{"path":"/home/qian-qi/.local/state/hepta-compute/jobs/1ceaf5e88639f89ccf109b0e10484c033ec3e07edaf06db6a02be7cb585954de/outputs/artifacts/MONOTONE_OWNER.json","bytes":7854,"sha256":"175f2577ff6ca669eb2b03507df6b489affe9f5ccbefe0ee6b52f4a4cee27d89"},"MONOTONE_PUBLIC.zip":{"path":"/home/qian-qi/.local/state/hepta-compute/jobs/1ceaf5e88639f89ccf109b0e10484c033ec3e07edaf06db6a02be7cb585954de/outputs/artifacts/MONOTONE_PUBLIC.zip","bytes":306357,"sha256":"02a85d39d59fffe01590cf46e3e1ff1a134e0e173ce182e264e6c4efd498752f"},"MONOTONE_RESULT.bin":{"path":"/home/qian-qi/.local/state/hepta-compute/jobs/1ceaf5e88639f89ccf109b0e10484c033ec3e07edaf06db6a02be7cb585954de/outputs/artifacts/MONOTONE_RESULT.bin","bytes":222145,"sha256":"968995aa1c5f3b2f73ae4d7d85b2382a3faf81874d1a591a07cd5f255b65aedd"},"normal_stderr":{"path":"/home/qian-qi/.local/state/hepta-compute/jobs/1ceaf5e88639f89ccf109b0e10484c033ec3e07edaf06db6a02be7cb585954de/outputs/logs/stderr.log","bytes":0,"sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"},"normal_stdout":{"path":"/home/qian-qi/.local/state/hepta-compute/jobs/1ceaf5e88639f89ccf109b0e10484c033ec3e07edaf06db6a02be7cb585954de/outputs/logs/stdout.log","bytes":897,"sha256":"303380113c59f5ed363da5e9a766797360c7c713753be6f0fe1cac7d18c6b7e2"}}
OUTPUT = "/home/qian-qi/ndu-quality-gate-r376-282018-v1/MONOTONE_ROOT_SAVED_AUDIT.json"
report={"schema":"hepta.ndu.monotone.saved-root-audit.v1","status":"STARTED","checks":0,
        "failures":[],"rows":[],"new_risk_calls":0,"new_isqrt_calls":0,
        "candidate_imports":0,"candidate_calls":0,"model_calls":0,"training_updates":0,
        "negative_cases_reexecuted":0,"original_inputs":INPUTS}
def check(label,condition):
    report["checks"]+=1
    if not condition: report["failures"].append(label)
def pin(b): return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def atom(r): return Q(r["constant"]),Q(r["root_coefficient"])
def add(a,b): return a[0]+b[0],a[1]+b[1]
def scale(a,s): return a[0]*s,a[1]*s
def sub(a,b): return add(a,scale(b,-1))
def mul(a,b,h): return a[0]*b[0]+a[1]*b[1]*h,a[0]*b[1]+a[1]*b[0]
def total(seq): return tuple(map(sum,zip(*seq))) if seq else (Q(0),Q(0))
def sign(a,h):
    x,y=a
    if not y or not h:return (x>0)-(x<0)
    if not x:return (y>0)-(y<0)
    if (x>0)==(y>0):return (x>0)-(x<0)
    d=x*x-y*y*h
    return ((d>0)-(d<0))*((x>0)-(x<0))
def equal(a,b,h):return sign(sub(a,b),h)==0
def read_inputs():
    data={}
    for name,expected in INPUTS.items():
        b=pathlib.Path(expected["path"]).read_bytes()
        check("input_pin:"+name,pin(b)=={k:expected[k] for k in ("bytes","sha256")})
        data[name]=b
    if report["failures"]:raise ValueError("original input identity failed")
    return data
def audit():
    raw=read_inputs()
    r=json.loads(raw["MONOTONE_RESULT.bin"])
    owner=json.loads(raw["MONOTONE_OWNER.json"])
    footer=json.loads(raw["normal_stdout"])
    child=json.loads(raw["MONOTONE_CHILD.stdout"])
    with zipfile.ZipFile(io.BytesIO(raw["MONOTONE_PUBLIC.zip"])) as z:
        names=z.namelist()
        check("archive_22_unique",len(names)==22 and len(set(names))==22)
        check("archive_crc_all",z.testzip() is None)
        check("archive_stored_only",all(x.compress_type==zipfile.ZIP_STORED for x in z.infolist()))
        members={n:z.read(n) for n in names}
    index=json.loads(members["ARCHIVE_INDEX.json"])
    check("archive_index_set",set(x["name"] for x in index["members"])==set(members)-{"ARCHIVE_INDEX.json"})
    for x in index["members"]:
        check("archive_member:"+x["name"],pin(members[x["name"]])=={k:x[k] for k in ("bytes","sha256")})
    packet=json.loads(members["control/RUNTIME_PACKET.original.json"])
    for x in packet["members"]:
        b=members["source/"+x["path"]]
        check("runtime_source:"+x["path"],b==x["text"].encode() and pin(b)=={k:x[k] for k in ("bytes","sha256")})
    freeze=json.loads(members["source/SOURCE_FREEZE.json"])
    menu=json.loads(members["source/FIXED_MENU.json"])
    report["original_menu_pin"]=pin(members["source/FIXED_MENU.json"])
    check("source_metadata_before_after",owner["source_before"]==owner["source_after"])
    check("owner_metadata_before_after",owner["owner_source_before"]==owner["owner_source_after"])
    check("result_sources_before_after",r["source_before"]==r["source_after"])
    check("freeze_pin",r["freeze_identity"]==pin(members["source/SOURCE_FREEZE.json"]))
    check("runtime_count",len(packet["members"])==11)
    for name,x in r["source_before"].items():
        check("scientific_source:"+name,x==pin(members["source/"+name]))
    bs=json.loads(members["control/BOOTSTRAP_START.json"])
    bf=json.loads(members["control/BOOTSTRAP_FINAL.json"])
    check("isolation",all(bs[k] is True for k in ("isolated","no_site","dont_write_bytecode","only_frozen_owned_directory_added")))
    check("bootstrap_exit",bf["entry_exit_code"]==0 and bf["entry_system_exit_observed"] and bf["source_unchanged"])
    check("child_exit_dual_eof",owner["child"]["returncode"]==0 and owner["child"]["reaped"] and all(x["eof"] for x in owner["child"]["streams"].values()))
    check("owner_footer",owner["status_before_final_stream"]=="PASS" and footer["status"]=="PASS" and footer["owner"]==pin(raw["MONOTONE_OWNER.json"]))
    check("child_result_link",child["status"]=="PASS" and child["identity"]==pin(raw["MONOTONE_RESULT.bin"]))
    check("science_terminal",r["status"]=="PASS" and not r["failed_checks"] and not r["integrity_failures"] and r["primary_failure"] is None)
    check("science_counts",r["checks"]==1593 and r["risk_started"]==r["risk_completed"]==20 and r["negative_started"]==r["negative_completed"]==10)
    check("source_menu_identity",[x["id"] for x in r["rows"]]==[x["id"] for x in menu["cases"]])
    check("reported_work",sum(x["result"]["isqrt_calls"] for x in r["rows"])==19==r["isqrt_calls_in_completed_risk_results"] and r["root_bisections_in_completed_results"]==0)
    check("no_model_training",r["model_calls"]==0 and r["training_updates"]==0 and r["provider_calls"]==0)
    check("original_predicate_count",sum(x["audit"]["checks"] for x in r["rows"])+len(r["negative_rows"])+len(r["linear_h_rows"])==1593)
    for row,case in zip(r["rows"],menu["cases"]):
        before=report["checks"]; prefix=row["id"]+":"
        ck=lambda label,ok:check(prefix+label,ok)
        d=row["result"];p=list(map(Q,case["p"]));y=list(map(Q,case["y"]))
        beta=Q(case["beta"]);delta=Q(case["delta"]);n=len(p)
        mu=sum(a*b for a,b in zip(p,y));var=sum(p[i]*(y[i]-mu)**2 for i in range(n))
        h=Q(d["radical_squared"]);lo,hi=map(Q,d["radical_interval"])
        qs=[atom(x) for x in d["q"]];value=atom(d["value"])
        ck("input_identity",d["p"]==case["p"] and d["y"]==case["y"] and Q(d["beta"])==beta and Q(d["delta"])==delta)
        ck("moments",Q(d["mean"])==mu and Q(d["variance"])==var)
        ck("root_enclosure",0<=lo<=hi and lo*lo<=h<=hi*hi and hi-lo<=Q(1,2**112))
        ck("precision_and_work",d["bits"]==112 and d["root_bisections"]==d["model_calls"]==0 and d["isqrt_calls"]==int(beta>0))
        ck("q_length",len(qs)==n)
        ck("normalization",equal(total(qs),(Q(1),Q(0)),h))
        for i,q in enumerate(qs):
            ck("q_nonnegative_"+str(i),sign(q,h)>=0)
            ck("q_nominal_zero_"+str(i),p[i]>0 or equal(q,(Q(0),Q(0)),h))
        for name,x in [("value",d["value"])]+[("q"+str(i),x) for i,x in enumerate(d["q"])]+([] if d["threshold"] is None else [("threshold",d["threshold"])]):
            a,b=atom(x);expected=sorted((a+b*lo,a+b*hi))
            ck("interval_"+name,list(map(Q,x["interval"]))==expected)
        act=d["active_indices"]
        ck("active_support",[i for i in range(n) if sign(qs[i],h)>0]==act)
        free=all(p[i]==0 or y[i]<=mu or beta*beta*(y[i]-mu)**2<=1+var/delta for i in range(n))
        ck("free_probability_flag",d["original_free_probability_nonnegative"]==free and d["equal_to_original_by_theorem"]==free)
        if beta==0:
            ck("zero_beta",d["branch"]=="zero-beta" and h==0 and d["threshold"] is None and all(q==(p[i],Q(0)) for i,q in enumerate(qs)) and value==(mu,Q(0)))
        else:
            P=sum(p[i] for i in act);am=sum(p[i]*y[i] for i in act)/P
            D=sum(p[i]*(y[i]-am)**2 for i in act);k=1+beta*beta*delta
            ck("prefix_mass",P>0 and k*P>1 and Q(d["active_mass"])==P)
            ck("prefix_moments",Q(d["active_mean"])==am and Q(d["active_centered_mass_moment"])==D)
            ck("root_squared_formula",h==(k*P-1)/(P*(D+delta)))
            tau=(am,1/(P*h));ck("threshold_formula",equal(atom(d["threshold"]),tau,h))
            for i in range(n):
                expected=(p[i]/P,p[i]*(am-y[i])) if i in act else (Q(0),Q(0))
                ck("q_formula_"+str(i),equal(qs[i],expected,h))
                if p[i]>0:ck("threshold_complementarity_"+str(i),(sign(sub(tau,(y[i],Q(0))),h)>0)==(i in act))
            chi=total([scale(mul(sub(qs[i],(p[i],Q(0))),sub(qs[i],(p[i],Q(0))),h),1/p[i]) for i in range(n) if p[i]>0])
            ck("chi_formula",equal(chi,(Q(d["chi_squared"]),Q(0)),h))
            slack=beta*beta*delta-Q(d["chi_squared"])
            ck("strict_ball",slack>0 and slack==delta*h and Q(d["norm_slack"])==slack and d["norm_strictly_interior"])
            dual=add(total([scale(qs[i],y[i]) for i in range(n)]),(beta*delta,-delta))
            ck("dual_value",equal(value,dual,h))
            ck("closed_value",equal(value,(am+beta*delta,-(D+delta)),h))
            cap=[(y[i],Q(0)) if sign(sub(tau,(y[i],Q(0))),h)>=0 else tau for i in range(n)]
            capmean=total([scale(cap[i],p[i]) for i in range(n)])
            capvar=total([scale(mul(sub(cap[i],capmean),sub(cap[i],capmean),h),p[i]) for i in range(n)])
            ck("cap_risk_identity",equal(scale(add(capvar,(delta,Q(0))),h),(beta*beta*delta,Q(0)),h))
            primal=add(capmean,(beta*delta,-beta*beta*delta/h))
            ck("cap_primal_dual",equal(primal,value,h))
            for i in range(n):
                density=sub((Q(1),Q(0)),mul((Q(0),Q(1)),sub(cap[i],capmean),h))
                ck("cap_density_"+str(i),equal(scale(density,p[i]),qs[i],h))
        expected=case["expect"]
        ck("expected_active",act==expected["active"])
        ck("expected_equality",d["equal_to_original_by_theorem"]==expected["equal_original"])
        if "value" in expected:ck("expected_value",equal(value,(Q(expected["value"]),Q(0)),h))
        if "q" in expected:
            for i,x in enumerate(expected["q"]):ck("expected_q_"+str(i),equal(qs[i],(Q(x),Q(0)),h))
        if "value_quad" in expected:
            x=expected["value_quad"]
            ck("expected_quadratic",Q(x["radical_squared"])==h and equal(value,atom(x),h))
        ck("recorded_predicates",row["audit"]["checks"]==len(row["audit"]["predicates"]) and not row["audit"]["failures"] and all(x["pass"] is True for x in row["audit"]["predicates"]))
        report["rows"].append({"id":row["id"],"atoms":n,"checks":report["checks"]-before,"active_indices":act,"radical_squared":str(h),"equal_to_original":free})
    check("negative_identities",[x["id"] for x in r["negative_rows"]]==[x["id"] for x in menu["invalid"]])
    for row in r["negative_rows"]:check("negative_record:"+row["id"],row["rejected"] is True and row["error"]["type"]=="ValueError")
    for i,row in enumerate(r["linear_h_rows"]):
        x=menu["linear_h_checks"][i];a,b=map(Q,x["value_interval"]);cost,reward,delta,rho=[Q(x[k]) for k in ("cost","reward","delta","rho")]
        expected=[(a-cost+delta*reward)/(1+delta*rho),(b-cost+delta*reward)/(1+delta*rho)]
        check("linear_h_saved:"+str(i),row["input"]==x and list(map(Q,row["actual"]))==expected==list(map(Q,x["expected"])))
    for name,expected in INPUTS.items():
        check("input_unchanged_after:"+name,pin(pathlib.Path(expected["path"]).read_bytes())=={k:expected[k] for k in ("bytes","sha256")})
    report["archive_members"]=len(members)
    report["original_checks_reported"]=r["checks"]
    report["original_isqrt_calls_reported"]=r["isqrt_calls_in_completed_risk_results"]
    report["original_science_elapsed_seconds"]=r["elapsed_seconds"]

try:
    audit()
    report["status"]="PASS" if not report["failures"] else "FAILED"
except BaseException as exc:
    report["status"]="FAILED_EXCEPTION";report["exception"]={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
payload=(json.dumps(report,sort_keys=True,separators=(",",":"))+"\n").encode()
fd=os.open(OUTPUT,os.O_RDWR|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0),0o600)
try:
    done=0
    while done<len(payload):
        n=os.write(fd,payload[done:])
        if n<=0:raise OSError("short write")
        done+=n
    os.fsync(fd);os.lseek(fd,0,os.SEEK_SET)
    if os.read(fd,len(payload)+1)!=payload:raise OSError("audit readback mismatch")
finally:os.close(fd)
print(json.dumps({"status":report["status"],"checks":report["checks"],"failures":report["failures"],"exception":report.get("exception"),"result":OUTPUT,**pin(payload)},sort_keys=True))
sys.exit(0 if report["status"]=="PASS" else 1)
