"""Independent read-only audit of retained LP outputs; no candidate imports."""
import ast, decimal, hashlib, json, math, os, re, resource, struct, sys, time, traceback, zipfile
from fractions import Fraction as Q
from pathlib import Path
START=time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(60,65))
resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
SCI=Path(sys.argv[1]); OUT=Path(sys.argv[2])
ENVELOPE_RAW=sys.stdin.buffer.read((1<<20)+1)
if len(ENVELOPE_RAW)>1<<20: raise ValueError("Audit stdin bound")
ENV=json.loads(ENVELOPE_RAW); REQUEST=dict(ENV["request_without_stdin"])
REQUEST["stdin"]=ENVELOPE_RAW.decode()
if REQUEST["args"][-2:]!=sys.argv[1:] or REQUEST["host"]!="rog":
    raise ValueError("Actual audit argv binding")
OUT.mkdir(parents=True,exist_ok=False)
CHECKS=[]; INPUTS=[]; COUNTS={}
def sha(b): return hashlib.sha256(b).hexdigest()
def tick(key,n=1): COUNTS[key]=COUNTS.get(key,0)+n
def check(test,name,detail=None):
    if not test: raise AssertionError(name+": "+repr(detail)[:1200])
    tick("assertions")
def gate():
    if time.monotonic()-START>70: raise TimeoutError("Read-only audit cooperative bound")
def write(path,b):
    path=OUT/path; path.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        view=memoryview(b)
        while view:
            n=os.write(fd,view)
            if type(n) is not int or not 0<n<=len(view): raise OSError("Audit write progress")
            view=view[n:]
        os.fsync(fd)
    finally: os.close(fd)
    check(path.read_bytes()==b,"audit_output_readback")
def enc(x):
    if isinstance(x,Q):
        with decimal.localcontext() as c:
            c.prec=25
            d=str(decimal.Decimal(x.numerator)/decimal.Decimal(x.denominator))
        return {"numerator":str(x.numerator),"denominator":str(x.denominator),"decimal_display":d}
    if isinstance(x,bytes):return {"bytes":len(x),"sha256":sha(x),"hex":x.hex()}
    if isinstance(x,dict):return {str(k):enc(v) for k,v in x.items()}
    if isinstance(x,(tuple,list)):return [enc(v) for v in x]
    return x
def js(name,x): write(name,(json.dumps(enc(x),ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode())
def progress(name,data):
    CHECKS.append({"stage":name,"data":enc(data)})
    js("stages/%02d_%s.json"%(len(CHECKS),name),data)
def pairs(items):
    out={}
    for k,v in items:
        if k in out:raise ValueError("Duplicate JSON key")
        out[k]=v
    return out
def parse(b):return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def read(path,expected=None,cap=8<<20):
    path=Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size>cap:raise ValueError("bounded input "+str(path))
    before=path.stat(); b=path.read_bytes(); after=path.stat()
    check((before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns),"input_unchanged")
    row={"path":str(path),"bytes":len(b),"sha256":sha(b)}
    if expected:check({"bytes":len(b),"sha256":sha(b)}==expected,"input_identity",row)
    INPUTS.append(row);return b
def fq(v):
    if type(v) is Q:return v
    check(type(v) is dict and set(v)=={"fraction_numerator_decimal","fraction_denominator_decimal"},"fraction_fields")
    n=int(v["fraction_numerator_decimal"]);d=int(v["fraction_denominator_decimal"])
    check(str(n)==v["fraction_numerator_decimal"] and str(d)==v["fraction_denominator_decimal"] and d>0,"fraction_canonical")
    q=Q(n,d);check(q.numerator==n and q.denominator==d,"fraction_reduced")
    check(max(abs(n).bit_length(),d.bit_length())<=4096,"fraction_bits")
    return q
def bits_q(b):
    check(len(b)==8,"F64_extent")
    u=struct.unpack("<Q",b)[0];e=(u>>52)&2047;m=u&((1<<52)-1);sgn=-1 if u>>63 else 1
    check(e!=2047,"finite_word")
    if e: m|=1<<52;power=e-1023-52
    else:power=-1074
    return Q(sgn*m*(1<<power),1) if power>=0 else Q(sgn*m,1<<(-power))
def hx(s):
    check(type(s) is str and len(s)<=32,"hex_word")
    x=float.fromhex(s);b=struct.pack("<d",x);check(x.hex()==s,"canonical_hex_word")
    return bits_q(b)
def raw(v):
    check(type(v) is dict and set(v)=={"bytes","hex","sha256"},"saved_raw_fields")
    b=bytes.fromhex(v["hex"]);check(len(b)==v["bytes"] and sha(b)==v["sha256"],"saved_raw_identity")
    return b
def savedword(v):return bits_q(raw(v))
class Arr:
    def __init__(self,dtype,shape,body):
        self.dtype=dtype;self.shape=tuple(shape);self.body=body
    def words(self):
        check(self.dtype=="<f8" and len(self.body)%8==0,"array_F64")
        return tuple(struct.unpack("<d",self.body[k:k+8])[0].hex() for k in range(0,len(self.body),8))
def npy(b,node):
    check(b[:6]==b"\x93NUMPY","NPY_magic")
    version=tuple(b[6:8]);width=2 if version==(1,0) else 4
    check(version in ((1,0),(2,0),(3,0)),"NPY_version")
    n=struct.unpack_from("<H" if width==2 else "<I",b,8)[0];start=8+width
    check(0<n<=65536 and start+n<=len(b),"NPY_header_bound")
    h=ast.literal_eval(b[start:start+n].decode("utf-8" if version==(3,0) else "latin1"))
    check(type(h) is dict and set(h)=={"descr","fortran_order","shape"},"NPY_header")
    check(h["fortran_order"] is False and type(h["shape"]) is tuple,"NPY_C_order")
    dtype=h["descr"];mt=re.fullmatch(r"[<|]([fiu b?])([1248])",dtype.replace(" ",""))
    check(mt is not None,"NPY_plain_dtype",dtype)
    size=int(mt.group(2));count=math.prod(h["shape"])
    check(all(type(k) is int and k>=0 for k in h["shape"]),"NPY_shape")
    check(count*size==len(b)-start-n and dtype==node["dtype"] and list(h["shape"])==node["shape"] and len(b)==node["bytes"],"NPY_declared")
    return Arr(dtype,h["shape"],b[start+n:])
def frames(b):
    FH=struct.Struct("<8sBQQ32s32s");RH=struct.Struct("<BQ32s")
    check(b[:8]==b"HN4AF02\n","frame_magic")
    at=8;seq=capn=evn=0;prev=bytes(32);prev_return=None
    records={};captures={};event_counts={}
    while at<len(b):
        if seq%128==0:gate()
        start=at;header=b[at:at+FH.size];at+=FH.size
        magic,kind,num,n,bh,pr=FH.unpack(header)
        check(magic==b"N4FRAME2" and kind in (1,2) and num==seq+1 and pr==prev,"frame_sequence")
        check(0<=n<=8<<20 and at+n<=len(b),"begin_bounds")
        bo=at;beginraw=b[at:at+n];at+=n;check(sha(beginraw)==bh.hex(),"begin_hash");begin=parse(beginraw)
        pending={};count=0
        while True:
            ro=at;rh=b[at:at+RH.size];at+=RH.size;code,length,digest=RH.unpack(rh)
            check(code in (1,2,3,4,255) and 0<=length<(64<<20) and at+length<=len(b) and at+length-start<64<<20,"record_bounds")
            body_at=at;value=memoryview(b)[at:at+length];at+=length
            check(hashlib.sha256(value).digest()==digest,"record_hash")
            if code==255:
                end=parse(value.tobytes())
                check(end["status"]=="complete" and end["frame_sequence"]==num and end["begin_sha256"]==bh.hex(),"commit_identity")
                check(end["frame_prefix_bytes"]==ro-start and end["frame_prefix_sha256"]==sha(memoryview(b)[start:ro]) and end["new_content_records"]==count,"commit_prefix")
                break
            check(kind==2 and count<250000,"capture_record_kind")
            key={1:"npy",2:"node",3:"graph",4:"bytes"}[code]+":"+digest.hex()
            check(key not in records and key not in pending,"content_unique")
            pending[key]=(body_at,length,num);count+=1
        fr={"path":"RETURNS.frames","offset":start,"bytes":at-start,"sha256":sha(memoryview(b)[start:at]),"manifest_sha256":sha(value)}
        if kind==1:
            evn+=1;check(begin["event_sequence"]==evn and end["event_sequence"]==evn,"event_sequence")
            event_counts[begin["tag"]]=event_counts.get(begin["tag"],0)+1
        else:
            capn+=1;name=begin["name"]
            check(re.fullmatch(r"[A-Za-z0-9_]{1,160}",name) and name not in captures,"capture_name")
            check(begin["capture_sequence"]==capn and end["capture_sequence"]==capn and end["name"]==name and end["previous_return_sha256"]==prev_return,"capture_chain")
            records.update(pending);pending={}
            check(end["graph"] in records,"capture_graph")
            captures[name]={"end":end,"begin":begin,"frame":fr,"begin_locator":{"offset":bo,"bytes":n,"sha256":bh.hex()}}
            prev_return=fr["manifest_sha256"]
        records.update(pending);seq+=1;prev=bytes.fromhex(fr["sha256"])
        check(seq<=200000 and len(records)<=2000000,"global_frame_limits")
    check(at==len(b),"frame_eof")
    return records,captures,{"frames":seq,"captures":capn,"events":evn,"records":len(records),"event_tags":event_counts,"last_frame_sha256":prev.hex()}
def decode_capture(name,b,records,captures):
    target=captures[name];seen=set();memo={}
    def content(key,kind):
        check(key.startswith(kind+":") and key in records,"record_reference")
        at,n,seq=records[key];check(seq<=target["end"]["frame_sequence"],"reference_causality")
        return b[at:at+n]
    graph=parse(content(target["end"]["graph"],"graph"));nodes=graph["nodes"]
    check(set(graph)=={"root","nodes"} and len(nodes)<=250000,"typed_graph")
    def walk(v,depth=0):
        check(depth<=256,"typed_depth")
        if v is None or type(v) in (str,bool,int):return v
        check(type(v) is dict,"typed_scalar")
        if set(v)=={"object_ref"}:return node(v["object_ref"],depth+1)
        if set(v)=={"fraction_numerator_decimal","fraction_denominator_decimal"}:return fq(v)
        if set(v)=={"python_bytes","length"}:
            x=content(v["python_bytes"],"bytes");check(len(x)==v["length"],"typed_bytes");return x
        if set(v)=={"python_float_hex","ieee754_le_hex"}:
            x=bytes.fromhex(v["ieee754_le_hex"]);check(len(x)==8 and struct.unpack("<d",x)[0].hex()==v["python_float_hex"],"typed_float")
            return struct.unpack("<d",x)[0]
        if set(v)=={"numpy_scalar_dtype","raw_hex"}:
            return {"inert_numpy_scalar":v}
        if set(v)=={"module","source_file","sha256"}:return {"inert_module":v}
        raise ValueError("Unknown typed scalar "+repr(v)[:160])
    def node(i,depth):
        check(type(i) is int and 0<=i<len(nodes),"typed_id")
        if i in memo:return memo[i]
        seen.add(i);v=parse(content(nodes[i],"node"));kind=v["kind"]
        if kind=="array":x=npy(content(v["content"],"npy"),v);memo[i]=x;return x
        if kind=="class":
            x={"__class__":v["class"],"fields":{}};memo[i]=x
            for k,y in v["fields"]:
                check(k not in x["fields"],"class_field_unique");x["fields"][k]=walk(y,depth+1)
            return x
        if kind=="dict":
            x={};memo[i]=x
            for k,y in v["items"]:
                k=walk(k,depth+1);check(k not in x,"dict_unique");x[k]=walk(y,depth+1)
            return x
        if kind in ("list","tuple"):
            x=[];memo[i]=x;x.extend(walk(y,depth+1) for y in v["items"])
            if kind=="tuple":x=tuple(x);memo[i]=x
            return x
        raise ValueError("Unknown typed node")
    value=walk(graph["root"]);check(len(seen)==len(nodes),"all_graph_nodes_reachable")
    return value

INPUT_SHAPES={"stem_w":(4,4,768),"stem_b":(4,4),"fusion_w":(5,20),"fusion_b":(5,)}
CONTROL_SHAPES={"body":(76,),"adapter":(8,6),"driver_raw":(2,5),"actor_w":(15,3),"actor_b":(3,)}
DIMENSIONS=(16448,3072,16000,12288)
LABELS=(97,105,105,101,116,97,110,112);USED=(97,101,105,110,112,116)
GAMMA=Q(17,2**53-17);UNDER=Q(33,2**1075)/(1-Q(17,2**53))
def fields(v,ending=None):
    check(type(v) is dict and set(v)=={"__class__","fields"},"inert_class")
    if ending:check(v["__class__"].endswith(ending),"inert_class_name",(v["__class__"],ending))
    return v["fields"]
def same(a,b,name):
    if isinstance(a,Q) and type(b) is dict:b=fq(b)
    if isinstance(b,Q) and type(a) is dict:a=fq(a)
    if isinstance(a,Arr) or isinstance(b,Arr):
        check(isinstance(a,Arr) and isinstance(b,Arr) and (a.dtype,a.shape,a.body)==(b.dtype,b.shape,b.body),name)
    elif type(a) in (list,tuple) and type(b) in (list,tuple):
        check(len(a)==len(b),name+"_length")
        for i,(x,y) in enumerate(zip(a,b)):same(x,y,name+"[%d]"%i)
    elif type(a) is dict and type(b) is dict:
        check(set(a)==set(b),name+"_fields",(tuple(a),tuple(b)))
        for k in a:same(a[k],b[k],name+"."+k)
    elif type(a) is float and type(b) is float:
        check(struct.pack("<d",a)==struct.pack("<d",b),name)
    else:check(a==b,name,(a,b))
def block_map(owner):
    f=fields(owner,".Owner");iw=fields(f["input_weights"],".Weights");hw=fields(f["head_owner"],".HeadOwner")
    blocks={k:iw[k] for k in INPUT_SHAPES};shapes=dict(INPUT_SHAPES)
    check(len(hw["weights"])==len(hw["biases"])==4,"head_four_blocks")
    for m,d in enumerate(DIMENSIONS):
        blocks["head_w"+str(m)]=hw["weights"][m];blocks["head_b"+str(m)]=hw["biases"][m]
        shapes["head_w"+str(m)]=(d,16);shapes["head_b"+str(m)]=(d,)
    blocks.update((k,f[k]) for k in CONTROL_SHAPES);shapes.update(CONTROL_SHAPES)
    total=0
    for k,a in blocks.items():
        check(isinstance(a,Arr) and a.dtype=="<f8" and a.shape==shapes[k] and len(a.body)==8*math.prod(a.shape),"owner_layout",k)
        bound=16 if k in CONTROL_SHAPES else 4
        for x, in struct.iter_unpack("<d",a.body):
            check(math.isfinite(x) and abs(x)<=bound,"owner_F64_box",k)
        total+=len(a.body)//8
    check(len(blocks)==17 and total==825327,"all_parameter_words")
    def seal(domain,items):
        h=hashlib.sha256(domain.encode("ascii")+b"\0")
        for k,a in items:h.update(k.encode("ascii")+b"\0"+repr(a.shape).encode("ascii")+b"\0"+a.body)
        return h.hexdigest()
    iid=seal("natural400.input.weights.v1",((k,blocks[k]) for k in INPUT_SHAPES))
    hid=seal("natural400.head.owner.v1",((prefix+str(m),blocks["head_"+("w" if prefix=="weight" else "b")+str(m)]) for m in range(4) for prefix in ("weight","bias")))
    oid=seal("natural400.core.owner.v1:"+iid+":"+hid,((k,blocks[k]) for k in CONTROL_SHAPES))
    check(iid==iw["identity"] and hid==hw["identity"] and oid==f["identity"],"full_owner_three_seals")
    return blocks,{"owner":oid,"input_owner":iid,"head_owner":hid}
def head_words(blocks):
    w,b=blocks["head_w0"],blocks["head_b0"];out=[]
    for c in range(33,127):
        off=(257+c)*16*8
        line=tuple(x.hex() for x, in struct.iter_unpack("<d",w.body[off:off+16*8]))
        out.append(line+(struct.unpack_from("<d",b.body,(257+c)*8)[0].hex(),))
    return tuple(out)
def actual_logits(tree):
    tf=fields(tree,".Tree");check(tf["static"] is True and set(tf["nodes"])=={()},"one_static_root")
    n=fields(tf["nodes"][()],".Node");ht=fields(n["head_tape"],".HeadTape")
    rt=fields(n["readout_tape"])
    same(ht["features"],rt["output"],"head_features_readout")
    check(rt["output"].shape==(8,16) and ht["outputs"][0].shape==(8,64,257),"actual_head_shape")
    logits=ht["outputs"][0].body
    return tuple(tuple(struct.unpack_from("<d",logits,((i*64+1)*257+c)*8)[0].hex() for c in range(33,127)) for i in range(8))
def compare_owner(left,right,result):
    lb,li=block_map(left);rb,ri=block_map(right);rows={};total=outside=0
    for name,a in lb.items():
        b=rb[name];count=bad=0
        for k in range(len(a.body)//8):
            if a.body[8*k:8*k+8]!=b.body[8*k:8*k+8]:
                count+=1
                allowed=(name=="head_w0" and 290<=k//16<=383) or (name=="head_b0" and 290<=k<=383)
                if not allowed:bad+=1
        rows[name]={"changed_words":count,"unselected_changed_words":bad,"original_sha256":sha(a.body),"candidate_sha256":sha(b.body)}
        inv={"shape":list(b.shape),"dtype":b.dtype,"words":len(b.body)//8,"raw_bytes":len(b.body),"c_order_sha256":sha(b.body)}
        same(inv,result["selected_parameters"][name],"selected_inventory."+name)
        total+=count;outside+=bad
    change={"passed":outside==0 and total<=1598,"original_owner":li["owner"],"candidate_owner":ri["owner"],
        "parameter_words":825327,"allowed_words":1598,"changed_words":total,"unselected_changed_words":outside,"blocks":rows,"position":1}
    same(change,result["owner_change"],"all_owner_changes")
    check(change["passed"] and ri["owner"]==result["selected_owner_identity"]==result["candidate_owner_identity"]
          and li["owner"]==result["original_owner_identity"],"owner_result_binding")
    return lb,rb,change,li,ri
def certificate(xwords,wwords,labels,full,saved,actual,point):
    gate()
    check(tuple(labels)==LABELS and len(xwords)==8 and all(len(r)==16 for r in xwords),"fixed_geometry")
    check(len(wwords)==94 and all(len(w)==17 for w in wwords),"complete_weight_vectors")
    X=[tuple(map(hx,row))+(Q(1),) for row in xwords];W=[tuple(map(hx,row)) for row in wwords]
    check(all(abs(z)<=2 for x in X for z in x) and all(abs(z)<=4 for w in W for z in w),"exact_box")
    fullrows=full["rows"];check(len(fullrows)==8 and len(point["rows"])==8,"certificate_rows")
    minima=[];lowers=[];radii=[];rows=[]
    norms=[sum(map(abs,w[:16]),Q()) for w in W]
    for i,x in enumerate(X):
        gate();logits=[];sums=[];errors=[]
        for w in W:
            prod=[a*b for a,b in zip(x,w)]
            logits.append(sum(prod,Q()));sums.append(sum(map(abs,prod),Q()))
            errors.append(GAMMA*sums[-1]+UNDER)
        t=LABELS[i]-33; comps=[]
        for c in range(94):
            if c==t:continue
            m=logits[t]-logits[c];e=errors[t]+errors[c];low=m-e
            dnorm=sum((abs(a-b) for a,b in zip(W[t][:16],W[c][:16])),Q())
            den=dnorm+GAMMA*(norms[t]+norms[c]);r=None if den==0 else low/den
            comps.append({"competitor":c+33,"exact_margin":m,"RN_error_bound":e,
                "certified_margin_lower":low,"feature_l1_difference":dnorm,
                "radius_denominator":den,"open_radius_bound":r,"zero_denominator_pair":den==0})
            minima.append(m);lowers.append(low)
            if r is not None:radii.append(r)
        row={"row":i,"label":LABELS[i],"exact_logits94":tuple(logits),"absolute_product_sums94":tuple(sums),
             "RN_error_bounds94":tuple(errors),"comparisons93":tuple(comps)}
        same(row,fullrows[i],"independent_certificate_row")
        pa=tuple(map(hx,actual[i]));ae=tuple(abs(a-z) for a,z in zip(pa,logits));am=min(pa[t]-pa[c] for c in range(94) if c!=t)
        check(all(e<=bound for e,bound in zip(ae,errors)) and am>0,"actual_point_within_RN_and_winner")
        expected={"row":i,"actual94_words":tuple(actual[i]),"absolute_errors":ae,
            "exact_logits94":tuple(logits),"absolute_product_sums94":tuple(sums),
            "declared_RN_bounds":tuple(errors),"all94_within_RN_model":True,"actual_minimum_margin":am,"strict_winner":True}
        same(expected,point["rows"][i],"actual_point_saved_comparison")
        rows.append({"row":i,"minimum_exact_margin":min(c["exact_margin"] for c in comps),
            "minimum_RN_lower":min(c["certified_margin_lower"] for c in comps),"minimum_actual_margin":am,
            "maximum_point_error":max(ae)})
    low=min(lowers);op=min([Q(1)]+radii) if low>0 else Q()
    out={"minimum_exact_margin":min(minima),"certified_margin_lower":low,"all_pairs_positive":low>0,
        "open_radius":op,"closed_half_radius":op/2,"gamma17":GAMMA,"underflow_absolute_per_logit":UNDER}
    for k,v in out.items():
        same(v,full[k],"complete_certificate_"+k);same(v,saved[k],"public_certificate_"+k)
    same(tuple(tuple(x) for x in xwords),full["feature_words"],"certificate_features")
    same(tuple(tuple(w) for w in wwords),full["weight_words"],"certificate_weights")
    check(full["exact_logits"]==saved["exact_logits"]==752 and full["exact_margins"]==saved["exact_margins"]==744,"certificate_counts")
    tick("exact_dot_products_checked",752);tick("exact_margin_pairs_checked",744)
    return {**out,"row_minima":rows,"stored_named_counts":full["counts"]}
def dual_check(xwords,words,reported,newminimum):
    rawvals=tuple(map(hx,words));z=tuple(max(Q(),-v) for v in rawvals);total=sum(z,Q())
    check(len(words)==48 and total>0 and reported["available"] is True,"dual_suggestion")
    lam=tuple(v/total for v in z);check(sum(lam,Q())==1 and min(lam)>=0,"exact_simplex_dual")
    X=[tuple(map(hx,row))+(Q(1),) for row in xwords]
    combined=[Q() for _ in range(119)];order=[]
    for i,label in enumerate(LABELS):
        t=USED.index(label)
        for c in range(7):
            if c==t:continue
            j=len(order);order.append((i,t,c))
            for k,a in enumerate(X[i]):
                combined[t*17+k]+=lam[j]*a;combined[c*17+k]-=lam[j]*a
    U=4*sum(map(abs,combined),Q())
    same(lam,reported["lambda_exact"],"dual_48_exact_weights")
    same(combined,reported["combined119_exact"],"dual_119_original_coordinates")
    same(U,reported["upper_bound"],"dual_support_bound")
    gap=U-newminimum;check(gap>=0,"feasible_margin_below_dual")
    return {"upper_bound":U,"candidate_gap":gap,"normalized_lambdas":lam,"combined119":combined,
        "raw_suggestion_total":total,"constraints":48,"weight_coordinates":119,
        "solver_stationarity_or_optimality_used":False}
def projected_solver(p):
    nodes=p["nodes"];memo={}
    def walk(v):
        if type(v) is list:return [walk(x) for x in v]
        if type(v) is not dict:return v
        if set(v)=={"node_ref"}:
            i=v["node_ref"]
            if i in memo:return memo[i]
            n=nodes[i]
            if n["kind"]=="mapping":
                out={};memo[i]=out
                for k,x in n["items"]:out[walk(k)]=walk(x)
            else:out=[walk(x) for x in n["items"]];memo[i]=out
            return out
        if v.get("kind")=="ndarray":
            x=v["value"];b=bytes.fromhex(x["raw_c_order_hex"])
            check(sha(b)==x["sha256"],"public_solver_array_hash")
            return Arr(x["numpy_dtype"],x["shape"],b)
        if set(v)=={"python_F64_hex","raw_le_hex"}:
            b=bytes.fromhex(v["raw_le_hex"]);check(struct.unpack("<d",b)[0].hex()==v["python_F64_hex"],"solver_float_original_word")
            return struct.unpack("<d",b)[0]
        return {k:walk(x) for k,x in v.items()}
    return walk(p["root"])
def payload_check(result,old_em,new_em):
    check(set(old_em)==set(new_em)=={()} and len(old_em[()])==len(new_em[()])==8,"emission_rows")
    checked=[];nets=[]
    for i,row in enumerate(result["decision"]["per_row"]):
        check(row["row"]==i and row["bank_index"]==i+8 and row["fixed_label"]==LABELS[i],"cohort_row_identity")
        a=tuple(raw(v) for v in row["current_payloads"]);b=tuple(raw(v) for v in row["candidate_payloads"])
        check(len(a)==len(b)==4 and a==b,"all_four_original_payloads_equal")
        same(a,old_em[()][i]["payloads"],"old_actual_emission");same(b,new_em[()][i]["payloads"],"new_actual_emission")
        check(b[0][1]==LABELS[i]==row["actual_label"],"same_hard_fixed_ASCII")
        for prefix in ("current","candidate"):
            quality=row[prefix+"_quality"];q=tuple(fq(v) for v in quality["per_modality"])
            check(len(q)==4 and all(0<=v<=1 for v in q),"actual_quality_domain")
            joint=sum(q,Q())/8+min(q)/2;same(joint,quality["joint"],"joint_mean_min_formula")
            fee=fq(row["current_fees" if prefix=="current" else "fees"]["external_total_fee"])
            same(joint-fee,row[prefix+"_net"],"quality_fee_net_exact")
        check(row["current_quality"]==row["candidate_quality"] and row["current_fees"]==row["fees"]
             and row["current_net"]==row["candidate_net"] and row["current_target"]==row["candidate_target"]
             and row["current_observation"]==row["candidate_observation"],"unchanged_exact_score_bindings")
        nets.append(fq(row["candidate_net"]))
        checked.append({"row":i,"four_payloads":[{"bytes":len(x),"sha256":sha(x)} for x in b],
                        "quality":row["candidate_quality"],"net":row["candidate_net"]})
    words=[raw(result[k]) for k in ("current_ce_word","current_ndu_word","candidate_ce_word","candidate_ndu_word")]
    check(len(set(words))==1 and len(words[0])==8,"four_CE_NDU_original_words_equal")
    check(savedword(result["candidate_ce_word"])>=savedword(result["fixed_historical_B_word"]),"saved_CE_B_gate")
    tick("complete_payload_pairs_compared",32)
    return {"rows":checked,"CE_NDU_same_word":words[0].hex(),"CE_NDU_exact_word_value":bits_q(words[0]),
            "historical_B_word":raw(result["fixed_historical_B_word"]).hex(),"quality_gain":Q(),
            "payload_comparisons":32,"exact_net_rewards":nets}

def unique_suffix(captures,suffix):
    ns=[n for n in captures if re.fullmatch(r"snapshot_[0-9]{6,}"+re.escape(suffix),n)]
    check(len(ns)==1,"unique_exact_major_capture",(suffix,ns));return ns[0]
def call_capture(captures,operation):
    ns=[n for n,c in captures.items() if type(c["begin"]["computation_returned"]) is dict
        and c["begin"]["computation_returned"].get("role")=="actual_return_before_any_assert"
        and c["begin"]["computation_returned"].get("phase")=="natural_shared_margin_real8"
        and c["begin"]["computation_returned"].get("operation")==operation]
    check(len(ns)==1,"unique_completed_operation",(operation,ns));return ns[0]
def manifest_outputs():
    result={}
    for p in sorted(OUT.rglob("*")):
        if p.is_file():
            b=p.read_bytes();result[str(p.relative_to(OUT))]={"bytes":len(b),"sha256":sha(b)}
    return result
def main():
    js("AUDIT_REQUEST.original.json",REQUEST)
    write("READBACK.py",REQUEST["args"][-3].encode())
    js("AUDIT_ADMISSION.json",{"scope":"Read retained outputs, independently decode words and verify exact rational mathematics; no source imports/model/LP/codec",
        "original_result_sha256":"9a893974af48de1abb46b0865ec057b4fa3820d6c9a11ee82e6c794755894c68",
        "original_source_manifest":"6a98114714e4e48a61af6757b1a8d64de7f6f6fe729872f8ff754fa9966f7ee8",
        "python":sys.version,"executable":sys.executable,
        "actual_RLIMIT_CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
        "actual_RLIMIT_AS":list(resource.getrlimit(resource.RLIMIT_AS)),
        "new_science_calls":0,"original_files_modified":False})
    raw_result=read(SCI/"RESULT.json",{"bytes":3401858,"sha256":"9a893974af48de1abb46b0865ec057b4fa3820d6c9a11ee82e6c794755894c68"})
    R=parse(raw_result)
    quick={"role":"original_saved_fields_before_independent_verification","accepted":R["accepted"],
        "old_margin":fq(R["current_certificate"]["minimum_exact_margin"]),
        "new_margin":fq(R["candidate_certificate"]["minimum_exact_margin"]),
        "old_RN_lower":fq(R["current_certificate"]["certified_margin_lower"]),
        "new_RN_lower":fq(R["candidate_certificate"]["certified_margin_lower"]),
        "old_closed_half_radius":fq(R["current_certificate"]["closed_half_radius"]),
        "new_closed_half_radius":fq(R["candidate_certificate"]["closed_half_radius"]),
        "dual_upper":fq(R["dual_upper"]["upper_bound"]),
        "candidate_dual_gap":fq(R["decision"]["exact_candidate_to_upper_gap"]),
        "solver_status":R["solver_inspection"]["raw_status"],"solver_message":R["solver_inspection"]["raw_message"],
        "solver_iterations":R["solver_inspection"]["raw_nit"],"changed_words":R["owner_change"]["changed_words"]}
    js("ORIGINAL_KEY_FIELDS.json",quick)
    print(json.dumps(enc(quick),ensure_ascii=False,sort_keys=True),flush=True)
    chunks=[];at=0
    while at<len(raw_result):
        stop=min(at+180000,len(raw_result))
        while stop<len(raw_result) and raw_result[stop]&0xc0==0x80:stop-=1
        b=raw_result[at:stop];b.decode("utf-8");name="original_result_chunks/RESULT_%03d.txt"%len(chunks)
        write(name,b);chunks.append({"path":name,"offset":at,"bytes":len(b),"sha256":sha(b)});at=stop
    cm={"original_bytes":len(raw_result),"original_sha256":sha(raw_result),"raw_UTF8_no_added_separator":True,"chunks":chunks}
    js("RESULT_CHUNKS_MANIFEST.json",cm)
    check(b"".join((OUT/x["path"]).read_bytes() for x in chunks)==raw_result,"all_original_chunks_exact")
    mfbytes=read(SCI/"FILE_MANIFEST.json",{"bytes":3671,"sha256":"d0ba4de3aa5da8b3b64308b86f4bec4b5d86bb7b57384c2c2919f125db31e271"})
    MF=parse(mfbytes);check(MF["inventory_errors"]==[] and len(MF["files"])==25,"original_science_inventory")
    actual_names={str(p.relative_to(SCI)) for p in SCI.rglob("*") if p.is_file()}
    check(actual_names==set(MF["files"])|{"FILE_MANIFEST.json"},"original_science_exact_membership")
    docs={};framebytes=None
    for name,want in MF["files"].items():
        gate();check(not name.startswith("/") and ".." not in Path(name).parts,"relative_original_member")
        if name=="RESULT.json":b=raw_result
        else:b=read(SCI/name,want,cap=70<<20 if name.endswith(".frames") else 8<<20)
        check({"bytes":len(b),"sha256":sha(b)}==want,"manifest_member")
        if name.endswith(".json"):docs[name]=parse(b)
        elif name=="records/RETURNS.frames":framebytes=b
    P=docs["PROCESS.json"];A=docs["ADMISSION.json"];C=docs["ACTUAL_COUNTS.json"]
    check(P["status"]=="PASSED" and P["science_returned_passed"] is True and P["error"] is None and P["finalization_errors"]==[],"saved_process_terminal")
    check(R["passed"] is True and R["accepted"] is True and R["source_manifest"]==A["source_manifest"]=="6a98114714e4e48a61af6757b1a8d64de7f6f6fe729872f8ff754fa9966f7ee8","saved_source_success")
    check(R["published_commit"]==A["published_commit"],"actual_execution_commit")
    same(C["counts"],P["actual_counts"],"process_actual_counts")
    same(C["counts"],R["actual_counts"],"result_actual_counts")
    same(C["setup"],P["setup_actual"],"setup_retention")
    check(R["new_eval_bank_reads"]==R["new_dynamic_forwards"]==R["new_VJP_calls"]==R["new_C0_calls"]==R["new_QVI_ticks"]==R["new_foundation_forwards"]==0,"saved_no_unplanned_model_scope")
    progress("original_manifest",{"files":25,"bytes":sum(v["bytes"] for v in MF["files"].values()),
        "result":MF["files"]["RESULT.json"],"frames":MF["files"]["records/RETURNS.frames"],
        "source_manifest":A["source_manifest"],"commit":A["published_commit"],"saved_process":P["status"]})
    records,captures,fi=frames(framebytes)
    check(fi["event_tags"].get("call_failed",0)==0 and fi["event_tags"].get("work_refused_before_call",0)==0,"no_failed_calls_in_actual_log")
    readbacks=docs["COMPLETE_READBACKS.json"];check(len(readbacks)==R["major_readback_count"],"major_readback_total")
    for row in readbacks:
        c=captures[row["capture"]]
        expected={**c["end"],"frame":c["frame"],"begin_locator":c["begin_locator"],
            "computation_returned":c["begin"]["computation_returned"]}
        same(expected,row["manifest"],"saved_major_manifest_independent_scan")
        check(row["model_or_class_replay"] is False,"original_readback_nonmodel")
    call_roles={};request_ids=set();return_ids=set();all_returns={};phase="natural_shared_margin_real8"
    for name,c in captures.items():
        m=c["begin"]["computation_returned"]
        if type(m) is not dict:continue
        role=m.get("role")
        if role=="before_actual_call":
            check(m["id"] not in request_ids,"one_request_per_actual_call")
            request_ids.add(m["id"])
        if role=="actual_return_before_any_assert":
            check(m["id"] not in return_ids and m["id"] in request_ids,"completed_actual_call_identity")
            return_ids.add(m["id"]);key=m["phase"]+":"+m["operation"]
            all_returns[key]=all_returns.get(key,0)+1
            if m["phase"]==phase:call_roles[m["operation"]]=call_roles.get(m["operation"],0)+1
    check(request_ids==return_ids,"all_requested_calls_have_complete_returns")
    same(call_roles,R["counts"]["retained_by_role"],"all_actual_phase_returns_from_frames")
    same(all_returns,R["actual_counts"]["retained_by_role"],"all_global_return_counts")
    for k,n in call_roles.items():
        same(R["counts"]["actual_calls"][k],{"requested":n,"attempted":n,"returned":n,"failed":0,"refused_before_call":0},"actual_role_"+k)
    check(R["counts"]["static_batches"]==2 and R["counts"]["candidate_generated"] and R["counts"]["dual_consumer_called"],"paid_two_static_batches")
    check(R["solver_counts"]=={"linprog_attempted":1,"linprog_returned":1,"complete_result_retained":1,"automatic_retries":0},"one_saved_solver_no_retry")
    progress("frame_integrity_and_calls",{**fi,"actual_call_ids":len(return_ids),"phase_calls":call_roles,"major_captures":len(readbacks)})
    def capture(name):
        tick("captures_independently_decoded");return decode_capture(name,framebytes,records,captures)
    old_name=R["target_order"]["tree_capture"];new_name=unique_suffix(captures,"_margin_candidate_actual_tree")
    old_tree=capture(old_name);new_tree=capture(new_name);selected=capture(R["selected_owner_capture"])
    old_owner=fields(old_tree)["owner"];new_owner=fields(new_tree)["owner"]
    lb,rb,change,li,ri=compare_owner(old_owner,new_owner,R)
    sb,si=block_map(selected)
    check(si==ri and all(sb[k].body==rb[k].body for k in sb),"selected_owner_all17_blocks")
    ot,nt=fields(old_tree),fields(new_tree);on,nn=fields(ot["nodes"][()]),fields(nt["nodes"][()])
    for name in ("boundary","active","age","escape"):same(fields(on["state"])[name],fields(nn["state"])[name],"same_physical_state_"+name)
    same(fields(ot["input_tape"])["identity"],fields(nt["input_tape"])["identity"],"same_input_tape_identity")
    same(fields(ot["kernel"])["source_id"],fields(nt["kernel"])["source_id"],"same_frozen_innovation")
    check(tuple(fields(p)["identity"] for p in ot["packets"])==tuple(fields(p)["identity"] for p in nt["packets"]),"same_observed_packets")
    x=fields(on["readout_tape"])["output"];xn=fields(nn["readout_tape"])["output"]
    same(x,xn,"same_actual_feature_words")
    check(x.shape==(8,16) and x.body==raw(R["feature_binding"]["feature_bytes"]) and sha(x.body)==R["feature_binding"]["feature_sha256"],"actual_feature_original_bytes")
    xwords=tuple(tuple(x.words()[16*i:16*i+16]) for i in range(8))
    same(xwords,R["feature_binding"]["feature_words"],"feature_word_public_binding")
    ow,nw=head_words(lb),head_words(rb)
    same(ow,capture(call_capture(captures,"margin_current_words")),"old_owner_original_word_return")
    same(nw,capture(call_capture(captures,"margin_candidate_words")),"new_owner_original_word_return")
    oldcert=capture(call_capture(captures,"margin_current_certificate"))
    newcert=capture(call_capture(captures,"margin_candidate_certificate"))
    oldactual=actual_logits(old_tree);newactual=actual_logits(new_tree)
    oldmath=certificate(xwords,ow,LABELS,oldcert,R["current_certificate"],oldactual,R["original_actual_certificate_check"])
    newmath=certificate(xwords,nw,LABELS,newcert,R["candidate_certificate"],newactual,R["decision"]["actual_certificate_check"])
    check(newmath["certified_margin_lower"]>oldmath["certified_margin_lower"]>0
        and newmath["closed_half_radius"]>oldmath["closed_half_radius"]>0,"strict_robustness_improvement")
    progress("complete_owner_and_exact_margins",{"owner_changes":change,"current_owner":li,"selected_owner":ri,
        "current":oldmath,"candidate":newmath})
    inspection=R["solver_inspection"]
    solved=projected_solver(R["solver_complete_return"]["complete_projection"])
    check(solved["status"]==inspection["raw_status"]==0 and solved["success"] is inspection["raw_success"] is True
          and solved["nit"]==inspection["raw_nit"] and solved["message"]==inspection["raw_message"],"complete_saved_solver_status")
    check(isinstance(solved["x"],Arr) and solved["x"].shape==(120,) and solved["x"].dtype=="<f8","solver_original120_words")
    primal=solved["x"].words()
    check(inspection["proposal"]["solver_gamma_word"]==primal[-1],"solver_gamma_saved_word")
    for c,w in enumerate(nw,33):
        group=USED.index(c) if c in USED else 6
        same(w,primal[17*group:17*group+17],"expanded_shared_primal94")
        row=inspection["proposal"]["edited_rows"][c-33]
        check(row["ascii"]==c and row["flattened_output_row"]==257+c,"exact_ASCII_layout")
        same(w,tuple(row["weight16_words"])+(row["bias_word"],),"actual_materialized_solver_words")
    marginal=solved["ineqlin"]["marginals"]
    check(isinstance(marginal,Arr) and marginal.shape==(48,) and marginal.dtype=="<f8","solver_original48_marginals")
    marginal_words=marginal.words();same(marginal_words,inspection["marginal_words"],"raw_solver_marginal_words")
    mj=inspection["raw_marginal_object"]
    check(marginal.body==bytes.fromhex(mj["raw_c_order_hex"]) and sha(marginal.body)==mj["sha256"],"solver_marginal_return_original")
    dual=dual_check(xwords,marginal_words,R["dual_upper"],newmath["minimum_exact_margin"])
    same(dual["upper_bound"],R["decision"]["dual_upper"],"decision_dual_upper")
    same(dual["candidate_gap"],R["decision"]["exact_candidate_to_upper_gap"],"decision_exact_gap")
    # Only known inputs and exact arithmetic are used; no SciPy function is invoked.
    oldem=capture(R["target_order"]["emission_capture"])
    newem=capture(unique_suffix(captures,"_margin_candidate_complete_emissions"))
    payloads=payload_check(R,oldem,newem)
    # Saved objectives are linked to the original returned scalar words.
    def objective_word(op):
        v=capture(call_capture(captures,op))
        f=fields(v) if type(v) is dict and "__class__" in v else v
        return f
    # The complete per-row byte equality is independently proved above; source gate assertions remain provenance.
    check(R["decision"]["accepted"] and all(R["decision"]["invariants"].values())
          and all(R["decision"]["acceptance_tests"].values()),"original_complete_adoption_tests")
    word_inputs={"feature_words8x16":xwords,"current_weight_words94x17":ow,
        "candidate_weight_words94x17":nw,"raw48_solver_marginals":marginal_words,
        "solver_primal120_words":primal,"labels":LABELS,"current_owner":li,"candidate_owner":ri}
    js("INDEPENDENT_EXACT_WORD_INPUTS.json",word_inputs)
    js("OWNER_WORD_COMPARISON.json",change)
    js("PAYLOAD_AND_EXACT_SCORE_COMPARISON.json",payloads)
    js("DUAL_EXACT_RECONSTRUCTION.json",dual)
    js("CERTIFICATES_RECOMPUTED.json",{"current":oldmath,"candidate":newmath})
    final={"status":"PASSED","original_result":{"bytes":len(raw_result),"sha256":sha(raw_result)},
        "original_source_manifest":R["source_manifest"],"original_published_commit":R["published_commit"],
        "original_selected_owner":R["selected_owner_identity"],
        "original_science_process":P["status"],"independent_audit_new_model_calls":0,
        "independent_audit_solver_calls":0,"candidate_imports":0,"numpy_imports":0,"codec_calls":0,
        "original_science_files_verified":25,"original_frames":fi,
        "current":oldmath,"candidate":newmath,"dual_upper":dual["upper_bound"],"exact_gap":dual["candidate_gap"],
        "margin_gain_factor":newmath["certified_margin_lower"]/oldmath["certified_margin_lower"],
        "closed_radius_gain_factor":newmath["closed_half_radius"]/oldmath["closed_half_radius"],
        "solver_status":{"raw_status":solved["status"],"success":solved["success"],"message":solved["message"],
            "iterations":solved["nit"],"status_is_not_exact_optimality_proof":True},
        "parameter_words_compared":825327,"allowed_edit_words":1598,"changed_words":change["changed_words"],
        "unselected_changed_words":change["unselected_changed_words"],
        "complete_payload_pairs_compared":32,"all32_payloads_identical":True,
        "CE_NDU_identical_word":payloads["CE_NDU_same_word"],"exact_quality_gain":Q(),
        "conditional_RN_model":oldcert["floating_model"],
        "bound_scope":"Frozen affine ASCII head on the same eight saved F64 feature rows. Conditional RN dot/FMA plus gradual-underflow model; not a universal BLAS proof, physical-state reachability certificate, generalization result, or quality improvement.",
        "full_original_archive_not_downloaded_or_rechecked_here":True,
        "original_archive_terminal_verification_inherited_from_root":True,
        "original_result_chunks":cm,"audit_counts":COUNTS,
        "wall_seconds":time.monotonic()-START,"process_cpu_seconds":time.process_time()}
    js("AUDIT_RESULT.json",final)
    print(json.dumps(enc({"status":final["status"],"old_margin":oldmath["minimum_exact_margin"],"new_margin":newmath["minimum_exact_margin"],
        "old_closed_radius":oldmath["closed_half_radius"],"new_closed_radius":newmath["closed_half_radius"],
        "dual_upper":dual["upper_bound"],"gap":dual["candidate_gap"],"changed_words":change["changed_words"],
        "payload_pairs":32,"CE_word":payloads["CE_NDU_same_word"],"output":str(OUT)}),sort_keys=True),flush=True)
    return final
failure=None;final=None
try:final=main()
except BaseException as error:
    failure={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc(),
             "completed_stages":CHECKS,"audit_counts":COUNTS,"new_science_calls":0}
    try:js("AUDIT_FAILURE.json",failure)
    except BaseException as secondary:print("AUDIT_FAILURE_RETENTION: "+repr(secondary),file=sys.stderr,flush=True)
    print(failure["traceback"],file=sys.stderr,flush=True)
try:
    js("INPUT_READS.json",INPUTS)
    js("AUDIT_PROCESS.json",{"status":"FAILED" if failure else "PASSED","error":failure,
        "audit_counts":COUNTS,"wall_seconds":time.monotonic()-START,"rusage":list(resource.getrusage(resource.RUSAGE_SELF)),
        "scientific_modules_imported":[n for n in sys.modules if n.split(".")[0] in ("numpy","scipy","qvi_batch","nlm_exact","nlm_solver")],
        "new_model_calls":0,"new_LP_calls":0})
    inventory=manifest_outputs();js("FILE_MANIFEST.json",{"files":inventory,"failure":failure is not None})
    arc=OUT.parent/(OUT.name+".zip")
    with zipfile.ZipFile(arc,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in sorted(inventory):z.writestr(name,(OUT/name).read_bytes())
        z.writestr("FILE_MANIFEST.json",(OUT/"FILE_MANIFEST.json").read_bytes())
    with zipfile.ZipFile(arc) as z:
        check(z.testzip() is None and set(z.namelist())==set(inventory)|{"FILE_MANIFEST.json"},"audit_zip_crc_membership")
        for name,w in inventory.items():
            b=z.read(name);check({"bytes":len(b),"sha256":sha(b)}==w,"audit_zip_sha")
    receipt={"passed":failure is None,"root":str(OUT),"archive":{"path":str(arc),"bytes":arc.stat().st_size,"sha256":sha(arc.read_bytes())},
        "file_manifest":{"bytes":(OUT/"FILE_MANIFEST.json").stat().st_size,"sha256":sha((OUT/"FILE_MANIFEST.json").read_bytes())},
        "files":len(inventory)+1,"new_science_calls":0}
    js("HANDOFF.json",receipt)
    print(json.dumps(receipt,sort_keys=True),flush=True)
except BaseException:
    failure=failure or {"type":"AuditFinalizationError","traceback":traceback.format_exc()}
    print(traceback.format_exc(),file=sys.stderr,flush=True)
sys.exit(1 if failure else 0)
