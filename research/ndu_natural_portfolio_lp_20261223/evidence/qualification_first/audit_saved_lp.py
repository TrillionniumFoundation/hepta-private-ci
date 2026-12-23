"""Read-only check of saved LP witnesses; imports no candidate/optimizer code."""
import argparse
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import sys
import traceback
import zipfile

MANIFEST_SHA = "508553705f144a8c9a868765818015397b0e5108fc647ebb800c224b3c0caa10"
TERMINAL_SHA = "b168fbb371ffff3b5cca48c7a4866c8294e144c80666860f436e181be6c2ec6b"
OPERATOR_SHA = "e513d2875ac12acde0d6c8f82bc9014494d3300041b0eb7cd8da3ca688deb388"
SOURCE_SHA = "535294e87ee814252c3c6ad76074cb521de6e68a20dac0b017beef31d8b3e0c0"
FIELDS = ("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")

def need(ok, message):
    if not ok:
        raise ValueError(message)

def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode()

def ident(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def parse(raw):
    def pairs(items):
        out={}
        for key,value in items:
            need(key not in out,"Duplicate JSON key")
            out[key]=value
        return out
    def reject(value):
        raise ValueError(value)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=reject)

def fraction(value):
    need(type(value) is list and len(value)==2 and all(type(x) is str for x in value),"Exact saved rational pair")
    need(all(re.fullmatch(r"-?(0|[1-9][0-9]*)",x) for x in value),"Canonical rational integers")
    a,b=map(int,value)
    need(str(a)==value[0] and str(b)==value[1] and b>0,"Canonical positive denominator")
    out=F(a,b)
    need(out.numerator==a and out.denominator==b,"Reduced saved fraction")
    return out

def vector(raw,n):
    need(type(raw) is list and len(raw)==n,"Complete vector")
    return tuple(fraction(x) for x in raw)

def problem(raw):
    need(set(raw)=={"matrix","rhs","objective"},"Exact problem fields")
    m,n=len(raw["rhs"]),len(raw["objective"])
    need(1<=m<=512 and 1<=n<=768 and len(raw["matrix"])==m,"Complete bounded matrix")
    return tuple(vector(row,n) for row in raw["matrix"]),vector(raw["rhs"],m),vector(raw["objective"],n)

def dot(a,b):
    need(len(a)==len(b),"Complete dot product")
    return sum((x*y for x,y in zip(a,b)),F(0))

def transpose(A,y):
    need(len(A)==len(y),"Complete dual")
    return tuple(sum((row[j]*v for row,v in zip(A,y)),F(0)) for j in range(len(A[0])))

def certificate(P,r):
    A,b,c=P;m,n=len(b),len(c);status=r["status"]
    if status=="resource_limit":
        need(r["mathematical_feasibility_or_optimality_claimed"] is False,"Resource stop is not a certificate")
        return {"status":status,"mathematical_proof":False}
    if status in ("optimal","unbounded"):
        x=vector(r["primal"],n)
        need(all(v>=0 for v in x) and tuple(dot(row,x) for row in A)==b,"Every original primal equality")
    if status=="optimal":
        y=vector(r["dual"],m);value=dot(c,x)
        need(all(v<=w for v,w in zip(transpose(A,y),c)),"Every original dual inequality")
        need(value==dot(b,y)==fraction(r["objective"]),"Exact primal-dual equality")
        return {"status":status,"objective":[str(value.numerator),str(value.denominator)],"mathematical_proof":True}
    if status=="infeasible":
        y=vector(r["farkas"],m);v=dot(b,y)
        need(all(t>=0 for t in transpose(A,y)) and v<0,"Original Farkas contradiction")
        return {"status":status,"contradiction":[str(v.numerator),str(v.denominator)],"mathematical_proof":True}
    if status=="unbounded":
        q=vector(r["ray"],n);v=dot(c,q)
        need(all(t>=0 for t in q) and all(dot(row,q)==0 for row in A) and v<0,"Original improving recession ray")
        return {"status":status,"slope":[str(v.numerator),str(v.denominator)],"mathematical_proof":True}
    raise ValueError("Unknown mathematical status")

def tableau(P,r):
    A,b,c=P;m,n=len(b),len(c);e=r["execution"];phase=e["phase"]
    need(phase in ("admission","phase_I","remove_zero_artificials","phase_II"),"Known saved phase")
    basis=e["basis"];k=len(basis)
    need(len(set(basis))==k and all(type(v) is int for v in basis),"Unique basis")
    need(len(e["tableau"])==len(e["row_transform"])==len(e["rhs"])==k,"Complete tableau rows")
    width=n if phase=="phase_II" else n+m
    T=tuple(vector(row,width) for row in e["tableau"]);E=tuple(vector(row,m) for row in e["row_transform"])
    rhs=vector(e["rhs"],k)
    need(all(v>=0 for v in rhs) and all(0<=v<width for v in basis),"Feasible stored basis")
    need(all(tuple(dot(row,tuple(v[j] for v in A)) for j in range(n))==T[i][:n] for i,row in enumerate(E)),"Every E*A residual is zero")
    need(tuple(dot(row,b) for row in E)==rhs,"Every E*b residual is zero")
    if phase!="phase_II":
        signs=tuple(F(1) if v>=0 else F(-1) for v in b)
        need(all(T[i][n+j]==E[i][j]*signs[j] for i in range(k) for j in range(m)),"Artificial columns equal E*RHS-sign matrix")
    need(all(T[i][v]==int(i==j) for i in range(k) for j,v in enumerate(basis)),"All basis columns are identity")
    trace=e["pivot_trace"]
    need(type(e["completed_pivots"]) is int and e["completed_pivots"]==len(trace),"Every committed pivot represented")
    for j,p in enumerate(trace,1):
        a=fraction(p["pivot"]);old=fraction(p["leaving_rhs_before"]);new=fraction(p["entering_value"])
        need(p["pivot_number"]==j and a!=0 and old>=0 and new>=0 and new==old/a,"Saved pivot scalar identities")
        need(p["entering"] in p["basis_after"] and p["leaving"] not in p["basis_after"],"Saved pivot basis labels")
    for raw in e["removed_row_dependencies"]:
        v=vector(raw,m)
        need(any(v) and dot(v,b)==0 and all(dot(v,tuple(row[j] for row in A))==0 for j in range(n)),"Every removed-row dependence in original equations")
    if phase=="phase_II":
        x=[F(0)]*n
        for j,v in zip(basis,rhs):x[j]=v
        if "primal" in r:need(tuple(x)==vector(r["primal"],n),"Saved primal matches complete basis")
        if r["status"]=="optimal":
            y=tuple(sum((c[v]*row[j] for v,row in zip(basis,E)),F(0)) for j in range(m))
            need(y==vector(r["dual"],m),"Saved dual matches original-row transform")
    if r["status"]=="infeasible":
        need(phase=="phase_I","Infeasible result has Phase-I tableau")
        value=sum((v for j,v in zip(basis,rhs) if j>=n),F(0))
        y=tuple(-sum((row[j] for v,row in zip(basis,E) if v>=n),F(0)) for j in range(m))
        need(value==fraction(r["phase_I_objective"]) and value>0 and y==vector(r["farkas"],m),"Phase-I value and signed original-row Farkas")
    return {"rows":m,"columns":n,"stored_rows":k,"pivots":len(trace),"removed_dependencies":len(e["removed_row_dependencies"]),"E_A_and_E_b_exact":True}

def physical(original,reduced,new,old,policy,states):
    A,b,c=original;B,h,d=reduced;n=states;g=len(b)-6*n
    need(g>=0 and len(c)==10*n+g and len(d)==5*n+g,"Complete old/new physical dimensions")
    L=[]
    for i in range(5*n):
        L.append(tuple(F(int(i==j))+F(1,11) if i//5==j//5 and j<5*n else F(0) for j in range(len(d))))
    L += [tuple(F(int(i==j)) for j in range(len(d))) for i in range(5*n)]
    L += [tuple(F(int(j==5*n+i)) for j in range(len(d))) for i in range(g)]
    def mapped(row):
        return tuple(sum((v*L[i][j] for i,v in enumerate(row)),F(0)) for j in range(len(d)))
    kept=list(range(n))+list(range(6*n,len(b)));scales=[F(11)]*n+[F(1)]*g
    need(all(all(v==0 for v in mapped(A[n+i])) and b[n+i]==0 for i in range(5*n)),"All old floor equations vanish")
    need(B==tuple(tuple(scale*v for v in mapped(A[i])) for i,scale in zip(kept,scales))
         and h==tuple(scale*b[i] for i,scale in zip(kept,scales)) and d==mapped(c),"Independent complete floor elimination")
    if new["status"]=="optimal":
        z=vector(new["primal"],len(d));x=vector(old["primal"],len(c))
        need(x==tuple(dot(row,z) for row in L),"Complete original variable/slack lift")
        dual=vector(new["dual"],len(h));lift=[F(0)]*len(b)
        for i,scale,v in zip(kept,scales,dual):lift[i]=scale*v
        products=transpose(B,dual)
        for j in range(5*n):lift[n+j]=d[j]-products[j]
        need(tuple(lift)==vector(old["dual"],len(b)),"Complete lower-objective dual lift")
        need(len(policy["rows"])==n,"All saved policy rows")
        grid=True
        for i,row in enumerate(policy["rows"]):
            v=x[5*i:5*i+5];visit=sum(v,F(0));p=tuple(t/visit for t in v)
            need(visit>0 and fraction(row["visit"])==visit and vector(row["probabilities"],5)==p,"Exact physical conditional policy")
            units=tuple(16*t for t in p);integer=all(t.denominator==1 for t in units)
            need(row["count16"]==(list(t.numerator for t in units) if integer else None),"No implicit count rounding")
            grid=grid and integer
        need(policy["all_rows_on_count16_grid"] is grid,"Complete grid flag")
    else:
        need(new["status"]=="infeasible","Physical profile bounded")
        dual=vector(new["farkas"],len(h));lift=[F(0)]*len(b)
        for i,scale,v in zip(kept,scales,dual):lift[i]=scale*v
        products=transpose(B,dual)
        for j in range(5*n):lift[n+j]=-products[j]
        need(tuple(lift)==vector(old["farkas"],len(b)),"Complete Farkas lift")
    return certificate(original,old)

def examine_cases(words,order):
    rows=[];tableaux=0;proofs=0;bad_rejected=0
    expected={0:F(-9),1:F(2),3:F(0),4:F(1),6:F(0),7:F(0),9:F(-1),10:F(1,21),11:F(1)}
    for i,name in enumerate(order):
        prefix="cases/%02d_%s/"%(i,name)
        obj=lambda leaf:parse(words[prefix+leaf+".json"])
        complete=obj("COMPLETE");need(complete["name"]==name and complete["passed"] is True,"All fixed complete cases")
        saved=complete["result"];row={"ordinal":i,"name":name,"passed":True}
        if prefix+"solver.json" in words:
            r=obj("solver");inp=obj("input");key="reduced_input" if prefix+"reduced_input.json" in words else "input"
            P=problem(obj(key)["problem"])
            row["certificate"]=certificate(P,r);row["tableau"]=tableau(P,r);tableaux+=1
            proofs+=int(row["certificate"]["mathematical_proof"])
            need(saved.get("result",saved.get("unaltered_result"))==r,"Complete retained solver result agrees")
            if i in expected:need(r["status"]=="optimal" and fraction(r["objective"])==expected[i],"Independent hand optimum")
            if i in (2,5):need(r["status"]=="infeasible","Independent infeasible hand status")
            if i==8:need(r["status"]=="unbounded","Independent unbounded hand status")
            if 12<=i<=14:need(r["status"]=="resource_limit" and r["reason"]==("pivot_count" if i==12 else "normalized_fraction_bits"),"Exact resource reason; not a proof")
            if i==3:
                p=r["execution"]["pivot_trace"][1]
                need(p["entering"]==1 and p["leaving"]==0 and p["basis_after"]==[2,1],"Hand basic-index tie")
            if i==6:need(any(fraction(p["pivot"])<0 and p["reason"]=="zero_artificial_removed" for p in r["execution"]["pivot_trace"]),"Negative cleanup pivot retained")
            if i==14:need(r["execution"]["completed_pivots"]==1 and r["execution"]["basis"]==[0,4,5],"First pivot preserved after limit")
            if 16<=i<=19:
                bad=obj("changed_witness");need(saved["changed_result"]==bad,"Whole changed witness retained")
                try:certificate(P,bad)
                except ValueError:bad_rejected+=1
                else:raise ValueError("Changed certificate independently accepted")
                need(saved["guard"]["rejected"] is True,"Observed producer rejection")
                row["changed_witness_independently_rejected"]=True
            if 20<=i<=23:
                lifted=obj("lifted_witness");need(saved["lifted"]==lifted,"Complete lifted witness retained")
                original=problem(inp["problem"]);n=sum(v.startswith("flow:") for v in inp["rows"])
                row["original_certificate"]=physical(original,P,r,lifted["original_result"],lifted["policy"],n);proofs+=1
                if i in (20,21,23):
                    want={20:F(3,16),21:F(9,20),23:F(1,4)}[i]
                    need(fraction(lifted["original_result"]["objective"])==want,"Physical hand optimum")
                if i==20:need(lifted["policy"]["rows"][0]["count16"]==[1,1,1,1,12],"STOP floor policy")
                if i==21:
                    extra=saved["extra"];records=extra["complete_feasible_count_vectors"];seen=set()
                    for value,counts in records:
                        need(len(counts)==5 and all(type(v) is int and v>=1 for v in counts) and sum(counts)==16 and counts[0]>=7,"Feasible complete count vector")
                        need(tuple(counts) not in seen and fraction(value)==F(1,4)+F(counts[0],32),"Unique count objective")
                        seen.add(tuple(counts))
                    need(len(seen)==math.comb(9,4)==126 and any(v[0]==7 for v in seen),"Complete126 vectors by stars-and-bars count")
                    need(fraction(extra["continuous_value"])==F(9,20) and fraction(extra["count16_value"])==F(15,32) and fraction(extra["positive_gap"])==F(3,160),"Exact analytical continuous/count16 gap")
                    row["grid_vectors"]=126
        else:
            guard=saved if i==15 else saved["guard"]
            need(guard["rejected"] is True and guard["exception_type"]=="ValueError","Observed structural rejection")
            row["rejection_scope"]="Reported guard plus immutable source; no producer guard rerun"
            if i in (24,26):
                old=problem(saved["original_problem"]);changed=problem(saved["changed_problem"])
                need(old[1:]==changed[1:],"Only a matrix coefficient changed")
                delta=[(r,c,changed[0][r][c]-old[0][r][c]) for r in range(len(old[0])) for c in range(len(old[2])) if old[0][r][c]!=changed[0][r][c]]
                want=[(1,0,F(1,32))] if i==24 else [(len(old[0])-1,len(old[2])-1,F(2))]
                need(delta==want,"Exact invalid floor/slack mutation")
            if i==25:
                A,b,c=problem(saved["original_problem"])
                need(A[0][5]<0 and A[1][0]<0,"Explicit two-state cycle retained")
        rows.append(row)
    need(len(rows)==27 and tableaux==23 and bad_rejected==4,"Complete fixed audit coverage")
    return {"passed":True,"cases":rows,"saved_tableaux_checked":tableaux,"mathematical_certificates_checked":proofs,
            "tampered_witnesses_independently_rejected":bad_rejected,"solver_or_qualifier_imported_or_reexecuted":False,
            "pivot_selection_not_replayed":True,"structural_guard_rejections_not_reexecuted":True}

def stamp(st):
    return {k:getattr(st,k) for k in FIELDS}

def read(path,cap=32*1024**2):
    path=Path(path)
    need(path.is_absolute() and path.resolve()==path,"Canonical original path")
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=cap,"Bounded regular single-link original")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        need(stamp(os.fstat(stream.fileno()))==stamp(before),"Opened original inode")
        raw=stream.read(cap+1)
        need(len(raw)==before.st_size and stamp(os.fstat(stream.fileno()))==stamp(before),"Complete stable original")
    need(stamp(path.lstat())==stamp(before),"Stable original path")
    return raw,dict(ident(raw),stat=stamp(before))

def snapshot(root):
    words,observed={},{};total=0;directories=0
    def failure(error):
        raise error
    for parent,dirs,names in os.walk(root,followlinks=False,onerror=failure):
        parent=Path(parent);directories+=1
        need(directories<=1024 and stat.S_ISDIR(parent.lstat().st_mode),"Complete regular directory walk")
        for name in dirs:need(stat.S_ISDIR((parent/name).lstat().st_mode),"No directory symlink")
        for name in names:
            key=(parent/name).relative_to(root).as_posix()
            need(not key.startswith("/") and "\\" not in key and all(v not in ("",".","..") for v in key.split("/")),"Canonical original member")
            words[key],observed[key]=read(parent/name);total+=len(words[key])
            need(len(words)<=1024 and total<=32*1024**2,"Complete finite original namespace")
    return words,observed

def put(path,raw):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    need(path.parent.resolve()==path.parent,"No output parent symlink")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as stream:
        need(stream.write(raw)==len(raw),"Full audit record")
        stream.flush();os.fsync(stream.fileno())
    need(read(path)[0]==raw,"Full audit record readback")

def unwrap(record):
    if "status" in record:
        need(record["status"]=="fulfilled","Completed saved tool call")
        record=record["value"]
    need(record.get("isError") is False,"Successful saved native tool")
    rows=[v["text"] for v in record["content"] if v["type"]=="text"]
    need(len(rows)==1,"Whole native JSON tool content")
    return parse(rows[0])

def native_observation(raw,terminal,request,root):
    need(ident(raw)["sha256"]==OPERATOR_SHA,"External full operator transcript identity")
    o=parse(raw);launch=unwrap(o["launch"]);status=unwrap(o["status_observation"]);logs=unwrap(o["stdout_stderr_observation"])
    need(o["root_go"]["source_manifest"]==SOURCE_SHA and o["root_go"]["one_native_job"] is True and o["root_go"]["automatic_retry"] is False,"Original GO scope")
    need(launch["reused"] is False and launch["job"]["launch_state"]=="launched","Observed first native launch")
    job=launch["job"]["id"]
    need(job=="1a2a40aafc9-d253-14bbd" and status["job_id"]==logs["job_id"]==job,"Exact original native job")
    need(status["state"]=="succeeded" and type(status["exit_code"]) is int and status["exit_code"]==0
         and status["output_complete"] is True and status["output_durable"] is True
         and status["timed_out"] is False and status["automatic_retry"] is False,"Actual native completion")
    native_request=o["request"]
    need(launch["job"]["args"]==native_request["args"] and request["argv"]==native_request["args"][2:],"Actual original argv binding")
    need(native_request["args"][-1]==str(root) and request["preexecution_commit"]==o["root_go"]["preexecution_commit"]
         and request["source_manifest_sha256"]==SOURCE_SHA,"Actual output/source/publication binding")
    saved={}
    for stream in ("stdout","stderr"):
        item=logs[stream];word=bytes.fromhex(item["bytes_hex"])
        need(item["offset"]==0 and item["eof"] is True and item["next_offset"]==item["size"]==len(word)
             and item["text"].encode()==word,"Complete original native log bytes")
        need(status["log_bytes"][stream]=={"seen":len(word),"stored":len(word)} and status["log_truncated"][stream] is False
             and status["log_synced"][stream] is True and status["log_errors"][stream] is None,"Durable nontruncated native log")
        saved[stream]=word
    need(saved["stdout"]==terminal and saved["stderr"]==b"","Native stdout equals whole terminal, stderr empty")
    return saved,{"job_id":job,"exit_code":0,"stdout":ident(saved["stdout"]),"stderr":ident(saved["stderr"]),
                 "source":"Exact existing process_read bytes_hex and saved tool transcript; not RPC wire bytes"}

def admit(words):
    need(ident(words["OUTPUT_MANIFEST.json"])["sha256"]==MANIFEST_SHA and ident(words["TERMINAL.json"])["sha256"]==TERMINAL_SHA,"External original finalization pins")
    m=parse(words["OUTPUT_MANIFEST.json"]);t=parse(words["TERMINAL.json"]);q=parse(words["QUALIFICATION_CONTENT.json"])
    need(set(words)==set(m["files"])|{"OUTPUT_MANIFEST.json","TERMINAL.json"},"Exact complete original namespace")
    need(len(m["files"])==118 and m["bytes"]==sum(len(words[n]) for n in m["files"]),"Complete118 original index entries")
    for name,row in m["files"].items():need(ident(words[name])==row,"Every full original member SHA")
    need(t["passed"] is True and t["finalization_complete"] is True and t["actual_process_exit0_required"] is True,"Separate complete terminal")
    for role,name in (("content","QUALIFICATION_CONTENT.json"),("manifest","OUTPUT_MANIFEST.json")):
        need(t[role]==dict(name=name,**ident(words[name])),"Exact terminal descriptor")
    need(q["passed"] is False and q["finalization_pending"] is True and q["all_cases_passed"] is True
         and q["failures"]==[] and q["source_manifest_sha256"]==SOURCE_SHA,"Original pending content and successful final gate")
    source=words["source_before/new/SIMPLEX_SOURCE_MANIFEST.json"]
    need(ident(source)["sha256"]==SOURCE_SHA,"Frozen complete source closure")
    manifest=parse(source);expected={"new/SIMPLEX_SOURCE_MANIFEST.json":ident(source)}
    expected.update({"new/"+k:v for k,v in manifest["new_files"].items()})
    expected.update({"inherited/"+k:v for k,v in manifest["inherited_files"].items()})
    before=parse(words["SOURCE_IDENTITIES_BEFORE.json"]);after=parse(words["SOURCE_IDENTITIES_AFTER.json"])
    need(before==after and set(before)==set(expected) and len(expected)==13,"Complete13 source observations before/after")
    for name,row in expected.items():
        a=words["source_before/"+name];b=words["source_after/"+name]
        need(a==b and ident(a)==row and {k:before[name][k] for k in ("bytes","sha256")}==row,"Every original source word and saved stat unchanged")
        st=before[name]["stat"]
        need(set(st)==set(FIELDS) and all(type(v) is int for v in st.values()) and st["st_size"]==row["bytes"] and st["st_nlink"]==1 and stat.S_ISREG(st["st_mode"]),"Complete original regular source stat")
    protocol=parse(words["source_before/new/SIMPLEX_PROTOCOL.json"])
    need(q["completed_cases"]==protocol["case_order"] and len(protocol["case_order"])==27,"All27 prospective cases")
    expected_names={"REQUEST.json","SOURCE_IDENTITIES_BEFORE.json","SOURCE_IDENTITIES_AFTER.json","QUALIFICATION_CONTENT.json","OUTPUT_MANIFEST.json","TERMINAL.json"}
    expected_names.update(prefix+"/"+name for prefix in ("source_before","source_after") for name in expected)
    for i,name in enumerate(protocol["case_order"]):
        leaves=["COMPLETE"]
        if i!=15:leaves+=["input"]
        if i<15 or 16<=i<=23:leaves+=["solver"]
        if 16<=i<=19:leaves+=["changed_witness"]
        if 20<=i<=23:leaves+=["reduced_input","lifted_witness"]
        expected_names.update("cases/%02d_%s/%s.json"%(i,name,leaf) for leaf in leaves)
    need(set(words)==expected_names and len(words)==120,"Source-derived complete120-file namespace")
    return protocol["case_order"]

def run(args):
    os.umask(0o077)
    root=Path(args.root);operator=Path(args.operator);out=Path(args.output);archive=Path(args.archive)
    for path in (root,operator,out,archive):
        need(path.is_absolute() and path.resolve()==path,"Canonical fixed audit paths")
    receipt=Path(str(archive)+".receipt.private.json")
    for path in (out,archive,receipt):
        need(not path.exists() and not path.is_symlink(),"New audit artifact only")
        for protected in (root,operator.parent,Path(__file__).resolve().parent):
            need(not path.is_relative_to(protected) and not protected.is_relative_to(path),"Audit cannot alter original scope")
    need(not archive.is_relative_to(out) and not out.is_relative_to(archive),"Separate archive")
    self_raw,self_id=read(Path(__file__).resolve())
    need(ident(self_raw)["sha256"]==args.self_sha256,"Fixed audit source identity")
    words,before=snapshot(root);operator_raw,operator_id=read(operator,65536)
    out.mkdir(mode=0o700,parents=True,exist_ok=False)
    put(out/"CHECKER.original.py",self_raw)
    put(out/"TOOL_OBSERVATIONS.original.json",operator_raw)
    put(out/"INPUT_INDEX_BEFORE.json",canonical(before))
    errors=[]
    try:
        order=admit(words)
        logs,native=native_observation(operator_raw,words["TERMINAL.json"],parse(words["REQUEST.json"]),root)
        for name,raw in logs.items():put(out/("native_"+name+".original.txt"),raw)
        report=examine_cases(words,order);report["original_native_execution"]=native
    except BaseException as error:
        full="".join(traceback.TracebackException.from_exception(error,capture_locals=False,max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format())
        sys.stderr.write(full);put(out/"AUDIT_FAILURE.original.txt",full.encode())
        errors.append({"stage":"read_only_artifact_audit","type":type(error).__name__,"message":str(error)})
        report={"passed":False}
    try:
        after_words,after=snapshot(root)
        need(after_words==words and after==before,"Every original byte/stat unchanged through verification")
        need(read(operator)==(operator_raw,operator_id) and read(Path(__file__).resolve())==(self_raw,self_id),"Operator transcript and audit source unchanged")
        put(out/"INPUT_INDEX_AFTER.json",canonical(after))
    except BaseException as error:
        full=traceback.format_exc();sys.stderr.write(full);put(out/"POSTCHECK_FAILURE.original.txt",full.encode())
        errors.append({"stage":"whole_original_postcheck","type":type(error).__name__,"message":str(error)})
    report.update(schema="independent-saved-exact-LP-artifact-audit-v1",passed=report.get("passed") is True and not errors,
        source_manifest_sha256=SOURCE_SHA,original_manifest_sha256=MANIFEST_SHA,original_terminal_sha256=TERMINAL_SHA,
        operator_original=ident(operator_raw),checker_source=ident(self_raw),errors=errors,
        original_files=len(words),original_bytes=sum(map(len,words.values())),
        checker_written_after_producer_execution=True,actual_independent_audit_exit0_required=True,
        original_generator_or_qualification_or_optimizer_reexecuted=False)
    put(out/"AUDIT_SUMMARY.json",canonical(report))

    audit_words,audit_stats=snapshot(out)
    packed={"qualification/"+n:v for n,v in words.items()}
    packed.update({"independent_audit/"+n:v for n,v in audit_words.items()})
    index={"schema":"complete-LP-qualification-originals-and-audit-v1","files":{n:ident(v) for n,v in sorted(packed.items())},
           "original_bytes":sum(map(len,packed.values())),"original_files":len(packed),
           "original_qualification_native_logs_included":True,"independent_audit_native_logs_remain_external":True}
    packed["PACK_INDEX.json"]=canonical(index)
    need(len(packed)<=1024 and sum(map(len,packed.values()))<=32*1024**2,"Whole finite evidence package")
    fd=os.open(archive,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as stream:
        with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
            for name,raw in sorted(packed.items()):
                item=zipfile.ZipInfo(name,(1980,1,1,0,0,0));item.create_system=3;item.external_attr=0o100600<<16;item.compress_type=zipfile.ZIP_DEFLATED
                z.writestr(item,raw)
        stream.flush();os.fsync(stream.fileno())
    raw,archive_id=read(archive)
    with zipfile.ZipFile(archive) as z:
        need(len(z.namelist())==len(set(z.namelist()))==len(packed) and set(z.namelist())==set(packed),"Exact whole archive namespace")
        for name,expected in packed.items():need(z.read(name)==expected,"Every whole archive member CRC and original word")
    need(read(archive)==(raw,archive_id) and snapshot(root)==(words,before) and snapshot(out)==(audit_words,audit_stats),"All originals and packed archive still unchanged")
    result={"schema":"independent-LP-complete-originals-retention-v1","passed":report["passed"],"archive":ident(raw),
            "members":len(packed),"raw_bytes":sum(map(len,packed.values())),"pack_index":ident(packed["PACK_INDEX.json"]),
            "summary":ident(canonical(report)),"all_member_CRC_SHA_namespace_verified":True,"actual_audit_exit0_required":True}
    put(receipt,canonical(result));print(canonical(result).decode(),end="")
    return 0 if report["passed"] else 1

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("root","operator","output","archive","self-sha256"):p.add_argument("--"+name,required=True)
    return run(p.parse_args())

if __name__=="__main__":
    raise SystemExit(main())
