"""Source-bound I/O and independent integer scoring; no model import."""
from __future__ import annotations
import base64, csv, hashlib, io, json, os, sys
from pathlib import Path
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/wsp-weightcode-scan-gold-audit-bd719729-v2")
OUT=ROOT/"actual_once"
KEY="wsp-bd719729-scan-gold-audit-v2"
MAX_BYTES=16*1024*1024
MAX_FILES=32
TAGS=("base","published_child")+tuple("adam_lr"+lr+"_step"+str(step)
    for lr in ("0.001","0.01") for step in (10,30,100,300))
COUNTS={k:0 for k in (
"numpy_import_attempts","numpy_import_returns","data_module_compile_attempts","data_module_exec_returns",
"test_function_compile_attempts","test_builder_attempts","test_builder_returns",
"condition_builder_attempts","condition_builder_returns","generator_attempts","generator_returns",
"permutation_attempts","permutation_returns","prediction_archives_opened","prediction_arrays_decoded",
"integer_scored_arrays","integer_scored_rows","integer_scored_labelled_positions",
"aggregate_summaries_checked","input_read_open_events","runtime_read_open_events","refused_open_events",
"refused_import_events","model_constructions","model_forward_calls","training_steps",
"model_weight_payloads_read","HIA_VM_calls","HIA_native_calls","child_processes")}
OWN_FDS=set()
WRITTEN=[]
def need(v,why):
    if not v: raise RuntimeError(why)
def sha(b): return hashlib.sha256(b).hexdigest()
def json_bytes(o):
    return (json.dumps(o,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def read_json(p): return json.loads(Path(p).read_text(encoding="utf-8"))
def describe(p):
    p=Path(p); b=p.read_bytes()
    return {"path":str(p),"bytes":len(b),"sha256":sha(b)}
def check(d):
    got=describe(d["path"])
    need(got["bytes"]==d["bytes"] and got["sha256"]==d["sha256"],"identity mismatch: "+d["path"])
    return got
def dirsync():
    fd=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY); OWN_FDS.add(fd)
    try: os.fsync(fd)
    finally: OWN_FDS.discard(fd); os.close(fd)
def create_bytes(name,data):
    p=OUT/name
    need(p.parent==OUT and not p.exists(),"create-only output leaf")
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600); OWN_FDS.add(fd)
    try:
        with os.fdopen(fd,"wb",closefd=False) as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
    finally: OWN_FDS.discard(fd); os.close(fd)
    dirsync()
    d=describe(p); WRITTEN.append(d); return d
def create_json(name,o): return create_bytes(name,json_bytes(o))
def output_limit():
    files=[p for p in OUT.rglob("*") if p.is_file()]
    need(len(files)<=MAX_FILES and all(not p.is_symlink() for p in files),"output file bound")
    total=sum(p.stat().st_size for p in files)
    need(total<=MAX_BYTES,"16 MiB aggregate output bound")
    return {"files":len(files),"bytes":total}
def canonical(np,arrays):
    h=hashlib.sha256()
    for key in sorted(arrays):
        a=np.asarray(arrays[key]); need(a.dtype.kind in "iub","integer/bool identity only")
        h.update(key.encode()); h.update(b"\0"); h.update(a.dtype.str.encode("ascii")); h.update(b"\0")
        h.update(",".join(str(n) for n in a.shape).encode("ascii")); h.update(b"\0")
        h.update(np.ascontiguousarray(a).tobytes(order="C"))
    return h.hexdigest()
def save_arrays(np,name,arrays):
    stream=io.BytesIO(); np.savez(stream,**arrays)
    return {"file":create_bytes(name,stream.getvalue()),"canonical_sha256":canonical(np,arrays),
        "arrays":{k:{"shape":list(v.shape),"dtype":v.dtype.str,"bytes":int(v.nbytes)}
                  for k,v in arrays.items()}}
def install_guard(allowed):
    allowed={str(Path(p).absolute()) for p in allowed}
    runtime=tuple(str(Path(p).absolute())+"/" for p in
        (sys.prefix,sys.base_prefix,"/usr/lib","/usr/local/lib","/lib","/etc","/proc","/sys"))
    forbidden={"torch","transformers","safetensors","scipy","weightcode",
               "socket","urllib.request","http","requests","subprocess"}
    def forbidden_import(name):
        return any(name==prefix or name.startswith(prefix+".") for prefix in forbidden)
    preloaded=sorted(name for name in sys.modules if forbidden_import(name))
    need(not preloaded,"forbidden module already imported: "+",".join(preloaded))
    def audit(event,args):
        if event=="import" and args and forbidden_import(str(args[0])):
            COUNTS["refused_import_events"]+=1; raise PermissionError("FORBIDDEN_IMPORT")
        if event.startswith(("subprocess.","os.exec","os.spawn","os.fork","socket.")):
            raise PermissionError("NO_SUBPROCESS_OR_NETWORK")
        if event=="open":
            p,mode,flags=args
            if isinstance(p,int):
                need(p in OWN_FDS,"unowned fd open"); return
            s=os.path.abspath(os.fsdecode(p))
            write=bool(flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND))
            output=s==str(OUT) or s.startswith(str(OUT)+"/")
            if write:
                if not output:
                    COUNTS["refused_open_events"]+=1; raise PermissionError("WRITE_OUTSIDE_NEW_OUTPUT")
                return
            if s in allowed or output:
                COUNTS["input_read_open_events"]+=1; return
            if not s.startswith("/home/qian-qi/HeptaRuntimeTasks/") and (
                    s.startswith(runtime) or s in ("/dev/urandom","/dev/null")):
                if s.endswith((".npz",".safetensors",".pt",".pth")):
                    COUNTS["refused_open_events"]+=1; raise PermissionError("UNBOUND_ARRAY_OR_WEIGHT_READ")
                COUNTS["runtime_read_open_events"]+=1; return
            COUNTS["refused_open_events"]+=1; raise PermissionError("UNBOUND_INPUT_READ")
    sys.addaudithook(audit)
def integer_score(y,prediction):
    # Independent scalar integer scoring, never original metric functions or saved scores.
    rows=[]; tokens=[]
    for gold,pred in zip(y.tolist(),prediction.tolist()):
        need(len(gold)==len(pred)==59,"integer scorer width")
        labelled=correct=0
        for g,p in zip(gold,pred):
            need(type(g) is int and type(p) is int and 0<=p<7,"integer prediction classes")
            if g!=-1:
                need(0<=g<7,"gold class range"); labelled+=1; correct+=int(p==g)
        need(labelled==48,"48 OUT slots including END")
        rows.append(int(correct==labelled)); tokens.append(correct)
        COUNTS["integer_scored_rows"]+=1; COUNTS["integer_scored_labelled_positions"]+=labelled
    COUNTS["integer_scored_arrays"]+=1
    return rows,tokens
def summary(indices,base,child):
    n=len(indices)
    if not n: return {"n":0},{"n":0}
    rb,tb=base; rc,tc=child
    b=sum(rb[i] for i in indices); c=sum(rc[i] for i in indices)
    bt=sum(tb[i] for i in indices); ct=sum(tc[i] for i in indices)
    fixed=sum((1-rb[i])*rc[i] for i in indices)
    broken=sum(rb[i]*(1-rc[i]) for i in indices)
    need(c-b==fixed-broken,"paired integer conservation")
    display={"n":n,"em_base":b/n,"em_child":c/n,"delta":c/n-b/n,
             "fixed":fixed,"broken":broken,"token_acc_base":bt/(48*n),"token_acc_child":ct/(48*n)}
    exact={"n":n,"em_base_numerator":b,"em_child_numerator":c,"em_denominator":n,
           "token_base_numerator":bt,"token_child_numerator":ct,"token_denominator":48*n,
           "delta_numerator":c-b,"delta_denominator":n,"fixed":fixed,"broken":broken}
    return display,exact

def verify_loaded_numpy(record_descriptor):
    # RECORD itself is fixed by the original input freeze. Bind each currently
    # imported NumPy Python/extension payload, including PCG64 and Generator.
    check(record_descriptor)
    site=Path(record_descriptor["path"]).parent.parent
    table={}
    for row in csv.reader(Path(record_descriptor["path"]).read_text(encoding="utf-8").splitlines()):
        need(len(row)==3,"NumPy RECORD row")
        rel,code,size=row
        if rel.startswith(("numpy/","numpy.libs/")) and code:
            algorithm,digest=code.split("=",1)
            need(algorithm=="sha256","NumPy RECORD SHA256")
            raw=base64.urlsafe_b64decode(digest+"="*((4-len(digest)%4)%4))
            need(len(raw)==32,"NumPy RECORD digest width")
            table[str((site/rel).absolute())]={"bytes":int(size),"sha256":raw.hex()}
    files=[]
    for name,module in sorted(sys.modules.items()):
        if name=="numpy" or name.startswith("numpy."):
            filename=getattr(module,"__file__",None)
            if not filename: continue
            p=str(Path(filename).absolute())
            need(p in table,"loaded NumPy module absent from fixed RECORD: "+name)
            d=check({"path":p,**table[p]})
            if d not in files: files.append(d)
    need(any("/random/_pcg64." in d["path"] for d in files) and
         any("/random/_generator." in d["path"] for d in files),"PCG64/Generator payloads bound")
    return files
