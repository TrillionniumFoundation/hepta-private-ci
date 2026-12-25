"""A frozen base plus a readout active solely on previously visited local input keys."""
from pathlib import Path
from collections import Counter,defaultdict
import json
from counts import D,le,np,Q,need,labels,load_panel,template,split,quantize,signals,weight,design,hstack,q,commit,sha256

PLAN=D/'GATED_PLAN.json'
SPEC=json.loads(PLAN.read_bytes())


def before(d,history):
    last={}
    frequencies=Counter()
    prior=[]
    count=[]
    active=[]
    positions=defaultdict(list)
    for i,(state,prev,features) in enumerate(history):
        ep=d.keys[i]
        key=ep,state
        seen=d.rows[i][4][3]
        need(len(seen)<=29,'finite transcript cap')
        # A previous decision at this key is reconstructed exclusively from the
        # current prefix. Independent online callback simulation validates order.
        earlier=positions[key]
        y=d.acts.index(seen[earlier[-1]]) if earlier else -1
        visits=len(earlier)
        need(y==last.get(key,-1) and visits==features['visits']==frequencies[key],'strict prefix')
        prior.append(y)
        active.append(visits>0)
        count.append(prev*30+visits-1 if visits else -1)
        # Only now can the currently observed assistant label update the memory.
        earlier.append(len(seen))
        last[key]=int(d.y[i])
        frequencies[key]+=1
    A=np.array(active)
    memory=defaultdict(set)
    for i,h in enumerate(history):memory[d.keys[i]].add(h[0])
    max_keys=max(map(len,memory.values()))
    return np.array(prior),A,count,dict(max_active_keys_in_one_episode=max_keys,
                     max_visits=max(frequencies.values()),total_key_entries=len(frequencies),
                     total_queries=len(history),repeat_queries=int(A.sum()))


def evaluate(d,idx,preds,act):
    weights,total=weight(d,idx)
    out={}
    y=d.y[idx]
    active=act[idx]
    p0=preds['base'][idx]
    units=[weights[d.keys[i]] for i in idx]
    for k,pred in preds.items():
        p=pred[idx]
        hit=p==y
        base=p0==y
        val={'rows':len(y),'correct':int(hit.sum()),'active':int(active.sum()),
             'active_correct':int((hit&active).sum()),'first_visit_changes':int(((p!=p0)&~active).sum()),
             'args_changed':int((p!=p0).sum()),'gains':int((hit&~base).sum()),
             'losses':int((base&~hit).sum()),'mass':sum(w for w,v in zip(units,hit) if v),
             'denominator':total,'decision_sha':commit(p)}
        need(val['first_visit_changes']==0,'gate')
        pdelta=Counter()
        for i,h,b,w in zip(idx,hit,base,units):
            pdelta[d.keys[i][0]]+=(int(h)-int(b))*w
        val.update(profile_wins=sum(a>0 for a in pdelta.values()),
                   profile_losses=sum(a<0 for a in pdelta.values()),profiles=len(pdelta))
        out[k]=val
    return out


def score(Xq,Wq):
    if Xq.nnz==0:return np.zeros((Xq.shape[0],Wq.shape[1]),dtype=np.int64)
    need(Xq.shape[1]*int(abs(Xq.data).max())*int(abs(Wq).max())<2**63,'range')
    v=Xq@Wq
    y=np.sign(v)*(abs(v)//Q)
    need(int(abs(y).max())<=8*Q and int(abs(Wq).max())<=8*Q,'output')
    return y


def run(d,X,reg,indices,base_ref):
    train=indices['train_first4']
    _,Y,w=d.batch(train)
    QX=quantize(X)
    W=q(le.direct(*le.mass(X[train],Y,w),reg))
    base=score(QX,W)
    history,_=signals(d,QX)
    prior,A,counts,budget=before(d,history)
    visits=design(counts,30*(len(d.acts)+1))
    last=design(prior,len(d.acts))
    combined=hstack((visits,last),format='csr')
    current=X.multiply(A[:,None]).tocsr()
    current.eliminate_zeros()
    preds={'base':base.argmax(1)}
    preds['copy_previous']=np.where(A,prior,preds['base'])
    totals={}
    for name,Z in [('count',visits),('last_action',last),('combined',combined),('active_input',current)]:
        used=train[A[train]]
        need(len(used)>0,'training repeats required')
        labels=d.Y[used]-base[used]/Q
        weight=w[A[train]]
        R=le.direct(*le.mass(Z[used],labels,weight),reg)
        delta=score(quantize(Z),q(R))
        need((delta[~A]==0).all(),'first-visit bit equality')
        result=base+delta
        need(int(abs(result).max())<=8*Q,'sum')
        preds[name]=result.argmax(1)
        totals[name]=dict(width=Z.shape[1],trained_on=len(used),weights_sha=commit(q(R)),
                          nonzero_q24=int(np.count_nonzero(q(R))))
    need(list(preds)==SPEC['controls'],'fixed grid')
    metrics={k:evaluate(d,ix,preds,A) for k,ix in indices.items()}
    for k,m in metrics.items():
        need(m['base']['decision_sha']==base_ref['metrics'][k]['decisions_sha'],'base consistency')
    return dict(metrics=metrics,budget=budget,patches=totals)


def main():
    panel=load_panel()
    source=json.loads((D/'COUNTERS.json').read_bytes())['domains']
    rows,_=le.records(['train','dev','test'])
    frozen=json.loads((le.D/'dev.json').read_bytes())['selection']
    tags=json.loads((le.D/'manifest.json').read_bytes())['ids']
    result={}
    for dm,users in tags.items():
        d=le.Sets(dm,rows,users['train'])
        indices=split(d)
        result[dm]={base:run(d,X,frozen[dm]['gs'],indices,source[dm]['models'][base]['signals']['none'])
                    for base,X in [('R',template(d,panel)),('Q',d.X)]}
    print(json.dumps(dict(domains=result,plan_sha256=sha256(PLAN.read_bytes()).hexdigest(),
                     scope='fixed CPU replay, one historical prefix at a time, with teacher forcing'),
                     sort_keys=True,indent=2))


if __name__=='__main__':main()
