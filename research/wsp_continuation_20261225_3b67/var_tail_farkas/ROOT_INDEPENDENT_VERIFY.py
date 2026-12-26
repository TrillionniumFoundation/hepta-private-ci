"""Independent standard-library check of saved low/high exact linear combinations.
Original solver/builders/models are never imported. World-to-matrix construction
and the earlier primary/center bounds are explicitly inherited.
"""
from fractions import Fraction as F
from pathlib import Path
import argparse,gzip,hashlib,io,json,math,os,re,resource,signal,stat,struct,sys,time,traceback
Z=F(0)
N,T,NE,NU=1469,1468,401,43
HERE=Path(__file__).resolve().parent
P={}
R={}
C={"matrix_decodes":0,"vector_decodes":0,"columns":0,"sparse_terms":0,"rhs_terms":0,
   "json_rationals":0,"LP":0,"model":0,"BP":0,"policy":0,"new_world":0,"new_eta":0}

def need(ok,message):
    if not ok:raise ValueError(message)

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def canonical(value):
    return (json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,
                       separators=(",",":"))+"\n").encode()

def parse(raw):
    def pairs(items):
        out={}
        for k,v in items:
            need(k not in out,"duplicate JSON key");out[k]=v
        return out
    def bad(_x):raise ValueError("nonfinite JSON constant")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)

def regular(path):
    path=Path(path)
    need(path.is_absolute() and path.resolve()==path,"absolute non-symlink input")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW);s=os.fstat(fd)
    if not(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=64<<20):
        os.close(fd);raise ValueError("bounded regular single-link input")
    return os.fdopen(fd,"rb")

def filepin(path):
    h=hashlib.sha256();size=0
    with regular(path) as f:
        for b in iter(lambda:f.read(1<<20),b""):h.update(b);size+=len(b)
    return {"bytes":size,"sha256":h.hexdigest()}

def ip(role):
    return {k:P["inputs"][role][k] for k in ("bytes","sha256")}

def read(role):
    with regular(P["inputs"][role]["path"]) as f:b=f.read((64<<20)+1)
    need(pin(b)==ip(role),"input identity: "+role)
    return b

def obj(role):return parse(read(role))

def allpins():
    result={}
    for role,item in P["inputs"].items():
        actual=filepin(item["path"]);need(actual==ip(role),"before/after pin: "+role)
        result[role]=actual
    return result

def checkq(q):
    need(type(q) is F and max(abs(q.numerator).bit_length(),q.denominator.bit_length())<=65536,
         "rational extent")
    return q

def qb(q):
    checkq(q);n,d=abs(q.numerator),q.denominator
    a=n.to_bytes(max(1,(n.bit_length()+7)//8),"big")
    b=d.to_bytes(max(1,(d.bit_length()+7)//8),"big")
    return struct.pack(">BII",int(q<0),len(a),len(b))+a+b

def endpoints(q):
    n,d=q.numerator<<64,q.denominator
    return [n//d,-((-n)//d)]

def q(obj):
    need(isinstance(obj,dict) and type(obj.get("negative")) is bool,"rational object/sign")
    for key in ("numerator_hex","denominator_hex"):
        value=obj.get(key)
        need(isinstance(value,str) and len(value)<=16384 and
             re.fullmatch(r"0|[1-9a-f][0-9a-f]*",value) is not None,"canonical hex")
    n,d=int(obj["numerator_hex"],16),int(obj["denominator_hex"],16)
    need(d>0 and math.gcd(n,d)==1 and not(n==0 and obj["negative"]),"reduced signed rational")
    value=checkq(F(-n if obj["negative"] else n,d))
    need(hashlib.sha256(qb(value)).hexdigest()==obj["sha256"],"rational binary hash")
    need(type(obj["Q64"]) is list and len(obj["Q64"])==2 and
         all(type(v) is int for v in obj["Q64"]) and obj["Q64"]==endpoints(value),"exact Q64")
    C["json_rationals"]+=1
    return value

def record(q):
    return {"negative":q<0,"numerator_hex":format(abs(q.numerator),"x"),
            "denominator_hex":format(q.denominator,"x"),
            "sha256":hashlib.sha256(qb(q)).hexdigest(),
            "Q64":[str(v) for v in endpoints(q)],"display":float(q)}

class Binary:
    def __init__(self,data):self.data=memoryview(data);self.i=0
    def take(self,n):
        need(type(n) is int and 0<=n<=len(self.data)-self.i,"bounded binary field")
        end=self.i+n;b=self.data[self.i:end];self.i=end;return b
    def unpack(self,fmt):return struct.unpack(fmt,self.take(struct.calcsize(fmt)))
    def fraction(self):
        sign,na,nb=self.unpack(">BII")
        need(sign<=1 and 1<=na<=8192 and 1<=nb<=8192,"binary rational extent")
        a,b=self.take(na),self.take(nb)
        need((na==1 or a[0]!=0) and (nb==1 or b[0]!=0),"minimal binary integers")
        n,d=int.from_bytes(a,"big"),int.from_bytes(b,"big")
        need(d>0 and math.gcd(n,d)==1 and not(sign and n==0),"canonical binary rational")
        return checkq(F(-n if sign else n,d))
    def finish(self):need(self.i==len(self.data),"no binary trailer")

def expand(role,expected):
    raw=read(role)
    with gzip.GzipFile(fileobj=io.BytesIO(raw),mode="rb") as f:
        data=f.read(expected["bytes"]+1)
        need(len(data)==expected["bytes"] and f.read(1)==b"","bounded complete gzip")
    need(pin(data)==expected,"uncompressed identity")
    return data

def matrix(role,descriptor):
    need(descriptor["stored"]==ip(role) and descriptor["gzip"] is True,"matrix lineage")
    decoder=Binary(expand(role,descriptor["uncompressed"]))
    magic=b"HEPTA-VAR-INTERVAL-OUTER-LP-V1\0"
    need(bytes(decoder.take(len(magic)))==magic and
         decoder.unpack(">4I")==(N,T,NE,NU),"matrix format/dimensions")
    columns=[[] for _ in range(N)];rows=[]
    for count in (NE,NU):
        labels=set()
        for _ in range(count):
            size,=decoder.unpack(">I");need(1<=size<=100,"label extent")
            label=bytes(decoder.take(size)).decode("ascii")
            need(label not in labels,"unique group label");labels.add(label)
            rhs=decoder.fraction();nz,=decoder.unpack(">I");need(nz<=N,"row extent")
            terms={};previous=-1;row_index=len(rows)
            for _ in range(nz):
                j,=decoder.unpack(">I");need(previous<j<N,"ordered unique columns")
                coefficient=decoder.fraction();need(coefficient!=0,"nonzero entry")
                terms[j]=coefficient;columns[j].append((row_index,coefficient));previous=j
            rows.append((label,rhs,terms))
    decoder.finish()
    by={label:i for i,(label,_,_) in enumerate(rows[NE:])}
    gains=[by[s] for s in ("fixed_hinge_gain_0","fixed_hinge_gain_1")]
    mass=by["proved_nonnegative_mass_at_most8"]
    need(rows[NE+mass][1]==8 and rows[NE+mass][2]=={j:F(1) for j in range(T)},
         "original mass row RHS8")
    for i,(_,_,terms) in enumerate(rows):
        target=F(1) if i>=NE and i-NE in gains else Z
        need(terms.get(T,Z)==target,"only gain rows contain free tau")
    C["matrix_decodes"]+=1
    return {"rows":rows,"columns":columns,"gains":gains,"mass":mass,
            "compressed":ip(role),"canonical":descriptor["uncompressed"],
            "nnz":sum(map(len,columns))}

def vector(role,descriptor):
    need(descriptor["stored"]==ip(role) and descriptor["gzip"] is True,"vector lineage")
    decoder=Binary(expand(role,descriptor["uncompressed"]))
    magic=b"HEPTA-EXACT-RATIONAL-VECTOR-V1\0"
    need(bytes(decoder.take(len(magic)))==magic and decoder.unpack(">I")==(N,),
         "vector format/extent")
    values=[decoder.fraction() for _ in range(N)];decoder.finish()
    C["vector_decodes"]+=1
    return values

def weights(role,descriptor,keys):
    need(descriptor["stored"]==ip(role) and descriptor["uncompressed"]==ip(role)
         and descriptor["gzip"] is False,"weight lineage")
    data=obj(role);a,b=keys
    need(len(data[a])==NE and len(data[b])==NU,"full weight domains")
    return data,[q(v) for v in data[a]],[q(v) for v in data[b]]

def combine(problem,weights):
    need(len(weights)==NE+NU,"row-weight extent")
    values=[]
    # Independently traverse each transposed sparse column; do not call original core.
    for terms in problem["columns"]:
        value=Z
        for i,coefficient in terms:value+=coefficient*weights[i]
        values.append(checkq(value));C["columns"]+=1;C["sparse_terms"]+=len(terms)
    rhs=Z
    for (_,bound,_),weight in zip(problem["rows"],weights):
        rhs+=bound*weight;C["rhs_terms"]+=1
    return values,checkq(rhs)

def arm(problem,name,high=False):
    cert=obj(name+"_certificate")
    before_key,after_key=(("normalized_dual","repaired_dual") if high else ("normalized","repaired"))
    keys_before=("equality_duals","normalized_inequality_duals") if high else ("y","w")
    keys_after=("equality_duals","inequality_duals") if high else ("y","w")
    original,y,w=weights(name+"_weights_before",cert[before_key],keys_before)
    repaired,yy,ww=weights(name+"_weights_after",cert[after_key],keys_after)
    need(y==yy and all(v>=0 for v in w+ww),"equality identity/inequality signs")
    target=F(1) if high else Z
    need(sum((w[i] for i in problem["gains"]),Z)==target and
         sum((ww[i] for i in problem["gains"]),Z)==target,"gain normalization")
    if not high:
        need(all(w[i]==ww[i]==0 for i in problem["gains"]),"zero Farkas gain weights")
        need(sum((abs(v) for v in y),Z)+sum(w,Z)<=1,"low proposal normalization")
    before,rhs_before=combine(problem,y+w);after,rhs_after=combine(problem,yy+ww)
    need(before==vector(name+"_columns_before",cert["columns_before"]) and
         after==vector(name+"_columns_after",cert["columns_after"]),"all exact saved columns")
    epsilon=checkq(max(Z,-min(before[:T])))
    need(all(ww[i]==w[i]+(epsilon if i==problem["mass"] else Z) for i in range(NU)),
         "mass-only repair")
    need(before[T]==after[T]==target and min(after[:T])>=0,"exact tau and column signs")
    need(all(after[j]==before[j]+epsilon for j in range(T)) and
         rhs_after==rhs_before+8*epsilon,"exact repaired column/RHS identities")
    if high:
        need(cert["verified"] is True and q(cert["bound"])==rhs_after<0,"negative high upper")
        mapping={"free_tau_column":F(1),"minimum_before":min(before[:T]),
                 "minimum_after":min(after[:T]),"mass_dual_added":epsilon,"upper_added":8*epsilon}
        need(repaired["mass_row"]==problem["mass"] and
             q(repaired["mass_weight_added"])==epsilon and
             q(repaired["RHS_added"])==8*epsilon and
             q(repaired["RHS_before"])==rhs_before,"saved high repair")
    else:
        need(cert["valid_nonnegative_linear_combination"] is True and
             cert["contradiction"]==(rhs_after<0),"low validity/contradiction")
        mapping={"rhs":rhs_after,"free_tau_coefficient":Z,"minimum_column_before":min(before[:T]),
                 "minimum_column_after":min(after[:T]),"mass_repair":epsilon}
        need(repaired["mass_row"]==problem["mass"] and q(repaired["repair"])==epsilon and
             q(repaired["rhs_before"])==rhs_before and
             q(repaired["rhs_after_expected"])==rhs_after,"saved low repair")
    need(all(q(cert[key])==value for key,value in mapping.items()),"saved scalar identities")
    R["arms"].append({"arm":name,"passed":True,"tau":str(target),"columns":N,
        "before_after_all_equal":True,"rhs_before":record(rhs_before),"rhs_after":record(rhs_after),
        "minimum_before":record(min(before[:T])),"minimum_after":record(min(after[:T])),
        "mass_repair":record(epsilon),"strict_negative_rhs":rhs_after<0,"original_record":ip(name+"_certificate")})
    return rhs_after

def linkage():
    lp,lr,op,old=obj("low_protocol"),obj("low_result"),obj("interval_protocol"),obj("interval_result")
    need(lr["status"]=="completed_exact_low_infeasibility" and lr["inputs_after_verified"]
         and lr["low_exactly_empty"],"successful low record")
    need(old["status"]=="completed_exact_upper_with_full_cover" and old["inputs_after_verified"],
         "successful prior interval record")
    for name,protocol,result in (("low",lp,lr),("interval",op,old)):
        need(result["protocol"]==ip(name+"_protocol") and result["source"]==protocol["sources"],
             "original source/protocol linkage")
        after=obj(name+"_sources_after")
        need(len(after)==len(protocol["sources"]) and
             {v["name"] for v in after}==set(protocol["sources"]),"source after domain")
        for v in after:
            need(v["verified"] and {k:v[k] for k in ("bytes","sha256")}==
                 protocol["sources"][v["name"]]==ip(name+".source."+v["name"]),
                 "original reopened source after identity")
        ledger=[parse(line) for line in read(name+"_inputs_after").splitlines()]
        need(len(ledger)==len(protocol["inputs"]) and
             {v["name"] for v in ledger}==set(protocol["inputs"]),"input after domain")
        for v in ledger:
            need(v["verified"] and v["actual"]==v["expected"]==protocol["inputs"][v["name"]],
                 "original input after receipt")
        if name=="low":
            need(ledger==result["after_input_results"],"embedded low after receipt")
            for filename,expected in protocol["inputs"].items():
                need(ip("low.input."+filename)==expected,"reopened low original inputs")
    need(lp["inputs"]["INTERVAL_RESULT.json"]==ip("interval_result") and
         lp["inputs"]["INTERVAL_PROTOCOL.json"]==ip("interval_protocol") and
         lp["inputs"]["HIGH_DUAL_CERTIFICATE.json"]==ip("high_certificate"),"inherited source linkage")
    cover=obj("support")
    need(cover=={"high_count":7,"low_count":184,"point_count":1,
                 "saved_support_records_checked":192,"new_eta_objective_or_dual_evaluations":0},
         "retained complete support cover")
    need(lr["counts"]["LP_dispatches"]==lr["counts"]["LP_returns"]==1 and
         lr["counts"]["dual_columns"]==5876 and lr["counts"]["original_interval_matrices_decoded"]==1,
         "saved science counters")
    return lp,lr,op,old,cover

def evaluate():
    lp,lr,op,old,cover=linkage()
    low_art=obj("low_artifacts")["artifacts"]
    interval_art=obj("interval_artifacts")["artifacts"]
    for role,filename,which in P["artifact_bindings"]:
        need(which in ("low","interval"),"artifact source domain")
        selected=low_art if which=="low" else interval_art
        need(ip(role)==selected[filename]["stored"],"original artifact binding: "+role)
    low_desc=interval_art["secondary_below1_MATRIX.private.bin.gz"]
    need(low_desc["uncompressed"]==lp["matrix_uncompressed"],"original low canonical pin")
    low=matrix("low_matrix",low_desc)
    ra=arm(low,"analytic");rn=arm(low,"numerical")
    need(ra>=0 and rn<0,"failed analytic arm preserved, strict numerical contradiction")
    R["matrices"].append({"name":"low",**{k:low[k] for k in ("compressed","canonical","nnz")}})
    del low
    high=matrix("high_matrix",interval_art["secondary_above1_MATRIX.private.bin.gz"])
    rh=arm(high,"high",True)
    R["matrices"].append({"name":"high",**{k:high[k] for k in ("compressed","canonical","nnz")}})
    del high
    for i,name in enumerate(("analytic","numerical")):
        need(lr["arms"][i]==obj(name+"_certificate"),"low original result/arm identity")
    branches={v["name"]:v for v in old["branches"]}
    need(branches["secondary_above1"]["dual"]==obj("high_certificate"),"high branch linkage")
    og,inherited_bounds,ng=obj("interval_global"),obj("low_inherited"),obj("low_global")
    center,primary=q(old["center_upper"]),q(old["inherited_primary_upper"])
    need(primary>=center>=0 and q(og["upper"])==q(old["new_global_upper"])==primary and
         q(og["center_upper"])==center and og["all_inputs_after_verified"],"old upper linkage")
    need(q(branches["secondary_above1"]["upper"])==min(primary,rh),"old high cap")
    need(lr["inherited"]==inherited_bounds and q(inherited_bounds["center_upper"])==center and q(inherited_bounds["high_upper"])==rh
         and q(inherited_bounds["primary_upper"])==q(inherited_bounds["previous_global_upper"])==primary and
         inherited_bounds["inherited_support_cover"]==cover,"new inherited bounds")
    final=max(Z,center,rh)
    need(final==center and q(lr["new_global_upper"])==q(ng["upper"])==final and
         q(ng["inherited_center"])==center and q(ng["inherited_high"])==rh and
         ng["low_exactly_empty"] and ng["all_after_gates_passed"] and
         ng["true_optimum_zero_claim"] is False,"new global upper assembly")
    need(C["matrix_decodes"]==2 and C["vector_decodes"]==6 and C["columns"]==6*N,
         "frozen audit calculation count")
    R["conclusion"]={"low_matrix_exactly_empty":True,"high_upper_independently_verified":True,
        "inherited_primary":record(primary),"inherited_center":record(center),
        "new_global_upper":record(final),"support_cover_inherited":cover,
        "true_optimum_exactly_zero_proved":False,"world_to_matrix_construction_inherited":True,
        "primary_all_eta_screen_inherited":True,"center_dual_arithmetic_inherited":True,
        "baseline_feasibility_inherited":True,"new_generalization_or_trading_claim":False}

def write(path,value):
    data=canonical(value);need(len(data)<=1<<20,"bounded output")
    with Path(path).open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
    fd=os.open(Path(path).parent,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return pin(data)

def main():
    global P
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol",type=Path,required=True)
    parser.add_argument("--protocol-sha256",required=True)
    args=parser.parse_args()
    need(sys.flags.isolated,"isolated interpreter")
    raw=args.protocol.read_bytes()
    need(hashlib.sha256(raw).hexdigest()==args.protocol_sha256,"protocol hash")
    P=parse(raw)
    need(P["schema"]=="hepta.root-independent-var-audit.v1" and P["status"]=="frozen",
         "frozen root protocol")
    need(args.protocol.absolute()==HERE/"PROTOCOL.json" and
         filepin(Path(__file__))==P["source"],"owned protocol and verifier source")
    os.umask(0o077)
    out=HERE/"results_q1";out.mkdir(mode=0o700,exist_ok=False)
    wall,cpu=time.monotonic(),time.process_time();code=1
    R.update(schema="hepta.root-independent-var-audit-result.v1",status="running",
        source=P["source"],protocol=pin(raw),arms=[],matrices=[],counts=C,
        all_before_after_verified=False,scope=P["scope"],conclusion=None)
    try:
        resource.setrlimit(resource.RLIMIT_CPU,(45,50))
        resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
        resource.setrlimit(resource.RLIMIT_FSIZE,(1<<20,1<<20))
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        def expire(_s,_f):raise TimeoutError("independent exact audit deadline")
        signal.signal(signal.SIGALRM,expire);signal.signal(signal.SIGXCPU,expire);signal.alarm(60)
        R["resource_readback"]={"CPU":list(resource.getrlimit(resource.RLIMIT_CPU)),
            "AS":list(resource.getrlimit(resource.RLIMIT_AS)),"requested_outer":P["outer_requests"],
            "outer_enforcement_claim":False,"python":sys.version}
        def guard(event,_args):
            if event in ("socket.connect","socket.connect_ex","socket.bind","socket.getaddrinfo",
                         "subprocess.Popen","os.posix_spawn","os.fork","os.forkpty"):
                raise RuntimeError("AUDIT_NETWORK_OR_CHILD_FORBIDDEN:"+event)
        sys.addaudithook(guard)
        before=allpins();write(out/"INPUTS_BEFORE.json",before)
        evaluate()
        after=allpins()
        need(before==after and args.protocol.read_bytes()==raw and filepin(Path(__file__))==P["source"],
             "all sources/inputs/protocol unchanged")
        write(out/"INPUTS_AFTER.json",after)
        R["all_before_after_verified"]=True;R["status"]="passed";code=0
    except BaseException as e:
        R.update(status="failed_preserved",conclusion=None,
                 error={"type":type(e).__name__,"message":str(e),"traceback":traceback.format_exc()})
    finally:
        signal.alarm(0)
        R["wall_seconds_before_result"]=time.monotonic()-wall
        R["CPU_seconds_before_result"]=time.process_time()-cpu
        R["max_RSS_KiB"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        result=write(out/"RESULT.json",R)
        print(json.dumps({"status":R["status"],"RESULT":result,"counts":C,
            "wall_seconds_through_result":time.monotonic()-wall,
            "CPU_seconds_through_result":time.process_time()-cpu,"automatic_retry":False},
            sort_keys=True),flush=True)
    return code

if __name__=="__main__":
    raise SystemExit(main())
