"""Certify unchanged/changed decisions using one-sided gap tests. Unknown keys incur full loss."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import tables as model

k,a,t,check,np,HERE=model.k,model.audit,model.t,model.check,model.np,model.HERE
NAMES=a.NAMES
STATUSES=("same","different")
WIDTH=1<<60
FILES=("PLAN.md","kernel.py","tables.py","tables.json","marginals.py","marginals.json",
       "screen.py","test_screen.py","../student_teacher_tilt/constants.json",
       "../student_teacher_response/policy.py","../student_teacher_exchange/policies.py",
       "../student_teacher_alphabet/fit.py")


def identity():
    return {x:sha256((HERE/x).read_bytes()).hexdigest() for x in FILES}


def codebook(local,values,arms):
    # Original tie priority is -1,0,...,6. A zero gap coefficient can be
    # ignored only when the frozen local arm wins the tie.
    n=len(local)
    check(local.shape==(n,96) and values.shape==(n,7,96) and arms.shape==(n,))
    check(arms.min()>=-1 and arms.max()<=6 and values.max()<1<<44 and values.min()>-(1<<44))
    options=np.zeros((n,8,96),dtype=np.int64)
    options[:,1:]=values
    winner=arms.astype(np.int64)+1
    others=np.stack([np.delete(np.arange(8),i) for i in range(8)])[winner]
    lhs=options[np.arange(n),winner]
    gap=lhs[:,None,:]-options[np.arange(n)[:,None],others]
    norm=np.abs(gap).sum(axis=2)
    check(norm.max()<1<<52)
    stable=(norm==0)&(others>winner[:,None])
    margin=np.ldexp(norm.astype(np.float64),-34)
    matrix=np.empty((n,8,96))
    matrix[:,0]=local
    matrix[:,1:]=matrix[:,:1]*gap
    return matrix.reshape(-1,96),margin,stable


def screen(compiled,peers):
    matrix,margin,tied=compiled
    n=len(margin)
    check(peers.dtype==np.float64 and peers.shape[1]==96)
    values=np.matmul(matrix,peers.T).reshape(n,8,-1)
    normal=values[:,:1]
    check(normal.min()>0 and np.isfinite(values).all())
    error=normal*margin[:,:,None]
    estimate=values[:,1:]
    yes=np.all((estimate>error)|tied[:,:,None],axis=1)
    no=np.any(estimate< -error,axis=1)
    check(not (yes&no).any())
    return yes,no


def lookup(masses):
    # Each byte selects eight disjoint peer ranks. Row sums cannot exceed 2^60.
    check(min(masses)>=0 and sum(masses)<=k.SCALE and len(masses)%8==0)
    bits=((np.arange(256)[:,None]>>np.arange(8))&1).astype(np.int64)
    sums=np.asarray([x*WIDTH//k.SCALE for x in masses],dtype=np.int64).reshape(-1,8)@bits.T
    check(int(sums[:,255].sum())<=WIDTH)
    return sums


def measure(mask,table):
    check(table.shape==(mask.shape[1],256))
    return table[np.arange(mask.shape[1]),mask].sum(axis=1)


def trace(mask,first,second):
    positions=[]
    for verdict in (*mask,~(mask[0]|mask[1])):
        at=int(verdict.argmax())
        i,j=divmod(at,len(second))
        if verdict[i,j]:
            positions.append((first[i],second[j],bool(mask[0][i,j]),bool(mask[1][i,j])))
    return positions


def check_examples(cases,local,peers,values,arms):
    # Run original quantization, per-limb integer score and exact tie order.
    summary=dict(same=0,different=0,unknown=0,unknown_changed=0)
    for at in range(0,len(cases),48):
        part=cases[at:at+48]
        padded=part+[part[0]]*(48-len(part))
        x=[v[0] for v in padded]
        y=[v[1] for v in padded]
        before=model.fit.select((local[x],values[x]))
        after=model.fit.select((local[x],values[x]),peers[y])
        check(np.array_equal(before,arms[x]))
        for j,(_,_,yes,no) in enumerate(part):
            same=bool(before[j]==after[j])
            check((not yes or same) and (not no or not same))
            flag="same" if yes else "different" if no else "unknown"
            summary[flag]+=1
            summary["unknown_changed"]+=int(flag=="unknown" and not same)
    return summary


def validate(raw,law):
    prep=json.loads((HERE/"tables.json").read_bytes())
    check(prep["files"]==model.identity() and prep["sha256"]==sha256(raw).hexdigest())
    prob=json.loads((HERE/"marginals.json").read_bytes())
    check(prob["files"]==a.identity() and prob["table"]==t.metadata(law))
    check(prob["scale"]==k.SCALE and np.finfo(np.float64).nmant==52)
    local,peer,weights,arms=model.decode(raw)
    check(local.min()>=0 and local[local>0].min()>2.0**-400 and peer.min()>2.0**-400)
    groups=a.unpack(law)
    check(a.budget(groups)==prob["coverage"])
    positive={tag:Q(prob["proof"][tag]["positive"]) for tag in NAMES}
    return (local,peer,weights,arms),groups,positive


def metrics(data,groups,positive):
    table={}
    tail=Q(a.report.b.read("tilt","constants")["limits"]["M"])
    for tag in NAMES:
        summary={}
        for branch in STATUSES:
            count,prob,weighted=data[tag,branch]
            summary[branch]=dict(keys=count,probability=str(Q(prob,WIDTH*k.SCALE)),
                                 positive_weight=str(Q(weighted,WIDTH*k.SCALE)))
        remain=positive[tag]-Q(summary["same"]["positive_weight"])
        check(remain>=Q(summary["different"]["positive_weight"])>=0)
        unknown=1-sum(Q(z["probability"]) for z in summary.values())
        bound=458*remain+tail/(3 if tag==NAMES[1] else 1)
        check(0<=unknown<=1)
        table[tag]=dict(**summary,unknown_upper=str(unknown),lower=str(-bound))
    return table


def run(raw,law):
    launch=t.start()
    source=identity()
    (local,peer,values,arms),groups,positive=validate(raw,law)
    h,j=a.ordering(groups)
    ordered=peer[j].astype(np.float64)
    costs={name:lookup([groups[name][2][z] for z in j]) for name in NAMES}
    intervals=[]
    for bounds,step in (([p[0] for p in a.BUDGETS],192),([p[1] for p in a.BUDGETS],1024)):
        chunks=[]
        start=0
        for stop in bounds:
            for at in range(start,stop,step):
                chunks.append((at,min(at+step,stop)))
            start=stop
        intervals.append(chunks)
    check(all(x%8==y%8==0 for x,y in intervals[1]))
    digest=sha256()
    samples=[]
    ledger=[{(tag,branch):[0,0,0] for tag in NAMES for branch in STATUSES} for _ in a.BUDGETS]
    clock=dict(prepare=t.elapsed(launch))
    measure_start=t.start()
    for u,v in intervals[0]:
        ii=h[u:v]
        matrix=codebook(local[ii],values[ii],arms[ii])
        cumulative={(tag,branch):np.zeros(len(ii),dtype=np.int64) for tag in NAMES for branch in STATUSES}
        counters={branch:0 for branch in STATUSES}
        for start,end in intervals[1]:
            result=screen(matrix,ordered[start:end])
            samples.extend(trace(result,ii,j[start:end]))
            for branch,mask in zip(STATUSES,result,strict=True):
                packed=np.packbits(mask,axis=1,bitorder="little")
                digest.update(packed.tobytes())
                counters[branch]+=int(mask.sum())
                for tag in NAMES:
                    cumulative[tag,branch]+=measure(packed,costs[tag][start//8:end//8])
            for budget,(nh,nj) in enumerate(a.BUDGETS):
                if end!=nj or v>nh:
                    continue
                for key,amounts in cumulative.items():
                    tag,branch=key
                    sums=ledger[budget][key]
                    sums[0]+=counters[branch]
                    check(amounts.min()>=0 and amounts.max()<=WIDTH)
                    for rank in (0,1):
                        weight=groups[tag][rank]
                        sums[rank+1]+=sum(weight[id_]*int(p) for id_,p in zip(ii,amounts,strict=True))
        if v in [x for x,_ in a.BUDGETS]:
            print(v,t.elapsed(measure_start),file=sys.stderr,flush=True)
    clock["screen"]=t.elapsed(measure_start)
    record=[]
    for limits,sums in zip(a.BUDGETS,ledger,strict=True):
        info=metrics(sums,groups,positive)
        certified=sum(info[NAMES[0]][v]["keys"] for v in STATUSES)
        count=limits[0]*limits[1]
        check(0<=certified<=count)
        record.append(dict(bounds=limits,keys=count,uncertain_keys=count-certified,results=info))
    mark=t.start()
    examples=check_examples(samples,local,peer,values,arms)
    clock["direct"]=t.elapsed(mark)
    clock["total"]=t.elapsed(launch)
    check(source==identity())
    return dict(files=source,width=WIDTH,table_scale=k.SCALE,digest=digest.hexdigest(),
                budget=record,checked=examples,numpy=np.__version__),clock


if __name__=="__main__":
    output,clock=run(*(Path(x).read_bytes() for x in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as target:
        print(json.dumps(clock,indent=2,sort_keys=True),file=target)
    print(json.dumps(output,sort_keys=True,indent=2))
