"""Already seen paired schedules. Enumerate one stored witness per feasible support."""
from score_transfer import *
import time
SUPPORTS='a4482a009198f9acfc65158e9847e854a7c4078830f9d043c90fa0cfaf8230d9'
def models(w,path):
    f=w.f
    rec=json.loads(bind(path/'supports.json',SUPPORTS))
    raw=bind(path/'events.jsonl',rec['records'])
    values=[]
    for row in raw.splitlines():
        k,key,y,n=json.loads(row)
        if k!='witness':continue
        model=propose(f,y,f.b)
        pos=tuple(key)
        norm=f.e.norm2(f.parent,model)
        assert norm<=1
        values.append((pos,model,norm))
    values.sort()
    assert len(values)==82 and len({p for p,x,y in values})==82
    assert len({sha(pack(x)) for p,x,y in values})==82
    def actor(obj):
        v=json.loads(pack(obj))
        del v['nominal_raw']
        return w.Policy(v)
    return [actor(x) for p,x,y in values],np.array([float(y)**.5 for p,x,y in values])
def scores(api,panel,name,actors):
    # No environment access. All plans for this panel are fixed before scoring.
    out=[]
    nodes=Counter()
    signatures=Counter()
    start=time.process_time()
    for j,p in enumerate(panel):
        t=api.present(p)
        ids={t:0}
        keys=[0]
        for i,actor in enumerate(actors,1):
            u=api.present(p,actor)
            if u not in ids:
                api.check(p,u)
                ids[u]=len(ids)
            keys.append(ids[u])
            nodes[i]+=int(u!=t)
        signatures[len(set(keys[1:]))]+=1
        out.append((list(ids),keys))
        if (j+1)%512==0:print(name,j+1,flush=True)
    return out,dict(changes=[nodes[i] for i in range(1,len(actors)+1)],trees=signatures,cpu=time.process_time()-start)
def evaluation(api,panel,plans,k,norms):
    from schedule_scoring import worldscores,aggregate
    from edits import OWN,context,codec
    from experiment import E6 as archive
    v=OWN if k=='learned' else context.load_independent(codec.decode(archive)['nominal_raw'],31)
    values=[[] for j in range(len(norms)+1)]
    for p,(trees,use) in zip(panel,plans,strict=True):
        results=worldscores(p,v,{j:api.singleton(t) for j,t in enumerate(trees)})
        for j,key in enumerate(use):values[j].append(results[key])
    metrics=[aggregate(x,None)[0] for x in values]
    allstats=[delta(x,metrics[0]) for x in metrics[1:]]
    d={field:np.asarray([item[field] for item in allstats]) for field in allstats[0]}
    return dict(actual=allstats,parent=metrics[0],passed=sum(int(min(z.values())>=0) for z in allstats),
      quantiles={col:np.quantile(x,[0,.25,.5,.75,1]).tolist() for col,x in d.items()},
      positive={col:int(sum(x>0)) for col,x in d.items()},min_norm=allstats[int(np.argmin(norms))])
def main(b,root,s,src,path):
    api,w,_=setup(b,root,s,src)
    actors,norms=models(w,path)
    original=json.loads(bind(s/'plans.json',PLANS))
    out=dict(norms=norms.tolist(),source=sha(Path(__file__).read_bytes()),support=SUPPORTS,
          plans=PLANS,adopted=False,posthoc=True)
    for name,panel,info in runs(api,w):
        assert all(original['panels'][name][k]==v for k,v in info.items())
        plans,out[name]=scores(api,panel,name,actors)
        for law in ['learned','independent']:
            result=evaluation(api,panel,plans,law,norms)
            out[name][law]=result
            print(name,law,result['quantiles']['J'],result['passed'],flush=True)
    print(dump(path/'panel.json',out))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
