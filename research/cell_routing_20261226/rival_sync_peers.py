"""Run four processes with exactly one coefficient path on every nonempty cut."""
import multiprocessing as mp
from statistics import median
from time import perf_counter_ns as now
import numpy as np

from massive_panel import body,digest,require
from menu_direct import Model
from rival_circuit import build,stable
from rival_peers import partition,receive,send
from rival_place import place
from rival_sync import MODES,budget,dispatch


def order(reps):
    require(3<=reps<=18 and reps%3==0,"three starts")
    return [mode for i in [0,*range(reps)] for mode in ((j+i)%3 for j in range(3))]


def peer(i,s,links,result,reps,lower):
    n=len(s["rhs"])
    row_norm=s["diagonal"]+np.bincount(s["row"],abs(s["val"]),minlength=n)
    upper=float(row_norm.max())
    counts=[0,0,0,0]
    def reduce(*value,maximum=False):
        counts[1]+=1
        if i:
            counts[3]+=send(links[0],value)
            return tuple(map(float,receive(links[0],len(value))))
        others=[receive(links[j],len(value)) for j in (1,2,3)]
        combined=[]
        for j,x in enumerate(value):
            parts=[float(v[j]) for v in others]
            combined.append(max(x,*parts) if maximum and j==1 else x+sum(parts))
        for j in (1,2,3):
            counts[3]+=send(links[j],combined)
        return tuple(combined)
    def apply(z):
        counts[0]+=1
        blocks=[]
        for j,size in enumerate(s["sizes"]):
            if i==j:
                blocks.append(z)
                continue
            out=z[s["source"][j]]
            c=links[j]
            if i<j and len(out):
                counts[2]+=send(c,out)
            blocks.append(receive(c,size) if size else np.empty(0))
            if i>j and len(out):
                counts[2]+=send(c,out)
        v=np.concatenate(blocks)
        return z*s["diagonal"]+np.bincount(s["row"],s["val"]*v[s["col"]],minlength=n)
    records=[]
    baseline={}
    for r,mode in enumerate(order(reps)):
        counts[:]=[0]*4
        t0=now()
        x,k,err=dispatch(MODES[mode],s["rhs"],apply,reduce,lower,upper)
        ns=now()-t0
        if r<3:
            baseline[mode]=x.copy()
        else:
            require(np.array_equal(baseline[mode],x),"repeat consistency")
            records.append([mode,ns,k,err,*counts])
    for mode in range(3):
        send(result,baseline[mode])
    send(result,records)
    result.close()
    for c in links.values():
        c.close()


def run(g,params,reps=9):
    groups,shards=partition(g,params)
    ctx=mp.get_context("spawn")
    links=[{} for _ in groups]
    for i in range(4):
        for j in range(i):
            links[i][j],links[j][i]=ctx.Pipe()
    children=[]
    receivers=[]
    wall=now()
    try:
        for i,shard in enumerate(shards):
            rx,tx=ctx.Pipe(duplex=False)
            receivers.append(rx)
            p=ctx.Process(target=peer,args=(i,shard,links[i],tx,reps,params[1]))
            p.start()
            children.append(p)
            tx.close()
        for region in links:
            for c in region.values():
                c.close()
        coeff=np.empty((3,len(g.u)))
        reports=[]
        for ids,c in zip(groups,receivers,strict=True):
            for x in coeff:
                require(c.poll(180),"peer reply deadline")
                x[ids]=receive(c,len(ids))
            require(c.poll(20),"metrics")
            reports.append(receive(c,3*reps*8).reshape(3*reps,8))
        for p in children:
            p.join(10)
            require(p.exitcode==0,"worker")
    finally:
        for p in children:
            if p.is_alive():
                p.terminate()
                p.join()
        for c in receivers:
            c.close()
    elapsed=now()-wall
    data=np.stack(reports)
    require((data[:,:,0]==order(reps)[3:]).all(),"aligned order")
    profile=g.traffic()
    stats={}
    for m,key in enumerate(MODES):
        rows=data[:,data[0,:,0]==m,:]
        ns=list(map(int,rows[:,:,1].max(axis=0)))
        k=int(rows[0,0,2])
        err=float(rows[0,0,3])
        edges,rounds,words=budget(key,k)
        expected=[edges*profile["scalars"]*8,words*6*8]
        require((rows[:,:,2:6]==[k,err,edges,rounds]).all(),"iteration or reduction count")
        require((rows[:,:,6:].sum(axis=0)==expected).all(),"all-peer payload")
        x=coeff[m]
        residual=g.multiply(x,params[1])-np.maximum(0,params[0]-g.gap)
        norm=float(np.linalg.norm(residual))
        require(err<2.e-11 and norm<2.e-11,"distributed and host residual")
        stats[key]=dict(steps=k,neighbor=edges,global_rounds=rounds,payload=expected,
                        total=sum(expected),time_ns=ns,median_ns=median(ns),distributed=err,
                        residual=norm,digest=digest(x.tolist()))
    return coeff,dict(modes=stats,wall_ns=elapsed,traffic=profile)


def trial():
    from rival_circuit_trial import FROZEN,INPUT,ROOT,checked,freeze,get
    frozen,models,tasks=freeze()
    require(frozen==checked(ROOT/"rival_frozen.json",FROZEN),"frozen parameters")
    panels=checked(ROOT/"reserve_panels.json",INPUT)
    for t in tasks:
        params=frozen["selections"][t.name]["search"]["params"]
        g=build(*t.examples(),t.peers[t.sources>0])
        name=t.name.lower()
        fresh=get(panels["panels"][name],name)[0]
        inputs=np.vstack((t.dev,fresh))
        direct=models[t.name]["rival"]
        target=direct.act(inputs)[0]
        for label,graph in (("original",g),("scheduled",place(g)[0])):
            coeff,r=run(graph,params)
            metrics=r["modes"]
            for key,x in zip(MODES,coeff,strict=True):
                obs=metrics[key]
                w=graph.u.T@(x[:,None]*graph.v)
                model=Model("direct",t.p,direct.counts,w,params[3])
                require(np.array_equal(model.act(inputs)[0],target),"same actions")
                safe,margin=stable(model,max(obs["residual"],obs["distributed"]),params[1],inputs)
                require(safe==len(target),"margin")
                obs.update(safe=safe,min_margin=margin,weight_error=float(np.linalg.norm(w-direct.w)))
            yield dict(task=t.name,placement=label,actions=digest(target.tolist()),**r)


if __name__=="__main__":
    for row in trial():
        print(body(row).decode(),flush=True)
