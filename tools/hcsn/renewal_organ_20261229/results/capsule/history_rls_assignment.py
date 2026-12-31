"""HIA score and apply a bounded, possibly non-cyclic class assignment."""
import os,sys,json,hashlib,argparse,runpy,itertools
from pathlib import Path
os.environ["CUDA_VISIBLE_DEVICES"]=""
os.environ["OPENBLAS_NUM_THREADS"]="1"
import numpy as np
ROOT=Path(__file__).resolve().parent
def check(x):
    if not x:raise ValueError("verification")
def sha(b):return hashlib.sha256(b).hexdigest()
def library(n,h):
    p=ROOT/n
    check(sha(p.read_bytes())==h)
    return runpy.run_path(str(p))
def run(tool,archives,emit,consensus=False):
    scalar=library("history_rls_q23_hia.py","778814c3a50fce59f624359788429553a2c3a61235b6c6a3cae66172c4a34f26")
    q=library("history_rls_head_q23.py","81b87ed56c1782d0e84db2b5832a40e9a6b9675131445ecdf4c859627b560feb")
    compiler=scalar["deps"](tool)
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_runtime import _Machine,execute_program
    h=(ROOT/"history_rls_assignment.hepta").read_bytes()
    check(sha(h)=="c090c7ef4546b96ebd0cf35c8ddba138036da75600ca57d1b7460760501e0016")
    p=assemble_program(h.decode())
    closure=(ROOT/"history_rls_consensus.hepta").read_bytes()
    check(sha(closure)=="aa6bd162426e4269b896f1c0587ea5bed05aaa7a468bc6dc24a038048a8b0612")
    closed=assemble_program(closure.decode())
    base=(ROOT/"history_rls_head_q23.i32").read_bytes()
    heads=q["unpack"](base)
    vm=None
    def call(f,a):
        nonlocal vm
        if vm is None or vm.steps>998000:vm=_Machine(p,1_000_000,4096,None,256)
        z=vm.invoke(vm.functions[f],tuple(a))
        return z[0]if len(z)==1 else list(z)
    I=list(range(6))
    def choose(C):
        check(len(C)==36 and all(type(v)==int and 0<=v<=1000000 for v in C))
        candidates=[]
        for perm in itertools.permutations(I):
            r=call("points",C+list(perm))
            check(r==sum(C[6*i+j]for i,j in enumerate(perm)))
            candidates.append((r,list(perm)))
        candidates.sort(key=lambda k:-k[0])
        (top,target),(runner,_)=candidates[:2]
        ok=call("admit",[top,runner,1])
        check(ok==int(top-runner>2))
        if not consensus:
            return dict(permutation=target if ok else I,maximum=top,runner=runner,accepted=bool(ok))
        scores=np.array([value for value,perm in candidates],dtype=int)
        P=np.array([perm for value,perm in candidates],dtype=int)
        support=scores>=top-2
        attainable=scores==top
        records=0
        # Replace one positive-mass cell by any one vote, including a
        # different predicted row. These 36-by-36 changes cover all cases.
        for i,n in enumerate(C):
            if not n:continue
            base=scores-(P[:,i//6]==i%6)
            for j in range(36):
                y=base+(P[:,j//6]==j%6)
                attainable|=y==y.max()
                records+=1
        check(np.all(support|~attainable))
        near=P[support]
        forced=[int(col[0])if np.all(col==col[0])else 6 for col in near.T]
        chosen=execute_program(closed,"close",forced)["result"]
        check(sorted(chosen)==I)
        allow=[row.tolist()for row in P if all(r==k or r==forced[k] for k,r in enumerate(row))]
        width=max(sum(j!=k for j,k in enumerate(a))for a in allow)
        check([a for a in allow if sum(j!=k for j,k in enumerate(a))==width]==[chosen])
        return dict(permutation=chosen,maximum=top,runner=runner,admissible=int(support.sum()),
                    attainable=int(attainable.sum()),perturbations=records,forced=forced,active=width,
                    accepted=bool(width))
    def reorder(g,pi):
        check(sorted(pi)==I)
        sl=slice(6*g,6*g+6)
        for center,W,b in heads:
            for row in list(W)+[b]:
                old=row[sl].tolist()
                new=call("scatter",old+pi)
                check([new[i]for i in pi]==old)
                row[sl]=new
    for name,x in [("points",list(range(36))+I),("admit",[7,5,1]),("admit",[8,5,1]),
                   ("scatter",I+[3,5,2,0,1,4])]:
        check(call(name,x)==execute_program(p,name,x)["result"])
    bad=[[0]*6,[1,1,2,3,4,5],[-1,1,2,3,4,5],[0,1,2,3,4,6]]
    for row in bad:check(call("points",[1]*36+row)==-1)
    # No oracle or held labels are consulted when selecting and applying patches.
    C=json.loads((ROOT/"history_rls_assignment_votes.json").read_bytes())
    check(len(C)==6)
    decisions=[choose(row)for row in C]
    for g,r in enumerate(decisions):reorder(g,r["permutation"])
    edited=q["wire"](heads)
    if emit:
        with emit.open("xb")as f:f.write(edited)
    result=dict(compiler=compiler,program=sha(h),decisions=decisions,checked_permutations=4320,
                invalid_maps_rejected=len(bad),head=sha(edited),changed=int(np.sum(np.frombuffer(base,"<i4")!=np.frombuffer(edited,"<i4"))))
    if archives:
        take=q["source"]()
        expected=json.loads((ROOT/"history_rls_assignment.json").read_bytes())
        mapping=np.asarray(expected["configuration"]["mapping"]+[I]*6)
        for part in ["dev","held"]:
            rows=[take(archives,str(s),part)[3:]for s in [137,311,557]]
            y=rows[0][1];check(all(np.array_equal(y,v)for _,v in rows))
            def calc(h):
                return sum(q["apply"](v,b)[0]for (v,_),b in zip(rows,h))
            old=calc(q["unpack"](base));new=calc(heads)
            target=y//6*6+mapping[y//6,y%6]
            if part=="dev":
                counts=np.zeros((6,36),dtype=int)
                for i,t in enumerate(target):
                    g=t//6
                    if g<6:counts[g,int(old[i,6*g:6*g+6].argmax())*6+t%6]+=1
                check(counts.tolist()==C)
            else:
                z=expected["consensus_held"if consensus else"held"]
                check(int(np.sum(old.argmax(1)==target))==z["before"])
                check(int(np.sum(new.argmax(1)==target))==z["after"])
                check(int(np.sum((new.argmax(1)!=old.argmax(1))&(y>=36)))==z["protected_changed"])
    for g in reversed(I):reorder(g,np.argsort(decisions[g]["permutation"]).tolist())
    check(q["wire"](heads)==base);result["rollback"]=sha(base)
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("compiler_root",type=Path)
    p.add_argument("--emit",type=Path)
    p.add_argument("--archives",type=Path)
    p.add_argument("--consensus",action="store_true")
    args=p.parse_args()
    print(json.dumps(run(args.compiler_root,args.archives,args.emit,args.consensus),sort_keys=True))
