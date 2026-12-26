"""Independent reconstruction of four saved fixed-eta LP matrices and dual bounds.
The prior source-world and E6-budget bindings are inherited explicitly.
No solver, Bellman optimization, policy PMF, model or native execution.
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

import ast,io,zipfile
def loadjson(b,compressed=False):
    raw=gzip.decompress(b) if compressed else b
    need(len(raw)<=8388608,"bounded JSON expansion")
    return decode(json.loads(raw))
def f64_vector(raw,n):
    need(raw[:6]==b"\x93NUMPY" and raw[6:8] in (b"\x01\x00",b"\x02\x00"),"numeric NPY")
    size,start=(struct.unpack("<H",raw[8:10])[0],10) if raw[6]==1 else (struct.unpack("<I",raw[8:12])[0],12)
    need(size<=4096,"bounded NPY header")
    need(ast.literal_eval(raw[start:start+size].decode("ascii"))=={"descr":"<f8","fortran_order":False,"shape":(n,)},"numeric vector schema")
    body=raw[start+size:];need(len(body)==8*n,"complete vector")
    values=struct.unpack("<"+"d"*n,body);need(all(math.isfinite(v) for v in values),"finite proposal")
    return [F(v) for v in values]
def main(args):
    os.umask(0o077);t0=time.perf_counter();c0=time.process_time()
    raw=read(args.protocol);p=json.loads(raw)
    need(sha(raw)==args.sha256 and p["schema"]=="hepta.root.four-eta-dual-audit.v1","frozen protocol")
    need(sys.flags.isolated and sys.flags.no_site,"isolated stdlib")
    out=pathlib.Path(p["output"]);out.mkdir(mode=0o700,exist_ok=False)
    watched={str(args.protocol):pin(raw)}
    result={"schema":p["schema"],"passed":False,"new_LPs":0,"new_Bellman_passes":0,"new_policy_PMFs":0,"new_models":0,"new_worlds":0,"new_native":0,"original_source_world_and_E6_budget_binding_inherited":True}
    try:
        resource.setrlimit(resource.RLIMIT_CPU,(30,35));resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
        signal.signal(signal.SIGALRM,timeout);signal.signal(signal.SIGXCPU,timeout);signal.alarm(45)
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        controls={}
        for k,e in p["controls"].items():
            controls[k]=read(e["path"],e);watched[e["path"]]=pin(controls[k])
        need(pin(read(__file__))==pin(controls["audit_source"]),"audit source pin")
        manifest=json.loads(controls["manifest"]);data={}
        for role,e in manifest["roles"].items():
            data[role]=read(e["path"],e);watched[e["path"]]=pin(data[role])
        lpraw=json.loads(data["result_RESULT.json"]);lp=decode(lpraw)
        need(lp["status"]=="completed_exact_qualification" and lp["all_input_and_control_after_pins_passed"] is True,"completed LP result")
        need(lp["source"]==pin(data["control_SOURCE.py"]) and lp["protocol"]==pin(data["control_PROTOCOL.json"]),"LP control linkage")
        need(data["result_INPUTS_BEFORE.json"]==data["result_INPUTS_AFTER.json"],"original before/after")
        protocol=json.loads(data["control_PROTOCOL.json"])
        for role,e in protocol["inputs"].items():need(pin(data["input_"+role])=={k:e[k] for k in ("bytes","sha256")},"original input binding")
        for name,e in lpraw["artifacts_before_result"].items():
            need(pin(data["result_"+name])=={k:e[k] for k in ("bytes","sha256")},"result artifact binding")
            if "uncompressed" in e:need(pin(gzip.decompress(data["result_"+name]))==e["uncompressed"],"compressed identity")
        audit=json.loads(controls["all_eta_audit_result"])
        need(audit["passed"] is True and audit["all_before_after_pins_passed"] is True and audit["counts"]["independent_action_inequalities"]==278976,"previous independent all-eta audit")
        old=loadjson(data["input_all_eta_result"]);summary=loadjson(data["input_all_eta_summary"])
        need(old["status"]=="completed_exact_qualification" and old["all_input_and_control_after_pins_passed"] is True,"completed all-eta")
        graph_pin=old["artifacts_before_result"]["BOUND_GRAPH.private.json.gz"]
        need(pin(controls["graph"])=={k:graph_pin[k] for k in ("bytes","sha256")} and pin(gzip.decompress(controls["graph"]))==graph_pin["uncompressed"],"same audited graph")
        graph=loadjson(controls["graph"],True);nodes=graph["nodes"]
        need(len(nodes)==396,"all graph nodes")
        cols=[];edges={};atoms={}

        for i,n in enumerate(nodes):
            need(n["node"]==i and type(n["tick"]) is int and 0<=n["tick"]<=6,"node identity")
            fee,z=n["fee"],n["positive"];need(type(fee) is F and type(z) is F and fee>=0 and 0<=z<=1,"fee/posterior")
            edges[i]={a:rows for a,rows in n["edges"]}
            need(n["legal"]==sorted({0,4,5}|set(edges[i])),"legal action domain")
            for a,rows in edges[i].items():
                need(a in (1,2,3) and n["tick"]<6 and sum((pr for pr,ch in rows),ZERO)==1,"stochastic continuation")
                for pr,ch in rows:need(0<=pr<=1 and i<ch<396 and nodes[ch]["tick"]==n["tick"]+1,"DAG edge")
            for a in n["legal"]:cols.append([i,a])
            for a in (0,4,5):
                terms=[(-fee,F(1))] if a==0 else [(1-fee,1-z if a==4 else z),(-1-fee,z if a==4 else 1-z)]
                atoms[i,a]=[(reward,pr) for reward,pr in terms if pr>0]
        need(len(cols)==1453 and sum(len(row) for e in edges.values() for row in e.values())==437,"complete matrix domain")
        root,budgets=lp["own_root_SUBMIT0"],lp["original_E6_budgets"]
        need(root==old["own_root_SUBMIT0"] and budgets==old["original_E6_budgets"],"same root and budgets")
        mean=sum((r*pr for r,pr in atoms[0,4]),ZERO)
        need(root["mean"]==mean and root["CVaR"]==1 and root["calls"]==1 and root["J"]==mean-F(1,4)-F(1,100),"root objective")
        need(mean>=budgets["mean"] and budgets["CVaR"]>=1 and budgets["calls"]==7,"root feasible")
        old_upper=[x["root_upper"] for x in summary["points"]]
        need(len(old_upper)==192 and [i for i,x in enumerate(old_upper) if x>0]==[188,189,190,191] and old_upper[184]==0,"remaining support")
        checked_points=[];final=old_upper.copy()
        for point in lp["point_results"]:
            ordinal=point["ordinal"];need(ordinal==188+len(checked_points),"four ordered points")
            stem="result_ETA_"+format(ordinal,"04d")
            eta=point["eta"];need(eta==summary["points"][ordinal]["eta"] and 1<=eta<=budgets["CVaR"],"exact eta")
            matrix=loadjson(data[stem+"_MATRIX.private.json.gz"],True)
            need(matrix["eta"]==eta and matrix["columns"]==cols and matrix["nonnegative_variables"]==1453 and matrix["free_variables"]==0,"matrix schema")
            rewards=[];hinges=[];flow=[{} for _ in nodes]
            def add(row,j,v):
                row[j]=row.get(j,ZERO)+v
                if not row[j]:del row[j]
            for j,(i,a) in enumerate(cols):
                terms=atoms.get((i,a),[])
                rewards.append(sum((r*pr for r,pr in terms),ZERO))
                hinges.append(sum((max(-r-eta,ZERO)*pr for r,pr in terms),ZERO))
                add(flow[i],j,F(1))
                for pr,ch in edges[i].get(a,[]):add(flow[ch],j,-pr)
            eq=[{"label":"secondary_flow_"+str(i),"rhs":F(i==0),"entries":[[j,v] for j,v in sorted(row.items())]} for i,row in enumerate(flow)]
            ub=[{"label":"secondary_mean","rhs":-budgets["mean"],"entries":[[j,-v] for j,v in enumerate(rewards) if v]},
                {"label":"secondary_hinge_eta","rhs":budgets["CVaR"]-eta,"entries":[[j,20*v] for j,v in enumerate(hinges) if v]},
                {"label":"secondary_calls","rhs":budgets["calls"],"entries":[[j,F(1)] for j in range(1453)]}]
            objective=[r-5*h-F(1,100) for r,h in zip(rewards,hinges)]
            offset=-eta/4-root["J"]
            need(matrix["equalities"]==396 and matrix["inequalities"]==3 and matrix["eq"]==eq and matrix["ub"]==ub and matrix["objective"]==objective and matrix["offset"]==offset,"independent complete matrix reconstruction")
            inc("independently_reconstructed_matrix_columns",1453);inc("independent_flow_rows",396);inc("independent_budget_rows",3)
            weight=loadjson(data[stem+"_DUAL_WEIGHTS.private.json.gz"],True)
            with zipfile.ZipFile(io.BytesIO(data[stem+"_SOLVER_MARGINALS.private.npz"])) as z:
                need(set(z.namelist())=={"eq_marginals.npy","ub_marginals.npy"},"two raw marginal vectors")
                y=[-v for v in f64_vector(z.read("eq_marginals.npy"),396)]
                raw_z=[-v for v in f64_vector(z.read("ub_marginals.npy"),3)]
            need(weight["eta"]==eta and weight["y"]==y and weight["raw_z"]==raw_z,"raw F64 to exact dual")
            z0=[max(v,ZERO) for v in raw_z];need(weight["nonnegative_z"]==z0,"nonnegative proposal")
            def columns(zv):
                values=[-c for c in objective]
                for w,row in zip(y+zv,eq+ub):
                    for j,v in row["entries"]:values[j]+=w*v
                rhs=sum((w*row["rhs"] for w,row in zip(y+zv,eq+ub)),ZERO)+offset
                inc("independent_dual_columns",len(values))
                return values,rhs
            before,rhs0=columns(z0);repair=max(ZERO,-min(before));z1=z0.copy();z1[2]+=repair
            after,rhs1=columns(z1)
            need(weight["repaired_z"]==z1 and weight["repair"]==repair and min(after)>=0 and all(v>=0 for v in z1),"repaired feasible dual")
            need(all(a-b==repair for a,b in zip(after,before)) and rhs1-rhs0==7*repair,"exact repair identity")
            saved0=loadjson(data[stem+"_DUAL_COLUMNS_BEFORE.private.json.gz"],True)
            saved1=loadjson(data[stem+"_DUAL_COLUMNS_AFTER.private.json.gz"],True)
            need(saved0=={"columns":before,"rhs":rhs0} and saved1=={"columns":after,"rhs":rhs1},"all saved columns and RHS")
            cert=loadjson(data[stem+"_DUAL_CERTIFICATE.json"])
            need(cert["verified"] is True and cert["fixed_eta_gain_upper"]==rhs1 and cert["minimum_before"]==min(before) and cert["minimum_after"]==min(after) and cert["repair"]==repair,"dual summary")
            root_gain=(1-eta)/4;need(rhs1>=root_gain and point["root_hinge_gain"]==root_gain,"feasible root lower")
            structural=1-eta/4-F(1,100)-root["J"]
            expected=min(old_upper[ordinal],structural,rhs1)
            need(point["retained_upper"]==expected==rhs1 and point["retained_source"]=="exact_repaired_dual" and rhs1<0,"strictly negative retained upper")
            final[ordinal]=rhs1
            checked_points.append({"ordinal":ordinal,"eta":lpraw["point_results"][len(checked_points)]["eta"],"retained_upper":lpraw["point_results"][len(checked_points)]["retained_upper"],"exact_columns_verified":2906})

        need(len(checked_points)==4 and COUNTS["independent_dual_columns"]==11624 and COUNTS["independently_reconstructed_matrix_columns"]==5812,"complete four-point extent")
        need(max(final)==0 and final[184]==0 and all(final[i]==old_upper[i] for i in range(188)),"complete zero global bound")
        global_saved=loadjson(data["result_GLOBAL_BOUND.json"])
        need(global_saved["lower"]==global_saved["upper"]==0 and global_saved["source_capacity_zero_verified"] is True and global_saved["all_input_and_control_after_pins_passed"] is True,"global summary")
        need(len(global_saved["all_eta_bounds"])==192,"all global rows")
        for i,row in enumerate(global_saved["all_eta_bounds"]):
            need(row["ordinal"]==i and row["eta"]==summary["points"][i]["eta"] and row["retained_upper"]==final[i],"every combined bound")
        terminal=json.loads(data["receipt_H_TERMINAL_STATUS.json"])
        for _ in range(5):
            if "state" in terminal:break
            if terminal.get("structuredContent"):terminal=terminal["structuredContent"]
            else:terminal=json.loads(next(x["text"] for x in terminal["content"] if x["type"]=="text"))
        need(terminal["job_id"]==p["original_job_id"] and terminal["state"]=="succeeded" and terminal["exit_code"]==0 and terminal["terminal_publication_confirmed"] is True and terminal["output_durable"] is True and terminal["output_complete"] is True and not terminal["timed_out"],"trusted original terminal")
        after={path:pin(read(path,e)) for path,e in watched.items()}
        need(after==watched,"all sources and saved evidence unchanged")
        need(not any(x in sys.modules for x in ("numpy","scipy","torch")),"no numeric packages")
        detail=write(out/"CHECKED_FOUR_BOUNDS.json",checked_points)
        result.update(passed=True,counts=COUNTS,checked_file_count=len(watched),all_before_after_pins_passed=True,
            checked_bounds=detail,strictly_negative_new_bounds=4,inherited_negative_eta_count=187,
            inherited_exact_zero_eta_ordinal=184,complete_eta_count=192,capacity_lower="0",capacity_upper="0",
            zero_capacity_verified=True,positive_gain_witness=False,
            original_fixed_law_budgets_and_T_K_history_scope_only=True)
    except BaseException as e:
        result["error"]={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()}
    finally:
        signal.alarm(0)
        result.update(wall_seconds_before_result=time.perf_counter()-t0,CPU_seconds_before_result=time.process_time()-c0,maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        identity=write(out/"RESULT.json",result)
        print(json.dumps({"passed":result["passed"],"result":identity,"counts":result.get("counts"),"error":result.get("error")},sort_keys=True),flush=True)
    return 0 if result["passed"] else 1
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--protocol",type=pathlib.Path,required=True);ap.add_argument("--sha256",required=True)
    raise SystemExit(main(ap.parse_args()))
