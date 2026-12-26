"""Separate evaluator for the committed peer replies. Cross terms never use future targets."""
from .relay import (read,HERE,need,result,collect,packet,actions,heads,extract,unpack,add,
                    split,D,U,Q,MODES,ridge,group,summarize,hash_head,Path,json,np,sys,
                    threadpool_limits)


def reference(v):
    gram,cross=split(v)
    g=np.array(gram,dtype=float)/Q**2
    b=np.array(cross,dtype=float)/Q
    # Direct least squares system. The peers use integer elimination and a common denominator.
    x=ridge(g,b)
    y=np.rint(x*U).astype(np.int64)
    need(int(np.max(np.abs(y))) * D * Q < 2**62)
    return x,y


def change(x,y):
    need(np.array_equal(x[:,2],y[:,2]) and np.array_equal(x[:,4],y[:,4]))
    return dict(rows=len(x),won=int(np.sum(x[:,0]>y[:,0])),lost=int(np.sum(x[:,0]<y[:,0])),
                net=int(np.sum(x[:,0]-y[:,0])),steps=int(np.sum(x[:,1]-y[:,1])),
                api=int(np.sum(x[:,3]-y[:,3])),false_calls=int(np.sum(x[:,5]-y[:,5])))


def evaluate(path):
    need(read(HERE/"heads.json")==json.loads(json.dumps(heads(path))))
    need(read(HERE/"actions.json")==json.loads(json.dumps(actions(path))))
    parts,summary=collect(path)
    root,*cells=[unpack(extract(q,q["id"])) for q in parts]
    full=add([root,*cells])
    all_rows=[]
    by_node={}
    idx=[]
    omit={i:reference(add([root]+[p for j,p in enumerate(cells) if j!=i]))[1] for i in range(5)}
    other={i:[] for i in range(5)}
    changes=np.zeros(5,dtype=int)
    for i in range(5):
        configs=[[],[i],[i,(i-1)%5],list(range(5)),[j for j in range(5) if j!=i]]
        weights=[reference(add([root]+[cells[j] for j in c])) for c in configs]
        roots=[hash_head(m.T) for x,m in weights]
        results=[]
        for j in range(2):
            k=f"consume{i}_{j}"
            r=result(path,k)
            need(roots==r["roots"])
            actual=np.frombuffer(extract(r["actions"],k),dtype="u1").reshape((-1,len(MODES)))
            z,y,offset=packet(path,k)
            xi=z.astype(np.int64)
            current=[]
            for h,(x,m) in enumerate(weights):
                ref=np.argmax(xi@m,axis=1)
                need(np.array_equal(ref,actual[:,h]))
                changes[h]+=np.count_nonzero(ref!=np.argmax(z@x,axis=1))
                current.append(group(y,actual[:,h],offset))
            for owner,w in omit.items():
                other[owner].append(group(y,np.argmax(xi@w,axis=1),offset))
            results.append(np.stack(current))
        z=np.concatenate(results,axis=1)
        idx.extend([i]*z.shape[1])
        by_node[i]=dict(zip(MODES,map(summarize,z),strict=True))
        all_rows.append(z)
    totals=np.concatenate(all_rows,axis=1)
    prior,local,ring,pool,skipped=totals
    pairs=dict(full_prior=change(pool,prior),local_prior=change(local,prior),
               ring_local=change(ring,local),full_local=change(pool,local),
               full_ring=change(pool,ring),full_omit=change(pool,skipped))
    attribution={}
    for i,v in other.items():
        m=np.asarray(idx)==i
        excluded=np.vstack(v)
        need(np.array_equal(skipped[m],excluded[m]))
        attribution[i]=dict(self=change(pool[m],excluded[m]),elsewhere=change(pool[~m],excluded[~m]),
                            combined=change(pool,excluded))
    need(len(pool)==4700 and sum(pool[:,2])==46987)
    if not changes[3]:
        need(summarize(pool)==read(HERE/"native.json")["prefix"]["16"]["unique"])
    return dict(summary=dict(zip(MODES,map(summarize,totals),strict=True)),nodes=by_node,
                pairs=pairs,omission=attribution,q24_action_changes=changes.tolist())


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(evaluate(Path(sys.argv[1])),sort_keys=True,indent=2))
