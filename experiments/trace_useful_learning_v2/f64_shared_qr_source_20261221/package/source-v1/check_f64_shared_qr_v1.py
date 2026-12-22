#!/usr/bin/env python3
"""Independent exact-moment qualification of saved binary64 coefficients.
No factorization, fit, native forward, target generation or helper import.
"""
from fractions import Fraction as Q
from pathlib import Path, PurePosixPath
import hashlib,json,math,os,stat,struct,sys,time,traceback
N=2560
P=23
CELLS=(4,5,6,7)
GAINS=(6,7)
FREE=tuple(j for j in range(P) if j not in GAINS)
FLOOR=Q.from_float(1.0e-8)
FLOOR_BITS=struct.unpack("<Q",struct.pack("<d",1.0e-8))[0]
RESIDUAL_LIMIT=Q(1,1<<32)
EXCESS_LIMIT=Q(1,1<<40)
MAX_FILE=4*1024*1024
MAX_FRACTION_BITS=32768
if not __debug__:
    raise RuntimeError("optimized Python is outside this checker contract")
if hasattr(sys,"set_int_max_str_digits"):
    sys.set_int_max_str_digits(10000)

def object_no_duplicates(pairs):
    result={}
    for key,value in pairs:
        if key in result: raise ValueError("duplicate JSON key: "+key)
        result[key]=value
    return result

def parse(raw):
    return json.loads(raw,object_pairs_hook=object_no_duplicates,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite JSON "+value)))

def read_regular(path):
    fd=os.open(path,os.O_RDONLY|getattr(os,"O_NOFOLLOW",0))
    try:
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or not 0<=before.st_size<=MAX_FILE:
            raise ValueError("regular-file extent: "+str(path))
        chunks=[]
        remaining=before.st_size
        while remaining:
            chunk=os.read(fd,min(65536,remaining))
            if not chunk: raise ValueError("short read")
            chunks.append(chunk);remaining-=len(chunk)
        if os.read(fd,1): raise ValueError("file grew")
        after=os.fstat(fd)
        if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):
            raise ValueError("file changed during read")
        return b"".join(chunks)
    finally: os.close(fd)

def safe_relative(text):
    p=PurePosixPath(text)
    if not isinstance(text,str) or p.is_absolute() or ".." in p.parts or str(p)!=text:
        raise ValueError("unsafe relative path")
    return text

def integer(text):
    if not isinstance(text,str) or not 1<=len(text)<=8192:
        raise ValueError("bounded decimal integer")
    value=int(text)
    if str(value)!=text: raise ValueError("noncanonical integer")
    return value

def exact_record(value):
    return {"numerator":str(value.numerator),"denominator":str(value.denominator)}

def power2(exponent):
    if not isinstance(exponent,int) or isinstance(exponent,bool) or abs(exponent)>8192:
        raise ValueError("power-of-two bound")
    return Q(1<<exponent) if exponent>=0 else Q(1,1<<(-exponent))

def ordered_float_key(bits):
    return ((~bits)&((1<<64)-1)) if bits>>63 else bits|(1<<63)

class Book:
    def __init__(self,out):
        self.out=out
        self.counts={}
        self.checks=[]
        self.stages=[]
        self.loaded={}
        self.started_wall=time.monotonic()
        self.started_cpu=time.process_time()
    def add_count(self,name,n=1):
        self.counts[name]=self.counts.get(name,0)+n
    def check(self,name,ok,detail=None):
        entry={"name":name,"ok":bool(ok)}
        if detail is not None: entry["detail"]=detail
        self.checks.append(entry)
        return bool(ok)
    def require(self,name,ok):
        if not self.check(name,ok): raise ValueError(name)
    def read(self,path,expected=None):
        raw=read_regular(path)
        identity={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
        if expected is not None:
            self.require("input pin "+str(path),identity["bytes"]==expected["bytes"] and identity["sha256"]==expected["sha256"])
        key=str(path)
        if key in self.loaded:
            self.require("repeated read identity "+key,self.loaded[key]==identity)
        self.loaded[key]=identity
        self.add_count("bytes_read",len(raw));self.add_count("file_reads")
        return raw
    def write(self,relative,value):
        raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        if len(raw)>MAX_FILE: raise ValueError("output file cap")
        path=self.out/safe_relative(relative)
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        self.add_count("bytes_written",len(raw));self.add_count("files_written")
    def q(self,value):
        self.add_count("fraction_results")
        if max(abs(value.numerator).bit_length(),value.denominator.bit_length())>MAX_FRACTION_BITS:
            raise ValueError("fraction bit budget")
        return value
    def fraction_record(self,value):
        if not isinstance(value,dict): raise ValueError("rational record type")
        n=integer(value["numerator"]);d=integer(value["denominator"])
        if d<=0: raise ValueError("rational denominator")
        result=self.q(Q(n,d))
        if result.numerator!=n or result.denominator!=d:
            raise ValueError("noncanonical rational")
        return result
    def add(self,a,b):
        self.add_count("rational_adds");return self.q(a+b)
    def sub(self,a,b):
        self.add_count("rational_subtracts");return self.q(a-b)
    def mul(self,a,b):
        self.add_count("rational_products");return self.q(a*b)
    def div(self,a,b):
        self.add_count("rational_divisions");return self.q(a/b)
    def dot(self,a,b):
        if len(a)!=len(b):raise ValueError("dot arity")
        result=Q(0)
        self.add_count("dot_calls")
        for left,right in zip(a,b):
            self.add_count("dot_terms")
            result=self.add(result,self.mul(left,right))
        return result
    def sum_abs(self,values):
        result=Q(0)
        for value in values:result=self.add(result,abs(value))
        return result
    def stage(self,name,began_wall,began_cpu,before):
        self.stages.append({"stage":name,"wall_seconds":time.monotonic()-began_wall,
          "cpu_seconds":time.process_time()-began_cpu,
          "counts_delta":{k:v-before.get(k,0) for k,v in self.counts.items()}})
    def finish_rechecks(self):
        for path,expected in tuple(self.loaded.items()):
            raw=read_regular(path)
            self.check("post identity "+path,len(raw)==expected["bytes"] and hashlib.sha256(raw).hexdigest()==expected["sha256"])
            self.add_count("post_bytes_read",len(raw));self.add_count("post_file_reads")

def full_moment(K,q,c,d,dy,theta,b):
    w=[b.mul(theta[j],power2(dy-d[j])) for j in range(P)]
    Kw=[b.dot(row,w) for row in K]
    rho=[b.sub(q[j],Kw[j]) for j in range(P)]
    inner=b.add(b.sub(c,b.mul(Q(2),b.dot(q,w))),b.dot(w,Kw))
    sse=b.mul(inner,power2(-2*dy))
    b.add_count("full_moment_evaluations")
    return sse,w,rho

def normalized_residual(K,q,d,dy,theta,rho,e,ey,mask,b):
    k_norm=Q(0)
    for i in range(P):
        row=[b.mul(K[i][j],power2(-d[i]-d[j]-e[i]-e[j])) for j in range(P)]
        k_norm=max(k_norm,b.sum_abs(row))
    q_norm=max(abs(b.mul(q[i],power2(-d[i]-dy-e[i]-ey))) for i in range(P))
    u_norm=max(abs(b.mul(theta[j],power2(e[j]-ey))) for j in range(P))
    free=[j for j in range(P) if not ((j==6 and mask&1) or (j==7 and mask&2))]
    numerator=max(abs(b.mul(rho[j],power2(-d[j]-dy-e[j]-ey))) for j in free)
    denominator=b.add(b.mul(k_norm,u_norm),q_norm)
    if denominator==0:
        b.require("zero normal-residual denominator implies zero numerator",numerator==0)
        ratio=Q(0)
    else:ratio=b.div(numerator,denominator)
    return ratio,numerator,denominator

def delta_quadratic(K,d,dy,theta,oracle_theta,b):
    delta=[b.mul(b.sub(theta[j],oracle_theta[j]),power2(dy-d[j])) for j in range(P)]
    product=[b.dot(row,delta) for row in K]
    b.add_count("delta_quadratic_evaluations")
    return b.mul(b.dot(delta,product),power2(-2*dy))

def read_coefficients(path,b,expected=None):
    raw=b.read(path,expected)
    b.require("coefficient extent "+str(path),len(raw)==P*8)
    floats=struct.unpack("<"+"d"*P,raw)
    b.require("finite coefficients "+str(path),all(math.isfinite(v) for v in floats))
    bits=struct.unpack("<"+"Q"*P,raw)
    values=[b.q(Q.from_float(v)) for v in floats]
    b.add_count("binary64_coefficients_decoded",P)
    return raw,values,bits

EXPECTED_CLOSURE_SHA="d8d20a28f0515c316c854cc48542a38a4eaab37a8fb0f386f66d52b33e331a63"
ORIGINAL_MANIFEST={"bytes":32075,"sha256":"8a44f2651088dad16db47c81368fb810fc4c12898d7c5e0941eb5e6ba106d581"}
REFERENCE="reference/original-sse/"

class Bundle:
    def __init__(self,root,b):
        self.root=root;self.b=b
        raw=b.read(root/"INPUT_CLOSURE.json")
        b.require("frozen input closure SHA",hashlib.sha256(raw).hexdigest()==EXPECTED_CLOSURE_SHA)
        closure=parse(raw)
        b.require("byte-only input closure",closure["status"]=="BYTE_PREPARATION_ONLY" and closure["solver_calls"]==0 and closure["model_calls"]==0 and closure["target_calls"]==0 and closure["feature_products"]==0)
        entries=closure["original_files"]+closure["rows"]
        b.require("bounded exact closure member count",len(entries)==71)
        self.pins={}
        for entry in entries:
            rel=safe_relative(entry["path"])
            b.require("distinct closure path "+rel,rel not in self.pins)
            b.require("bounded closure entry "+rel,isinstance(entry["bytes"],int) and 0<=entry["bytes"]<=MAX_FILE and len(entry["sha256"])==64)
            self.pins[rel]=entry
        manifest=parse(b.read(root/REFERENCE/"PACKAGE_MANIFEST.json",ORIGINAL_MANIFEST))
        old={entry["path"]:entry for entry in manifest["files"]}
        b.require("distinct original manifest entries",len(old)==len(manifest["files"]))
        for entry in closure["original_files"]:
            rel=entry["path"]
            b.require("original prefix "+rel,rel.startswith(REFERENCE))
            original=old[rel[len(REFERENCE):]]
            b.require("original-to-closure identity "+rel,entry["bytes"]==original["bytes"] and entry["sha256"]==original["sha256"])
            b.read(root/rel,entry)
        b.require("exact four input row identities",[entry["cell"] for entry in closure["rows"]]==list(CELLS))
        for entry in closure["rows"]:
            b.require("packed input extent "+entry["path"],entry["bytes"]==N*(P+1)*8 and entry["rows"]==N and entry["columns_including_target"]==P+1)
            b.read(root/entry["path"],entry)
    def raw(self,rel):
        relative=REFERENCE+safe_relative(rel)
        return self.b.read(self.root/relative,self.pins[relative])
    def json(self,rel):
        return parse(self.raw(rel))

def parse_moments(value,b):
    d=value["column_exponents"];dy=value["target_exponent"]
    b.require("moment exponent arity",len(d)==P)
    b.require("bounded integer moment exponents",all(type(v) is int and abs(v)<=4096 for v in d+[dy]))
    b.require("moment matrix shape",len(value["K"])==P and all(len(row)==P for row in value["K"]))
    b.require("moment RHS shape",len(value["q"])==P)
    K=[[b.q(Q(integer(x))) for x in row] for row in value["K"]]
    q=[b.q(Q(integer(x))) for x in value["q"]];c=b.q(Q(integer(value["c"])))
    b.require("moment symmetry",all(K[i][j]==K[j][i] for i in range(P) for j in range(P)))
    b.require("nonnegative target energy",c>=0)
    return K,q,c,d,dy

def decoded_oracle(value,b,mask):
    b.require("oracle coefficient/rho/weight arity",all(len(value[name])==P for name in ("coefficients","rho","scaled_weights")))
    theta=[b.fraction_record(x) for x in value["coefficients"]]
    b.require("oracle floor identity",b.fraction_record(value["gain_floor"])==FLOOR)
    b.require("oracle active equalities",all(theta[j]==FLOOR for k,j in enumerate(GAINS) if mask&(1<<k)))
    return theta

def qualify_face(bundle,native,cell,mask,moments,exponents,b):
    began_wall=time.monotonic();began_cpu=time.process_time();before=b.counts.copy()
    K,q,c,d,dy=moments
    relative=f"execution-v1/cell_{cell}/mask_{mask}/"
    oracle=bundle.json(relative+"RATIONAL_SOLUTION.json")
    old_float=bundle.json(relative+"FLOAT_CANDIDATE.json")
    old_bytes=bundle.raw(relative+"COEFFICIENTS.f64le")
    b.require(f"old float extent c{cell}m{mask}",len(old_bytes)==P*8)
    old_bits=struct.unpack("<"+"Q"*P,old_bytes)
    theta_oracle=decoded_oracle(oracle,b,mask)
    oracle_sse,oracle_w,oracle_rho=full_moment(K,q,c,d,dy,theta_oracle,b)
    b.check(f"oracle SSE exact c{cell}m{mask}",oracle_sse==b.fraction_record(oracle["SSE"]))
    b.check(f"oracle scaled weights exact c{cell}m{mask}",oracle_w==[b.fraction_record(x) for x in oracle["scaled_weights"]])
    b.check(f"oracle rho exact c{cell}m{mask}",oracle_rho==[b.fraction_record(x) for x in oracle["rho"]])
    active=[j for k,j in enumerate(GAINS) if mask&(1<<k)]
    free=[j for j in range(P) if j not in active]
    b.require(f"oracle face stationarity c{cell}m{mask}",all(oracle_rho[j]==0 for j in free))
    path=native/f"cell_{cell}"/f"mask_{mask}.f64le"
    raw,theta,bits=read_coefficients(path,b)
    diagnostic=parse(b.read(path.with_suffix(".json")))
    b.check(f"saved diagnostic coefficient bits c{cell}m{mask}",diagnostic["mask"]==mask and diagnostic["coefficient_bits"]==[f"{v:016x}" for v in bits])
    b.require(f"actual active equality bits c{cell}m{mask}",all(bits[j]==FLOOR_BITS for j in active))
    sse,w,rho=full_moment(K,q,c,d,dy,theta,b)
    gain_ok=all(theta[j]>=FLOOR for j in GAINS)
    b.check(f"gain diagnostic exact c{cell}m{mask}",diagnostic["gain_feasible_f64"]==gain_ok)
    b.check(f"same face feasibility class c{cell}m{mask}",gain_ok==old_float["gain_feasible_exact"])
    excess=b.sub(sse,oracle_sse)
    quadratic=delta_quadratic(K,d,dy,theta,theta_oracle,b)
    b.check(f"same-face exact quadratic identity c{cell}m{mask}",excess==quadratic)
    b.check(f"nonnegative exact face excess c{cell}m{mask}",excess>=0)
    energy=b.mul(c,power2(-2*dy))
    excess_budget=b.mul(EXCESS_LIMIT,max(Q(1),energy))
    b.check(f"frozen exact face excess budget c{cell}m{mask}",excess<=excess_budget)
    ratio,num,den=normalized_residual(K,q,d,dy,theta,rho,exponents[:P],exponents[P],mask,b)
    b.check(f"frozen scaled free residual budget c{cell}m{mask}",ratio<=RESIDUAL_LIMIT)
    b.check(f"nonnegative actual SSE c{cell}m{mask}",sse>=0)
    old_values=struct.unpack("<"+"d"*P,old_bytes)
    b.require(f"old finite binary64 c{cell}m{mask}",all(math.isfinite(x) for x in old_values))
    b.require(f"old float record arity c{cell}m{mask}",len(old_float["coefficients_exact"])==P)
    b.check(f"old coefficient exact record c{cell}m{mask}",[b.q(Q.from_float(v)) for v in old_values]==[b.fraction_record(x) for x in old_float["coefficients_exact"]])
    b.check(f"old coefficient hex record c{cell}m{mask}",[v.hex() for v in old_values]==old_float["coefficients_hex"])
    if raw==old_bytes:
        b.check(f"identical bytes imply saved old SSE c{cell}m{mask}",sse==b.fraction_record(old_float["SSE_exact_moments"]))
    original_kkt=all(oracle_rho[j]==0 for j in free) and all(theta_oracle[j]>=FLOOR and oracle_rho[j]<=0 and b.mul(b.sub(theta_oracle[j],FLOOR),oracle_rho[j])==0 for j in GAINS)
    b.check(f"oracle exact KKT record c{cell}m{mask}",original_kkt==oracle["kkt_exact"])
    actual_kkt=all(rho[j]==0 for j in free) and all(theta[j]>=FLOOR and rho[j]<=0 and b.mul(b.sub(theta[j],FLOOR),rho[j])==0 for j in GAINS)
    coefficient_errors=[b.sub(theta[j],theta_oracle[j]) for j in range(P)]
    physical_rho=[b.mul(rho[j],power2(-d[j]-dy)) for j in range(P)]
    result={
      "cell":cell,"mask":mask,"actual_coefficient_sha256":hashlib.sha256(raw).hexdigest(),
      "actual_coefficient_bits":[f"{v:016x}" for v in bits],
      "actual_coefficients_exact":[exact_record(v) for v in theta],
      "same_bytes_as_original_rounded_face":raw==old_bytes,
      "maximum_ulp_distance_to_original_rounded_face":max(abs(ordered_float_key(bits[j])-ordered_float_key(old_bits[j])) for j in range(P)),
      "maximum_absolute_coefficient_error_from_exact_face":exact_record(max(abs(v) for v in coefficient_errors)),
      "SSE_actual_exact":exact_record(sse),"SSE_original_exact_face":exact_record(oracle_sse),
      "SSE_original_rounded_face":old_float["SSE_exact_moments"],
      "exact_face_excess":exact_record(excess),"exact_delta_quadratic":exact_record(quadratic),
      "frozen_excess_budget":exact_record(excess_budget),
      "scaled_free_normal_residual_ratio":exact_record(ratio),
      "scaled_free_normal_residual_numerator":exact_record(num),
      "scaled_free_normal_residual_denominator":exact_record(den),
      "frozen_residual_limit":exact_record(RESIDUAL_LIMIT),
      "gain_feasible_exact":gain_ok,"gain_values_exact":[exact_record(theta[j]) for j in GAINS],
      "physical_rho_exact":[exact_record(v) for v in physical_rho],
      "rho_integer_coordinates_exact":[exact_record(v) for v in rho],
      "kkt_exact":actual_kkt,"kkt_exact_is_not_required_for_binary64_qualification":True,
      "direct_f64_diagnostic":diagnostic,
      "scope":"original saved moments and same active face; no new solve or native evaluation"}
    b.write(f"cell_{cell}/mask_{mask}.json",result)
    b.add_count("face_qualifications_completed")
    b.stage(f"cell{cell}.mask{mask}.exact_moment_qualification",began_wall,began_cpu,before)
    return {"mask":mask,"sse":sse,"gain_feasible":gain_ok,"same_bytes":raw==old_bytes,
            "sha256":hashlib.sha256(raw).hexdigest(),"rho":rho,"theta":theta}

def qualify_cell(bundle,native,cell,b):
    native_dir=native/f"cell_{cell}"
    status=parse(b.read(native_dir/"CELL_STATUS.json"))
    b.require(f"native complete cell {cell}",status["status"]=="numerical_output_complete" and status["exact_qualification"] is False)
    shared=parse(b.read(native_dir/"SHARED_QR.json"))
    e=shared["column_exponents"]
    b.require(f"native exponent arity cell {cell}",len(e)==P+1)
    b.require(f"native finite exponent range cell {cell}",all(type(v) is int and abs(v)<=500 for v in e))
    b.require(f"actual free permutation cell {cell}",len(shared["non_gain_permutation"])==len(FREE) and sorted(shared["non_gain_permutation"])==list(FREE))
    b.require(f"native row count cell {cell}",shared["row_count"]==N)
    b.require(f"no inverse formed cell {cell}",shared["inverse_formed"] is False)
    projected=b.read(native_dir/"PROJECTED_GAIN_TARGET.f64le")
    b.require(f"projected tail extent cell {cell}",len(projected)==(N-len(FREE))*3*8)
    b.require(f"projected tail finite cell {cell}",all(math.isfinite(v[0]) for v in struct.iter_unpack("<d",projected)))
    b.require(f"scaled floor arity cell {cell}",len(shared["scaled_floors"])==2)
    for k,j in enumerate(GAINS):
        value=shared["scaled_floors"][k]
        b.require(f"scaled floor finite cell {cell} gain{k}",isinstance(value,(float,int)) and math.isfinite(value))
        scaled=b.q(Q.from_float(float(value)))
        b.check(f"scaled floor exact identity cell {cell} gain{k}",scaled==b.mul(FLOOR,power2(e[j]-e[P])))
    moments=parse_moments(bundle.json(f"execution-v1/cell_{cell}/INTEGER_MOMENTS.json"),b)
    report=bundle.json(f"execution-v1/cell_{cell}/CELL_REPORT.json")
    b.require(f"original cell identity {cell}",report["cell"]==cell and report["face_count"]==4)
    faces=[qualify_face(bundle,native,cell,mask,moments,e,b) for mask in range(4)]
    legal=[f for f in faces if f["gain_feasible"]]
    b.require(f"at least one actual feasible face cell {cell}",bool(legal))
    selected=min(legal,key=lambda f:(f["sse"],f["mask"]))
    old_lower=b.fraction_record(report["old_unconstrained_lower"])
    old_upper=b.fraction_record(report["selected_binary64_upper"])
    b.check(f"same original selected face cell {cell}",selected["mask"]==report["selected_binary64_mask"])
    b.check(f"actual upper strictly below original lower cell {cell}",selected["sse"]<old_lower)
    b.write(f"cell_{cell}/SELECTION.json",{
      "cell":cell,"selection_rule":"minimum exact SSE over actual gain-feasible faces; mask tie-break",
      "selected_mask":selected["mask"],"selected_coefficient_sha256":selected["sha256"],
      "SSE_selected_exact":exact_record(selected["sse"]),
      "old_unconstrained_lower":exact_record(old_lower),
      "old_selected_binary64_upper":exact_record(old_upper),
      "strict_margin_to_old_lower":exact_record(b.sub(old_lower,selected["sse"])),
      "change_from_original_rounded_selected_SSE":exact_record(b.sub(selected["sse"],old_upper)),
      "same_selected_bytes_as_original":selected["same_bytes"],
      "new_model_calls":0,"new_targets":0,"new_solver_calls":0,
      "CE_qualification":"no new CE; prior CE may only be cited if all selected model/input identities remain byte-equivalent"})
    b.add_count("cell_qualifications_completed")
    return {"cell":cell,"selected_mask":selected["mask"],"same_selected_bytes":selected["same_bytes"],
      "selected_coefficient_sha256":selected["sha256"],"upper_strictly_below_old_lower":selected["sse"]<old_lower,
      "selected_SSE":exact_record(selected["sse"])}

def execute(bundle_path,native,b):
    bundle=Bundle(bundle_path,b)
    native_result=parse(b.read(native/"RESULT.json"))
    b.require("native numerical output is complete",native_result["status"]=="NUMERICAL_OUTPUT_COMPLETE")
    b.require("native did not self-certify exact qualification",native_result["exact_qualification"] is False)
    b.require("native target/model/oracle call counts",all(native_result[name]==0 for name in ("native_model_calls","target_calls","oracle_solver_calls")))
    expected_native={"input_values":4*N*(P+1),"qr_started":8,"qr_completed":8,
      "reflections":4*(len(FREE)+2),"long_rhs_started":12,"long_rhs_completed":12,
      "small_rhs_completed":4,"face_started":16,"face_completed":16,
      "residual_rows":16*N,"output_coefficients":16*P}
    for key,value in expected_native.items():
        b.require("native actual coverage "+key,native_result["counts"].get(key)==value)
    cells=[qualify_cell(bundle,native,cell,b) for cell in CELLS]
    b.check("actual checker completed four cells",b.counts.get("cell_qualifications_completed",0)==4)
    b.check("actual checker completed sixteen faces",b.counts.get("face_qualifications_completed",0)==16)
    b.check("actual checker performed 32 full moment evaluations",b.counts.get("full_moment_evaluations",0)==32)
    b.check("actual checker performed 16 quadratic evaluations",b.counts.get("delta_quadratic_evaluations",0)==16)
    b.check("actual checker decoded 368 output coefficients",b.counts.get("binary64_coefficients_decoded",0)==368)
    return cells,native_result

def main():
    if len(sys.argv)!=4:
        print("usage: check_f64_shared_qr_v1.py FIXED_BUNDLE NATIVE_OUTPUT NEW_CHECK_OUTPUT",file=sys.stderr)
        return 2
    bundle_path,native,out=map(Path,sys.argv[1:])
    created_here=False
    book=None
    cells=[]
    native_result=None
    structural_error=None
    coverage_gate_reached=False
    post_recheck_completed=False
    try:
        out.mkdir(parents=False,exist_ok=False)
        created_here=True
        book=Book(out)
        cells,native_result=execute(bundle_path,native,book)
        coverage_gate_reached=True
    except BaseException as exc:
        structural_error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        if not created_here:
            print("create-only refused; existing output was not changed: "+str(exc),file=sys.stderr)
            return 2
    if book is None:
        print("checker initialization failed; no qualification report",file=sys.stderr)
        return 1
    try:
        book.finish_rechecks()
        post_recheck_completed=True
    except BaseException as exc:
        if structural_error is None:
            structural_error={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        book.check("post identity rechecks completed",False)
    qualified=coverage_gate_reached and post_recheck_completed and structural_error is None and all(c["ok"] for c in book.checks)
    same_bytes=len(cells)==4 and all(c["same_selected_bytes"] for c in cells)
    result={
      "schema":"hepta.p15.f64-shared-qr.exact-check.v1",
      "status":"QUALIFIED_SAVED_MOMENT_SSE" if qualified else "FAILED_NOT_QUALIFIED",
      "structural_error":structural_error,
      "coverage_gate_reached":coverage_gate_reached,
      "post_identity_rechecks_completed":post_recheck_completed,
      "actual_counts_before_control_output":book.counts.copy(),
      "elapsed_wall_seconds_before_control_output":time.monotonic()-book.started_wall,
      "cpu_seconds_before_control_output":time.process_time()-book.started_cpu,
      "checks":book.checks,"cells":cells,"stages":book.stages,
      "read_identities":book.loaded,
      "all_four_selected_coefficients_same_original_bytes":same_bytes,
      "new_solver_calls":0,"new_model_calls":0,"new_target_calls":0,
      "candidate_generation_source":"separate binary64 QR process; this checker never supplies coefficients",
      "tolerances":{"scaled_free_residual":exact_record(RESIDUAL_LIMIT),
        "face_excess_multiplier_of_max_one_target_energy":exact_record(EXCESS_LIMIT)},
      "CE_scope":"only identical complete model/input bytes can reference prior CE; otherwise CE unavailable; no new forward",
      "cost_scope":"exact rational verification and source checks included; final JSON serialization/file sync excluded from these inner timestamps and included by the outer runner",
      "native_saved_counts":None if native_result is None else native_result["counts"]}
    try:
        book.write("RESULT.json",result)
    except BaseException as exc:
        print("cannot persist qualification report: "+str(exc),file=sys.stderr)
        return 1
    return 0 if qualified else 1

if __name__=="__main__":
    raise SystemExit(main())
