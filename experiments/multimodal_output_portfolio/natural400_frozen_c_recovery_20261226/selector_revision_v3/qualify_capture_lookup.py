"""Six actual-AST name checks; no task import, recovery, bank, model or frame read."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace

OLD="614b1dcba04b54fb34a437698688056d6b8ea42362d0b43218d60521f7d30dd5"
NEW="cdf7668c4cca4aed2c6d712c1fb79e869308eb4ec640d0485a9ca895ce67eaa6"
NAMES=("original_train_collision","original_eval_collision","all_five_labels",
       "missing_exact_refused","multiple_exact_refused","anchored_labels")

def lookup(path,expected):
    raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError("Exact frozen source required")
    tree=ast.parse(raw,filename=str(path))
    cls=[n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=="Recovery"]
    if len(cls)!=1:raise ValueError("Unique Recovery class")
    fn=[n for n in cls[0].body if isinstance(n,ast.FunctionDef) and n.name=="load"]
    if len(fn)!=1:raise ValueError("Unique actual load")
    loop=[n for n in fn[0].body if isinstance(n,ast.For)]
    if len(loop)!=1:raise ValueError("Unique actual five-label loop")
    body=loop[0].body
    found=[i for i,n in enumerate(body) if isinstance(n,ast.Assign)
        and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id=="matches"]
    if len(found)!=1:raise ValueError("Unique actual assignment")
    i=found[0];guard=body[i+1]
    if not isinstance(guard,ast.If) or len(guard.body)!=1 or not isinstance(guard.body[0],ast.Raise) or guard.orelse:
        raise ValueError("Actual immediate uniqueness refusal")
    wrapper=ast.parse("def extracted(self,suffix):\n    return None\n")
    wrapper.body[0].body=[body[i],guard,ast.Return(value=ast.Subscript(
        value=ast.Name(id="matches",ctx=ast.Load()),slice=ast.Constant(value=0),ctx=ast.Load()))]
    import re
    ns={"__builtins__":{"len":len,"ValueError":ValueError},"re":re}
    exec(compile(ast.fix_missing_locations(wrapper),str(path)+"#actual-lookup-only","exec"),ns)
    return ns["extracted"],{"source_sha256":expected,"assignment":ast.dump(body[i],include_attributes=False),
                           "guard":ast.dump(guard,include_attributes=False)}

def call(fn,names,suffix):
    try:return {"returned":fn(SimpleNamespace(index={"captures":dict.fromkeys(names)}),suffix),"error":None}
    except ValueError as e:return {"returned":None,"error":{"type":type(e).__name__,"message":str(e)}}

def write(path,value):
    raw=(json.dumps(value,sort_keys=True,indent=2)+"\n").encode()
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view)
            if n<=0:raise OSError("Nonprogressing write")
            view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",required=True);p.add_argument("--old-source",required=True)
    p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False);rows=[];error=None;attempts=0
    try:
        new,ni=lookup(a.source,NEW);old,oi=lookup(a.old_source,OLD)
        write(a.output/"ACTUAL_AST.original.json",{"old":oi,"new":ni})
        def invoke(fn,names,suffix):
            nonlocal attempts
            attempts+=1
            returned=call(fn,names,suffix)
            write(a.output/("RETURN_%02d.json"%attempts),{"names":names,"suffix":suffix,"returned":returned})
            return returned
        def save(name,returns,ok):
            row={"case":name,"actual_returns":returns,"passed":bool(ok)}
            write(a.output/(name+".json"),row);rows.append(row)
            if not ok:raise AssertionError("Fixed pure case failed: "+name)
        train=["snapshot_004464_train_observations","snapshot_004465_case_complete_train_observations"]
        r=[invoke(old,train,"_train_observations"),invoke(new,train,"_train_observations")]
        save(NAMES[0],r,r[0]["error"] is not None and r[1]["returned"]==train[0])
        ev=["snapshot_004804_eval_observations","snapshot_004805_case_complete_exposed_eval_observations"]
        r=invoke(new,ev,"_eval_observations");save(NAMES[1],r,r["returned"]==ev[0])
        suffixes=["_train_"+x for x in ("observations","actual_static_tree","actual_complete_emissions",
                                      "actual_hard_scores","actual_static_objective")]
        actual=["snapshot_"+str(100+i).zfill(6)+x for i,x in enumerate(suffixes)]
        decoys=["snapshot_009999_case_complete"+x for x in suffixes]
        r=[invoke(new,actual+decoys,x) for x in suffixes]
        save(NAMES[2],r,[x["returned"] for x in r]==actual)
        r=invoke(new,train[1:],"_train_observations");save(NAMES[3],r,r["error"] is not None)
        r=invoke(new,[train[0],"snapshot_004466_train_observations"],"_train_observations")
        save(NAMES[4],r,r["error"] is not None)
        names=["prefix_snapshot_000001_train_observations","snapshot_000001_train_observations_tail",
               "snapshot_1_train_observations","snapshot_1000000_train_observations"]
        r=invoke(new,names,"_train_observations");save(NAMES[5],r,r["returned"]==names[-1])
    except BaseException as e:
        error={"type":type(e).__name__,"message":str(e)}
        write(a.output/"FAILURE.json",{"error":error,"completed_cases":rows,"attempts":attempts})
    result={"passed":error is None,"cases":rows,"case_names":list(NAMES),"groups":6,
        "lookup_attempts":attempts,"original_failure_not_relabelled":True,
        "models":0,"bank_reads":0,"frame_reads":0,"source_imports":0,"old_recovery_reruns":0,"error":error}
    write(a.output/"RESULT.json",result);print(json.dumps(result,sort_keys=True))
    return 0 if error is None else 1

if __name__=="__main__":raise SystemExit(main())
