"""Exact branch enumeration on the frozen stored-table law, evaluator side only."""
from fixtures import *
from collections import defaultdict


def distribution(p,actors):
    # Explicit tree of every reached action and every possible sensor response.
    matrices=[OWN.transition(t,d) for t,d in zip(p['duration'],p['drive'],strict=True)]
    emissions=[OWN.emission(r,np.asarray(actors[0].artifact['confusion']))
               for r in p['reliability']]
    end=[np.asarray(OWN.positive,dtype=np.float64)]
    for t in reversed(matrices):end.append(t@end[-1])
    end.reverse()
    n=len(actors)
    score=np.zeros((n,5))
    losses=[defaultdict(float)for _ in range(n)]
    plans=[bytearray()for _ in range(n)]
    def descend(s,ids,m):
        t=s['tick']
        legal=CTX.legal(p,s)
        group=defaultdict(list)
        # Representations are identical across all candidates by construction.
        x=bus_values(p,s,actors[0])
        for u in ids:
            network=actors[u].network
            h=np.tanh(network['w1']@x+network['b1'])
            z=network['w2']@h+network['b2']
            v=float(actors[u].sigmoid(z[3]))
            q=np.array([0.,*z[:3],1-2*v,2*v-1])
            if t==0 or u==0:
                actual=actors[u].predict(p,s)
                assert np.array_equal(q,np.asarray(actual['q']))
            a=int(np.argmax(np.where(legal,q,-np.inf)))
            assert legal[a]
            group[a].append(u)
            plans[u].append(a)
        mass=float(m.sum())
        positive=float(m@end[t])
        assert -1.e-12<=positive<=mass+1.e-12
        positive=min(mass,max(0.,positive))
        score[ids,0]+=mass
        for a,sub in group.items():
            if a in (0,4,5):
                fee=s['charges']
                score[sub,1]+=mass*fee
                if a==0:
                    score[sub,3]+=mass
                    for u in sub:losses[u][fee]+=mass
                else:
                    right=positive if a==5 else mass-positive
                    score[sub,2]+=right
                    for u in sub:
                        losses[u][fee-1]+=right
                        losses[u][fee+1]+=mass-right
                continue
            if a==2:score[sub,4]+=mass
            new=m@matrices[t]
            due=CTX.due_request(p,s,a)
            if due is None:
                descend(CTX.successor(p,s,a,None),sub,new)
            else:
                assert due==t+1
                failure=p['failure_probability']
                for outcome in (None,0,1):
                    if outcome is None:
                        event=dict(observation_tick=due,failure=True)
                        branch=new*failure
                    else:
                        event=dict(observation_tick=due,observation=outcome)
                        branch=(1-failure)*new*emissions[t][:,outcome]
                    descend(CTX.successor(p,s,a,event),sub,branch)
    descend(CTX.initial(p),list(range(n)),OWN.initial_mass(p['prior_distance']))
    for i,pmf in enumerate(losses):
        mass=sum(pmf.values())
        assert abs(mass-1.)<1.e-11 and min(pmf.values())>=0.
        score[i]/=mass
        for k in pmf:pmf[k]/=mass
    return score,losses,plans


def metrics(pmf,row):
    calls,fee,hit,fail,reads=map(float,row)
    assert abs(sum(pmf.values())-1.)<1.e-11
    mean=-sum(k*prob for k,prob in pmf.items())
    assert abs(mean-(2*hit+fail-1.-fee))<1.e-11
    tail=0.;remain=.05
    for loss,prob in sorted(pmf.items(),reverse=True):
        mass=min(remain,prob)
        tail+=loss*mass/.05
        remain-=mass
        if remain<=0:break
    assert remain<1.e-12
    return dict(J=mean-.25*tail-.01*calls,mean=mean,CVaR95=tail,calls=calls,
              fee=fee,correct=hit,fail=fail,reads=reads)


def evaluate(candidates,worldset):
    # Digest de-duplication only, retaining all original labels.
    lookup={}
    labels={}
    actors=[]
    for label,cfg in candidates.items():
        digest=sha256(canonical(cfg['network'])).hexdigest()
        if digest not in lookup:
            if actors:
                assert cfg['core']==actors[0].artifact['core']
                assert cfg['confusion']==actors[0].artifact['confusion']
                assert cfg['coordinates']==actors[0].artifact['coordinates']
            lookup[digest]=len(actors)
            actors.append(actor(cfg))
        labels[label]=lookup[digest]
    n=len(actors)
    rows=np.zeros((n,5))
    losses=[defaultdict(float)for _ in range(n)]
    plans=[[]for _ in range(n)]
    for p in worldset:
        scores,dist,tape=distribution(p,actors)
        rows+=scores/len(worldset)
        for u,l in enumerate(dist):
            for loss,mass in l.items():losses[u][loss]+=mass/len(worldset)
            plans[u].append(bytes(tape[u]))
    results=[metrics(pmf,row)for pmf,row in zip(losses,rows,strict=True)]
    reference=labels['healthy']
    for i,r in enumerate(results):
        r['plans']=sum(a!=b for a,b in zip(plans[i],plans[reference],strict=True))
    return {name:results[i]for name,i in labels.items()}
