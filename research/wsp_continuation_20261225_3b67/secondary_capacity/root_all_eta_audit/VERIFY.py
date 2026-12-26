"""Independent record verification of archived all-eta Bellman potentials.

The original source-world binding is inherited. This entry verifies the saved
bound graph, finite support, every potential inequality and the global maximum.
It does not run backward optimization, an LP, a policy PMF or a model.
"""
import argparse,gzip,hashlib,json,math,os,pathlib,resource,signal,stat,struct,sys,time,traceback
from fractions import Fraction as F
Q=1<<64
ZERO=F(0)
COUNTS={}
def need(ok,msg):
    if not ok: raise ValueError(msg)
def inc(k,n=1): COUNTS[k]=COUNTS.get(k,0)+n
def sha(b): return hashlib.sha256(b).hexdigest()
def pin(b): return {"bytes":len(b),"sha256":sha(b)}
def read(path,expected=None):
    p=pathlib.Path(path)
    need(p.is_absolute() and p.resolve(strict=True)==p,"ordinary absolute input")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd);need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=8388608,"bounded regular input")
        with os.fdopen(fd,"rb",closefd=False) as f: b=f.read(a.st_size+1)
        z=os.fstat(fd)
        keys=("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")
        need(all(getattr(a,k)==getattr(z,k) for k in keys) and len(b)==a.st_size,"stable complete input")
    finally: os.close(fd)
    if expected is not None: need(pin(b)=={k:expected[k] for k in ("bytes","sha256")},"input identity")
    return b
def rational(x):
    need(type(x) is dict and set(x)=={"negative","numerator_hex","denominator_hex","sha256","Q64"},"exact record shape")
    need(type(x["negative"]) is bool,"boolean sign")
    n,d=int(x["numerator_hex"],16),int(x["denominator_hex"],16)
    need(n>=0 and d>0 and max(n.bit_length(),d.bit_length())<=65536 and math.gcd(n,d)==1,"canonical bounded rational")
    need(format(n,"x")==x["numerator_hex"] and format(d,"x")==x["denominator_hex"] and (n!=0 or not x["negative"]),"canonical hex")
    a=n.to_bytes(max(1,(n.bit_length()+7)//8),"big");b=d.to_bytes(max(1,(d.bit_length()+7)//8),"big")
    need(sha(struct.pack(">BII",int(x["negative"]),len(a),len(b))+a+b)==x["sha256"],"rational digest")
    v=F(-n if x["negative"] else n,d);z=v*Q
    lo=z.numerator//z.denominator;hi=lo+int(z.numerator%z.denominator!=0)
    need(x["Q64"]==[str(lo),str(hi)],"rational Q64 enclosure")
    inc("rational_records_validated")
    return v
def decode(x):
    if type(x) is dict:
        if "numerator_hex" in x:return rational(x)
        return {k:decode(v) for k,v in x.items()}
    if type(x) is list:return [decode(v) for v in x]
    return x
def word(x):
    need(type(x) is str,"string integer word");n=int(x)
    need(str(n)==x and abs(n).bit_length()<=256,"canonical bounded word")
    return n
def write(path,x):
    b=(json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    need(len(b)<=8388608,"bounded result")
    with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    return pin(b)
def timeout(sig,frame):raise TimeoutError("bounded saved-record verification")
def main(args):
    os.umask(0o077);t0=time.perf_counter();c0=time.process_time()
    raw=read(args.protocol);p=json.loads(raw)
    need(sha(raw)==args.sha256 and p["schema"]=="hepta.root.all-eta-record-audit.v1","frozen audit protocol")
    need(sys.flags.isolated and sys.flags.no_site,"isolated stdlib process")
    out=pathlib.Path(p["output"]);out.mkdir(mode=0o700,exist_ok=False)
    watched={str(args.protocol):pin(raw)}
    result={"schema":p["schema"],"passed":False,"new_backward_bound_passes":0,"new_LPs":0,
        "new_model_calls":0,"new_policy_PMF_propagations":0,"new_worlds":0,"new_native_calls":0,
        "original_source_world_binding_inherited":True,"original_E6_budget_binding_inherited":True}
    try:
        resource.setrlimit(resource.RLIMIT_CPU,(35,40));resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
        signal.signal(signal.SIGALRM,timeout);signal.signal(signal.SIGXCPU,timeout);signal.alarm(50)
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        controls={}
        for role,e in p["controls"].items():
            controls[role]=read(e["path"],e);watched[e["path"]]=pin(controls[role])
        need(pin(read(__file__))==pin(controls["audit_source"]),"audit source identity")
        bp=json.loads(controls["bound_protocol"])
        for e in bp["inputs"].values():
            b=read(e["path"],e);watched[e["path"]]=pin(b)
        old=json.loads(controls["bound_result"]);base=pathlib.Path(p["controls"]["bound_result"]["path"]).parent
        need(old["status"]=="completed_exact_qualification" and old["all_input_and_control_after_pins_passed"] is True,"completed bound source")
        need(old["source"]==pin(controls["bound_source"]) and old["protocol"]==pin(controls["bound_protocol"]),"bound control linkage")
        data={}
        for name,e in old["artifacts_before_result"].items():
            need(pathlib.PurePosixPath(name).name==name and e["file"]==name,"artifact basename")
            b=read(base/name,e);watched[str(base/name)]=pin(b);data[name]=b
        need(data["INPUTS_BEFORE.json"]==data["INPUTS_AFTER.json"],"old before/after identity")
        graphraw=gzip.decompress(data["BOUND_GRAPH.private.json.gz"])
        need(pin(graphraw)==old["artifacts_before_result"]["BOUND_GRAPH.private.json.gz"]["uncompressed"],"graph uncompressed identity")
        graph=decode(json.loads(graphraw));nodes=graph["nodes"]
        need(len(nodes)==396 and graph["source_archive"]=={k:bp["inputs"]["support_archive"][k] for k in ("bytes","sha256")},"graph source binding")
        atoms={};edges={};columns=[];losses=set();edge_count=0
        for i,n in enumerate(nodes):
            need(type(n["node"]) is int and n["node"]==i and type(n["tick"]) is int and 0<=n["tick"]<=6,"node identity/tick")
            f,z=n["fee"],n["positive"];need(type(f) is F and type(z) is F and f>=0 and 0<=z<=1,"exact source fee/posterior")
            e={}
            for a,rows in n["edges"]:
                need(type(a) is int and a in (1,2,3) and a not in e and n["tick"]<6,"continuation action")
                need(sum((pr for pr,ch in rows),ZERO)==1,"controlled row unit mass")
                for pr,ch in rows:
                    need(type(pr) is F and 0<=pr<=1 and type(ch) is int and i<ch<len(nodes)
                        and nodes[ch]["tick"]==n["tick"]+1,"finite forward DAG")
                    edge_count+=1
                e[a]=rows
            edges[i]=e
            need(n["legal"]==sorted({0,4,5}|set(e)),"all legal actions")
            columns.extend([[i,a] for a in n["legal"]])
            for a in (0,4,5):
                values=[(-f,F(1))] if a==0 else [(1-f,1-z if a==4 else z),(-1-f,z if a==4 else 1-z)]
                values=[(r,pr) for r,pr in values if pr>0]
                atoms[i,a]=values;losses.update(-r for r,pr in values)
                inc("saved_graph_terminal_kernels");inc("saved_graph_positive_atoms",len(values))
        need(edge_count==437 and len(columns)==1453,"full graph action/edge counts")
        need(json.loads(data["ACTION_DOMAIN.private.json"])["columns"]==columns,"saved action domain")
        metrics=decode(old["own_root_SUBMIT0"]);budgets=decode(old["original_E6_budgets"])
        r=sum((r*pr for r,pr in atoms[0,4]),ZERO)
        need(nodes[0]["tick"]==0 and nodes[0]["fee"]==0 and F(1,20)<nodes[0]["positive"]<F(19,20),"root support")
        need(metrics["mean"]==r and metrics["CVaR"]==1 and metrics["calls"]==1
            and metrics["J"]==r-F(1,4)-F(1,100),"independent root objective")
        cap=budgets["CVaR"];etas=sorted(x for x in losses if x<=cap)
        coverage=decode(json.loads(data["ETA_COVERAGE.json"]))
        need(len(etas)==192 and coverage["included_etas"]==etas and coverage["risk_cap"]==cap
            and coverage["excluded_etas_above_cap"]==sorted(x for x in losses if x>cap)
            and coverage["all_loss_atom_count"]==len(losses),"complete finite support coverage")
        need([x["loss"] for x in coverage["ordered_all_atoms"]]==sorted(losses),"all supported loss atoms")
        for row in coverage["ordered_all_atoms"]:
            w=row["first_positive_source"];r,pr=atoms[w["node"],w["action"]][w["atom"]]
            need(row["loss"]==-r and w["probability"]==pr and row["included"] is (row["loss"]<=cap),"positive source witness")
        summary=json.loads(data["ETA_SUMMARY.json"]);points=[]
        need(summary["blocks"]==old["blocks"],"block index")
        for j,block in enumerate(old["blocks"]):
            e=block["artifact"];body=gzip.decompress(data[e["file"]])
            need(pin(body)==e["uncompressed"],"upper block expansion")
            b=json.loads(body);journal=data[e["file"].replace(".json.gz",".jsonl")]
            need(b["scale"]==str(Q) and b["first_ordinal"]==block["first_ordinal"]==8*j
                and len(b["points"])==block["point_count"]==8,"eight-point block coverage")
            need(b["points"]==[json.loads(x) for x in journal.splitlines()],"durable journal equality")
            points.extend(b["points"])
        need(len(points)==192,"all eta points")
        roots=[];rows=[]
        for j,point in enumerate(points):
            eta=rational(point["eta"]);need(j==point["ordinal"] and eta==etas[j],"exact eta identity")
            u=[word(x) for x in point["node_upper_Q64_words"]]
            need(len(u)==396 and word(point["root_upper_Q64_word"])==u[0]
                and rational(point["root_upper"])==F(u[0],Q),"complete saved potential/root")
            need({k:v for k,v in point.items() if k!="node_upper_Q64_words"}==summary["points"][j],"summary equals full point")
            minimum=None;which=None
            for i,a in columns:
                if (i,a) in atoms:
                    value=sum((pr*(r-5*max(-r-eta,ZERO)) for r,pr in atoms[i,a]),ZERO)
                    rhs=Q*(value-F(1,100)-eta/4-metrics["J"])
                else:rhs=sum((pr*u[ch] for pr,ch in edges[i][a]),ZERO)-F(Q,100)
                slack=F(u[i])-rhs;need(slack>=0,"every saved potential action inequality")
                if minimum is None or slack<minimum:minimum,which=slack,[i,a]
                inc("independent_action_inequalities")
            v=point["verification"]
            need(rational(v["minimum_scaled_slack"])==minimum
                and rational(v["minimum_unscaled_slack"])==minimum/Q
                and v["minimum_pair"]==which,"minimum inequality slack")
            if eta==1:need(u[0]==0,"eta1 exact zero");inc("eta1_zero_checks")
            roots.append(u[0]);rows.append({"ordinal":j,"eta":point["eta"],"upper_word":str(u[0])})
        maximum=max(roots);g=json.loads(data["GLOBAL_BOUND.json"])
        need(rational(g["upper"])==F(maximum,Q) and rational(g["lower"])==0
            and g["maximum_root_Q64_word"]==str(maximum)
            and g["maximum_attaining_eta_ordinals"]==[j for j,x in enumerate(roots) if x==maximum]
            and g["source_capacity_zero_verified"] is (maximum==0),"global maximum")
        need(COUNTS["independent_action_inequalities"]==192*1453 and COUNTS["eta1_zero_checks"]==1,"full count")
        after={path:pin(read(path,e)) for path,e in watched.items()};need(after==watched,"all saved files unchanged")
        need(not any(x in sys.modules for x in ("numpy","scipy","torch")),"no numeric packages")
        detail=write(out/"CHECKED_ROOTS.json",rows)
        result.update(passed=True,counts=COUNTS,checked_roots=detail,checked_file_count=len(watched),
            all_before_after_pins_passed=True,negative_eta_count=sum(x<0 for x in roots),
            zero_eta_count=sum(x==0 for x in roots),positive_ordinals=[j for j,x in enumerate(roots) if x>0],
            maximum_root_Q64_word=str(maximum),zero_capacity_verified=maximum==0,
            positive_policy_witness_found=False)
    except BaseException as e:
        result["error"]={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
    finally:
        signal.alarm(0);result.update(wall_seconds_before_result=time.perf_counter()-t0,
            CPU_seconds_before_result=time.process_time()-c0,maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        identity=write(out/"RESULT.json",result)
        print(json.dumps({"passed":result["passed"],"result":identity,"error":result.get("error"),
            "counts":result.get("counts")},sort_keys=True),flush=True)
    return 0 if result["passed"] else 1
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--protocol",type=pathlib.Path,required=True);ap.add_argument("--sha256",required=True)
    raise SystemExit(main(ap.parse_args()))
