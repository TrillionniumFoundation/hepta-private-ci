"""CPU HIA gate and optional raw-feature verification for a finite shift task."""
import pathlib,sys,hashlib,json,runpy,os,argparse
from pathlib import Path
os.environ["CUDA_VISIBLE_DEVICES"]=""
os.environ["OPENBLAS_NUM_THREADS"]="1"
import numpy as np
def check(x):
    if not x:raise ValueError("verification")
def sha(b):return hashlib.sha256(b).hexdigest()
ROOT=Path(__file__).resolve().parent
def library(name,seal):
    p=ROOT/name
    check(sha(p.read_bytes())==seal)
    return runpy.run_path(str(p))
def run(base,archives):
    compiler=library("history_rls_q23_hia.py","778814c3a50fce59f624359788429553a2c3a61235b6c6a3cae66172c4a34f26")["deps"](base)
    q=library("history_rls_head_q23.py","81b87ed56c1782d0e84db2b5832a40e9a6b9675131445ecdf4c859627b560feb")
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_runtime import execute_program,_Machine
    code=(ROOT/"history_rls_guard.hepta").read_bytes()
    check(sha(code)=="f7952be013f2e799555fbfe219cf0936eb5351c1c3ae5c0b029c5fbb6beaba91")
    program=assemble_program(code.decode())
    vm=_Machine(program,1_000_000,4096,None,256)
    runs=0
    def decide(row,t,b):
        nonlocal vm,runs
        if vm.steps>999000:vm=_Machine(program,1_000_000,4096,None,256)
        args=row.tolist()+[int(t),int(b)]
        z=list(vm.invoke(vm.functions["guard"],tuple(args)))
        gap=int(np.max(row[:36])-np.max(row[36:]))
        want=int(gap>t>=0 and b>0)
        check(z==[want,b-want,gap])
        runs+=1
        return z
    threshold=107104
    for gap in [-1,0,1,threshold-1,threshold,threshold+1]:
        x=np.full(72,-1000000,dtype=np.int64)
        x[8]=gap;x[51]=0
        for credit in [0,1,25]:
            check(decide(x,threshold,credit)==execute_program(program,"guard",x.tolist()+[threshold,credit])["result"])
    raw=(ROOT/"history_rls_head_q23.i32").read_bytes()
    orig=q["unpack"](raw)
    altered=orig
    shifts=[2,5,1,4,3,2]+[0]*6
    for g in range(6):
        for _ in range(shifts[g]):altered=q["edit"](altered,g,1)
    check(sha(q["wire"](altered))=="d9bb77a331e8557fbeef3a49fa71c8ca2fea1b3a3317bcb1e79ddc56ea30afe7")
    evidence={}
    rng=np.random.default_rng(3809)
    for part in (["synthetic","dev","held"]if archives else ["synthetic"]):
        if part=="synthetic":
            data=[rng.normal(size=(192,96))for _ in range(3)]
            y=rng.integers(0,72,192)
        else:
            stage=[q["source"]()(archives,str(i),part)[3:]for i in [137,311,557]]
            y=stage[0][1];check(all(np.array_equal(v,y)for a,v in stage))
            data=[a for a,v in stage]
        def collect(h):return sum(q["apply"](x,p)[0]for x,p in zip(data,h))
        old,new=collect(orig),collect(altered)
        margin=old[:,:36].max(1)-old[:,36:].max(1)
        if part=="dev":
            protected=np.sort(margin[y>=36])[::-1]
            check(int(max(0,protected[len(protected)//20]))==threshold)
        truth=np.array([6*(v//6)+(v+shifts[v//6])%6 for v in y])
        parent=old.argmax(1)
        order=sorted(range(len(y)),key=lambda i:(-int(margin[i]),i))
        result=[]
        for quota in ([0,25,len(y)]if part=="synthetic"else [0,5,10,25,50,100,200,400,800,1311]):
            selected=parent.copy()
            left=quota
            for i in order:
                yes,left,_=decide(old[i],threshold,left)
                if yes:selected[i]=new[i].argmax()
            changed=selected!=parent
            check(int(changed.sum())<=quota-left)
            result.append(dict(quota=quota,hits=int(np.sum(selected==truth)),
                       changed=int(changed.sum()),protected_changed=int(np.sum(changed&(y>=36))),
                       restored=int(np.sum((selected==truth)&(parent!=truth))),
                       errors=int(np.sum((selected!=truth)&(parent==truth)))))
        if part!="synthetic":
            recorded=json.loads((ROOT/"history_rls_guard.json").read_bytes())
            check(result==recorded[part]["quotas"]["report"])
        evidence[part]=result
    return dict(compiler=compiler,program=sha(code),vm_calls=runs,public_checks=18,results=evidence)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("compiler_root",type=Path)
    p.add_argument("--archives",type=Path)
    args=p.parse_args()
    print(json.dumps(run(args.compiler_root,args.archives),sort_keys=True))
