"""Read only the fixed 40 saved laws and enclose their exact-real kappa=1 CE.

This runner has four declared constant-law checks, no model/codec/optimizer/RNG
or provider operation. It never changes the original binary64 acceptance rule.
Run once with -I -B, an externally pinned request and a new output directory.
"""
import argparse
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import re
import stat
import struct
import sys
import time
import traceback
import zipfile
from fractions import Fraction as Q

ROOT=Path(__file__).resolve().parent
SOURCE_NAMES=("rational_ce.py","PROOF_ZH.md","PROTOCOL.json","run_saved.py")
CONTEXTS=tuple(range(8,16))
CHECKPOINTS=(
 ("before","original_archive","science/actual/before","original_before_audit","old"),
 ("original_step_1_8","original_archive","science/actual/after","original_after_audit","old"),
 ("step_1_32","backtrack_archive","science/candidates/step_1_32","backtrack_step_1_32_aggregate","new"),
 ("step_1_128","backtrack_archive","science/candidates/step_1_128","backtrack_step_1_128_aggregate","new"),
 ("step_1_512","backtrack_archive","science/candidates/step_1_512","backtrack_step_1_512_aggregate","new"))
CONSTANT_REWARDS=(Q(-1),Q(0),Q(1,3),Q(1))
MARGIN=Q(1,1000000)
MAX_FILE=4<<20
MAX_OUTPUT=8<<20
MAX_FILES=96
ARCHIVE_CAP=100<<20
HELPER={"bytes":5833,"sha256":"fd5bc54f8d7ded0911d57c887fbb583f812644baffa12ecc1dde3df3e148243c"}

def need(ok,why):
    if not ok:raise ValueError(why)

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def words(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()

def strict(raw):
    def pairs(rows):
        out={}
        for k,v in rows:
            need(k not in out,"Duplicate JSON key");out[k]=v
        return out
    def reject(_):raise ValueError("Nonfinite JSON token")
    def number(s):
        value=float(s);need(math.isfinite(value),"Overflowing JSON number");return value
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=reject,parse_float=number)

def stamp(s):
    return tuple(getattr(s,k) for k in ("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns"))

def read(path,cap):
    p=Path(path)
    need(p.is_absolute() and p==p.resolve() and not any(x.is_symlink() for x in (p,*p.parents)),
         "Canonical absolute original without symlinks")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        a=os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=cap,"Bounded single-link original")
        raw=f.read(cap+1);b=os.fstat(f.fileno())
    need(len(raw)==a.st_size and stamp(a)==stamp(b)==stamp(p.lstat()),"Original changed while reading")
    return raw,stamp(b)

def pin(raw,descriptor):
    need(type(descriptor) is dict and set(descriptor)=={"bytes","sha256"}
         and type(descriptor["bytes"]) is int and descriptor["bytes"]>=0
         and type(descriptor["sha256"]) is str and re.fullmatch("[a-f0-9]{64}",descriptor["sha256"]),
         "Exact byte identity descriptor")
    need(identity(raw)==descriptor,"Original size/SHA differs")

def rational(v):
    need(type(v) is list and len(v)==2 and all(type(x) is str and len(x)<=128 for x in v),"Bounded rational strings")
    need(re.fullmatch(r"0|-?[1-9][0-9]*",v[0]) and re.fullmatch(r"[1-9][0-9]*",v[1]),"Canonical rational integer spelling")
    n,d=map(int,v);q=Q(n,d)
    need((q.numerator,q.denominator)==(n,d),"Reduced rational")
    return q

def pair(q):
    return [str(q.numerator),str(q.denominator)]

def exception(exc):
    t=traceback.TracebackException.from_exception(exc,capture_locals=False,
                       max_group_width=sys.maxsize,max_group_depth=sys.maxsize)
    return {"type":type(exc).__name__,"message":str(exc),"traceback":"".join(t.format())}

class Evidence:
    def __init__(self,path,forbidden):
        self.root=Path(path)
        need(self.root.is_absolute() and self.root==self.root.resolve() and not self.root.exists()
             and not any(p.is_symlink() for p in (self.root,*self.root.parents)),"Fresh canonical private output")
        for item in forbidden:
            p=Path(item).resolve()
            need(self.root!=p and self.root not in p.parents
                 and not self.root.is_relative_to(p if p.is_dir() else p.parent),"Output must be separate from originals")
        self.root.mkdir(mode=0o700);self.files={};self.intentions=[];self.total=0
    def put(self,name,raw):
        p=Path(name)
        need(type(name) is str and name and p.as_posix()==name and not p.is_absolute()
             and ".." not in p.parts and all(re.fullmatch(r"[A-Za-z0-9_.-]+",s) for s in p.parts),"Safe output name")
        need(type(raw) is bytes and len(raw)<=MAX_FILE and name not in self.files
             and len(self.intentions)<MAX_FILES and self.total+len(raw)<=MAX_OUTPUT,"Bounded complete output")
        self.intentions.append({"name":name,**identity(raw)})
        dest=self.root/p;dest.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        fd=os.open(dest,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,"wb") as f:
            need(f.write(raw)==len(raw),"Full evidence write");f.flush();os.fsync(f.fileno())
        need(read(dest,MAX_FILE)[0]==raw,"Evidence readback")
        self.files[name]=identity(raw);self.total+=len(raw)
    def json(self,name,value):
        self.put(name,words(value))
    def inventory(self):
        found={};total=0
        def fail(exc):raise exc
        for base,dirs,names in os.walk(self.root,followlinks=False,onerror=fail):
            need(all(not (Path(base)/d).is_symlink() for d in dirs),"No output directory symlink")
            for name in names:
                p=Path(base)/name;raw,_=read(p,MAX_FILE);found[p.relative_to(self.root).as_posix()]=identity(raw);total+=len(raw)
                need(len(found)<=MAX_FILES and total<=MAX_OUTPUT,"Full actual prefix bound")
        return found

def source_bytes(manifest_sha):
    raw,st=read(ROOT/"SOURCE_MANIFEST.json",262144)
    need(identity(raw)["sha256"]==manifest_sha,"External source manifest SHA")
    m=strict(raw);need(m["schema"]=="finite-real-ce-saved-runner-source-v2" and set(m["files"])==set(SOURCE_NAMES),"Exact four-source closure")
    result={"SOURCE_MANIFEST.json":raw};stats={"SOURCE_MANIFEST.json":st}
    for name,d in m["files"].items():
        need(set(d)=={"bytes","sha256","git_blob_sha1"},"Complete source identity")
        b,s=read(ROOT/name,262144);pin(b,{k:d[k] for k in ("bytes","sha256")})
        need(hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==d["git_blob_sha1"],"Source Git blob")
        result[name]=b;stats[name]=s
    pin(result["rational_ce.py"],HELPER)
    return result,stats

def load_helper(sources):
    name="rational_ce"
    need(name not in sys.modules,"No shadowed helper module")
    spec=importlib.util.spec_from_file_location(name,ROOT/"rational_ce.py")
    module=importlib.util.module_from_spec(spec);sys.modules[name]=module
    exec(compile(sources["rational_ce.py"],str(ROOT/"rational_ce.py"),"exec"),module.__dict__)
    return module

def open_archive(raw):
    z=zipfile.ZipFile(io.BytesIO(raw));rows=z.infolist();names=[r.filename for r in rows]
    need(not z.comment and 0<len(rows)<=4096 and len(set(names))==len(names),"Unique bounded original ZIP namespace")
    for r in rows:
        p=Path(r.filename)
        need(not r.is_dir() and not p.is_absolute() and ".." not in p.parts and p.as_posix()==r.filename
             and not r.flag_bits&1 and r.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED)
             and stat.S_IFMT(r.external_attr>>16) in (0,stat.S_IFREG) and 0<=r.file_size<=MAX_FILE,
             "Regular bounded original member")
    need(sum(r.file_size for r in rows)<=128<<20,"Original archive expansion bound")
    manifest_raw=z.read("FILE_MANIFEST.json");manifest=strict(manifest_raw)
    need(manifest["schema"]=="stateful-joint-complete-original-files-v1"
         and set(manifest["files"])==set(names)-{"FILE_MANIFEST.json"},"Complete original member manifest")
    return z,manifest["files"],manifest_raw

def law(raw):
    s=strict(raw)
    need(s["schema"]=="stateful-f64-actual-post-generation-score-v1"
         and type(s["leaves"]) is list and len(s["leaves"])==73,"Exactly73 saved actual leaves")
    ps=[];rs=[]
    for index,row in enumerate(s["leaves"]):
        need(type(row["index"]) is int and row["index"]==index,"Complete leaf order")
        p=rational(row["probability"]);r=rational(row["net_reward"])
        q=tuple(rational(v) for v in row["modal_quality"])
        g=rational(row["joint_quality"]);fee=rational(row["fee"])
        charge_word=row["charge_f64_le_hex"]
        need(type(charge_word) is str and re.fullmatch("[a-f0-9]{16}",charge_word),"Original whole charge word")
        charge=struct.unpack("<d",bytes.fromhex(charge_word))[0]
        need(math.isfinite(charge) and Q.from_float(charge)==fee,"Exact fee equals saved binary64 whole charge")
        need(p>0 and (1024*p).denominator==1 and len(q)==4 and all(0<=v<=1 for v in q),
             "Positive count/1024 mass and four exact codec qualities")
        need(g==sum(q,Q(0))/8+min(q)/2 and 0<=fee<=1 and r==g-fee and -1<=r<=1,
             "Exact joint-quality/fee/reward algebra")
        ps.append(p);rs.append(r)
    need(sum(ps,Q(0))==1,"Complete normalized exact law")
    return tuple(ps),tuple(rs),s

def saved_words(metadata,kind):
    if kind=="old":
        need(metadata["schema"]=="stateful-independent-actual-panel-audit-v1","Original independent panel schema")
        rows=metadata["contexts"];aggregate=metadata["aggregate"]
        need(len(rows)==8 and tuple(r["context"] for r in rows)==CONTEXTS,"Original audit context order")
        return tuple(r["conditional_CE"]["value_f64_le_hex"] for r in rows),aggregate["mean_eight_conditional_CE_f64_le_hex"],aggregate["pooled_uniform_context_CE"]["value_f64_le_hex"],rows
    need(metadata["schema"]=="actual-backtrack-fixed-eight-aggregate-v1" and metadata["contexts"]==list(CONTEXTS),
         "New independently audited aggregate schema")
    rows=metadata["conditional"]
    need(len(rows)==8 and tuple(r["context"] for r in rows)==CONTEXTS,"New aggregate context order")
    return tuple(r["CE"]["hex_le"] for r in rows),metadata["mean_conditional_CE"]["hex_le"],metadata["pooled_CE"]["hex_le"],rows

def expected_names():
    names={"source/"+n for n in (*SOURCE_NAMES,"SOURCE_MANIFEST.json")}
    names|={"REQUEST.original.json","SOURCE_IDENTITIES_BEFORE.json","INPUT_IDENTITIES_BEFORE.json",
            "LAW_INPUTS.json","CE_RESULTS.json","CONSTANT_LAWS.json","IDENTITIES_AFTER.json",
            "RESULT.json","OUTPUT_MANIFEST.json","TERMINAL.json"}
    names|={"metadata/"+r+".original.json" for _,_,_,r,_ in CHECKPOINTS}
    names|={"metadata/"+r+".original.json" for r in ("original_terminal","backtrack_terminal")}
    names|={"metadata/"+r+".member_manifest.original.json" for r in ("original_archive","backtrack_archive")}
    names|={"SCORES/"+name+"/context_%02d.json"%c for name,*_ in CHECKPOINTS for c in CONTEXTS}
    need(len(names)==64,"Fixed complete64-file result namespace")
    return names

def calculate(h,laws,metadata,tick,partial):
    constants=[];partial["constant_checks"]=constants
    for reward in CONSTANT_REWARDS:
        tick();value,moment=h.ce_bounds((Q(1),),(reward,))
        need(value.lo<=reward<=value.hi and value.width<=h.WIDTH_LIMIT,"Declared constant-law exact reward enclosure")
        constants.append({"reward":pair(reward),"exact_CE":pair(reward),"CE":h.report(value),
                          "moment":h.report(moment),"contains_exact_reward":True})
    results={};aggregates={}
    for label,_,_,role,kind in CHECKPOINTS:
        words_by_context,mean_word,pooled_word,rows=saved_words(metadata[role],kind)
        ces=[];moments=[];conditional=[]
        partial["current_checkpoint"]=label;partial["conditional_prefix"]=conditional
        for pos,context in enumerate(CONTEXTS):
            tick();item=laws[label][pos]
            need(item["context"]==context and item["generation_sha256"]==rows[pos]["generation_sha256"],
                 "Exact original law belongs to independently recorded context/generation")
            p=tuple(rational(v) for v in item["probabilities"]);r=tuple(rational(v) for v in item["rewards"])
            value,moment=h.ce_bounds(p,r);ces.append(value);moments.append(moment)
            conditional.append({"context":context,"score_member":item["score_member"],
                "score_identity":item["score_identity"],"leaf_count":73,"CE":h.report(value),
                "moment":h.report(moment),"saved_word_error":h.recorded_f64_error(words_by_context[pos],value)})
        mean=h.uniform_mean(tuple(ces))
        pooled_moment=h.uniform_mean(tuple(moments));pooled=h.ce_from_moment(pooled_moment)
        results[label]={"conditional":conditional,
            "mean_conditional":{"CE":h.report(mean),"saved_word_error":h.recorded_f64_error(mean_word,mean)},
            "pooled":{"CE":h.report(pooled),"moment":h.report(pooled_moment),
                      "saved_word_error":h.recorded_f64_error(pooled_word,pooled)}}
        aggregates[label]=(mean,pooled)
        partial["completed_checkpoints"]=results
    deltas={}
    for label,_,_,_,_ in CHECKPOINTS[1:]:
        delta={}
        for index,name in enumerate(("mean_conditional","pooled")):
            bounds=h.subtract(aggregates[label][index],aggregates["before"][index])
            after=rational(results[label][name]["saved_word_error"]["recorded_exact"])
            before=rational(results["before"][name]["saved_word_error"]["recorded_exact"])
            recorded=after-before
            delta[name]={"real_CE_delta":h.report(bounds),"engineering_margin":pair(MARGIN),
                "at_least_margin_certified":bounds.lo>=MARGIN,"below_margin_certified":bounds.hi<MARGIN,
                "threshold_unresolved":bounds.lo<MARGIN<=bounds.hi,
                "recorded_endpoint_word_difference":pair(recorded),
                "recorded_difference_minus_real_delta":h.report(h.Interval(recorded-bounds.hi,recorded-bounds.lo))}
        deltas[label]=delta
    return {"schema":"saved-finite-real-ce-results-v2","checkpoints":results,
        "deltas_relative_to_before":deltas,"conditional_laws":40,"leaf_records":2920,
        "mean_aggregates":5,"pooled_aggregates":5,"delta_pairs":8,
        "original_F64_selection_changed":False,"new_candidate_or_model_or_codec_calls":0,
        "scope":"Exact saved finite-law numerical enclosures; no statistical or generalization claim"},constants

def finish(evidence,passed,completed,errors):
    evidence.json("RESULT.json",{"schema":"saved-real-ce-pending-result-v2","passed":False,
        "pending_terminal":True,"calculation_completed":completed,"errors":errors,
        "success_requires":"TERMINAL passed plus genuine process exit0 and no failure override"})
    found=evidence.inventory()
    if passed:
        need(found==evidence.files and set(found)==expected_names()-{"OUTPUT_MANIFEST.json","TERMINAL.json"},
             "All complete originals before final terminal")
    evidence.json("OUTPUT_MANIFEST.json",{"schema":"saved-real-ce-original-manifest-v2",
        "files":found,"intentions":list(evidence.intentions),"includes_complete_and_partial_prefixes":True})
    evidence.json("TERMINAL.json",{"schema":"saved-real-ce-terminal-v2","passed":passed,
        "error_count":len(errors),"manifest":evidence.files["OUTPUT_MANIFEST.json"],
        "result":evidence.files["RESULT.json"],"requires_real_exit_zero":True,
        "model_codec_optimizer_or_provider_executed":False})
    fd=os.open(evidence.root,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    if passed:
        final=evidence.inventory()
        need(final==evidence.files and set(final)==expected_names(),"Exact complete successful words and namespace")

def run(args):
    started=time.monotonic();evidence=None;errors=[];completed=False;passed=False
    sources={};source_stats={};originals={};input_stats={};archives={};laws={};partial={}
    request_raw=None;request_stat=None;request=None
    def tick():
        need(time.monotonic()-started<560,"Cooperative calculation budget exceeded; retain complete prefix")
    def failure(exc,where):
        row={"where":where,**exception(exc)};errors.append(row)
        sys.stderr.write(row["traceback"]);sys.stderr.flush()
    try:
        need(sys.flags.isolated==1 and sys.dont_write_bytecode and sys.flags.optimize==0,
             "Use unoptimized isolated Python -I -B")
        sources,source_stats=source_bytes(args.source_manifest_sha256)
        protocol=strict(sources["PROTOCOL.json"])
        request_raw,request_stat=read(args.request,65536)
        need(identity(request_raw)["sha256"]==args.request_sha256,"External complete request SHA")
        request=strict(request_raw)
        need(set(request)=={"schema","source_manifest_sha256","inputs","output","requested_scope","automatic_retry"}
             and request["schema"]=="saved-finite-real-ce-request-v2"
             and request["source_manifest_sha256"]==args.source_manifest_sha256
             and request["automatic_retry"] is False
             and request["requested_scope"]=="40_saved_laws_plus_four_declared_constants","Exact fixed request")
        descriptors=request["inputs"];fixed=protocol["runner"]["fixed_input_identities"]
        need(type(descriptors) is dict and set(descriptors)==set(fixed) and len(descriptors)==9,
             "Exactly two archives, five saved-word reports and two prior audit terminals")
        for role,d in descriptors.items():
            need(type(d) is dict and set(d)=={"path","bytes","sha256"} and type(d["path"]) is str,
                 "Exact external original descriptor")
            need({k:d[k] for k in ("bytes","sha256")}==fixed[role],"Predeclared original identity")
        need(len({d["path"] for d in descriptors.values()})==9,"Distinct original inputs")
        evidence=Evidence(request["output"],[ROOT,Path(args.request),*[d["path"] for d in descriptors.values()]])
        evidence.put("REQUEST.original.json",request_raw)
        for name,raw in sources.items():evidence.put("source/"+name,raw)
        evidence.json("SOURCE_IDENTITIES_BEFORE.json",{n:{"identity":identity(b),"stat":source_stats[n]} for n,b in sources.items()})
        for role,d in descriptors.items():
            tick();cap=ARCHIVE_CAP if role.endswith("_archive") else MAX_FILE
            raw,st=read(d["path"],cap);pin(raw,{k:d[k] for k in ("bytes","sha256")})
            originals[role]=raw;input_stats[role]=st
            if not role.endswith("_archive"):evidence.put("metadata/"+role+".original.json",raw)
        evidence.json("INPUT_IDENTITIES_BEFORE.json",{"request":{"identity":identity(request_raw),"stat":request_stat},
            "inputs":{r:{"descriptor":descriptors[r],"stat":input_stats[r]} for r in originals}})
        metadata={r:strict(b) for r,b in originals.items() if not r.endswith("_archive")}
        for role,schema in (("original_terminal","stateful-saved-audit-terminal-v1"),
                            ("backtrack_terminal","backtrack-saved-audit-terminal-v1")):
            t=metadata[role]
            need(t["schema"]==schema and t["passed"] is True and t["error_count"]==0
                 and t["requires_real_exit_zero"] is True and t["model_or_gradient_replayed"] is False,
                 "Pinned prior independently completed audit terminal")
        for role in ("original_archive","backtrack_archive"):
            tick();z,index,raw=open_archive(originals[role]);archives[role]=(z,index)
            evidence.put("metadata/"+role+".member_manifest.original.json",raw)
        target_refs={};price_reference=None
        for label,archive_role,prefix,report_role,kind in CHECKPOINTS:
            laws[label]=[];z,index=archives[archive_role]
            _,_,_,audited=saved_words(metadata[report_role],kind)
            for pos,context in enumerate(CONTEXTS):
                tick();member=prefix+"/context_%02d/SCORES.json"%context
                raw=z.read(member);pin(raw,index[member])
                evidence.put("SCORES/"+label+"/context_%02d.json"%context,raw)
                ps,rs,s=law(raw)
                need(s["generation_sha256"]==audited[pos]["generation_sha256"],"Law and saved CE generation identity")
                if context in target_refs:need(s["targets"]==target_refs[context],"Same target identities across five checkpoints")
                else:target_refs[context]=s["targets"]
                if price_reference is not None:need(s["prices"]==price_reference,"Same full recorded research-price contract")
                else:price_reference=s["prices"]
                laws[label].append({"context":context,"score_member":member,"score_identity":identity(raw),
                    "generation_sha256":s["generation_sha256"],"probabilities":[pair(p) for p in ps],
                    "rewards":[pair(r) for r in rs]})
        evidence.json("LAW_INPUTS.json",{"schema":"saved-real-ce-exact-law-inputs-v2","laws":laws,
            "targets":target_refs,"prices":price_reference,"conditional_laws":40,"leaf_records":2920,
            "source_archives":{r:fixed[r] for r in archives},
            "scope":"Saved exact p/R only; prior byte-codec/native-exit verification is inherited from pinned audits, not replayed."})
        tick();h=load_helper(sources)
        result,constants=calculate(h,laws,metadata,tick,partial)
        tick();evidence.json("CONSTANT_LAWS.json",{"schema":"saved-real-ce-four-constant-checks-v2","checks":constants})
        evidence.json("CE_RESULTS.json",result);completed=True
    except BaseException as exc:
        failure(exc,"admission_or_calculation")
        if evidence is not None:
            for name,value in (("FAILURE.json",{"passed":False,"errors":errors}),
                               ("LAW_INPUTS.partial.json",{"laws":laws}),
                               ("CE_RESULTS.partial.json",partial),
                               ("INPUT_IDENTITIES.partial.json",{"inputs":{r:{"identity":identity(b),"stat":input_stats[r]} for r,b in originals.items()}})):
                try:evidence.json(name,value)
                except BaseException as nested:failure(nested,"retain_"+name)
    finally:
        for z,_ in archives.values():
            try:z.close()
            except BaseException as exc:failure(exc,"close_original_archive")
        after={"sources":{},"inputs":{},"request":None,"errors":[]}
        checks=[("sources",n,str(ROOT/n),b,source_stats[n],262144) for n,b in sources.items()]
        checks.extend(("inputs",r,request["inputs"][r]["path"],b,input_stats[r],
                       ARCHIVE_CAP if r.endswith("_archive") else MAX_FILE) for r,b in originals.items())
        if request_raw is not None:checks.append(("request","request",args.request,request_raw,request_stat,65536))
        for group,name,path,old,old_stat,cap in checks:
            try:
                raw,st=read(path,cap);observation={"identity":identity(raw),"stat":st}
                if group=="request":after["request"]=observation
                else:after[group][name]=observation
                need(raw==old and st==old_stat,"Original identity changed: "+group+"/"+name)
            except BaseException as exc:
                failure(exc,"final_identity_"+group+"/"+name);after["errors"].append(errors[-1])
        if evidence is not None:
            try:evidence.json("IDENTITIES_AFTER.json",after)
            except BaseException as exc:failure(exc,"retain_final_identity")
            passed=completed and not errors and len(originals)==9 and len(sources)==5
            try:finish(evidence,passed,completed,errors)
            except BaseException as exc:
                passed=False;failure(exc,"finalize_complete_evidence")
                try:evidence.json("FINALIZATION_FAILURE.json",{"passed":False,"errors":errors,
                    "actual_prefix":evidence.inventory(),"intentions":evidence.intentions,
                    "requires_nonzero_exit":True})
                except BaseException as nested:failure(nested,"retain_finalization_failure")
    report={"schema":"saved-real-ce-process-status-v2","passed":passed,"completed_calculation":completed,
            "conditional_laws":40 if completed else None,"constant_checks":4 if completed else None,
            "output":str(evidence.root) if evidence else None,"wall_seconds":time.monotonic()-started,
            "errors":len(errors),"new_model_or_codec_calls":0,"original_selection_changed":False}
    print(json.dumps(report,sort_keys=True,allow_nan=False),flush=True)
    return 0 if passed else 1

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--request",required=True)
    p.add_argument("--request-sha256",required=True)
    p.add_argument("--source-manifest-sha256",required=True)
    return run(p.parse_args())

if __name__=="__main__":
    raise SystemExit(main())
