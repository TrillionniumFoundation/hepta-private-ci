"""Frozen Stage A: original TRAIN algebra only; normal Colab private60 child."""
import time as _time
_ENTRY = _time.monotonic()
import os as _os, resource as _resource, signal as _signal, sys as _sys
def _stop(_s, _f):
    raise TimeoutError("Stage A absolute wall/CPU/termination limit")
def _lower(kind, soft, hard):
    a,b = _resource.getrlimit(kind)
    h = hard if b == _resource.RLIM_INFINITY else min(b,hard)
    s = soft if a == _resource.RLIM_INFINITY else min(a,soft)
    _resource.setrlimit(kind,(min(s,h),h))
for _sig in (_signal.SIGALRM,_signal.SIGXCPU,_signal.SIGTERM):
    _signal.signal(_sig,_stop)
_lower(_resource.RLIMIT_CPU,20,22)
_lower(_resource.RLIMIT_AS,256<<20,256<<20)
_lower(_resource.RLIMIT_FSIZE,4<<20,4<<20)
_lower(_resource.RLIMIT_CORE,0,0)
_signal.setitimer(_signal.ITIMER_REAL,max(.001,_ENTRY+30-_time.monotonic()))
_sys.dont_write_bytecode = True

import ast, gzip, hashlib, io, json, math, stat, struct, types, zipfile
from fractions import Fraction
from pathlib import Path

RUN = "wsp-bd719729-two-parameter-stage-a-colab-v1"
MIB = 1 << 20
WORK_DEADLINE = _ENTRY + 24
FINAL_DEADLINE = _ENTRY + 30
HELPER_SHA = "0b8d7ed76c9058d05486be83d9ae9fece2192b161bf111c222d79023b0516cf7"
HELPER_BYTES = 7754
DATA = {
 "TRAIN_EPISODES.jsonl.gz": {
  "bytes": 183544,
  "sha256": "4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea"
 },
 "TRAIN_FIELDS.npz": {
  "bytes": 5691,
  "sha256": "4c0ebc1168033f79994a5dafa733b144a79ce05af2444027c3cdfbc3073f0c06"
 },
 "ORIGINAL_CONSTRAINTS.json": {
  "bytes": 95551,
  "sha256": "9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4"
 },
 "ORIGINAL_FIELDS.npz": {
  "bytes": 1798,
  "sha256": "e74696c55170d88fe2bbf6de8f4940ef2e6dedb7f22a44fbf0e123bf9d8c5ec5"
 },
 "POSTERIOR_FIT_RESULT.json": {
  "bytes": 113446,
  "sha256": "2294fa3cbd23cae51cb60d1e656257a19daff9b738d0ab6b1902273482501718"
 },
 "POSTERIOR_FIELDS.npz": {
  "bytes": 2606,
  "sha256": "b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade"
 },
 "POSTERIOR_JOINT.npy": {
  "bytes": 73856,
  "sha256": "d3cd33ec3d5aeb726b67a1b59d3289c70b98925156cb44878460880c31949358"
 },
 "HCSN_FIELDS.npz": {
  "bytes": 1314,
  "sha256": "2a688d9d69d057ec253fb463a53f78b13e4acbc901ac25621c754c309b2797ee"
 },
 "EWMA_FIELDS.npz": {
  "bytes": 1314,
  "sha256": "22be685859e7083ba52e1b1249a5eb13367a005aeeef067a2d070cab119d9261"
 }
}
EXTRA = ("two_parameter_contract.py","STAGE_A_PROTOCOL.json","INPUT_DESCRIPTORS.json",
         "SOURCE_FREEZE.json","SOURCE_REVIEW.json","ROOT_ADMISSION.json")
ALL_INPUTS = tuple(DATA) + EXTRA
PARENT = {
 "hcsn":"e003236f2fa032efb1db42c48a240243e7f4369ff77161ad1554c90fae6f87f5",
 "ewma":"34ab9a89305be149b0f6ef73bc2b65a68261d66ffa68f72c11f96aa89fb22e6c"}
CURRENT = {
 "hcsn":"3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff",
 "ewma":"8bbe7ec9ea32734e398ac07b72245404aad479d8d9bb73e0c20f7aa3d4da8a2e"}
Q_SHA = "e6807c20d377c5b8417056df2a90205b1be6e2219e8d7146f6c83d89b59c3b2d"
MAX_WORD = 0x7f7fffff
GAMMA = Fraction(99,2**53-99)
TINY = Fraction(196,2**1074)
BOUND = Fraction.from_float(1+2e-12)
PYTHON = {
 "path":"/usr/bin/python3.13","bytes":6536120,
 "sha256":"dc9c6efba6e3583b8a2570140928b5278d8d39858dfcfe3792ca39daba7e045f"}
COUNTS = {
 "training_json_rows_decoded":0,"mixed_training_label_values_decoded":0,
 "mixed_training_latent_strings_decoded":0,"training_labels_used_in_construction":0,
 "npz_containers_opened":0,"npz_members_crc_hashed":0,"npz_required_arrays_decoded":0,
 "standalone_npy_arrays_decoded":0,"npy_headers_parsed":0,"finite_F32_word_checks":0,
 "finite_F64_word_checks":0,"q_F64_fraction_decodes":0,"feature_F64_fraction_decodes":0,
 "independent_field_F32_fraction_decodes":0,"rms_fraction_decodes":0,"margin_fraction_decodes":0,
 "protected_rows_constructed":0,"independent_full_margin_rows":0,
 "independent_full_margin_products":0,"independent_full_scale_products":0,
 "independent_weighted_cost_terms":0,"halfspaces_saved":0,
 "alpha_zero_halfspace_reductions":0,"analytic_endpoint_rounds":0,
 "neighbor_word_checks":0,"neighbor_halfspace_checks":0,
 "binary_searches_inferred_on_success":0,"helper_F32_decodes_inferred_on_success":0,
 "helper_compile_entered":0,"helper_compile_returned":0,"helper_exec_entered":0,"helper_exec_returned":0,
 "derive_entered":0,"derive_returned":0,"derive_raised":0,
 "interval_entered":0,"interval_returned":0,"interval_raised":0,
 "grid_entered":0,"grid_returned":0,"grid_raised":0,
 "model_calls":0,"score_calls":0,"original_guard_calls":0,"filter_calls":0,
 "solver_calls":0,"fit_calls":0,"candidate_materializations":0,"parameter_updates":0,
 "RNG_calls":0,"new_seeds":0,"exposed64_rows_decoded":0,"exposed1536_rows_decoded":0,
 "SDK_calls":0,"native_calls":0,"H_processes":0}
WRITTEN = {}
COMPLETED_REPRESENTATIONS = []
OUT = None

def need(ok, message):
    if not ok:
        raise ValueError(message)

def work_deadline():
    if _time.monotonic() >= WORK_DEADLINE:
        raise TimeoutError("Stage A work deadline; finalization reserve")

def final_deadline():
    if _time.monotonic() >= FINAL_DEADLINE:
        raise TimeoutError("Stage A final deadline")

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def describe(raw):
    return {"bytes":len(raw),"sha256":sha(raw)}

def unique_json(raw):
    def pairs(items):
        out={}
        for k,v in items:
            need(k not in out,"Duplicate JSON key")
            out[k]=v
        return out
    def reject(v):
        raise ValueError("Nonfinite JSON "+v)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=reject)

def qwire(q):
    need(type(q) is Fraction,"Exact Fraction output")
    return {"numerator":str(q.numerator),"denominator":str(q.denominator)}

def serialize(value):
    if type(value) is Fraction:
        return qwire(value)
    if type(value) is dict:
        return {k:serialize(v) for k,v in value.items()}
    if type(value) in (tuple,list):
        return [serialize(v) for v in value]
    need(value is None or type(value) in (str,int,bool,float),"JSON output type")
    if type(value) is float:
        need(math.isfinite(value),"Finite output float")
    return value

def wire(value):
    return (json.dumps(serialize(value),sort_keys=True,separators=(",",":"),
                       ensure_ascii=False,allow_nan=False)+"\n").encode()

def read_stable(path,maximum=4*MIB,expected=None):
    p=Path(path)
    need(p.is_absolute() and ".." not in p.parts,"Absolute bounded input")
    for ancestor in (p,*p.parents):
        need(not ancestor.is_symlink(),"No input symlink")
    fd=_os.open(p,_os.O_RDONLY|_os.O_NOFOLLOW|_os.O_NONBLOCK)
    try:
        st=_os.fstat(fd)
        need(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and 0<=st.st_size<=maximum,
             "Regular single-link bounded input")
        with _os.fdopen(fd,"rb",closefd=False) as stream:
            raw=stream.read(maximum+1)
        post=_os.fstat(fd);named=p.lstat()
        keys=("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_mode","st_nlink")
        need(all(getattr(st,k)==getattr(post,k)==getattr(named,k) for k in keys),
             "Input changed during read")
        need(len(raw)==st.st_size<=maximum,"Complete bounded input")
        if expected is not None:
            need(describe(raw)=={k:expected[k] for k in ("bytes","sha256")},"Input exact bytes")
        return raw
    finally:
        _os.close(fd)

def create(path,raw):
    need(type(raw) is bytes and len(raw)<=4*MIB,"Artifact per-file cap")
    fd=_os.open(path,_os.O_WRONLY|_os.O_CREAT|_os.O_EXCL|_os.O_NOFOLLOW,0o600)
    try:
        with _os.fdopen(fd,"wb",closefd=False) as f:
            need(f.write(raw)==len(raw),"Complete artifact write")
            f.flush();_os.fsync(f.fileno())
    finally:
        _os.close(fd)
    fd=_os.open(Path(path).parent,_os.O_RDONLY|_os.O_DIRECTORY)
    try:_os.fsync(fd)
    finally:_os.close(fd)

def save(name,value):
    need(OUT is not None and Path(name).name==name and name not in WRITTEN,
         "Exclusive flat owned artifact")
    raw=wire(value)
    need(sum(d["bytes"] for d in WRITTEN.values())+len(raw)<=12*MIB,
         "Owned uncompressed artifact cap")
    create(OUT/name,raw)
    WRITTEN[name]=describe(raw)
    return WRITTEN[name]

def ieee(word,exponent_bits,fraction_bits,bias):
    need(type(word) is int and 0<=word<1<<(1+exponent_bits+fraction_bits),"IEEE integer word")
    sign=-1 if word>>(exponent_bits+fraction_bits) else 1
    exp=(word>>fraction_bits)&((1<<exponent_bits)-1)
    mant=word&((1<<fraction_bits)-1)
    need(exp!=(1<<exponent_bits)-1,"Finite IEEE word")
    if exp:
        mant|=1<<fraction_bits
        shift=exp-bias-fraction_bits
    else:
        shift=1-bias-fraction_bits
    return sign*(Fraction(mant<<shift) if shift>=0 else Fraction(mant,1<<(-shift)))

def f64_fraction(value):
    need(type(value) in (int,float),"Original JSON number, not bool")
    x=float(value)
    need(math.isfinite(x),"Finite original JSON F64")
    return Fraction.from_float(x)

def npy_payload(raw,shape,dtype):
    need(type(raw) is bytes and raw[:6]==b"\x93NUMPY" and len(raw)>=10,"NPY magic")
    version=tuple(raw[6:8])
    need(version in ((1,0),(2,0),(3,0)),"Supported exact NPY version")
    nhead=2 if version==(1,0) else 4
    need(len(raw)>=8+nhead,"NPY length field")
    hlen=int.from_bytes(raw[8:8+nhead],"little")
    offset=8+nhead+hlen
    need(0<hlen<=16384 and offset<=len(raw) and offset%16==0,"Bounded aligned NPY header")
    head=raw[8+nhead:offset]
    need(head.endswith(b"\n"),"Terminated NPY header")
    text=head.decode("utf-8" if version==(3,0) else "latin1")
    expr=ast.parse(text.strip(),mode="eval").body
    need(type(expr) is ast.Dict,"Literal NPY header dict")
    keys=[ast.literal_eval(k) for k in expr.keys]
    need(len(keys)==len(set(keys))==3 and set(keys)=={"descr","fortran_order","shape"},
         "Exact NPY header keys")
    meta=ast.literal_eval(expr)
    need(type(meta["descr"]) is str and meta["descr"]==dtype and dtype in ("<f4","<f8"),
         "Fixed nonobject little-endian dtype")
    need(type(meta["fortran_order"]) is bool and meta["fortran_order"] is False,
         "Original C-order array")
    need(type(meta["shape"]) is tuple and meta["shape"]==shape
         and all(type(v) is int and 0<v<=384 for v in shape),"Fixed array shape")
    size=1
    for n in shape:size*=n
    width=4 if dtype=="<f4" else 8
    payload=raw[offset:]
    need(len(payload)==size*width and size<=18432,"Exact NPY payload/no trailing bytes")
    for (word,) in struct.iter_unpack("<I" if width==4 else "<Q",payload):
        exp=(word>>(23 if width==4 else 52))&((1<<(8 if width==4 else 11))-1)
        need(exp!=(255 if width==4 else 2047),"Finite original array payload")
        COUNTS["finite_F32_word_checks" if width==4 else "finite_F64_word_checks"]+=1
    COUNTS["npy_headers_parsed"]+=1
    return payload

class Npz:
    def __init__(self,raw,name):
        self.name=name
        self.members={}
        self.member_descriptors={}
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            info=z.infolist()
            need(1<=len(info)<=64 and not z.comment,"Bounded NPZ namespace")
            total=0
            for i in info:
                name=i.filename
                need(Path(name).name==name and name.endswith(".npy") and name not in self.members,
                     "Flat unique NPY members")
                need(not i.is_dir() and not i.flag_bits&1
                     and i.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED),
                     "Ordinary unencrypted NPZ member")
                mode=(i.external_attr>>16)&0xffff
                need(not stat.S_ISLNK(mode) and stat.S_IFMT(mode) in (0,stat.S_IFREG),
                     "Regular NPZ member")
                total+=i.file_size
                need(i.file_size<=MIB and total<=4*MIB,"NPZ expansion cap")
                value=z.read(i)
                need(len(value)==i.file_size,"Full CRC checked NPZ member")
                self.members[name]=value
                self.member_descriptors[name]=describe(value)
                COUNTS["npz_members_crc_hashed"]+=1
        COUNTS["npz_containers_opened"]+=1
        self.consumed=set()
    def get(self,key,shape,dtype):
        name=key+".npy"
        need(name in self.members and name not in self.consumed,"Unique required NPZ array")
        payload=npy_payload(self.members[name],shape,dtype)
        self.consumed.add(name)
        COUNTS["npz_required_arrays_decoded"]+=1
        return payload
    def inventory(self):
        return {"archive":self.name,
            "members":[{"name":k,**self.member_descriptors[k],"numerically_consumed":k in self.consumed}
                       for k in sorted(self.members)],
            "unconsumed_member_payloads_only_crc_hash_checked":True}

def matrix32(raw):
    need(len(raw)==384,"Two by48 complete raw F32 field")
    words=tuple(w for (w,) in struct.iter_unpack("<I",raw))
    values=[]
    for w in words:
        values.append(ieee(w,8,23,127));COUNTS["independent_field_F32_fraction_decodes"]+=1
    return (tuple(values[:48]),tuple(values[48:])),words

def helper_call(module,name,kind,*args):
    COUNTS[kind+"_entered"]+=1
    try:value=getattr(module,name)(*args)
    except BaseException:
        COUNTS[kind+"_raised"]+=1
        raise
    COUNTS[kind+"_returned"]+=1
    return value

def independent_interval(halfspaces):
    low=Fraction(0);high=None;conflicts=[]
    for h in halfspaces:
        c,g=h["constant"],h["gamma"]
        if g>0:
            low=max(low,-c/g)
        elif g<0:
            high=-c/g if high is None else min(high,-c/g)
        elif c<0:
            conflicts.append(h["name"])
        COUNTS["alpha_zero_halfspace_reductions"]+=1
    need(high is not None,"Positive archived RMS bounds gamma")
    return low,high,tuple(conflicts),bool(conflicts) or low>high

def word_value_independent(word):
    return ieee(word,8,23,127)

def floor_ceil_halfword(x):
    """Independent arithmetic rounding, no bisection and no candidate field."""
    need(type(x) is Fraction and x>=0,"Nonnegative interval endpoint")
    COUNTS["analytic_endpoint_rounds"]+=1
    maxval=word_value_independent(MAX_WORD)
    if x>maxval:
        return MAX_WORD,None
    if x==maxval:
        return MAX_WORD,MAX_WORD
    if x==0:
        return 0,0
    n,d=x.numerator,x.denominator
    e=n.bit_length()-d.bit_length()
    if ((n < (d << e)) if e >= 0 else ((n << (-e)) < d)):
        e-=1
    scale=max(-149,e-23)
    units=(n//(d<<scale)) if scale>=0 else ((n<<(-scale))//d)
    if e<-126:
        floor_word=units
    else:
        floor_word=((e+127)<<23)+(units-(1<<23))
    need(0<=floor_word<=MAX_WORD,"Analytic finite floor word")
    floor_value=word_value_independent(floor_word)
    need(floor_value<=x,"Analytic floor lower side")
    ceil_word=floor_word if floor_value==x else floor_word+1
    if ceil_word>MAX_WORD:
        ceil_word=None
    if ceil_word is not None:
        need(word_value_independent(ceil_word)>=x,"Analytic ceil upper side")
    return floor_word,ceil_word

def audit_grid(module,interval,halfspaces):
    grid=helper_call(module,"alpha_zero_f32_words","grid",interval)
    if interval["empty"]:
        need(grid==dict(first=None,last=None,count=0,scope="ALPHA_ZERO_ONLY"),"Empty real interval preserved")
        return {"helper":grid,"real_interval_empty":True,"analytic_grid_checked":True,
                "word_cases":[],"selected_candidate":False}
    COUNTS["binary_searches_inferred_on_success"]+=2
    lo,hi=interval["lower"],interval["upper"]
    _,first=floor_ceil_halfword(lo/2)
    last,_=floor_ceil_halfword(hi/2)
    empty=first is None or first>last
    if empty:
        need(grid==dict(first=None,last=None,count=0,scope="ALPHA_ZERO_ONLY"),
             "Exact real interval has no finite common F32 halfword")
        return {"helper":grid,"real_interval_empty":False,"analytic_grid_empty":True,
                "analytic_first":first,"analytic_last":last,"word_cases":[],
                "selected_candidate":False}
    need(grid["first"]==first and grid["last"]==last and grid["count"]==last-first+1
         and grid["scope"]=="ALPHA_ZERO_ONLY" and grid["half_word_decode_scale"]==2
         and grid["actual_guard_checked"] is False and grid["candidate_materialized"] is False,
         "Independent inward F32 interval identity")
    cases=[]
    checks=[("first",first,True),("last",last,True)]
    if first>0:checks.append(("predecessor",first-1,False))
    if last<MAX_WORD:checks.append(("successor",last+1,False))
    for role,word,expected in checks:
        gamma=2*word_value_independent(word)
        slacks=[h["constant"]+h["gamma"]*gamma for h in halfspaces]
        valid=all(s>=0 for s in slacks)
        need(valid is expected,"Endpoint or immediate neighbor full-halfspace predicate")
        if role=="predecessor":need(gamma<lo,"Strict below inward interval")
        if role=="successor":need(gamma>hi,"Strict above inward interval")
        COUNTS["neighbor_word_checks"]+=1
        COUNTS["neighbor_halfspace_checks"]+=len(halfspaces)
        cases.append({"role":role,"half_word_hex":"%08x"%word,"gamma_exact":gamma,
                      "all_halfspaces_pass":valid,
                      "violated_names":[h["name"] for h,s in zip(halfspaces,slacks) if s<0]})
    return {"helper":grid,"real_interval_empty":False,"analytic_grid_empty":False,
            "word_cases":cases,"selected_candidate":False,
            "actual_consumer_enclosure_checked":False}

def analyze(module,raw):
    with gzip.GzipFile(fileobj=io.BytesIO(raw["TRAIN_EPISODES.jsonl.gz"]),mode="rb") as f:
        expanded=f.read(4*MIB+1)
    need(len(expanded)<=4*MIB,"Bounded original training JSONL")
    lines=expanded.splitlines()
    need(len(lines)==384 and all(0<len(x)<=65536 for x in lines),"384 bounded TRAIN JSON rows")
    records=[]
    for line in lines:
        row=unique_json(line)
        need(type(row) is dict and row.get("split")=="train","Original TRAIN only")
        records.append(row);COUNTS["training_json_rows_decoded"]+=1
        COUNTS["mixed_training_label_values_decoded"]+=int("label" in row)
        COUNTS["mixed_training_latent_strings_decoded"]+=int("latent_evaluation_path" in row)
    need(all(type(r["row_id"]) is int for r in records)
         and len({r["row_id"] for r in records})==384,"Unique original TRAIN IDs")
    need(all("label" in r and "latent_evaluation_path" in r for r in records),
         "Original mixed input exposure identified")
    need(COUNTS["mixed_training_label_values_decoded"]==384
         and COUNTS["mixed_training_latent_strings_decoded"]==384,"Original mixed JSON fields present")
    old=unique_json(raw["ORIGINAL_CONSTRAINTS.json"])
    fit=unique_json(raw["POSTERIOR_FIT_RESULT.json"])
    qb=npy_payload(raw["POSTERIOR_JOINT.npy"],(384,24),"<f8")
    COUNTS["standalone_npy_arrays_decoded"]+=1
    need(sha(qb)==Q_SHA,"Original posterior joint payload")
    qflat=[]
    for (w,) in struct.iter_unpack("<Q",qb):
        qflat.append(ieee(w,11,52,1023));COUNTS["q_F64_fraction_decodes"]+=1
    need(len(qflat)==9216 and all(0<x<=BOUND for x in qflat),"Original bounded interior stored q")
    qrows=[tuple(qflat[24*i:24*i+24]) for i in range(384)]
    q_rms=fit["probes"]["hcsn"]["rms"][24:]
    need(len(q_rms)==24 and q_rms==fit["probes"]["ewma"]["rms"][24:],
         "Shared original posterior RMS")
    npzs={name:Npz(raw[name],name) for name in
          ("TRAIN_FIELDS.npz","ORIGINAL_FIELDS.npz","POSTERIOR_FIELDS.npz",
           "HCSN_FIELDS.npz","EWMA_FIELDS.npz")}
    probes={}
    for rep in ("hcsn","ewma"):
        work_deadline()
        plan,saved=old["probes"][rep],fit["probes"][rep]
        ids,signs=plan["constraint_row_indices"],plan["constraint_signs"]
        row_ids,roles=plan["constraint_row_ids"],plan["constraint_roles"]
        margins=plan["required_margins"]
        need(all(type(x) is list and len(x)==354 for x in (ids,signs,row_ids,roles,margins)),
             "Exactly354 original protected rows")
        need(all(type(i) is int and 0<=i<384 for i in ids) and len(set(ids))==354,
             "Original protected row indices")
        need(all(type(s) is int and s in (-1,1) for s in signs),"Original binary signs, not bool")
        need(all(type(x) is int for x in row_ids) and len(set(row_ids))==354,
             "Original protected row IDs")
        need([records[i]["row_id"] for i in ids]==row_ids,"Protected original row order")
        need(all(r in row_ids for r in (24220104,24220105)),"Original wrong-sign rows retained")
        need(plan["selected_seeds"]==[12010000,12010004,12010007,12010010],
             "Original selected training identities")
        for a,b in (("constraint_row_indices","old_constraint_row_indices"),
                    ("constraint_row_ids","old_constraint_row_ids"),("constraint_signs","constraint_signs"),
                    ("constraint_roles","constraint_roles"),("required_margins","required_margins")):
            need(plan[a]==saved[b],"Original protected condition unchanged "+a)
        need(len(plan["rms"])==24 and len(saved["rms"])==48,"Original RMS dimensions")
        rms_values=plan["rms"]+q_rms
        rms_bytes=struct.pack("<48d",*(float(v) for v in rms_values))
        need(rms_bytes==struct.pack("<48d",*(float(v) for v in saved["rms"])),"Saved RMS F64 bytes")
        rms=[]
        for v in rms_values:
            rms.append(f64_fraction(v));COUNTS["rms_fraction_decodes"]+=1
        need(all(x>0 for x in rms),"Strictly positive archived RMS")
        train_parent=npzs["TRAIN_FIELDS.npz"].get(rep+"_prior",(2,24),"<f4")
        original_parent=npzs["ORIGINAL_FIELDS.npz"].get(rep+"_prior",(2,24),"<f4")
        posterior_parent=npzs["POSTERIOR_FIELDS.npz"].get(rep+"_prior",(2,48),"<f4")
        own=npzs[rep.upper()+"_FIELDS.npz"]
        parent=own.get(rep+"_prior",(2,48),"<f4")
        current=own.get(rep+"_joint_candidate",(2,48),"<f4")
        need(sha(parent)==PARENT[rep] and sha(current)==CURRENT[rep],"Original complete field payload pins")
        need(parent==posterior_parent,"Original parent archive agreement")
        need(parent[:96]+parent[192:288]==train_parent==original_parent,
             "All original parent old24 sources agree")
        need(parent[96:192]+parent[288:384]==bytes(192),"Original positive-zero q parent")
        w,wwords=matrix32(current);p,pwords=matrix32(parent)
        need(all(w[0][j]==-w[1][j] and p[0][j]==-p[1][j] for j in range(48)),
             "Original numeric row centering")
        a=[]
        for k in range(12):
            j=24+2*k;x=w[1][j]
            need(x>=0 and w[0][j]==-x and w[1][j+1]==-x and w[0][j+1]==x,
                 "Original primary four-word antisymmetry")
            a.append(2*x)
        mean=sum(a,Fraction())/12;u=tuple(x-mean for x in a)
        feature_bytes=bytearray();features=[]
        for record in records:
            row=record["features"][rep]
            need(type(row) is list and len(row)==24 and all(type(x) in (int,float) for x in row),
                 "Stored original feature dimensions/numeric types")
            packed=struct.pack("<24d",*(float(x) for x in row))
            feature_bytes.extend(packed)
            vals=[]
            for (word,) in struct.iter_unpack("<Q",packed):
                val=ieee(word,11,52,1023)
                need(abs(val)<=BOUND,"Original feature finite bound")
                vals.append(val);COUNTS["feature_F64_fraction_decodes"]+=1
            features.append(tuple(vals))
        h=[features[i]+qrows[i] for i in range(384)]
        cost_terms=[]
        for j in range(48):
            cost_terms.append(rms[j]*sum((abs(w[k][j]-p[k][j]) for k in (0,1)),Fraction()))
            COUNTS["independent_weighted_cost_terms"]+=1
        cost=sum(cost_terms,Fraction())
        effective=sum((rms[j]*abs(w[1][j]-w[0][j]-p[1][j]+p[0][j])
                       for j in range(48)),Fraction())
        need(cost==effective,"Two physical rows and original effective parent cost agree")
        protected=[];muq=[];source_rows=[]
        for i,s,rid,role,m in zip(ids,signs,row_ids,roles,margins):
            v=f64_fraction(m);COUNTS["margin_fraction_decodes"]+=1
            need(v>=0,"Original nonnegative required margin")
            protected.append({"row_id":rid,"sign":s,"required":v,"features":h[i]});muq.append(v)
            source_rows.append({"original_index":i,"original_row_id":rid,"original_role":role,
                                "sign":s,"required":v})
            COUNTS["protected_rows_constructed"]+=1
        algebra=helper_call(module,"derive_halfspaces","derive",current,parent,tuple(rms),tuple(protected))
        need(algebra["schema"]=="hepta.posterior-two-parameter.algebra.v1"
             and algebra["exact_a"]==tuple(a) and algebra["exact_mean"]==mean and algebra["exact_u"]==u,
             "Independent coefficient/mean identity")
        COUNTS["helper_F32_decodes_inferred_on_success"]+=192
        need(algebra["fixed_old_cost"]==sum(cost_terms[:24],Fraction())
             and algebra["posterior_cost"]==tuple(rms[24+2*k]+rms[25+2*k] for k in range(12)),
             "Original parent budget/fixed spend")
        halfspaces=algebra["halfspaces"]
        need(len(halfspaces)==370 and len({x["name"] for x in halfspaces})==370
             and algebra["protected_row_count"]==354,"Complete370 original halfspaces")
        need(algebra["caller_provenance_authenticated"] is False
             and algebra["actual_readout_checked"] is False
             and algebra["new_candidate_materialized"] is False
             and algebra["scientific_execution_admitted"] is False,"Helper has no authority")
        anchor=algebra["original_parameter_excesses"]
        first16=(Fraction(1),Fraction(0),mean,*a,Fraction(4)-cost)
        need(tuple(anchor[:16])==first16,"Independent initial16 anchor constraints")
        slacks=[]
        for n,(i,s,rid,role,mu) in enumerate(zip(ids,signs,row_ids,roles,muq)):
            work_deadline()
            exact=sum((h[i][j]*(w[1][j]-w[0][j]) for j in range(48)),Fraction())
            scale=sum((abs(h[i][j])*(abs(w[0][j])+abs(w[1][j])) for j in range(48)),Fraction())
            slack=s*exact-GAMMA*scale-TINY-mu
            need(slack==anchor[16+n] and halfspaces[16+n]["name"]=="protected_"+str(rid),
                 "Independent all48-column guard margin equals helper anchor")
            COUNTS["independent_full_margin_rows"]+=1
            COUNTS["independent_full_margin_products"]+=48
            COUNTS["independent_full_scale_products"]+=48
            slacks.append(slack)
            source_rows[n].update(independent_ideal_margin=exact,independent_absolute_scale=scale,
                                  independent_anchor_slack=slack)
        need(algebra["original_parameter_pass"]==(cost<=4 and all(s>=0 for s in slacks)),
             "Independent original exact anchor predicate")
        roles_desc=save(rep.upper()+"_ORIGINAL_PROTECTED_ROWS.private.json",{
            "schema":"hepta.two-parameter-stage-a.original-protected-rows.v1",
            "representation":rep,"count":354,"rows":source_rows,
            "original_parent_sha256":PARENT[rep],"current_field_sha256":CURRENT[rep],
            "original_feature_F64_payload_sha256":sha(bytes(feature_bytes)),
            "original_rms_F64_payload_sha256":sha(rms_bytes),
            "labels_used_for_selection":False,"actual_score_calls":0})
        algebra_desc=save(rep.upper()+"_FULL_HALFSPACES.private.json",algebra)
        COUNTS["halfspaces_saved"]+=370
        need(algebra["original_parameter_pass"] is True,
             "SOURCE_OR_CONSTRUCTION_DISCREPANCY: original stored-q anchor fails")
        interval=helper_call(module,"alpha_zero_interval","interval",halfspaces)
        low,high,conflicts,empty=independent_interval(halfspaces)
        need((interval["lower"],interval["upper"],interval["constant_impossible"],interval["empty"])
             ==(low,high,conflicts,empty),"Independent alpha0 reduction")
        grid=audit_grid(module,interval,halfspaces)
        probe={
            "representation":rep,"original_parent_sha256":PARENT[rep],"current_field_sha256":CURRENT[rep],
            "fixed_old24_word_sha256":sha(current[:96]+current[192:288]),
            "original_budget":"4","original_complete_weighted_L1":cost,
            "fixed_old24_cost":algebra["fixed_old_cost"],"mean_exact":mean,
            "original_parameter_pass":True,"real_alpha0_interval":interval,"F32_alpha0_range":grid,
            "protected_rows":roles_desc,"halfspaces":algebra_desc,
            "full_2d_family_infeasible_claimed":False,"candidate_selected":False,
            "candidate_materialized":False,"actual_consumer_enclosure_checked":False}
        probes[rep]=probe
        save("PROGRESS_"+rep.upper()+".json",{"completed_representations":list(probes),
             "counts":dict(COUNTS),"probe":probe})
        COMPLETED_REPRESENTATIONS.append(rep)
    need(COUNTS["npz_required_arrays_decoded"]==10 and COUNTS["protected_rows_constructed"]==708
         and COUNTS["independent_full_margin_rows"]==708 and COUNTS["halfspaces_saved"]==740,
         "Complete fixed Stage A counts")
    need(COUNTS["independent_full_margin_products"]==33984
         and COUNTS["independent_full_scale_products"]==33984,"Full48 guard arithmetic counts")
    return probes,{"training_rows":384,"expanded_training_json_bytes":len(expanded),
        "q_shape":[384,24],"q_payload_sha256":sha(qb),
        "npz_inventories":[v.inventory() for v in npzs.values()],
        "mixed_labels_lexically_decoded_not_used_in_construction":True}

def bind_inputs():
    root=Path(_os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    attpath=Path(_os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"])
    need(root.is_absolute() and str(root).startswith("/content/") and not root.is_symlink(),
         "Normal Colab private-input root")
    need(set(p.name for p in root.iterdir())==set(ALL_INPUTS) and len(ALL_INPUTS)==15,
         "Exactly15 normally delivered private inputs")
    att_raw=read_stable(attpath,128<<10);att=unique_json(att_raw)
    need(att["schema"]=="hepta-colab-private-input-attestation-v1"
         and att["router_binding"]["task_id"]==RUN
         and att["all_file_bytes_verified_before_child"] is True,
         "Normal provider private-input attestation")
    inventory=att["files"]
    need(type(inventory) is list and len(inventory)==15
         and {x["name"] for x in inventory}==set(ALL_INPUTS),"Attested15-file inventory")
    descs={x["name"]:{k:x[k] for k in ("bytes","sha256")} for x in inventory}
    need(sum(d["bytes"] for d in descs.values())==att["total_bytes"]<=8*MIB,"Attested input bytes")
    raw={n:read_stable(root/n,4*MIB,descs[n]) for n in ALL_INPUTS}
    for n,d in DATA.items():need(describe(raw[n])==d,"Original nine data pin "+n)
    need(describe(raw["two_parameter_contract.py"])=={"bytes":HELPER_BYTES,"sha256":HELPER_SHA},
         "Unchanged reviewed two-parameter helper")
    descriptor=unique_json(raw["INPUT_DESCRIPTORS.json"])
    need(descriptor["schema"]=="hepta.two-parameter-stage-a.inputs.v1"
         and descriptor["execution_id"]==RUN and descriptor["data"]==DATA,
         "Exact source-bound nine input descriptors")
    source=Path(__file__).resolve()
    source_raw=read_stable(source,256<<10)
    freeze=unique_json(raw["SOURCE_FREEZE.json"])
    need(freeze["schema"]=="hepta.two-parameter-stage-a.source-freeze.v1"
         and freeze["execution_id"]==RUN,"Source freeze scope")
    expected={n:descs[n] for n in tuple(DATA)+("two_parameter_contract.py",
             "STAGE_A_PROTOCOL.json","INPUT_DESCRIPTORS.json")}
    need(freeze["private_members"]==expected and freeze["entry_source"]==describe(source_raw),
         "Complete source/data freeze before helper execution")
    protocol=unique_json(raw["STAGE_A_PROTOCOL.json"])
    need(protocol["schema"]=="hepta.two-parameter-stage-a.protocol.v1"
         and protocol["execution_id"]==RUN
         and protocol["scientific_scope"]=="ORIGINAL_TRAIN_EXACT_PARAMETER_DOMAIN_ONLY",
         "Fixed Stage A protocol")
    review=unique_json(raw["SOURCE_REVIEW.json"])
    admission=unique_json(raw["ROOT_ADMISSION.json"])
    need(review["schema"]=="hepta.two-parameter-stage-a.source-review.v1"
         and review["review_pass"] is True and review["source_freeze_sha256"]==sha(raw["SOURCE_FREEZE.json"])
         and review["entry_source_sha256"]==sha(source_raw),"Independent source review bound")
    need(admission["schema"]=="hepta.two-parameter-stage-a.root-admission.v1"
         and admission["execution_id"]==RUN
         and admission["analysis_execution_admitted"] is True
         and admission["source_freeze_sha256"]==sha(raw["SOURCE_FREEZE.json"])
         and admission["source_review_sha256"]==sha(raw["SOURCE_REVIEW.json"])
         and admission["entry_source_sha256"]==sha(source_raw)
         and admission["protocol_sha256"]==sha(raw["STAGE_A_PROTOCOL.json"]),
         "Root-selected reviewed exact analysis scope")
    for key in ("model_execution_admitted","score_execution_admitted","candidate_materialization_admitted",
                "solver_execution_admitted","new_samples_admitted","production_adoption"):
        need(admission.get(key) is False,"No additional execution authority: "+key)
    need(admission["automatic_retry"] is False,"One attempt only")
    need(_sys.version_info[:3]==(3,13,18) and _sys.byteorder=="little" and _sys.flags.optimize==0,
         "Frozen Colab Python version/little-endian/normal assertions")
    python=Path(_sys.executable).resolve()
    need(str(python)==PYTHON["path"] and describe(read_stable(python,16*MIB))==
         {k:PYTHON[k] for k in ("bytes","sha256")},"Actual cloud interpreter bytes")
    need(len(_os.sched_getaffinity(0))==1 and _os.nice(0)>=15,"Actual private child CPU/nice")
    resource_raw=read_stable(attpath.parent/"hepta-process-resources.json",128<<10)
    resource_note=unique_json(resource_raw)
    need(resource_note["schema"]=="hepta-colab-private-process-resource-v1"
         and resource_note["profile"]["name"]=="private-cpu-process-60-v1"
         and resource_note["cgroup_enforced"] is False,"Normal60s private process scope")
    for key,maximum in (("CPU",(45,46)),("AS",(1<<30,1<<30)),("FSIZE",(4*MIB,4*MIB)),
                        ("NOFILE",(64,64)),("CORE",(0,0))):
        value=resource_note["actual_rlimits"][key]
        need(type(value) is list and len(value)==2
             and all(type(x) is int and 0<=x<=m for x,m in zip(value,maximum)),
             "Provider bootstrap resource contract "+key)
    need(resource_note["code_sha256"]==sha(source_raw)
         and resource_note["identity"]=={k:att[k] for k in
             ("job_id","payload_sha256","endpoint","kernel_id","session_id")},
         "Same provider child/source identity")
    forbidden={"numpy","scipy","torch","jax","tensorflow","hepta","heptaruntime"}
    need(not any(n.split(".")[0] in forbidden for n in _sys.modules),"No numerical/model/SDK import")
    return root,attpath.parent,raw,descs,source_raw,att_raw,resource_raw

def package(work,raw,source_raw,att_raw,resource_raw,status):
    entries=[]
    for n in ALL_INPUTS:
        if n in raw:entries.append(("inputs/"+n,raw[n]))
    if source_raw is not None:entries.append(("source/stage_a_colab.py",source_raw))
    if att_raw is not None:entries.append(("provider/PRIVATE_INPUT_ATTESTATION.before.json",att_raw))
    if resource_raw is not None:entries.append(("provider/PRIVATE_PROCESS_RESOURCES.json",resource_raw))
    for name,d in sorted(WRITTEN.items()):
        body=read_stable(OUT/name,4*MIB,d);entries.append(("actual/"+name,body))
    manifest={"schema":"hepta.two-parameter-stage-a.complete-manifest.v1","execution_id":RUN,
        "status":status,"files":[{"path":n,**describe(b)} for n,b in entries],
        "manifest_excludes_itself":True,"all_original_bytes_preserved":True,
        "source_and_input_after_check_required_for_success":True,
        "provider_after_child_attestation_is_separate_collected_artifact":True}
    entries.append(("COMPLETE_MANIFEST.private.json",wire(manifest)))
    need(len(entries)<=64 and sum(len(v) for _,v in entries)<=12*MIB,"Complete output bounds")
    memory=io.BytesIO()
    with zipfile.ZipFile(memory,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=False) as z:
        for name,body in entries:
            info=zipfile.ZipInfo(name,(2027,1,1,0,0,0));info.create_system=3
            info.external_attr=(stat.S_IFREG|0o600)<<16;info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,body)
    blob=memory.getvalue()
    need(len(blob)<4*MIB-65536,"Private complete ZIP cap with summary reserve")
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        need(z.testzip() is None and len(z.infolist())==len(entries),"Complete ZIP CRC")
        for name,body in entries:need(z.read(name)==body,"Complete ZIP byte readback")
    create(work/"TWO_PARAMETER_STAGE_A_COMPLETE.private.zip",blob)
    summary={"schema":"hepta.two-parameter-stage-a.summary.v1","execution_id":RUN,"status":status,
        "archive":describe(blob),"members":len(entries),"complete_archive_written":True,
        "counts":dict(COUNTS),"elapsed_before_summary_fsync":_time.monotonic()-_ENTRY,
        "new_model_or_training_calls":0,"candidate_materialized":False,"production_adoption":False,
        "success_requires_real_provider_exit0_and_collect":True}
    summary_raw=wire(summary)
    need(len(summary_raw)<=65536 and len(summary_raw)+len(blob)<4*MIB,"ZIP and summary combined cap")
    create(work/"STAGE_A_SUMMARY.json",summary_raw)
    return summary

def main():
    global OUT
    root=work=None;raw={};source_raw=att_raw=resource_raw=None
    status="failed";owned=False;failure=None;probes={}
    try:
        root,work,raw,descs,source_raw,att_raw,resource_raw=bind_inputs()
        need(not (work/"TWO_PARAMETER_STAGE_A_COMPLETE.private.zip").exists()
             and not (work/"STAGE_A_SUMMARY.json").exists(),"No prior published artifact")
        OUT=work/"STAGE_A_ACTUAL_ONCE"
        OUT.mkdir(mode=0o700,exist_ok=False);owned=True
        save("INTENT.json",{"schema":"hepta.two-parameter-stage-a.intent.v1","execution_id":RUN,
             "source_sha256":sha(source_raw),"source_freeze_sha256":sha(raw["SOURCE_FREEZE.json"]),
             "admission_sha256":sha(raw["ROOT_ADMISSION.json"]),"automatic_retry":False,
             "absolute_start":_ENTRY,"work_deadline":WORK_DEADLINE,"final_deadline":FINAL_DEADLINE,
             "new_model_calls":0,"data_numeric_decodes_before_intent":0})
        save("ACTUAL_ENVIRONMENT.json",{"python":_sys.version,"executable":PYTHON,
             "stdlib_modules":[n for n in sorted(_sys.modules) if "." not in n],
             "affinity":sorted(_os.sched_getaffinity(0)),"nice":_os.nice(0),
             "rlimits":{k:list(_resource.getrlimit(v)) for k,v in
               (("CPU",_resource.RLIMIT_CPU),("AS",_resource.RLIMIT_AS),
                ("FSIZE",_resource.RLIMIT_FSIZE),("CORE",_resource.RLIMIT_CORE))},
             "full_runtime_image_identity_claimed":False,"task_explicit_RNG_calls":0,
             "startup_or_import_internal_RNG_not_exhaustively_instrumented":True})
        save("INPUTS_BEFORE.json",{"source":describe(source_raw),"private_files":descs,
             "private_attestation_sha256":sha(att_raw),"resource_attestation_sha256":sha(resource_raw),
             "original_nine_bytes":sum(DATA[n]["bytes"] for n in DATA)})
        work_deadline()
        module=types.ModuleType("_frozen_two_parameter_stage_a")
        module.__file__=str(root/"two_parameter_contract.py")
        COUNTS["helper_compile_entered"]+=1
        code=compile(raw["two_parameter_contract.py"],module.__file__,"exec")
        COUNTS["helper_compile_returned"]+=1
        COUNTS["helper_exec_entered"]+=1
        exec(code,module.__dict__)
        COUNTS["helper_exec_returned"]+=1
        probes,data_summary=analyze(module,raw)
        after={n:describe(read_stable(root/n,4*MIB,descs[n])) for n in ALL_INPUTS}
        need(after==descs and read_stable(Path(__file__).resolve(),256<<10)==source_raw,
             "Source and every private input unchanged after analysis")
        need(not any(n.split(".")[0] in {"numpy","scipy","torch","jax","tensorflow","hepta","heptaruntime"}
                     for n in _sys.modules),"No forbidden import after analysis")
        save("INPUTS_AFTER.json",{"source":describe(source_raw),"private_files":after,
                                "all_exact_before_after":True})
        status="completed_parameter_analysis"
        save("RESULT.private.json",{"schema":"hepta.two-parameter-stage-a.result.v1",
             "execution_id":RUN,"status":status,"probes":probes,"data_summary":data_summary,
             "counts":dict(COUNTS),"source_sha256":sha(source_raw),
             "source_freeze_sha256":sha(raw["SOURCE_FREEZE.json"]),
             "source_and_input_after_check_pass":True,"original_anchor_exact_checks_pass":True,
             "alpha0_empty_is_a_valid_negative_result":True,"two_dimensional_infeasibility_claim":False,
             "actual_readout_or_feature_generation_checked":False,"candidate_selected":False,
             "new_quality_or_financial_NDU_claim":False,"production_adoption":False,
             "scalar_operations_exhaustively_instrumented":False,
             "original_helper_word_value_binary_iterations_actual_count":"NOT_INSTRUMENTED; at most31 per executed search",
             "elapsed_before_result_fsync":_time.monotonic()-_ENTRY,
             "rusage":{"user_cpu":_resource.getrusage(_resource.RUSAGE_SELF).ru_utime,
                       "system_cpu":_resource.getrusage(_resource.RUSAGE_SELF).ru_stime,
                       "maxrss_kib":_resource.getrusage(_resource.RUSAGE_SELF).ru_maxrss}})
    except BaseException as exc:
        failure=exc;status="failed"
        if owned:
            try:save("FAILURE.private.json",{"schema":"hepta.two-parameter-stage-a.failure.v1",
                "execution_id":RUN,"error_type":type(exc).__name__,"message":str(exc)[:4096],
                "counts":dict(COUNTS),"completed_representations":list(COMPLETED_REPRESENTATIONS),
                "automatic_retry":False,"elapsed":_time.monotonic()-_ENTRY,
                "previous_success_files_never_override_external_nonzero":True})
            except BaseException:pass
    if owned:
        try:
            final_deadline()
            summary=package(work,raw,source_raw,att_raw,resource_raw,status)
            final_deadline()
            print(json.dumps({"schema":"hepta.two-parameter-stage-a.exit-observation.v1",
                "execution_id":RUN,"status":status,"archive":summary["archive"],
                "elapsed_after_fsync":_time.monotonic()-_ENTRY,"intended_exit":0 if status=="completed_parameter_analysis" else 1,
                "external_exit_still_required":True},sort_keys=True),flush=True)
        except BaseException as exc:
            failure=exc;status="failed"
    if status!="completed_parameter_analysis":
        print(json.dumps({"status":"failed","execution_id":RUN,
             "error_type":type(failure).__name__ if failure is not None else "Unknown",
             "message":str(failure)[:4096],"counts":COUNTS,
             "automatic_retry":False},sort_keys=True),file=_sys.stderr,flush=True)
        return 1
    return 0

if __name__=="__main__":
    raise SystemExit(main())
