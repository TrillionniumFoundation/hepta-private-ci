"""Only original retained data is read; no candidate/model/native computation."""
import collections, hashlib, io, json, math, os, resource, stat, struct, sys, time, traceback, zipfile
from pathlib import Path
from fractions import Fraction
t0=time.monotonic()
root=Path("/home/qian-qi/work/ndu-isolated-readout-native-29c21622-20261226-v1")
p=root/"first_qualification_v1";s=p/"science";o=root/"independent_readonly_review_v1"
o.mkdir(mode=0o700,exist_ok=False)
cfg=json.loads(Path(sys.argv[1]).read_bytes());checks=[];stages=[]
report={"passed":False,"schema":"ndu.isolated-readout.readonly-audit.v1","new_model_native_FD_VJP_calls":0,"candidate_imports":0,"target_reads":0}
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
def flat_owner(owner):
    out={n:owner[n] for n in ("body","adapter","driver_raw","actor_w","actor_b")}
    out.update((n,owner["input_weights"][n]) for n in ("stem_w","stem_b","fusion_w","fusion_b"))
    for i in range(4):out["head_w"+str(i)]=owner["head_owner"]["weights"][i];out["head_b"+str(i)]=owner["head_owner"]["biases"][i]
    out.update(("initial_"+n,owner["initial_weights"][n]) for n in ("gain","bias","mix"))
    if "readout_weights" in owner:out.update(("readout_"+n,owner["readout_weights"][n]) for n in ("potentials","mix"))
    return out

def gradient_stats(sel,k):
    g,u,rev=sel[("tree_pullback","fresh_base")]["value"]
    flat={n:g[n] for n in ("body","adapter","driver_raw","actor_w","actor_b")};flat.update(g["input_weights"])
    for i in range(4):flat["head_w"+str(i)]=g["head_weights"][i];flat["head_b"+str(i)]=g["head_biases"][i]
    flat.update(("initial_"+n,v) for n,v in g["initial_weights"].items());flat.update(("readout_"+n,v) for n,v in g["readout_weights"].items())
    f=sel[("flatten_twenty_two_block_gradient","fresh_base")]["value"]
    directions=sel[("isolated_readout_directions","fresh_base")]["value"]
    ck("22 saved gradient blocks",len(flat)==22 and set(flat)==set(f)==set(k["scope"]["parameter_names"]))
    rows=[]
    for name in k["scope"]["parameter_names"]:
        a,b=flat[name],f[name]
        ck("Gradient flatten exact "+name,a.dtype.str==b.dtype.str=="<f8" and a.shape==b.shape and a.tobytes()==b.tobytes() and np.isfinite(a).all())
        ss=exact_dot(a,a);lo=hi=math.sqrt(float(ss))
        while Fraction.from_float(lo)**2>ss:lo=math.nextafter(lo,-math.inf)
        while Fraction.from_float(hi)**2<ss:hi=math.nextafter(hi,math.inf)
        row={"block":name,"shape":list(a.shape),"words":int(a.size),"sha256":hashlib.sha256(a.tobytes()).hexdigest(),"max_abs":float(np.max(np.abs(a))),"nonzero":int(np.count_nonzero(a)),"sum_squares_exact":ss,"l2_lower":lo,"l2_upper":hi}
        if name in directions:
            d=directions[name];expected=k["isolated_directions"][name]
            norm=math.sqrt(math.fsum(float(x)*float(x) for x in a.ravel()))
            product=math.fsum(float(x)*float(y) for x,y in zip(a.ravel(),d["direction"].ravel()))
            ck("Original normalized direction "+name,norm==d["gradient_norm_f64"]==expected["gradient_norm_f64"] and norm>=1e-10 and d["direction"].shape==a.shape and np.isfinite(d["direction"]).all() and d["direction"].tobytes()==(a/norm).tobytes())
            ck("Original positive analytic pairing "+name,product==d["analytic"]==expected["analytic"] and product>0 and d["nonzero_coordinates"]==row["nonzero"] and d["qualification_only_not_training"])
            ck("JSON projection same direction words "+name,np.array(expected["direction"],dtype="<f8").shape==a.shape and np.array(expected["direction"],dtype="<f8").tobytes()==d["direction"].tobytes())
            row.update(direction_sha256=hashlib.sha256(d["direction"].tobytes()).hexdigest(),analytic=product,exact_dot=exact_dot(a,d["direction"]),norm_f64=norm)
        rows.append(row)
    ck("All829263gradientwords",sum(x["words"] for x in rows)==829263)
    ck("Full reverse counts",rev==k["scope"]["physical_reverse_counts"] and rev["complete_edge_reverse_sweeps"]==20 and rev["initial_reverse_sweeps"]==rev["input_bridge_reverse_sweeps"]==1 and rev["legacy_initial_reverse_sweeps"]==0)
    first=sel[("walsh_initial_pullback","fresh_base")]["value"];bridge=sel[("input_pullback","fresh_base")]["value"]
    for name in ("embedding","missing"):
        combined=bridge[name]+first[name]
        ck("Direct plus encoded merge once "+name,u[name].dtype==combined.dtype and u[name].shape==combined.shape and u[name].tobytes()==combined.tobytes())
    result={"tree_pullback_capture":sel[("tree_pullback","fresh_base")]["capture"],"direction_capture":sel[("isolated_readout_directions","fresh_base")]["capture"],"blocks":rows,"reverse":rev,"new_VJP_or_direction_calls":0,"scope":"Saved full gradient statistics and exact normalization/pairing arithmetic; two directions, not a full coordinate basis"}
    put("SAVED_GRADIENT_AND_DIRECTIONS.json",result)
    return {"blocks":22,"words":829263,"direct_encoded_merges":2,"isolated_directions":2,"tree_pullback_capture":result["tree_pullback_capture"]}

def saved_words(sel,k):
    base=sel[("tree_forward","fresh_base")]["value"]
    basep=flat_owner(base["owner"]);dirs=sel[("isolated_readout_directions","fresh_base")]["value"]
    ck("Fresh base tree identity",base["identity"]==k["scope"]["base_tree"] and base["owner"]["identity"]==k["scope"]["expanded_owner"] and len(base["nodes"])==21 and not base["static"])
    rows=[];identities=[];ordinal=0
    def eq(a,b,label,case):
        ok=a.dtype==b.dtype and a.shape==b.shape and a.tobytes()==b.tobytes()
        ck("Frozen words "+case+":"+label,ok)
        return {"label":label,"words":int(a.size),"word_equal":ok}
    for name in ("readout_mix","readout_potentials"):
        for h in (.0625,.03125):
            for sign in (1,-1):
                case=name+("_h" if h==.0625 else "_half")+("_plus" if sign==1 else "_minus")
                entry=sel[("tree_forward",case)];tree=entry["value"];owner=flat_owner(tree["owner"]);checks=[]
                ck("Fresh trial identity "+case,tree["identity"]!=base["identity"] and tree["identity"] not in [x["tree_identity"] for x in identities] and not tree["static"] and set(tree["nodes"])==set(base["nodes"]))
                for block in k["scope"]["parameter_names"]:
                    if block!=name:checks.append(eq(basep[block],owner[block],"fixed_owner/"+block,case))
                shifted=basep[name]+(sign*h)*dirs[name]["direction"]
                eq(shifted,owner[name],"selected_block_shift",case)
                for field,actual in (("embedding","embedding"),("missing","missing"),("input5","output")):
                    checks.append(eq(base["input_tape"][actual],tree["input_tape"][actual],field,case))
                for n in ("weight","bias"):eq(base["kernel"][n],tree["kernel"][n],"kernel_"+n,case)
                eq(base["qualification_initial_fee"],tree["qualification_initial_fee"],"qualification_fee",case)
                ck("Initial mode preserved "+case,base["owner"]["initial_weights"]["mode"]==tree["owner"]["initial_weights"]["mode"]==k["scope"]["initial_mode"])
                changed=0
                for path in sorted(base["nodes"],key=lambda x:(len(x),x)):
                    a,b=base["nodes"][path],tree["nodes"][path]
                    for field in ("boundary","active","age","escape"):checks.append(eq(a["state"][field],b["state"][field],repr(path)+":"+field,case))
                    for field in ("actor_features","actor_logits","soft_policy","policy","log_policy","log_reach"):checks.append(eq(a[field],b[field],repr(path)+":"+field,case))
                    ck("Same signal keys "+case+repr(path),set(a["signals"])==set(b["signals"]))
                    for action in a["signals"]:
                        for field in ("raw","probability_plus"):checks.append(eq(a["signals"][action][field],b["signals"][action][field],repr(path)+":"+str(action)+":"+field,case))
                    for x,y in zip(a["head_tape"]["outputs"],b["head_tape"]["outputs"]):
                        ck("Same head shape "+case+repr(path),x.dtype==y.dtype and x.shape==y.shape)
                        changed+=int(np.count_nonzero(x.view(np.uint64)!=y.view(np.uint64)))
                saved=k["frozen_graph_checks"][ordinal];ordinal+=1
                ck("Full saved frozen report "+case,checks==saved["checks"] and changed==saved["changed_head_words"] and changed>0 and saved["selected_block"]==name and saved["passed"] and saved["initial_mode_same"])
                scalar=sel[("isolated_scalar",case)]["value"]
                obj=sel[("native_objective_independent",case)]["value"]
                ck("Scalar/objective/tree provenance "+case,scalar["tree_identity"]==tree["identity"]==obj["tree_identity"] and scalar["objective_identity"]==obj["identity"] and scalar["recursive_ndu"]==obj["recursive_ndu"] and scalar["external_ce_fixed_M_diagnostic"]==obj["external_ce"] and scalar["block"]==name and scalar["h"]==h and scalar["sign"]==sign)
                fd=next(x for x in k["full_NDU_fd"] if x["block"]==name and x["h"]==h)
                ck("FD scalar words bound "+case,scalar["recursive_ndu"]==fd["plus" if sign==1 else "minus"])
                for path in base["nodes"]:eq(obj["moments"][path],sel[("native_objective_independent","fresh_base")]["value"]["moments"][path],"fixed_M"+repr(path),case)
                rows.append({"case":case,"capture":entry["capture"],"checks":checks,"changed_head_words":changed,"selected_shift_words":int(shifted.size)})
                identities.append({"case":case,"tree_identity":tree["identity"],"objective_identity":obj["identity"],"scalar":scalar["recursive_ndu"],"external_ce_fixed_M":scalar["external_ce_fixed_M_diagnostic"]})
    ck("8frozen actual graphs",len(rows)==8)
    put("SAVED_EIGHT_FROZEN_GRAPHS.json",{"rows":rows,"identities":identities,"new_forward_or_reverse":0,"content_identity_scope":"All tensor words independently compared. Cross-capture Python object-is assertions are retained source/producer evidence, not reconstructed as object identity by this inert reader."})
    return {"trial_graphs":8,"saved_word_comparisons":sum(len(x["checks"]) for x in rows),"selected_shift_checks":8,"fixed_M_word_checks":8*21}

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
    saved_requests=globals()["requests"]
    requests={};returns={}
    for r in rows:
        if r.get("operation")!="native_numeric":continue
        b=bytes.fromhex(r["raw_hex"]);x=b[:-1].decode("ascii").split("\t");i=r["sequence"]
        ck("Native line",b.endswith(b"\n") and len(b)<=2048 and b"\r" not in b)
        if r["phase"]=="request":
            ck("Unique raw request",i not in requests and x[:2]==[r["command"],str(i)] and hashlib.sha256(b[:-1]).hexdigest()==r["request_sha256"]);requests[i]=(r,x)
        else:
            ck("Unique raw return",i not in returns and hashlib.sha256(b).hexdigest()==r["return_sha256"]);returns[i]=(r,x)
    ck("202 original native commands",set(requests)==set(returns)==set(range(1,203)))
    prim=collections.defaultdict(list);rev=[];freq=collections.Counter()
    pn=("mean_increment","mean_utility","covariance","cross_moment","z","normalized_weight_minus","normalized_weight_plus","maximum_weight","scaled_total_weight","normalization_residual","condition_estimate","increment_eigenvalue_lower_estimate","maximum_relative_residual")
    vn=("weight_minus","increment_minus","utility_minus","weight_plus","increment_plus","utility_plus","duration_seconds","maximum_relative_linear_residual")
    for i in sorted(requests):
        q,qr=requests[i];r,rr=returns[i];op=q["command"];freq[op]+=1
        ck("Native protocol "+str(i),rr[:4]==["OK",str(i),op,q["request_sha256"]] and rr[-1]=="DENY_ALL")
        if op=="LINEARIZE":
            ck("Linearize fields",len(qr)==9 and len(rr)==22 and rr[4]==str(i))
            prim[rr[5]].append({"input_words":qr[3:],"words":dict(zip(pn,rr[8:-1])),"sequence":i})
        elif op=="VJP":
            ck("VJP fields",len(qr)==6 and len(rr)==17 and rr[4]==qr[2])
            origin=int(qr[2]);ck("Fresh saved VJP handle",origin in requests and origin<i and requests[origin][0]["command"]=="LINEARIZE" and requests[origin][0]["request_sha256"]==qr[3] and returns[origin][1][5:7]==rr[5:7])
            rev.append({"law":rr[5],"estimate":rr[6],"seeds":qr[4:],"words":dict(zip(vn,rr[8:-1])),"sequence":i})
    ck("Native command counts",dict(freq)=={"HELLO":1,"LINEARIZE":180,"VJP":20,"QUIT":1})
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
    objective_intervals=[]
    for cid,row in final["calls"].items():
        if row["operation"]=="native_objective_independent":
            objective_intervals.append({"id":int(cid),"case":row["case"],"start":saved_requests[int(cid)]["sequence"],"end":row["frame_sequence"]})
    groups=collections.Counter()
    for i,(request,qr) in requests.items():
        if request["command"]!="LINEARIZE":continue
        hit=[x for x in objective_intervals if x["start"]<request["audit_frame_sequence"]<returns[i][0]["audit_frame_sequence"]<x["end"]]
        ck("Fresh native objective interval "+str(i),len(hit)==1)
        groups[hit[0]["case"]]+=1
    ck("Nine fresh native20law objectives",len(groups)==9 and set(groups.values())=={20})
    put("NATIVE_FRESH_HANDLE_INTERVALS.json",{"objectives":objective_intervals,"linearize_by_case":dict(groups),"unique_linearize_handles":freq["LINEARIZE"],"no_worker_executed":True})
    put("NATIVE_RAW_BINDINGS.json",{"commands":dict(freq),"word_bindings":ties,"new_native_calls":0})
    return {"commands":dict(freq),"word_bindings":len(ties)}

try:
    put("CONFIG.original.json",cfg);put("AUDITOR.original.py",raw=read(__file__))
    status=json.loads(cfg["normal_status_raw"]);logs=json.loads(cfg["normal_logs_raw"])
    put("originals/NORMAL_STATUS.original.json",raw=cfg["normal_status_raw"].encode())
    put("originals/NORMAL_LOGS.original.json",raw=cfg["normal_logs_raw"].encode())
    ck("Normal complete successful original",status["job_id"]==logs["job_id"]=="1a2b5514aca-d253-3832d" and status["state"]=="succeeded" and status["exit_code"]==0 and status["output_complete"] and status["output_durable"] and not status["timed_out"] and not status["automatic_retry"])
    for name,n in (("stdout",732),("stderr",0)):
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
    ck("Pinned root result bytes",fh(s/"RESULT.json")=={"bytes":693813,"sha256":"09736bd04544df4b206bdfe5630cf19c94d33550591ad2c3d35fa9b55d91c4f9"})
    pub=json.loads(read(root/"ROOT_ACTUAL_PUBLICATION.json"));source=[]
    for kind,folder in (("science","source"),("executor","executor")):
        for name,pin in pub[kind]["files"].items():
            a=fh(root/folder/name);b=fh(p/folder/name)
            source.append({"section":kind,"name":name,"source":a,"retained_copy":b,"expected":pin});ck("Published source "+folder+"/"+name,a==b==pin)
    ck("Actual commit",pub["commit"]==result["published_commit"]=="316842f40c4719b39180571e70905430775cbc4f")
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
    ck("Complete journal and original ACK frontier",index["bytes"]==623978145 and index["sha256"]=="81d1265431a87107d415da2656e46a2a2de958d230ee8bf689bb392f41f015ad" and index["frame_count"]==9849 and len(index["captures"])==6967 and len(index["events"])==2882)
    counts=actual["counts"]
    ck("Actual recorded durable counters",counts==result["actual_counts"]==process["actual_counts"] and counts["actual_returned_calls"]==counts["recorded_return_calls"]==counts["durable_return_calls"]==4403 and not counts["open_call_ids"] and not counts["pending_return_ids"] and not counts["actual_returned_without_complete_capture_ids"] and not counts["logging_errors"])
    ids=set(final["actual_returned_ids"])
    ck("All actual IDs recorded and durable",ids==set(final["recorded_ids"])==set(final["durable_ids"])=={int(k) for k in final["calls"]} and len(ids)==4403)
    calls={v["capture"]:(int(k),v) for k,v in final["calls"].items()};expected={r["name"]:r for r in typed["capture_rows"]}
    ck("6967 exact original typed names",set(expected)==set(index["captures"]))
    selected={};rows=[];native_rows=[];requests={};classes=collections.Counter();roles=collections.Counter();final_equal=False
    selectops={"tree_forward","tree_pullback","isolated_readout_directions","flatten_twenty_two_block_gradient","input_pullback","walsh_initial_pullback","native_objective_independent"}
    selectcases={"fresh_base"}|{n+h+s for n in ("readout_mix","readout_potentials") for h in ("_h","_half") for s in ("_plus","_minus")}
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
                    decoded=inert(cap)
                    if meta["operation"]=="native_objective_independent":
                        decoded={**{k:decoded[k] for k in ("identity","recursive_ndu","external_ce","moments")},"tree_identity":decoded["tree"]["identity"]}
                    selected[key]={"value":decoded,"capture":name,"manifest":m,"array_contents":{k:dig(v) for k,v in cap["array_bytes"].items()}}
            elif meta and meta.get("role")=="before_actual_call":
                ck("Unique saved call request",meta["id"] not in requests)
                requests[meta["id"]]={"sequence":m["frame_sequence"],"parent":meta["parent"],"operation":meta["operation"]}
            if name.endswith("_native_numeric_original"):
                value=inert(cap);native_rows.append({**value,"audit_frame_sequence":m["frame_sequence"]})
            if name.endswith("_isolated_scalar"):
                value=inert(cap);key=("isolated_scalar",value["case"]);ck("Unique saved scalar "+value["case"],key not in selected)
                selected[key]={"value":value,"capture":name,"manifest":m}
            if name.endswith("_complete_result_return_before_assert"):
                ck("Unique final kernel snapshot",not final_equal);final_equal=plain(inert(cap))==koriginal;ck("Final typed kernel words",final_equal)
        events=[]
        for locator in index["events"]:
            e=pack.parse_json(rr.raw(locator,locator["sha256"]));events.append({"frame":locator["frame"],"event":e})
            if e["tag"]=="call_intent":
                m=e["data"];ck("Unique pure tick intent",m["operation"]=="q_step" and m["id"] not in requests and m["request"] is None and not m["durable_before_call_required"])
                requests[m["id"]]={"offset":locator["frame"]["offset"],"parent":m["parent"],"operation":m["operation"]}
    finally:rr.close()
    ck("All original typed class/count details",len(rows)==typed["captures_read"]==6967 and dict(classes)==typed["class_snapshots"] and final_equal and max(r["statistics"]["maximum_integer_bits"] for r in rows)==typed["maximum_integer_bits"])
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
    tick("6967 typed captures and 9849 frames read")

    report["native_exact"]=native_exact(kernel)
    report["native_originals"]=native_bind(native_rows,kernel)
    report["saved_words"]=saved_words(selected,kernel)
    ck("Four FD2blocks2steps",{(x["block"],x["h"]) for x in kernel["full_NDU_fd"]}=={(b,h) for b in ("readout_mix","readout_potentials") for h in (.0625,.03125)} and len(kernel["full_NDU_fd"])==4)
    report["gradient_statistics"]=gradient_stats(selected,kernel)
    fds=[]
    for row in kernel["full_NDU_fd"]:
        central=(row["plus"]-row["minus"])/(2*row["h"]);error=abs(central-row["analytic"])
        bound=2e-13+1e-4*max(abs(central),abs(row["analytic"]))
        ck("Independent saved scalar FD",central==row["central"] and error==row["absolute_error"] and bound==row["bound"] and row["passed"] and error<=bound and row["minimum_signal_ratio"]==100 and row["signal_resolved"] and abs(row["analytic"])>=100*bound and abs(central)>=100*bound)
        fds.append({"original":row,"independent_central":central,"independent_error":error,"independent_bound":bound})
    put("SAVED_FD_RECOMPUTATION.json",{"FD":fds,"two_isolated_block_directions_two_steps_each":True,"new_FD_calls":0,
        "two_block_directional_checks_only_not_full_coordinates":True})
    for role,c in counts["calls"].items():
        ck("Actual per-role counts "+role,c["requested"]==c["attempted"]==c["returned"]==roles[role] and c["failed"]==c["refused_before_call"]==0)
    report.update(passed=True,captures=6967,events=2882,frames=9849,actual_returned_recorded_durable=4403,
        source_files=len(source),source_commit=pub["commit"],qualification_scope=kernel["remaining_scope"],
        isolated_new_readout_block_qualification=True,maximum_FD_absolute_error=max(x["independent_error"] for x in fds),
        work_seconds=process["work_wall_seconds"],wall_before_archive=process["wall_before_archive"],
        total_outer_seconds=stdout["total_wall_seconds"],user_cpu=process["user_cpu_seconds"],
        system_cpu=process["system_cpu_seconds"],max_rss_kib=process["max_rss_kib"],
        original_limits=cfg["limits"],retention_timing=timing)
    tick("Eight frozen graphs, four saved FD values and22 gradient blocks finished")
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
    zpath=root/"independent_readonly_review_v1.zip"
    with zipfile.ZipFile(zpath,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for q in sorted(o.rglob("*")):
            if q.is_file():z.write(q,str(q.relative_to(o)))
    with zipfile.ZipFile(zpath) as z:
        if z.testzip() is not None:raise OSError("Audit bundle CRC mismatch")
    print(json.dumps({"passed":report["passed"],"result":{"path":str(o/"RESULT.json"),**fh(o/"RESULT.json")},
        "bundle":{"path":str(zpath),**fh(zpath)},"new_scientific_calls":0}),flush=True)
if not report["passed"]:sys.exit(1)
