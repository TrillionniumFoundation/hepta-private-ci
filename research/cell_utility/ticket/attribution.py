"""32 exact coalitions. For each consumer only the five locked jobs are actual device calls."""
from fractions import Fraction
from itertools import permutations
from collections import Counter
from .peer_score import reference
from .relay import (read,HERE,need,result,collect,packet,actions,heads,extract,unpack,add,
                    solve,hash_head,group,summarize,Path,json,np,sys,threadpool_limits,digest)

SOURCE="108090c876d95837b7ee591f1889be9db33aba8109b787ea65a20a6fde86f2d2"


def totals(v,account):
    t=list(map(int,v))
    a=account(t)
    terms=[0]*5
    freq=[Counter() for i in range(5)]
    for p in permutations(range(5)):
        s=0
        for i in p:
            y=s|1<<i
            diff=t[y]-t[s]
            terms[i]+=diff
            freq[i][diff]+=1
            s=y
    need(a["order_mean"]==[str(Fraction(j,120)) for j in terms])
    for j,f in enumerate(freq):
        need(sum(f.values())==120)
        need(sum(k*n for k,n in f.items())==terms[j])
    a["distribution"]=[dict(x) for x in freq]
    return a


def inverse_by_session(t,transform):
    u=t.copy()
    for j in range(5):
        for m in range(32):
            if m&(1<<j):
                u[m]-=u[m^(1<<j)]
    need(transform(list(map(int,t.sum(1))))==u.sum(1).tolist())
    need(np.array_equal(u[1:].sum(0),t[-1]-t[0]))
    rows={}
    for k in range(1,6):
        b=u[[j for j in range(1,32) if j.bit_count()==k]]
        rows[k]=dict(net=int(b.sum()),absolute=int(np.abs(b).sum()),
                     sessions=int(np.any(b!=0,axis=0).sum()),nonzero=int((b!=0).sum()))
    edges=[]
    for i in range(5):
        for j in range(32):
            if j&(1<<i):
                continue
            a=t[j|1<<i]-t[j]
            edges.append([i,j,int(a.sum()),int((a>0).sum()),int((a<0).sum())])
    need(len(edges)==80)
    return dict(interactions=rows,edges=edges,sensitive=int(np.any(t!=t[:1],axis=0).sum()))


def analyze(path,lib):
    need(digest((lib/"coalition_cost.py").read_bytes())==SOURCE)
    sys.path.insert(0,str(lib.resolve()))
    import coalition_cost as cc
    need(Path(cc.__file__).resolve().parent==lib.resolve())
    need(read(HERE/"heads.json")==json.loads(json.dumps(heads(path))))
    need(read(HERE/"actions.json")==json.loads(json.dumps(actions(path))))
    parts,_=collect(path)
    root,*owners=[unpack(extract(q,q["id"])) for q in parts]
    matrices=[]
    keys=[]
    for m in range(32):
        v=add([root]+[z for i,z in enumerate(owners) if m&(1<<i)])
        w=solve(v)
        _,b=reference(v)
        need(np.array_equal(b.T,w))
        matrices.append(b)
        keys.append(hash_head(w))
    joined=np.column_stack(matrices)
    data=[]
    batch_total=0
    for i in range(5):
        assigned=[0,1<<i,(1<<i)|(1<<((i-1)%5)),31,31^(1<<i)]
        for j in range(2):
            name=f"consume{i}_{j}"
            x,y,o=packet(path,name)
            z=result(path,name)
            ref=np.frombuffer(extract(z["actions"],name),dtype="u1").reshape((-1,5))
            pred=(x.astype(np.int64)@joined).reshape((-1,32,10)).argmax(axis=2)
            need([keys[s] for s in assigned]==z["roots"])
            need(np.array_equal(pred[:,assigned],ref))
            data.append(np.stack([group(y,p,o) for p in pred.T]))
            batch_total+=ref.size
    all_counts=np.concatenate(data,axis=1)
    need(all_counts.shape==(32,4700,7) and batch_total==234935)
    per=all_counts.reshape((32,5,940,7)).sum(axis=2)
    report={}
    for name,col in [("complete",0),("correct",1),("calls_correct",3),("negative_false_calls",5)]:
        t=per[:,:,col].T*(-1 if col==5 else 1)
        pooled=totals(t.sum(0),cc.account)
        tables=t.tolist()
        local=[totals(row,cc.account) for row in t]
        need([sum(a["leave"][i] for a in local) for i in range(5)]==pooled["leave"])
        need([str(sum(Fraction(a["order_mean"][i]) for a in local)) for i in range(5)]==pooled["order_mean"])
        report[name]=dict(aggregate=pooled,per_consumer=local,tables=tables)
    v=report["complete"]
    v["path"]=cc.paths(v["tables"])
    v.update(inverse_by_session(all_counts[:,:,0],cc.transform))
    need(sum((i-1)*z["net"] for i,z in v["interactions"].items())==v["aggregate"]["excess"])
    need(v["aggregate"]["net"]==-5 and v["aggregate"]["excess"]==-5)
    return dict(roots=keys,observed_predictions=batch_total,statistics=report,production=False,payment=False)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(analyze(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
