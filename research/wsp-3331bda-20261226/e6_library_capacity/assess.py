"""Open development-only catalog diagnostics and fixed route receipts."""
from source import *
from union import choose_masks
from route import try_bias,survey,physical,early
from smaller import check_gap

def evaluate(tasks,kept,k):
    group=read('readouts_'+str(k)+'.json')
    actors=[]
    for item in group:
        d=np.frombuffer(bytes.fromhex(item['delta']),dtype='<f8').reshape(4,49)
        actor,info=reload_actor(d)
        assert info==item['archive']
        actors.append(actor)
    routes=[]
    check_count=0
    for i,t in enumerate(tasks):
        for j,a in enumerate(actors):
            check_count+=1
            measured=physical(t.p,a,t.tree)
            if measured is not None and check_gap(t,a)>=F(GAP):
                routes.append(j)
                break
        else:
            raise ValueError('uncovered',t.key)
    return dict(size=k,used=[routes.count(j) for j in range(k)],checks=check_count,
                smallest_gap=min(item['fp'] for item in group),
                min_exact=float(min(F(item['exact']) for item in group)),
                largest=max(item['archive']['l2'] for item in group),
                changed=[item['archive']['words'] for item in group],
                raw=[item['n'] for item in group],routing=tag(routes))

def study():
    tasks,kept=data()
    profile=read('catalog.json')
    old=json.loads((ROOT/'e6_static_guard'/'bank.json').read_text())
    info={}
    for key in ('greedy','uniform','bp'):
        indices=[j for j,name in enumerate(profile['order']) if name.startswith(key+'_')]
        assert len(indices)==8
        hits=sum(any((int(m)>>u)&1 for u in indices) for m in profile['masks'])
        info[key]=hits
    d=dict(fit=tag([t.key for t in tasks]),skipped=tag(kept),prior=info,
           counts=Counter('root' if t.cut==[()] else 'later' for t in tasks),bank={})
    for k in (3,4,5,6):
        if (HERE/('readouts_'+str(k)+'.json')).exists():
            d['bank'][str(k)]=evaluate(tasks,kept,k)
    return d

if __name__=='__main__':
    d=study()
    print(d,flush=True)
    print(record('audit.json',d,sys.argv[1]))
