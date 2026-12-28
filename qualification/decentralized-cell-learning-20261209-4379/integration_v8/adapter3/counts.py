"""Finite-state side channels for a frozen, teacher-independent feature map."""
from collections import Counter,defaultdict
from hashlib import sha256
from math import lcm
from pathlib import Path
import json
import sys

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'adapter2'))
from projections import encoder,need

PLAN=D/'COUNTER_PLAN.json'
SCHEME=json.loads(PLAN.read_bytes())
le=encoder()
np=le.np
from scipy.sparse import csr_matrix,hstack

Q=1<<24
q=lambda a:np.rint(a*Q).astype(np.int64)
commit=lambda a:sha256(a.astype('<i8',copy=False).tobytes()).hexdigest()
labels=('train_first4','train_later','dev','test')


def load_panel():
    b=(D.parent/'runtime_tau'/'PANEL.json').read_bytes()
    need(sha256(b).hexdigest()=='6847722e678e4347848decae71fe636f8e5d13973c4b5a13f8166feacba4346b','panel')
    return {tuple(r['projection']):r['id'] for r in json.loads(b)}


def design(rows,width):
    n=len(rows)
    cols=np.asarray(rows)
    idx=np.flatnonzero(cols>=0)
    return csr_matrix((np.ones(len(idx)),(idx,cols[idx])),shape=(n,width),dtype=np.float64)


def split(d):
    out={k:[] for k in labels}
    for i,r in enumerate(d.rows):
        k=r[0]
        if k=='train':k='train_first4' if r[2][-1]<4 else 'train_later'
        out[k].append(i)
    need(np.array_equal(d.train(),out['train_first4']),'training membership')
    return {k:np.array(v) for k,v in out.items()}


def template(d,panel):
    tags=[]
    for r in d.rows:
        b,v,l,seen,u,n=r[4]
        tags.append(panel[d.dm,b,v,l,min(n,2),min(len(seen),5)])
    return design(tags,len(panel))


def quantize(X):
    z=(X*Q).rint().astype(np.int64).tocsr()
    z.sum_duplicates()
    z.eliminate_zeros()
    z.sort_indices()
    return z


def signals(d,X):
    """Read previous count first. The current proposal is never an input."""
    act={k:i for i,k in enumerate(d.acts+['start'])}
    visited=Counter()
    order=Counter()
    out=[]
    base={}
    visits_by_key=Counter()
    for i,r in enumerate(d.rows):
        a,b=X.indptr[i:i+2]
        vector=(X.indices[a:b].tobytes(),X.data[a:b].tobytes())
        state=base.setdefault(vector,len(base))
        episode=r[2]
        back,v,l,seen,u,n=r[4]
        length=len(seen)
        need(r[3]==length==order[episode],'episode order')
        order[episode]+=1
        times=visited[episode,state]
        run=0
        for past in reversed(seen):
            if past!=v:break
            run+=1
        raw=dict(none=0,step2=length%2,step4=length%4,step8=length%8,step=length,
                 streak=n,last_count=seen.count(v),repeat_bit=int(times>0),
                 visits=times,run=run,previous_two=(1+act[seen[-2]] if length>1 else 0))
        need(set(raw)==set(SCHEME['signals']),'signal set')
        out.append((state,act[v],raw))
        visited[episode,state]+=1
        visits_by_key[state]=max(visits_by_key[state],times+1)
    return out,dict(unique_states=len(base),max_visits_one_episode=max(visits_by_key.values()),
                    episodes=len(order),max_steps=max(order.values()))


def side(signal,n,meta):
    width=n if signal=='previous_two' else 8
    col=[]
    exact=[]
    for state,last,values in meta:
        v=values[signal]
        col.append(last*width+min(width,v)-1 if v else -1)
        exact.append((state,v))
    z=design(col,width*(n+1)) if signal!='none' else csr_matrix((len(col),0))
    # Diagnostic key equals the input to the model after clipping and interaction.
    keys=[(state,c) for (state,_,_),c in zip(meta,col)]
    return z,keys,exact


def integer_prediction(X,W):
    need(X.shape[1]==W.shape[0] and int(abs(X.data).max())<=8*Q and
         int(abs(W).max())<=8*Q and X.shape[1]*int(abs(X.data).max())*int(abs(W).max())<2**63,
         'range')
    v=X@W
    logits=np.sign(v)*(abs(v)//Q)
    need(int(abs(logits).max())<=8*Q,'Q24 output')
    ties=(logits==logits.max(axis=1)[:,None]).sum(1)>1
    return logits.argmax(1),ties


def weight(d,ix):
    counts=Counter(d.keys[i] for i in ix)
    per=Counter(k[:2] for k in counts)
    tcount=Counter(t[0] for t in per)
    den={e:tcount[e[0]]*per[e[:2]]*n for e,n in counts.items()}
    L=lcm(*set(den.values()))
    vals={e:L//v for e,v in den.items()}
    need(sum(vals[d.keys[i]] for i in ix)==len(tcount)*L,'mass')
    return vals,len(tcount)*L


def metric(d,ix,w,keys,exact_keys,training,pred,tied):
    units,total=w
    correct=mass=overlap=0
    micro=defaultdict(Counter)
    eqv=defaultdict(Counter)
    weighted=defaultdict(Counter)
    episode=defaultdict(Counter)
    for i in ix:
        y=int(d.y[i])
        u=units[d.keys[i]]
        state=keys[i]
        hit=int(y==pred[i])
        correct+=hit
        mass+=u*hit
        micro[state][y]+=1
        weighted[state][y]+=u
        eqv[exact_keys[i]][y]+=1
        episode[d.keys[i],state][y]+=1
        overlap+=int(state in training)
    optimum=lambda v:sum(max(c.values()) for c in v.values())
    best=optimum(micro)
    mass_best=optimum(weighted)
    need(correct<=best and mass<=mass_best,'oracle')
    return dict(rows=len(ix),keys=len(micro),training_key_matches=overlap,
                micro_ceiling=best,exact_signal_ceiling=optimum(eqv),
                residual_with_episode=len(ix)-optimum(episode),
                balanced_ceiling_mass=mass_best,balanced_ceiling=mass_best/total,correct=correct,
                balanced_mass=mass,mass_denominator=total,balanced=mass/total,
                ties=int(tied[ix].sum()),decisions_sha=commit(pred[ix]))


def trial(d,base,X,panel,ids,lam):
    fit=ids['train_first4']
    _,Y,w=d.batch(fit)
    Xf=X[fit]
    G,H=le.mass(Xf,Y,w)
    A=G.copy()
    A.flat[::len(A)+1]+=lam
    factor=le.la.cho_factor(A,lower=False,check_finite=False)
    U=le.direct(G,H,lam)
    QX=quantize(X)
    meta,summary=signals(d,QX)
    results={}
    scales={s:weight(d,ix) for s,ix in ids.items()}
    for name in SCHEME['signals']:
        Z,keys,exact=side(name,len(d.acts),meta)
        if Z.shape[1]:
            Zf=Z[fit]
            B,R=le.mass(Zf,Y,w)
            C=(Xf.T@Zf.multiply(w[:,None])).toarray()
            V=le.la.cho_solve(factor,C,check_finite=False)
            aux=le.direct(B-C.T@V,R-C.T@U,lam)
            via=np.vstack([U-V@aux,aux])
            full=hstack((Xf,Zf),format='csr')
            ref=le.direct(*le.mass(full,Y,w),lam)
            xq=hstack((QX,quantize(Z)),format='csr')
        else:
            via=ref=U
            xq=QX
        err=float(abs(via-ref).max())
        need(err<1e-8 and xq.shape[1]<=4096,'Schur residual or shape')
        reference,ties=integer_prediction(xq,q(ref))
        other,_=integer_prediction(xq,q(via))
        trainkeys={keys[i] for i in fit}
        record={k:metric(d,ix,scales[k],keys,exact,trainkeys,reference,ties)
                for k,ix in ids.items()}
        results[name]=dict(width=xq.shape[1],schur_max_abs=err,
                           schur_q24_diffs=int((q(ref)!=q(via)).sum()),
                           schur_argmax_diffs=int((reference!=other).sum()),
                           weights_sha=commit(q(ref)),metrics=record)
    if base=='Q':
        published=json.loads((D.parent/'adapter'/'BRIDGE.json').read_bytes())['domains'][d.dm]
        need(results['none']['metrics']['test']['decisions_sha']==published['expected_argmax'] and
             results['none']['weights_sha']==published['source']['weight_commitment'],'baseline')
    return dict(**summary,lambda_sum=lam,signals=results)


def main():
    rows,_=le.records(['train','dev','test'])
    panel=load_panel()
    frozen=json.loads((le.D/'dev.json').read_bytes())['selection']
    tags=json.loads((le.D/'manifest.json').read_bytes())['ids']
    stats={}
    for dm,v in tags.items():
        d=le.Sets(dm,rows,v['train'])
        ix=split(d)
        stats[dm]=dict(profiles={s:len({d.keys[i][0] for i in a}) for s,a in ix.items()},
                       models={base:trial(d,base,X,panel,ix,frozen[dm]['gs'])
                               for base,X in [('R',template(d,panel)),('Q',d.X)]})
    print(json.dumps(dict(plan_sha256=sha256(PLAN.read_bytes()).hexdigest(),domains=stats,
                          scope='exposed synthetic trajectory prefixes and CPU local side features'),
                     sort_keys=True,indent=2))


if __name__=='__main__':main()
