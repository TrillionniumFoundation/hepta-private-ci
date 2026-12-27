"""Record a four-member near-cover. Keep the parent for every uncovered job."""
from swap import *
from smaller import check_gap
from scope_lower import prune_zero

def study(mode):
    tasks,_=data()
    f='partial.json'
    if mode=='verify':
        x=[np.frombuffer(bytes.fromhex(r['delta']),dtype='<f8') for r in read(f)['bank']]
    else:
        B=[system4(t) for t in tasks]
        groups,x,bad=pack(B,priority(B),4)
        relabel(B,x,4,2192,60)
    actors=[reload_actor(d.reshape(4,49))[0] for d in x]
    masks=[]
    sets=[[] for a in actors]
    missed=[]
    for i,t in enumerate(tasks):
        js=[j for j,a in enumerate(actors)
            if physical(t.p,a,t.tree) is not None and check_gap(t,a)>=F(GAP)]
        masks.append(sum(1<<j for j in js))
        if js:
            sets[js[0]].append(i)
        else:
            missed.append(i)
    chosen=[t for j,t in enumerate(tasks) if j not in missed]
    remap={id(t):j for j,t in enumerate(chosen)}
    ids=[[remap[id(tasks[i])] for i in g] for g in sets]
    out=certificate(chosen,ids,x)
    omitted=[tasks[j] for j in missed]
    retained,counts,keys=prune_zero(omitted)
    d=dict(masks=masks,bank=out,skipped=missed,scope=counts,
           omitted=[dict(key=t.key,n=len(t.states),root=t.cut==[()]) for t in omitted])
    print('closed',len(chosen),d['omitted'],counts,min(r['fp'] for r in out),
                        max(r['archive']['l2'] for r in out),flush=True)
    print(record(f,d,mode))

if __name__=='__main__':
    study(sys.argv[1])
