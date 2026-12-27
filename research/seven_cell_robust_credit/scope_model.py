"""Run the scoped ACT inputs end to end with one HIA call per coordinate-step."""
import base64
import importlib.util
import json
from pathlib import Path
import sys
import time
import numpy as np

import scope_cpu
from scope_batch import Owner,selftest
from scope_panel import SCALES,check,design,inputs_record,panel,sha,summary

ROOT=Path(__file__).resolve().parent
REFERENCE=scope_cpu.independent_flow
MODES=("reference","floor24","floor31","near31","reset31")


def counts(raw):
    stats=summary(np.frombuffer(raw,dtype="<f8").reshape(576,8))
    return {case:{k:v["failures_by_group"] for k,v in s["arms"].items()}
            for case,s in stats["by_scope"].items()}


def physical(owner,mode):
    if mode=="reference":
        return REFERENCE
    owner.profile(24 if mode=="floor24" else 31,int(mode in ("near31","reset31")))
    if mode!="reset31":
        return owner.flow
    def reset(u,v,gate):
        # Same projection, HIA transition, bias, head and search. Start
        # every time point from the default half/half state.
        return np.concatenate([owner.flow(u[:,j:j+1],v[:,j:j+1],gate[:,j:j+1])
                               for j in range(u.shape[1])],axis=1)
    return reset


def measure(reader,x,pins,edit,parent,mode,owner):
    saved={}
    def capture(h,y,d,anchor):
        saved["hidden"]=np.concatenate((anchor[None],h))
        return inputs_record(h,y,d,anchor)
    start=time.monotonic_ns()
    scope_cpu.inputs_record=capture
    scope_cpu.independent_flow=physical(owner,mode)
    try:
        raw,record=scope_cpu.run(reader,x,pins,edit)
    finally:
        scope_cpu.inputs_record=inputs_record
        scope_cpu.independent_flow=REFERENCE
    elapsed=time.monotonic_ns()-start
    # Read each head a second time and require byte identity with the actual
    # end-to-end run before comparing it against the reference output.
    spec=reader.manifest["metadata"]["config"]
    for k in spec["heads"]:
        def read(n):
            name="heads."+k+"."+n
            t=reader.tensors[name]
            return reader.read_slice(name,0,t["numel"]).reshape(t["shape"])
        saved[k]=saved["hidden"]@read("weight").T+read("bias")
    check({k:sha(v.tobytes()) for k,v in saved.items()}==record["output_hashes"])
    if mode=="reference":
        check(record["rows_sha256"]==parent["rows_sha256"] and
              record["output_hashes"]==parent["output_hashes"])
    else:
        check(owner.count==int(np.prod(x.shape[:2]))*spec["width"]*spec["layers"])
    # same_last is group 3. All last inputs here match the reference.
    history={}
    for k,v in saved.items():
        last=v[1:,-1].reshape(64,9,-1)[:,3]
        gap=abs(last-v[0,-1])
        history[k]=[float(gap.max()),int(np.count_nonzero(gap.max(1)))]
    record.update(wall_ns=elapsed,time_inside_driver_ns=0 if mode=="reference" else owner.ns,
                  native_calls=0 if mode=="reference" else owner.count,
                  last_history=history,mode=mode)
    return raw,record,saved


def run(source,models,native,root,scale):
    pins=json.loads((ROOT/"scope_lock.json").read_bytes())
    check(sha((ROOT/"scope_cpu.py").read_bytes())==pins["cpu_sha256"])
    check(sha((ROOT/"scope_panel.py").read_bytes())==pins["panel_sha256"])
    check(panel()==pins["panel"])
    p=source/"foundation_20261227/artifacts.py"
    check(sha(p.read_bytes())==pins["dependencies"]["foundation_20261227/artifacts.py"])
    spec=importlib.util.spec_from_file_location("scope_artifacts",p)
    api=importlib.util.module_from_spec(spec)
    sys.modules["scope_artifacts"]=api
    spec.loader.exec_module(api)
    edit=base64.b64decode(json.loads((ROOT/"scope_rows.json").read_bytes())[scale],validate=True)
    parent=json.loads((ROOT/"scope_cpu_receipts.json").read_bytes())[SCALES.index(scale)]
    ref,a=design()
    x=np.concatenate((ref[None],a))
    root.mkdir()
    owner=Owner(native,root/"host")
    checks=selftest(owner)
    meta=pins["models"][scale]
    path=models/scale
    check(sha((path/"manifest.json").read_bytes())==meta["manifest"])
    full={"model":scale,"checks":checks,"numpy":np.__version__,"profiles":[]}
    for mode in MODES:
        start=time.monotonic_ns()
        with api.CheckpointReader(path) as reader:
            raw,info,y=measure(reader,x,meta,edit,parent,mode,owner)
        info["wall_with_load_ns"]=time.monotonic_ns()-start
        with (root/(mode+".bin")).open("xb") as f:
            f.write(raw)
        if mode=="reference":
            baseline=y
            control=counts(raw)
        info["max_abs"]={k:float(abs(v.astype(float)-baseline[k]).max()) for k,v in y.items()}
        info["changed"]={k:int(np.count_nonzero(v!=baseline[k])) for k,v in y.items()}
        info["counts_equal"]=counts(raw)==control
        info["agreements"]={k:v==control[k] for k,v in counts(raw).items()}
        with (root/(mode+".json")).open("x") as f:
            f.write(json.dumps(info,sort_keys=True,allow_nan=False)+"\n")
        print(scale,mode,info["native_calls"],max(info["max_abs"].values()),
              info["counts_equal"],info["wall_with_load_ns"],flush=True)
        full["profiles"].append(info)
    with (root/"result.json").open("x") as f:
        f.write(json.dumps(full,sort_keys=True,allow_nan=False)+"\n")


if __name__=="__main__":
    _,source,models,native,output,scale=sys.argv
    run(Path(source),Path(models),Path(native),Path(output),scale)
