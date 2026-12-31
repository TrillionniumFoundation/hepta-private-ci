"""A bounded cyclic-label correction test. Dev votes are aggregate counts only."""
import os,sys,json,hashlib,runpy,argparse
from pathlib import Path
os.environ["CUDA_VISIBLE_DEVICES"]=""
os.environ["OPENBLAS_NUM_THREADS"]="1"
import numpy as np
def check(x):
    if not x:raise ValueError("verification")
def sha(b):return hashlib.sha256(b).hexdigest()
ROOT=Path(__file__).resolve().parent
def lib(name,seal):
    p=ROOT/name
    check(sha(p.read_bytes())==seal)
    return runpy.run_path(str(p))
def inputs(votes,rotations):
    return [np.roll(row,k).tolist()for row,k in zip(votes,rotations)]
def simple(v,b):
    if not all(type(n)is int and 0<=n<=1000000 for n in [*v,b]):return [-1,-1,-1]
    order=sorted(v,reverse=True)
    margin=order[0]-order[1]
    return [1,v.index(order[0]),margin]if margin>2*b else [0,-1,margin]
def run(deps,emit,real):
    scalar=lib("history_rls_q23_hia.py","778814c3a50fce59f624359788429553a2c3a61235b6c6a3cae66172c4a34f26")
    vector=lib("history_rls_vector96.py","8dfeca4ac18c66cf64eb89466c049a057a3da47092b56f85ed6ddddc0a28848f")
    q=lib("history_rls_head_q23.py","81b87ed56c1782d0e84db2b5832a40e9a6b9675131445ecdf4c859627b560feb")
    compiler=scalar["deps"](deps)
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_runtime import execute_program,_Machine
    vp=assemble_program(vector["vector_program"]())
    source=(ROOT/"history_rls_vote.hepta").read_bytes()
    check(sha(source)=="e9434899694b566866bac4bc6cb3d6fd93642ce6ae056d5162b349d4e7c96fc3")
    gate=assemble_program(source.decode())
    raw=(ROOT/"history_rls_head_q23.i32").read_bytes()
    heads=q["unpack"](raw)
    d=json.loads((ROOT/"history_rls_orbit_input.json").read_bytes())
    # Only the scheduled six edited blocks can be modified. The selector
    # sees support counts without the intended shifts or the held table.
    admitted=d["observed_dev"]
    vm=_Machine(gate,1_000_000,4096,None,256)
    rotate=_Machine(vp,1_000_000,4096,None,256)
    def select(v,b):
        a=[*v,b]
        return list(vm.invoke(vm.functions["vote"],tuple(a)))
    def patch(g,direction):
        sl=slice(6*g,6*g+6)
        for c,W,b in heads:
            for row in list(W)+[b]:
                a=tuple(row[sl].tolist()+[direction])
                row[sl]=list(rotate.invoke(rotate.functions["cycle"],a))
    replay=[];strength=[];gaps=[]
    for g,v in enumerate(admitted):
        b=sum(v)//10
        verdict=select(v,b)
        check(verdict==execute_program(gate,"vote",[*v,b])["result"]==simple(v,b))
        ok,k,gap=verdict
        replay.append(k if ok==1 else 0);strength.append(b);gaps.append(gap)
        for step in range(replay[-1]):patch(g,1)
    edited=q["wire"](heads)
    if emit:
        with emit.open("xb")as f:f.write(edited)
    expected=d["shifts"]
    old=q["unpack"](raw)
    for g,v in enumerate(expected):
        for step in range(v):old=q["edit"](old,g,1)
    check(edited==q["wire"](old))
    # Metrics use stored full 72-class predictions, including errors outside
    # the correct six-class block. A cross-block error stays cross-block.
    counts=d["held_full_counts"]
    shifts=expected+[0]*6
    selected=replay+[0]*6
    before=[v[-k%6]for v,k in zip(counts,shifts)]
    after=[v[(u-k)%6]for v,k,u in zip(counts,shifts,selected)]
    if real:
        take=q["source"]()
        for part,expected_n in (("dev",1147),("held",1311)):
            data=[take(real,k,part)[3:]for k in ("137","311","557")]
            y=data[0][1]
            check(len(y)==expected_n and all(np.array_equal(y,z)for _,z in data))
            def logits(h):return sum(q["apply"](x,w)[0]for (x,_),w in zip(data,h))
            z=logits(q["unpack"](raw))
            if part=="dev":
                votes=np.zeros((6,6),dtype=int)
                for i,v in enumerate(y):
                    g=v//6
                    if g<6:
                        p=z[i,g*6:g*6+6].argmax()
                        votes[g,(v+expected[g]-p)%6]+=1
                check(votes.tolist()==admitted)
            else:
                target=np.asarray([6*(v//6)+(v+shifts[v//6])%6 for v in y])
                check(int(np.sum(z.argmax(1)==target))==sum(before))
                check(int(np.sum(logits(heads).argmax(1)==target))==sum(after))
    for g in reversed(range(len(replay))):
        for _ in range(replay[g]):patch(g,-1)
    check(q["wire"](heads)==raw)
    # Exhaustive small histograms, budgets, ties and invalid counts.
    def hist(n,k):
        if k==1:yield [n];return
        for t in range(n+1):
            for rem in hist(n-t,k-1):yield [t]+rem
    tests=0
    for n in range(8):
        for v in hist(n,6):
            for b in range(4):
                check(select(v,b)==simple(v,b));tests+=1
    for vals in [[-1,0,0,0,0,0,0],[0,1000001,0,0,0,0,2],[1,2,3,4,5,6,-1]]:
        check(select(vals[:6],vals[6])==[-1]*3)
    # Agreement alone does not establish truth.
    check(select([0,0,100,0,0,0],10)==[1,2,100])
    return {"compiler":compiler,"gate":sha(source),"votes":sum(map(sum,admitted)),
            "shifts":replay,"budgets":strength,"plurality_gaps":gaps,
            "old_sha256":sha(raw),"edited_sha256":sha(edited),"exact_rollback":True,
            "small_cases":tests,"invalid_rejected":3,"held_clips":1311,
            "baseline_hits":sum(before),"edited_hits":sum(after),
            "unchanged_group_hits":[sum(before[6:]),sum(after[6:])],"raw_replay":bool(real)}
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("compiler_root",type=Path)
    p.add_argument("--emit",type=Path)
    p.add_argument("--archives",type=Path)
    opts=p.parse_args()
    print(json.dumps(run(opts.compiler_root,opts.emit,opts.archives),sort_keys=True))
