"""Design terminal probes to preserve future firing predictions at matched cell-tick cost."""
import itertools
import json

import numpy as np
from scipy.optimize import minimize_scalar
from design import HERE,INDEX,WORDS,PHYS_HI,PHYS_LO,experiment,groups,endpoints,train_states

def select_predictive(response):
    previous=json.loads((HERE/'results.json').read_text())['arms']
    candidates=[w for w in WORDS if len(w) in (1,3,5,7)]
    lookup={w:i for i,w in enumerate(candidates)}
    ix=np.array([INDEX[w] for w in candidates])
    cost=np.array([1+len(w) for w in candidates])
    base=np.zeros(len(candidates));pooled=base.copy()
    for key,z in [('base',base),('design',pooled)]:
        for w,f in zip(previous[key]['words'],previous[key]['cost_share']):
            z[lookup[tuple(w)]]=f
    public=np.random.default_rng(44872).integers(0,3,(160,64))
    probe=groups([tuple(w) for w in public])
    inf=[];metrics=[];average=[]
    for theta in itertools.product(np.linspace(-.2,.2,3),np.linspace(-1.1,-.15,3),np.linspace(.26,.35,3)):
        mats,dm=response.kernels(theta,True)
        state,sens=train_states(mats,response.start,dm)
        p=state[ix,0];j=sens[ix,0,:]*(PHYS_HI-PHYS_LO)
        inf.append(j[:,:,None]*j[:,None,:]/(p*(1-p)*cost)[:,None,None])
        q=endpoints(mats,dm,response.start,probe)[1]*(PHYS_HI-PHYS_LO)
        metrics.append(q.T@q/len(q));average.append(p)
    infos=np.stack(inf);metric=np.stack(metrics);avg=np.mean(average,axis=0)
    def information(f):
        return np.einsum('n,tnij->tij',f,infos)
    def risk(mat):
        return float(np.einsum('tij,tji->',metric,np.linalg.inv(mat))/len(mat))
    reserve=.25*information(base)
    # The selection variable allocates the other 75% of the ticks.
    w=base.copy()
    route=[]
    for it in range(12):
        current=reserve+.75*information(w)
        inv=np.linalg.inv(current)
        gains=np.einsum('tij,tnji->n',inv@metric@inv,infos,optimize=True)
        best=int(np.argmax(gains))
        trial=reserve+.75*infos[:,best]
        direction=trial-current
        line=minimize_scalar(lambda a:risk(current+a*direction),bounds=(0.,1.),method='bounded',
                             options={'xatol':1e-9})
        val,frac=min([(float(line.fun),float(line.x)),(risk(current),0.),(risk(trial),1.)])
        route.append(dict(step=it,word=list(candidates[best]),fraction=frac,objective=val))
        w*=1-frac;w[best]+=frac
    new=.25*base+.75*w
    snaps={'base':base,'design':pooled,'predictive':new}
    report={'route':route,'prior_risk':{k:risk(information(wt)) for k,wt in snaps.items()}}
    (HERE/'predictive_selection.json').write_text(json.dumps(report,indent=2)+'\n')
    arms={}
    for name,frac in snaps.items():
        # Keep original zero-allocation rows in the pooled arm so the rounding rule remains identical.
        ids=(np.array([lookup[tuple(w)] for w in previous['design']['words']]) if name=='design'
             else np.flatnonzero(frac>0))
        arms[name]=dict(words=[candidates[i] for i in ids],fraction=frac[ids],prior=avg[ids],
            information=information(frac).mean(0),cost=cost[ids])
    return arms
if __name__=='__main__':
    experiment(select_predictive,parameter_seed=391452,test_seed=48055,cells=48,
               output='predictive_results.json',target='predictive')
