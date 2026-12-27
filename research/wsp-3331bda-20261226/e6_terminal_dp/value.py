"""Score only sealed policies. STOP receives no directional hit, win, or loss."""
from decide import *
from shared import Trace,singleton
from finite import measure,UNIT
from score import both_laws
from schedule_scoring import worldscores,aggregate
from collections import defaultdict
from math import fsum
LOCK='3a6d1d22fabb1c8147f04db29a51f92ab4595da1bc75d55ebf1afbc7b541f77d'
FIELDS=('mean','calls','CVaR95','J','submit','hit_mass','charge')

def prepared():
    assert digest(HERE/'sealed.json')==LOCK
    sealed=json.loads((HERE/'sealed.json').read_bytes())
    assert sealed['code']==digest(HERE/'decide.py') and not sealed['dev'] and sealed['design']==FIXED
    result={}
    for domain,batch in sample(TESTING,512).items():
        meta=sealed['details'][domain]
        assert meta['public']==tag(batch)
        f=HERE/('panel_'+domain+'.json')
        assert digest(f)==meta['digest']
        rows=json.loads(f.read_bytes())
        plans=[]
        for row,p in zip(rows,batch,strict=True):
            assert set(row)==set(ARMS)
            out={k:tuple((tuple(map(tuple,path)),a,c) for path,a,c in v) for k,v in row.items()}
            for tree in set(out.values()):replay(p,tree)
            assert out['base']==convert(present(p))
            plans.append(out)
        result[domain]=batch,plans
    return result

def fill(losses):
    n=sum(losses.values())
    remain=n
    items=[]
    for k in sorted(losses,reverse=True):
        z=min(remain,losses[k]*20)
        items.append(k*(z/n))
        remain-=z
        if not remain:break
    assert remain==0
    return fsum(items)

def summary(g):
    m,fee,calls,submit,hit=g[0]
    risk=fill(g[1])
    return dict(mean=m,charge=fee,calls=calls,submit=submit,hit_mass=hit,
        conditional_accuracy=hit/submit if submit else None,CVaR95=risk,J=m-risk/4-.01*calls)
def combined(group):
    vec=[]
    losses=Counter()
    for v,l in group:
        vec.append(v)
        losses.update(l)
    x=summary(([fsum(t)/len(vec) for t in zip(*vec,strict=True)],losses))
    return x

def world(p,law,plans):
    out={}
    cache={}
    checkable={}
    for name in ARMS:
        rows=plans[name]
        if rows in cache:
            out[name]=cache[rows]
            continue
        tree=tuple(Trace(path,F(int(a==5)),F(c)) for path,a,c in rows)
        if not any(a==0 for path,a,c in rows):
            checkable[name]=singleton(tree)
        v,err=measure(p,law,tree)
        assert sum(v)==UNIT and err<len(v)
        losses=Counter()
        calls=submit=hit=0
        fee=[]
        for j,(path,a,c) in enumerate(rows):
            neg,pos=v[2*j:2*j+2]
            mass=neg+pos
            calls+=mass*(1+len(path))
            fee.append(c*(mass/UNIT))
            if a==0:
                losses[c]+=mass
            else:
                win=pos if a==5 else neg
                hit+=win
                submit+=mass
                losses[c-1]+=win
                losses[c+1]+=mass-win
        assert sum(losses.values())==UNIT
        charge=fsum(fee)
        mean=(2*hit-submit)/UNIT-charge
        assert abs(mean+fsum(z*(n/UNIT) for z,n in losses.items()))<1.e-12
        out[name]=cache[rows]=([mean,charge,calls/UNIT,submit/UNIT,hit/UNIT],losses)
    # Independent float calculation in the original scorer for all complete-submit distinct trees.
    reference=worldscores(p,law,checkable)
    for k,(vec,l) in reference.items():
        a=summary(out[k])
        assert abs(a['mean']-vec[0])<1.e-10 and abs(a['hit_mass']-vec[2])<1.e-10
        assert abs(a['calls']-vec[3])<1.e-10 and a['submit']==1
    return out,reference

def evaluate(batch,policies,law):
    processed=[world(p,law,r) for p,r in zip(batch,policies,strict=True)]
    answers={}
    for name in ARMS:
        group=[row[name] for row,ref in processed]
        whole=combined(group)
        if name=='base':
            v=aggregate([ref['base'] for row,ref in processed],None)[0]
            for k in ('mean','CVaR95','J','calls'):assert abs(whole[k]-v[k])<1.e-10
        local=[summary(t) for t in group]
        mat=np.array([[q['mean'],-q['CVaR95'],-q['calls'],q['J']] for q in local])
        if name=='base':before=mat
        gain=mat-before
        neg=gain< -1.e-10
        if name=='greedy':assert not neg.any()
        if name=='stop':assert whole['J']==-.01 and whole['hit_mass']==whole['submit']==0
        if name in ('direction','actor_offset','posterior_offset'):
            assert np.abs(gain[:,2]).max()<=1.e-12
        baseline=answers['base']['total'] if answers else whole
        answers[name]=dict(total=whole,delta={k:whole[k]-baseline[k] for k in FIELDS},
           world_losses=neg.sum(0).tolist(),world_gains=(gain>1.e-10).sum(0).tolist(),
           component_failures=int(neg[:,:3].any(1).sum()),minima=gain.min(0).tolist(),
           never_submit=sum(t['submit']==0 for t in local),all_submit=sum(t['submit']==1 for t in local),
           initial_stop=sum(r[name][0][1]==0 and len(r[name][0][0])==0 for r in policies))
    return answers

def main(dev):
    if dev:panels,info=panel(True)
    else:panels=prepared()
    laws=both_laws()
    result={'seal':LOCK,'code':digest(HERE/'value.py'),'domains':{}}
    for domain,(batch,plans) in panels.items():
        got={}
        for k,law in laws:
            report=evaluate(batch,plans,law)
            got[k]=report
            print(domain,k,[(a,round(report[a]['total']['J'],6),round(report[a]['total']['submit'],4))
                       for a in ARMS],flush=True)
        result['domains'][domain]=got
    if not dev:save('values.json',result)

if __name__=='__main__':
    assert sys.argv[1:] in (['dev'],['run'])
    main(sys.argv[1]=='dev')
