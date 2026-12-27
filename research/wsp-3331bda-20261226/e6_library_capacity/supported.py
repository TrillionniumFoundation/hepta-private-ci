"""Separate, weaker deployment contract excluding impossible failures only."""
from swap import *
from smaller import check_gap
from scope_lower import prune_zero,FAIL
from shared import present

def alive(p,h):
    return p['failure_probability']>0 or all(e!=FAIL for a,e in h)

def project(p,tree):
    return tuple(r for r in tree if alive(p,r.path))

def supported_gap(t,actor):
    p=t.p
    if project(p,present(p,actor))!=project(p,t.tree):
        return None
    states,actions,labels=check(p,t.tree)
    actions.update({h:4+int(a) for h,a in labels.items()})
    smallest=10.
    for h,y in actions.items():
        if alive(p,h):
            q=actor.predict(p,states[h])['q']
            mask=CTX.legal(p,states[h])
            adv=q[y]-max(q[j] for j,v in enumerate(mask) if v and j!=y)
            smallest=min(smallest,float(adv))
    if smallest>=GAP:
        return smallest

def emit_supported(tasks,groups,x,original):
    assert sorted(j for g in groups for j in g)==list(range(len(tasks)))
    result=[]
    for ids,d in zip(groups,x,strict=True):
        delta=np.asarray(d,dtype='<f8').reshape(4,49)
        actor,archive=reload_actor(delta)
        mismatches=0
        fp=10.
        exact=F(10)
        for j in ids:
            t=tasks[j]
            m=supported_gap(t,actor)
            assert m is not None
            fp=min(fp,m)
            exact=min(exact,check_gap(t,actor))
            u=original[t.key]
            if physical(t.p,actor,t.tree) is None or check_gap(u,actor)<F(GAP):
                mismatches+=1
        assert fp>=GAP and exact>=F(GAP)
        result.append(dict(ids=ids,n=len(ids),fp=fp,exact=str(exact),archive=archive,
                      delta=delta.tobytes().hex(),rejected_full=mismatches))
    return result

def study(k,mode):
    all_tasks,_=data()
    tasks,counts,stamp=prune_zero(all_tasks)
    f='supported_'+str(k)+'.json'
    if mode=='verify':
        raw=read(f)
        groups=[r['ids'] for r in raw]
        x=[np.frombuffer(bytes.fromhex(r['delta']),dtype='<f8') for r in raw]
    else:
        B=[system4(t) for t in tasks]
        groups,x,bad=pack(B,priority(B),k)
        print('initial',len(bad),flush=True)
        if bad:
            found=relabel(B,x,k,2192,75)
            if found is None:
                return None
            groups,x=found
    out=emit_supported(tasks,groups,x,{t.key:t for t in all_tasks})
    print('evidence',[r['n'] for r in out],sum(r['rejected_full'] for r in out),
          max(r['archive']['l2'] for r in out),min(r['fp'] for r in out),flush=True)
    print(record(f,out,mode))
    return out

if __name__=='__main__':
    now=clock()
    study(int(sys.argv[1]),sys.argv[2])
    print('cpu',(clock()-now)*1.e-9)
