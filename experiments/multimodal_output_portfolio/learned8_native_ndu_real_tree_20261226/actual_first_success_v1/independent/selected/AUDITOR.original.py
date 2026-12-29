"""Only original retained data is read; no candidate/model/native computation."""
import collections, hashlib, io, json, math, os, resource, stat, struct, sys, time, traceback, zipfile
from pathlib import Path
from fractions import Fraction
t0=time.monotonic()
root=Path("/home/qian-qi/work/ndu-learned8-native-real-tree-29c21622-20261226-v1")
p=root/"first_qualification_v1";s=p/"science";o=root/"independent_readonly_review_v3"
o.mkdir(mode=0o700,exist_ok=False)
cfg=json.loads(Path(sys.argv[1]).read_bytes());checks=[];stages=[]
report={"passed":False,"schema":"ndu.learned22.readonly-audit.v3","new_model_native_FD_VJP_calls":0,"candidate_imports":0,"target_reads":0}
def plain(v):
    if type(v) is Fraction:return {"numerator":str(v.numerator),"denominator":str(v.denominator)}
    if isinstance(v,Path):return str(v)
    if type(v) in (list,tuple):return [plain(x) for x in v]
    if type(v) is dict:return {str(k):plain(x) for k,x in v.items()}
    return v
def dig(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def put(name,v=None,raw=None):
    if raw is None:raw=(json.dumps(plain(v),sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    dest=o/name;dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    if dest.read_bytes()!=raw:raise OSError("Audit output readback")
    return {"path":str(dest),**dig(raw)}
def ck(label,ok):
    checks.append({"label":label,"passed":bool(ok)})
    if not ok:raise ValueError("AUDIT: "+label)
def tick(label):
    row={"stage":label,"wall":time.monotonic()-t0,"cpu":time.process_time()}
    stages.append(row);print(json.dumps(row),flush=True)
def token(st):return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
def read(path,cap=16<<20):
    path=Path(path)
    if any(x.is_symlink() for x in (path,*path.parents)):raise ValueError("Symlink")
    with path.open("rb") as f:
        a=os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or a.st_size>cap:raise ValueError("Regular bounded source")
        raw=f.read(cap+1);b=os.fstat(f.fileno())
    if token(a)!=token(b) or len(raw)!=a.st_size:raise ValueError("Original changed")
    return raw
def fh(path):
    path=Path(path)
    if any(x.is_symlink() for x in (path,*path.parents)):raise ValueError("Symlink")
    h=hashlib.sha256();n=0
    with path.open("rb") as f:
        a=os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1:raise ValueError("Regular original")
        while True:
            b=f.read(1<<20)
            if not b:break
            n+=len(b);h.update(b)
        b=os.fstat(f.fileno())
    if token(a)!=token(b) or n!=a.st_size:raise ValueError("Original changed")
    return {"bytes":n,"sha256":h.hexdigest()}
def original(name,science=True):
    base,mf=(s,sm) if science else (p,om)
    raw=read(base/name);put("originals/"+("science/" if science else "")+name,raw=raw)
    ck("Original "+name,dig(raw)==mf["files"][name]);return json.loads(raw)
def archive(path,base,mf,pin):
    whole=fh(path);wanted=dict(mf["files"]);wanted["FILE_MANIFEST.json"]=fh(base/"FILE_MANIFEST.json");rows=[]
    with zipfile.ZipFile(path) as z:
        names=z.namelist();ck("ZIP membership "+path.name,len(names)==len(set(names)) and set(names)==set(wanted))
        for info in z.infolist():
            h=hashlib.sha256();n=0
            with z.open(info) as f:
                while True:
                    b=f.read(1<<20)
                    if not b:break
                    h.update(b);n+=len(b)
            obs={"bytes":n,"sha256":h.hexdigest()}
            rows.append({"name":info.filename,**obs,"crc32":"%08x"%info.CRC,"EOF":True})
            ck("ZIP "+path.name+":"+info.filename,obs==wanted[info.filename] and n==info.file_size and not info.is_dir())
    put("ZIP_"+base.name+".json",{"path":path,"identity":whole,"members":rows})
    ck("ZIP whole "+path.name,whole==pin)
    return {"path":str(path),**whole,"members":len(rows),"SHA_CRC_EOF":True}
def word(x):return struct.pack(">d",float(x)).hex()
def fq(x):return Fraction(int(x["numerator"]),int(x["denominator"]))
def fromword(x):return Fraction.from_float(struct.unpack(">d",bytes.fromhex(x))[0])
def stats_descriptor(v):
    row={"arrays":0,"bytes_values":0,"fractions":0,"maximum_integer_bits":0,"classes":{}};todo=[v]
    while todo:
        x=todo.pop()
        if x is None or type(x) in (bool,str):continue
        if type(x) is int:
            bits=abs(x).bit_length()
            if bits>4096:raise ValueError("Integer bound")
            row["maximum_integer_bits"]=max(row["maximum_integer_bits"],bits)
        elif type(x) is list:todo.extend(x)
        elif type(x) is dict:
            if set(x)==frac.FIELDS:
                q=frac.decode(x);row["fractions"]+=1
                row["maximum_integer_bits"]=max(row["maximum_integer_bits"],abs(q.numerator).bit_length(),q.denominator.bit_length());continue
            if "class" in x:
                c=x["class"]
                if c not in registry or [k for k,_ in x["fields"]]!=registry[c]:raise ValueError("Registry class/fields")
                row["classes"][c]=row["classes"].get(c,0)+1
            row["arrays"]+=int("array" in x);row["bytes_values"]+=int(set(x)=={"python_bytes","length"});todo.extend(x.values())
        else:raise ValueError("Descriptor domain")
    return row
def inert(cap):
    memo={}
    def rec(x):
        if x is None or type(x) in (bool,int,str):return x
        if type(x) is list:return [rec(v) for v in x]
        if set(x)=={"object_ref"}:return memo[x["object_ref"]]
        if set(x)==frac.FIELDS:return frac.decode(x)
        if set(x)=={"python_float_hex","ieee754_le_hex"}:return struct.unpack("<d",bytes.fromhex(x["ieee754_le_hex"]))[0]
        if set(x)=={"numpy_scalar_dtype","raw_hex"}:return np.frombuffer(bytes.fromhex(x["raw_hex"]),dtype=x["numpy_scalar_dtype"])[0].item()
        if set(x)=={"python_bytes","length"}:return cap["byte_values"][x["python_bytes"]]
        if set(x)=={"module","source_file","sha256"}:return dict(x)
        i=x["object_id"]
        if "array" in x:
            memo[i]=np.load(io.BytesIO(cap["array_bytes"][x["array"]["content"]]),allow_pickle=False);memo[i].setflags(write=False)
        elif "dict_items" in x:
            memo[i]=d={}
            for k,v in x["dict_items"]:
                key=rec(k)
                value=rec(v)
                d[key]=value
        elif "class" in x:
            memo[i]=d={"__saved_class__":x["class"]}
            for k,v in x["fields"]:d[k]=rec(v)
        elif "tuple" in x:memo[i]=tuple(rec(v) for v in x["tuple"])
        elif "list" in x:memo[i]=[rec(v) for v in x["list"]]
        else:raise ValueError("No executable construction")
        return memo[i]
    return rec(cap["value"])

def exact_dot(a,b):
    total=0;power=0
    for x,y in zip(a.flat,b.flat):
        nx,dx=float(x).as_integer_ratio();ny,dy=float(y).as_integer_ratio();n=nx*ny
        if not n:continue
        e=2-dx.bit_length()-dy.bit_length()
        if not total:total,power=n,e
        elif e<power:total=(total<<(power-e))+n;power=e
        else:total+=n<<(e-power)
    return Fraction(total<<max(power,0),1<<max(-power,0))
def array_stats(a,d,name,wanted):
    ck("Finite F64 gradient "+name,a.dtype.str==d.dtype.str=="<f8" and a.shape==d.shape and np.isfinite(a).all() and np.isfinite(d).all())
    ss=exact_dot(a,a);dot=exact_dot(a,d);lo=hi=math.sqrt(float(ss))
    while Fraction.from_float(lo)**2>ss:lo=math.nextafter(lo,-math.inf)
    while Fraction.from_float(hi)**2<ss:hi=math.nextafter(hi,math.inf)
    rd=float(np.sum(a*d));ck("Saved dot "+name,word(rd)==word(wanted))
    return {"block":name,"shape":list(a.shape),"dtype":a.dtype.str,"words":int(a.size),
        "c_order_sha256":hashlib.sha256(a.tobytes()).hexdigest(),"direction_c_order_sha256":hashlib.sha256(d.tobytes()).hexdigest(),
        "max_abs":float(np.max(np.abs(a))),"max_abs_exact":Fraction.from_float(float(np.max(np.abs(a)))),
        "positive":int(np.count_nonzero(a>0)),"negative":int(np.count_nonzero(a<0)),"nonzero":int(np.count_nonzero(a)),
        "zero":int(np.count_nonzero(a==0)),"negative_zero":int(np.count_nonzero((a==0)&np.signbit(a))),
        "sum_squares_exact":ss,"l2_lower":lo,"l2_upper":hi,"exact_dot":dot,"exact_dot_rounded_f64":float(dot),
        "original_numpy_dot":wanted,"independent_same_reduction":rd,"exact_dot_minus_saved_dot":dot-Fraction.from_float(wanted)}
def gradient_stats(sel,k):
    g,u,rev=sel[("tree_pullback","nonzero_base")]["value"]
    flat={n:g[n] for n in ("body","adapter","driver_raw","actor_w","actor_b")};flat.update(g["input_weights"])
    for i in range(4):flat["head_w"+str(i)]=g["head_weights"][i];flat["head_b"+str(i)]=g["head_biases"][i]
    flat.update(("initial_"+n,v) for n,v in g["initial_weights"].items())
    flat.update(("readout_"+n,v) for n,v in g["readout_weights"].items())
    f=sel[("flatten_twenty_two_block_gradient","nonzero_base")]["value"]
    d=sel[("fixed_joint_direction","zero_mix_compatibility")]["value"]
    ck("22 actual parameter block coverage",len(flat)==22 and set(flat)==set(f)==set(d["parameters"]))
    rows=[]
    for n in d["blocks"]:
        a,b=flat[n],f[n]
        ck("Pullback/flattened words "+n,a.dtype==b.dtype and a.shape==b.shape and a.tobytes()==b.tobytes())
        rows.append(array_stats(a,d["parameters"][n],n,k["direction_pairing"]["parameter_contributions"][n]))
    emb=array_stats(u["embedding"],d["embedding"],"embedding",k["direction_pairing"]["embedding_contribution"])
    ck("829263 actual gradient words",sum(x["words"] for x in rows)==829263)
    ck("20 edges one root one input reverse",rev["complete_edge_reverse_sweeps"]==20 and rev["initial_reverse_sweeps"]==rev["input_bridge_reverse_sweeps"]==1)
    v={"capture":{n:v for n,v in sel[("tree_pullback","nonzero_base")].items() if n!="value"},
        "direction_capture":sel[("fixed_joint_direction","zero_mix_compatibility")]["capture"],
        "blocks":rows,"embedding":emb,"reverse":rev,"missing_bar_shape":list(u["missing"].shape),
        "missing_bar_nonzero":int(np.count_nonzero(u["missing"])),"new_derivative_calls":0,
        "L2_bracket_checked_by_exact_squared_endpoints":True,"joint_FD_is_not_independent_new_block_acceptance":True}
    put("GRADIENT_22_BLOCK_STATISTICS.json",v)
    return {"blocks":22,"words":829263,"tree_pullback_capture":v["capture"]["capture"]}
def saved_words(sel,k):
    old=sel[("restore_saved_baseline","original428_and_compact_N2")]["value"]
    z=sel[("tree_forward","zero_mix_compatibility")]["value"]
    base=sel[("tree_forward","nonzero_base")]["value"];st=sel[("tree_forward","same_owner_static")]["value"]
    rows=[];states=("boundary","active","age","escape")
    def eq(a,b,label,scope):
        ck("Exact words "+scope+":"+label,a.dtype==b.dtype and a.shape==b.shape and a.tobytes()==b.tobytes())
        rows.append({"scope":scope,"label":label,"shape":list(a.shape),"dtype":a.dtype.str,
                     "words":int(a.size),"sha256":hashlib.sha256(a.tobytes()).hexdigest()})
    eq(z["input_tape"]["output"],old["input"],"input5","old_zero")
    ck("Original21 paths",len(z["nodes"])==21 and set(z["nodes"])==set(old["nodes"]))
    for path in sorted(z["nodes"],key=lambda x:(len(x),x)):
        a,b=z["nodes"][path],old["nodes"][path]
        for n in states:eq(a["state"][n],b["state"][n],repr(path)+":"+n,"old_zero")
        eq(a["readout_tape"]["output"],b["features"],repr(path)+":features","old_zero")
        for n in ("actor_features","actor_logits","soft_policy","policy","log_policy","log_reach"):eq(a[n],b[n],repr(path)+":"+n,"old_zero")
        for label,key in (("head_raws","raws"),("head_outputs","outputs")):
            for m,(x,y) in enumerate(zip(a["head_tape"][key],b[label])):eq(x,y,repr(path)+":"+label+str(m),"old_zero")
        for action in a["signals"]:
            for n in ("raw","probability_plus"):eq(a["signals"][action][n],b["signals"][action][n],repr(path)+":signal"+str(action)+":"+n,"old_zero")
    n=len(rows);ck("All original word comparisons",n==len(k["zero_endpoint"]["comparisons"]))
    ck("Same base/static owner",base["owner"]["identity"]==st["owner"]["identity"]==k["scope"]["expanded_owner"] and base["identity"]==k["scope"]["base_tree"])
    a,b=base["nodes"][()],st["nodes"][()]
    eq(base["input_tape"]["output"],st["input_tape"]["output"],"input5","same_static")
    for name in states:eq(a["state"][name],b["state"][name],name,"same_static")
    eq(a["readout_tape"]["output"],b["readout_tape"]["output"],"readout16","same_static")
    for key in ("raws","outputs"):
        for m,(x,y) in enumerate(zip(a["head_tape"][key],b["head_tape"][key])):eq(x,y,key+str(m),"same_static")
    ck("Forced static emit",st["static"] and len(st["nodes"])==1 and np.all(b["policy"][:,0]==1) and np.all(b["policy"][:,1:]==0) and np.all(b["actor_logits"]==0) and not b["signals"] and not b["segments"])
    _,u,_=sel[("tree_pullback","nonzero_base")]["value"]
    first=sel[("walsh_initial_pullback","nonzero_base")]["value"];bridge=sel[("input_pullback","nonzero_base")]["value"]
    for name in ("embedding","missing"):eq(u[name],bridge[name]+first[name],name,"single_root_merge")
    put("SAVED_OLD_STATIC_ROOT_WORDS.json",{"comparisons":rows,"new_forward_or_reverse":0})
    return {"old_zero":n,"static":14,"root_merge":2}

def native_exact(k):
    ref=k["exact_reference"];rows=[];inputs={};maximum=Fraction(0)
    def cmp(kind,label,item,value,law):
        nonlocal maximum
        actual=fromword(item["actual_f64_be"]);err=abs(actual-value);tol=Fraction.from_float(2e-12)
        ck("Native exact "+kind+":"+label+":"+str(len(rows)),word(item["actual"])==item["actual_f64_be"] and fq(item["expected"])==value and fq(item["absolute_error_exact"])==err and fq(item["tolerance_exact"])==tol and item["passed"] and err<=tol)
        maximum=max(maximum,err)
        rows.append({"kind":kind,"field":label,"law_digest":law,"actual_f64_be":item["actual_f64_be"],"expected_exact":value,"absolute_error_exact":err,"tolerance_exact":tol})
    for r in ref["primal"]:
        w0,w1,x0,x1,y0,y1=map(fromword,r["input_words"]);W=w0+w1;p0,p1=w0/W,w1/W;mx=p0*x0+p1*x1;my=p0*y0+p1*y1
        C=p0*(x0-mx)**2+p1*(x1-mx)**2;B=p0*(x0-mx)*(y0-my)+p1*(x1-mx)*(y1-my)
        ck("Positive saved law",w0>0 and w1>0 and C>0);inputs[r["law_digest"]]=r["input_words"]
        vals=dict(normalized_weight_minus=p0,normalized_weight_plus=p1,mean_increment=mx,mean_utility=my,covariance=C,cross_moment=B,z=B/C)
        for n,v in vals.items():cmp("primal",n,r["checks"][n],v,r["law_digest"])
    for r in ref["reverse"]:
        w0,w1,x0,x1,y0,y1=map(fromword,inputs[r["law_digest"]]);a,b=fq(r["mean_seed"]),fq(r["z_seed"]);W=w0+w1;dx=x1-x0;dy=y1-y0;nu=(w0*y0+w1*y1)/W
        vals=dict(weight_minus=a*(y0-nu)/W,weight_plus=a*(y1-nu)/W,increment_minus=b*dy/dx**2,increment_plus=-b*dy/dx**2,utility_minus=a*w0/W-b/dx,utility_plus=a*w1/W+b/dx,duration_seconds=Fraction(0))
        for n,v in vals.items():cmp("reverse",n,r["checks"][n],v,r["law_digest"])
    ck("280 saved native Fraction comparisons",len(rows)==ref["comparisons"]==280 and float(maximum)==ref["maximum_absolute_error"])
    put("NATIVE_280_EXACT_RECOMPUTATION.json",{"rows":rows,"maximum_absolute_error_exact":maximum,"no_native_execution":True})
    return {"comparisons":len(rows),"maximum_absolute_error":float(maximum)}
def native_bind(rows,k):
    requests={};returns={}
    for r in rows:
        if r.get("operation")!="native_numeric":continue
        b=bytes.fromhex(r["raw_hex"]);x=b[:-1].decode("ascii").split("\t");i=r["sequence"]
        ck("Native line",b.endswith(b"\n") and len(b)<=2048 and b"\r" not in b)
        if r["phase"]=="request":
            ck("Unique raw request",i not in requests and x[:2]==[r["command"],str(i)] and hashlib.sha256(b[:-1]).hexdigest()==r["request_sha256"]);requests[i]=(r,x)
        else:
            ck("Unique raw return",i not in returns and hashlib.sha256(b).hexdigest()==r["return_sha256"]);returns[i]=(r,x)
    ck("122 original native commands",set(requests)==set(returns)==set(range(1,123)))
    prim=collections.defaultdict(list);rev=[];freq=collections.Counter()
    pn=("mean_increment","mean_utility","covariance","cross_moment","z","normalized_weight_minus","normalized_weight_plus","maximum_weight","scaled_total_weight","normalization_residual","condition_estimate","increment_eigenvalue_lower_estimate","maximum_relative_residual")
    vn=("weight_minus","increment_minus","utility_minus","weight_plus","increment_plus","utility_plus","duration_seconds","maximum_relative_linear_residual")
    for i in sorted(requests):
        q,qr=requests[i];r,rr=returns[i];op=q["command"];freq[op]+=1
        ck("Native protocol "+str(i),rr[:4]==["OK",str(i),op,q["request_sha256"]] and rr[-1]=="DENY_ALL")
        if op=="LINEARIZE":
            ck("Linearize fields",len(qr)==9 and len(rr)==22)
            prim[rr[5]].append({"input_words":qr[3:],"words":dict(zip(pn,rr[8:-1])),"sequence":i})
        elif op=="VJP":
            ck("VJP fields",len(qr)==6 and len(rr)==17)
            rev.append({"law":rr[5],"estimate":rr[6],"seeds":qr[4:],"words":dict(zip(vn,rr[8:-1])),"sequence":i})
    ck("Native command counts",dict(freq)=={"HELLO":1,"LINEARIZE":100,"VJP":20,"QUIT":1})
    ties=[]
    for r in k["exact_reference"]["primal"]:
        match=[p for p in prim[r["law_digest"]] if p["input_words"]==r["input_words"]]
        for n,item in r["checks"].items():
            seq=[p["sequence"] for p in match if p["words"][n]==item["actual_f64_be"]]
            ck("Reference/raw primal word",bool(seq));ties.append({"kind":"primal","field":n,"sequences":seq,"word":item["actual_f64_be"]})
    for r in k["exact_reference"]["reverse"]:
        match=[p for p in rev if p["law"]==r["law_digest"] and p["estimate"]==r["estimate_digest"] and p["seeds"]==[word(fq(r[n])) for n in ("mean_seed","z_seed")]]
        ck("Unique native reverse reference",len(match)==1)
        for n,item in r["checks"].items():
            ck("Reference/raw reverse word",match[0]["words"][n]==item["actual_f64_be"])
            ties.append({"kind":"reverse","field":n,"sequences":[match[0]["sequence"]],"word":item["actual_f64_be"]})
    put("NATIVE_RAW_BINDINGS.json",{"commands":dict(freq),"word_bindings":ties,"new_native_calls":0})
    return {"commands":dict(freq),"word_bindings":len(ties)}

try:
    put("CONFIG.original.json",cfg);put("AUDITOR.original.py",raw=read(__file__))
    status=json.loads(cfg["normal_status_raw"]);logs=json.loads(cfg["normal_logs_raw"])
    put("originals/NORMAL_STATUS.original.json",raw=cfg["normal_status_raw"].encode())
    put("originals/NORMAL_LOGS.original.json",raw=cfg["normal_logs_raw"].encode())
    ck("Normal complete successful original",status["job_id"]==logs["job_id"]=="1a2b52a5da8-d253-37ab7" and status["state"]=="succeeded" and status["exit_code"]==0 and status["output_complete"] and status["output_durable"] and not status["timed_out"] and not status["automatic_retry"])
    for name,n in (("stdout",734),("stderr",0)):
        x=logs[name];b=bytes.fromhex(x["bytes_hex"]);put("originals/normal_"+name+".original",raw=b)
        ck("Normal full "+name,x["offset"]==0 and x["eof"] and x["next_offset"]==x["size"]==len(b)==n and status["log_bytes"][name]=={"seen":n,"stored":n} and status["log_synced"][name] and not status["log_truncated"][name] and status["log_errors"][name] is None)
    stdout=json.loads(bytes.fromhex(logs["stdout"]["bytes_hex"]))
    for path,pin in cfg["pins"].items():
        raw=read(root/path);ck("Pinned input "+path,dig(raw)==pin);put("pinned/"+path,raw=raw)
    sm=json.loads(read(s/"FILE_MANIFEST.json"));om=json.loads(read(p/"FILE_MANIFEST.json"))
    ck("Manifests no inventory errors",sm["inventory_errors"]==om["inventory_errors"]==[])
    identities=[]
    for name,pin in om["files"].items():
        actual=fh(p/name);identities.append({"name":name,"actual":actual,"expected":pin});ck("Full original "+name,actual==pin)
    ck("Exact original inventory",{str(q.relative_to(p)) for q in p.rglob("*") if q.is_file()}==set(om["files"])|{"FILE_MANIFEST.json"})
    for name,pin in sm["files"].items():ck("Science/outer consistency "+name,om["files"]["science/"+name]==pin)
    put("ALL_ORIGINAL_FILE_IDENTITIES.json",identities)
    report["archives"]=[archive(p/"science.original.zip",s,sm,cfg["science_archive"]),archive(root/"first_qualification_v1.original.zip",p,om,cfg["outer_archive"])]
    tick("Originals and both complete ZIPs verified")
    result=original("RESULT.json");kernel=result["kernel"];process=original("PROCESS.json");actual=original("ACTUAL_COUNTS.json")
    final=original("FINAL_CALL_INDEX.original.json");typed=original("TYPED_READBACK.original.json")
    koriginal=original("KERNEL_RESULT.original.json");timing=original("RETENTION_TIMING.json")
    close=original("records/GROUP_CLOSE.json");after=original("SOURCE_AFTER.json");original("ENVIRONMENT_AFTER.json")
    outer=original("OUTER_RESULT.json",False);original("CHILD_PROCESS.original.json",False)
    ck("Producer result/process complete success",result["passed"] and process["status"]=="PASSED" and process["science_returned_passed"] and process["complete_qualification_verified"] and process["error"] is None and process["finalization_errors"]==[] and process["setup"]["all_typed_readback"] and outer["error"] is None and outer["finalization_errors"]==[] and outer["passed_before_archive"])
    ck("Complete kernel original",kernel==koriginal)
    ck("Pinned root result bytes",fh(s/"RESULT.json")=={"bytes":492404,"sha256":"d1378c718ea1d24906cce28ed1cb593a16d056751a69d464e0ab34f6f3855d16"})
    pub=json.loads(read(root/"ROOT_ACTUAL_PUBLICATION.json"));source=[]
    for kind,folder in (("science","source"),("executor","executor")):
        for name,pin in pub[kind]["files"].items():
            a=fh(root/folder/name);b=fh(p/folder/name)
            source.append({"section":kind,"name":name,"source":a,"retained_copy":b,"expected":pin});ck("Published source "+folder+"/"+name,a==b==pin)
    ck("Actual commit",pub["commit"]==result["published_commit"]=="03253e0cebc3ce2bc28dc5c6e1d28ad0b205c8b3")
    sf=json.loads(read(root/"source/SOURCE_MANIFEST.json"))
    ck("Complete source after",after["files"]==sf["files"])
    put("SOURCE_IDENTITY_REVIEW.json",{"members":source,"candidate_imports":0})
    rd=o/"reader_source";rd.mkdir()
    for name in ("n4_return_reader.py","n4_return_pack.py","n4_fraction.py"):
        raw=read(root/"source/group"/name);ck("Read-only reader "+name,dig(raw)==sf["files"]["group/"+name]);put("reader_source/"+name,raw=raw)
    sys.path.insert(0,str(rd))
    import numpy as np
    import n4_return_reader as reader
    import n4_return_pack as pack
    import n4_fraction as frac
    registry=json.loads(read(root/"source/TYPED_REGISTRY.json"))["classes"]
    index=reader._index(s/"records")
    ck("Complete journal and original ACK frontier",index["bytes"]==525114895 and index["sha256"]=="b3b722812805ca7cb316b3b439656499dda72826c9b25076c9a8664634ffd1f6" and index["frame_count"]==6602 and len(index["captures"])==4680 and len(index["events"])==1922)
    counts=actual["counts"]
    ck("Actual recorded durable counters",counts==result["actual_counts"]==process["actual_counts"] and counts["actual_returned_calls"]==counts["recorded_return_calls"]==counts["durable_return_calls"]==2985 and not counts["open_call_ids"] and not counts["pending_return_ids"] and not counts["actual_returned_without_complete_capture_ids"] and not counts["logging_errors"])
    ids=set(final["actual_returned_ids"])
    ck("All actual IDs recorded and durable",ids==set(final["recorded_ids"])==set(final["durable_ids"])=={int(k) for k in final["calls"]} and len(ids)==2985)
    calls={v["capture"]:(int(k),v) for k,v in final["calls"].items()};expected={r["name"]:r for r in typed["capture_rows"]}
    ck("4680 exact original typed names",set(expected)==set(index["captures"]))
    selected={};rows=[];native_rows=[];requests={};classes=collections.Counter();roles=collections.Counter();final_equal=False
    selectops={"restore_saved_baseline","tree_forward","tree_pullback","fixed_joint_direction","flatten_twenty_two_block_gradient","input_pullback","walsh_initial_pullback"}
    selectcases={"original428_and_compact_N2","zero_mix_compatibility","nonzero_base","same_owner_static"}
    rr=pack.RecordReader(index["path"])
    try:
        for name in sorted(index["captures"]):
            cap=reader._expand_capture(index["captures"][name],index,rr);m=cap["manifest"];meta=m["computation_returned"]
            ds=stats_descriptor(cap["value"])
            row={"name":name,"frame_sequence":m["frame_sequence"],"frame_sha256":m["frame"]["sha256"],"graph":m["graph"],"array_bytes":sum(map(len,cap["array_bytes"].values())),"immutable_bytes":sum(map(len,cap["byte_values"].values())),"statistics":ds}
            ck("Typed original "+name,row==expected[name]);rows.append(row);classes.update(ds["classes"])
            if name in calls:
                cid,c=calls[name]
                ck("Complete call index "+name,meta["id"]==cid and all(meta[k]==c[k] for k in ("operation","phase","case","parent")) and meta["role"]=="actual_return_before_any_assert" and m["frame_sequence"]==c["frame_sequence"] and c["recorded"] and c["durable"])
                roles[meta["phase"]+":"+meta["operation"]]+=1
                if meta["operation"] in selectops and meta["case"] in selectcases:
                    key=(meta["operation"],meta["case"]);ck("Unique selected saved return "+str(key),key not in selected)
                    selected[key]={"value":inert(cap),"capture":name,"manifest":m,"array_contents":{k:dig(v) for k,v in cap["array_bytes"].items()}}
            elif meta and meta.get("role")=="before_actual_call":
                ck("Unique saved call request",meta["id"] not in requests)
                requests[meta["id"]]={"sequence":m["frame_sequence"],"parent":meta["parent"],"operation":meta["operation"]}
            if name.endswith("_native_numeric_original"):native_rows.append(inert(cap))
            if name.endswith("_complete_result_return_before_assert"):
                ck("Unique final kernel snapshot",not final_equal);final_equal=plain(inert(cap))==koriginal;ck("Final typed kernel words",final_equal)
        events=[]
        for locator in index["events"]:
            e=pack.parse_json(rr.raw(locator,locator["sha256"]));events.append({"frame":locator["frame"],"event":e})
            if e["tag"]=="call_intent":
                m=e["data"];ck("Unique pure tick intent",m["operation"]=="q_step" and m["id"] not in requests and m["request"] is None and not m["durable_before_call_required"])
                requests[m["id"]]={"offset":locator["frame"]["offset"],"parent":m["parent"],"operation":m["operation"]}
    finally:rr.close()
    ck("All original typed class/count details",len(rows)==typed["captures_read"]==4680 and dict(classes)==typed["class_snapshots"] and final_equal and max(r["statistics"]["maximum_integer_bits"] for r in rows)==typed["maximum_integer_bits"])
    ck("All roles bound",dict(roles)==counts["recorded_by_role"]==counts["retained_by_role"])
    ck("Every actual return has prior saved request",set(requests)==ids)
    for cid in sorted(ids):
        c=final["calls"][str(cid)];req=requests[cid];ret=index["captures"][c["capture"]]
        before=req["offset"]<ret["frame"]["offset"] if "offset" in req else req["sequence"]<ret["frame_sequence"]
        ck("Call request interval "+str(cid),before and req["parent"]==c["parent"] and req["operation"]==c["operation"])
        if c["parent"] is not None:ck("Nested saved interval "+str(cid),c["parent"]<cid and ret["frame_sequence"]<final["calls"][str(c["parent"])]["frame_sequence"])
    put("ALL_TYPED_CAPTURE_REVIEW.json",{"rows":rows,"classes":dict(classes),"calls":len(ids),"single_index_scan":True,"journal":{"bytes":index["bytes"],"sha256":index["sha256"]}})
    put("EVENT_SEQUENCE_REVIEW.json",events)
    put("SELECTED_CAPTURE_IDENTITIES.json",{a+"::"+b:{k:v for k,v in x.items() if k!="value"} for (a,b),x in selected.items()})
    tick("4680 typed captures and 6602 frames read")

    report["native_exact"]=native_exact(kernel)
    report["native_originals"]=native_bind(native_rows,kernel)
    report["saved_words"]=saved_words(selected,kernel)
    report["gradient_statistics"]=gradient_stats(selected,kernel)
    fds=[]
    for row in kernel["full_NDU_fd"]:
        central=(row["plus"]-row["minus"])/(2*row["h"]);error=abs(central-row["analytic"])
        bound=1e-8+2e-5*max(abs(central),abs(row["analytic"]))
        ck("Independent saved scalar FD",central==row["central"] and error==row["absolute_error"] and bound==row["bound"] and row["passed"] and error<=bound)
        fds.append({"original":row,"independent_central":central,"independent_error":error,"independent_bound":bound})
    put("SAVED_FD_RECOMPUTATION.json",{"FD":fds,"one_joint_tangent_two_steps":True,"new_FD_calls":0,
        "all_new_blocks_independently_certified":False})
    for role,c in counts["calls"].items():
        ck("Actual per-role counts "+role,c["requested"]==c["attempted"]==c["returned"]==roles[role] and c["failed"]==c["refused_before_call"]==0)
    report.update(passed=True,captures=4680,events=1922,frames=6602,actual_returned_recorded_durable=2985,
        source_files=len(source),source_commit=pub["commit"],qualification_scope=kernel["remaining_scope"],
        isolated_new_readout_block_qualification=False,maximum_FD_absolute_error=max(x["independent_error"] for x in fds),
        work_seconds=process["work_wall_seconds"],wall_before_archive=process["wall_before_archive"],
        total_outer_seconds=stdout["total_wall_seconds"],user_cpu=process["user_cpu_seconds"],
        system_cpu=process["system_cpu_seconds"],max_rss_kib=process["max_rss_kib"],
        original_limits=cfg["limits"],retention_timing=timing)
    tick("Exact words, scalar references and 22 gradient blocks finished")
except BaseException as e:
    report.update(passed=False,error={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()})
finally:
    report["audit_wall_seconds"]=time.monotonic()-t0
    report["audit_user_cpu_seconds"]=resource.getrusage(resource.RUSAGE_SELF).ru_utime
    report["audit_system_cpu_seconds"]=resource.getrusage(resource.RUSAGE_SELF).ru_stime
    report["audit_max_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    report["checks"]=len(checks);report["failed_checks"]=[x for x in checks if not x["passed"]]
    put("CHECKS.json",checks);put("STAGES.json",stages);put("RESULT.json",report)
    mf={str(q.relative_to(o)):fh(q) for q in sorted(o.rglob("*")) if q.is_file()}
    put("FILE_MANIFEST.json",{"files":mf,"original_producer_modified":False})
    zpath=root/"independent_readonly_review_v3.zip"
    with zipfile.ZipFile(zpath,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for q in sorted(o.rglob("*")):
            if q.is_file():z.write(q,str(q.relative_to(o)))
    with zipfile.ZipFile(zpath) as z:
        if z.testzip() is not None:raise OSError("Audit bundle CRC mismatch")
    print(json.dumps({"passed":report["passed"],"result":{"path":str(o/"RESULT.json"),**fh(o/"RESULT.json")},
        "bundle":{"path":str(zpath),**fh(zpath)},"new_scientific_calls":0}),flush=True)
if not report["passed"]:sys.exit(1)
