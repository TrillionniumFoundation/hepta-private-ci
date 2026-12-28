"""Four spawned CPU solvers. Only signed contrasts' scalar directions cross each edge."""
import multiprocessing as mp
from statistics import median
from time import perf_counter_ns as now
import sys
import numpy as np

from massive_panel import body,digest,require
from rival_circuit import build
from rival_place import CODES,place


def partition(g,params):
    m,lam,a,t=params
    require(a==0 and lam>0 and 4<=len(g.u)<=256,"pilot scale")
    shards=[]
    groups=[np.flatnonzero(g.peers==p) for p in CODES]
    require(all(map(len,groups)),"four peers")
    left=np.r_[g.first,g.last]
    right=np.r_[g.last,g.first]
    v=np.tile(g.product,2)
    for i,ids in enumerate(groups):
        use=np.isin(left,ids)
        target=right[use]
        blocks=[np.intersect1d(target,h) if j!=i else ids for j,h in enumerate(groups)]
        merged=np.concatenate(blocks)
        positions=np.full(len(g.u),-1,int)
        positions[merged]=np.arange(len(merged))
        require(np.all(positions[target]>=0),"remote index")
        send=[np.searchsorted(ids,np.intersect1d(right[np.isin(left,h)],ids))
              for h in groups]
        send[i]=np.arange(len(ids))
        shards.append(dict(source=send,sizes=list(map(len,blocks)),
                           row=np.searchsorted(ids,left[use]),col=positions[target],val=v[use],
                           diagonal=lam+2*np.sum(g.u[ids]**2,axis=1),
                           rhs=np.maximum(0,m-g.gap[ids])))
    return groups,shards


def receive(c,n):
    raw=c.recv_bytes(8*n)
    require(len(raw)==8*n,"extent")
    return np.frombuffer(raw,"<f8")


def send(c,v):
    data=np.asarray(v,dtype="<f8").tobytes()
    c.send_bytes(data)
    return len(data)


def peer(i,s,links,result,reps):
    n=len(s["rhs"])
    counts=[0,0]
    def combine(value):
        if i:
            counts[1]+=send(links[0],[value])
            return float(receive(links[0],1)[0])
        total=value+sum(float(receive(links[j],1)[0]) for j in (1,2,3))
        for j in (1,2,3):
            counts[1]+=send(links[j],[total])
        return total
    def apply(z,all_rows):
        parts=[]
        for j,size in enumerate(s["sizes"]):
            if j==i:
                parts.append(z)
                continue
            c=links[j]
            out=z if all_rows else z[s["source"][j]]
            need=s["full"][j] if all_rows else size
            if i<j and len(out):
                counts[0]+=send(c,out)
            data=receive(c,need) if need else np.empty(0)
            if i>j and len(out):
                counts[0]+=send(c,out)
            parts.append(data[s["wanted"][j]] if all_rows else data)
        vect=np.concatenate(parts)
        return z*s["diagonal"]+np.bincount(s["row"],s["val"]*vect[s["col"]],minlength=n)
    outputs=[]
    for repeat in range(-2,reps):
        mode=repeat%2
        counts[:]=[0,0]
        x=np.zeros(n)
        r=s["rhs"].copy()
        p=r.copy()
        start=now()
        rr=combine(float(r@r))
        iteration=0
        while rr>1.e-24:
            y=apply(p,mode)
            step=rr/combine(float(p@y))
            x+=step*p
            r-=step*y
            old,rr=rr,combine(float(r@r))
            p=r+(rr/old)*p
            iteration+=1
            require(iteration<1050,"convergence")
        elapsed=now()-start
        if repeat>=0:
            outputs.append((mode,elapsed,iteration,*counts))
        if repeat==-2:
            baseline=x.copy()
        else:
            require(np.array_equal(baseline,x),"same bits")
    send(result,baseline)
    send(result,outputs)
    result.close()
    for c in links.values():
        c.close()


def run(g,params,reps=14):
    require(reps%2==0 and 2<=reps<=64,"rounds")
    ctx=mp.get_context("spawn")
    groups,shards=partition(g,params)
    links=[{} for region in groups]
    for i in range(4):
        for j in range(i):
            links[i][j],links[j][i]=ctx.Pipe()
    processes=[]
    readers=[]
    t0=now()
    try:
        for i,s in enumerate(shards):
            s["full"]=list(map(len,groups))
            s["wanted"]=[q["source"][i] for q in shards]
            c,tx=ctx.Pipe(duplex=False)
            readers.append(c)
            process=ctx.Process(target=peer,args=(i,s,links[i],tx,reps))
            process.start()
            processes.append(process)
            tx.close()
        for group in links:
            for c in group.values():
                c.close()
        coeff=np.empty(len(g.u))
        reports=[]
        for ids,c in zip(groups,readers,strict=True):
            require(c.poll(90),"solver timeout")
            coeff[ids]=receive(c,len(ids))
            reports.append(receive(c,5*reps).reshape(reps,5).astype(np.int64))
        for proc in processes:
            proc.join(10)
            require(proc.exitcode==0,"worker status")
    finally:
        for proc in processes:
            if proc.is_alive():
                proc.terminate()
                proc.join()
        for c in readers:
            c.close()
    elapsed=now()-t0
    data=np.stack(reports)
    require(np.min(data[:,:,2])==np.max(data[:,:,2]) and
            np.array_equal(data[:,:,0],np.tile(np.arange(reps)%2,(4,1))),"iterations")
    steps=int(data[0,0,2])
    profile=g.traffic()
    totals={}
    for j,key in enumerate(("scalars","broadcast")):
        rows=[int(v) for v in data[:,j::2,1].max(axis=0)]
        edge=profile[key]*8*steps
        reduction=(1+2*steps)*6*8
        measured=data[:,j::2,3:].sum(axis=0)
        require((measured==np.array([edge,reduction])).all(),"exchanged bytes")
        totals[key]=dict(ns=rows,median_ns=median(rows),direction_bytes=edge,
                         reduction_bytes=reduction,bytes=edge+reduction)
    rhs=np.maximum(0,params[0]-g.gap)
    norm=float(np.linalg.norm(g.multiply(coeff,params[1])-rhs))
    require(norm<2e-11,"distributed residual")
    return dict(solves=reps,steps=steps,payloads=totals,residual=norm,wall_ns=elapsed,
                solution=digest(coeff.tolist()))


def main():
    from rival_trial import freeze
    d,models,tasks=freeze()
    for task in tasks:
        g=build(*task.examples(),task.peers[task.sources>0])
        params=d["selections"][task.name]["search"]["params"]
        placed,_=place(g)
        for label,graph in (("original",g),("scheduled",placed)):
            r=run(graph,params)
            print(body(dict(task=task.name,placement=label,result=r)).decode(),flush=True)


if __name__=="__main__":
    main()
