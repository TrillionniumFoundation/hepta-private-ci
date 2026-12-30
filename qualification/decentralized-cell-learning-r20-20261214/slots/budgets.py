"""Derive optimal old-position budgets. Recalculate all 11 distinct solutions by fresh Transformer forward."""
from prove import *

def select():
    cert=json.loads((SLOT_BASE/'certificate.json').read_text())
    best=max(cert['sweep'],key=lambda z:z['guaranteed'])
    assert best['guaranteed']>0
    return best['power']

def costs(ix):
    return sorted([(int((ix==i).sum()),int(i)) for i in np.unique(ix)])

def optimal(ix):
    ordered=costs(ix)
    picked=[(0,0)]
    mask=0
    for count,cmd in ordered:
        before=mask.bit_count()
        mask|=sum(1<<int(i) for i in np.flatnonzero(ix==cmd))
        assert mask.bit_count()==before+count
        picked.append((mask.bit_count(),mask))
    frontier=[]
    for budget in range(20):
        k=max(i for i,(c,m) in enumerate(picked) if c<=budget)
        cost,mask=picked[k]
        frontier.append(dict(budget=budget,cost=cost,mask=mask,upper=20900+k))
    return frontier

def prepare(args):
    p,t,data,split,test=inputs(args.archive,args.index)
    H,d=aligned(args.work)
    assert np.array_equal(split,d['split'])
    assert np.array_equal(data['y'][data['x']==3].reshape(-1,48),d['truth'])
    ix,j=np.nonzero(d['truth']!=d['forced'])
    old=d['split']==0
    assert len(ix)==19 and old[ix].all() and len(set(ix))==10
    assert np.array_equal(d['teacher'][old],d['forced'][old])
    return H,d,ix,j,p,t,data

def fresh(args):
    H,d,ix,j,p,t,data=prepare(args)
    W,R=obtain()
    eps=select()
    curve=optimal(ix)
    distinct={q['mask']:q for q in curve}
    x=data['x']
    old=d['split']==0
    models={}
    outcomes={}
    details={}
    for mask in distinct:
        out=assign(t,emit(W,R,eps,mask))
        r=receipt(t,out)
        assert canonical(replay(r,replay(r,t),True))==canonical(t)
        assert all(np.array_equal(out[k],t[k]) for k in t if k not in [HEAD,BIAS])
        models[mask]=out
        outcomes[mask]=np.empty_like(x,dtype='u1')
        details[mask]=dict(mask=mask,model=canonical(out),words=r['count'],
                           total_words=support(p,out),changed_rows=r['rows'])
    prior=np.empty_like(x,dtype='u1')
    for i,z in enumerate(batches(x,t)):
        rows=slice(i*SIZE,i*SIZE+len(z))
        assert np.array_equal(z[x[rows]==3].reshape(len(z),48,128),H[rows])
        for key,m in models.items():
            outcomes[key][rows]=logits(z,m).argmax(2)
        prior[rows]=logits(z,p).argmax(2)
        if (i+1)%256==0:print('fresh',(i+1)*SIZE,file=sys.stderr,flush=True)
    assert np.array_equal(prior[old][x[old]==3],d['forced'][old].ravel())
    for mask,pred in outcomes.items():
        bits=np.array([bool((mask>>i)&1) for i in range(19)])
        expected=d['forced'].copy()
        expected[ix[bits],j[bits]]=d['truth'][ix[bits],j[bits]]
        actual=pred[x==3].reshape(-1,48)
        assert np.array_equal(actual,expected)
        wrong=actual!=d['truth']
        changed=actual[old]!=d['forced'][old]
        correct=int((~wrong.any(1)).sum())
        assert not wrong[~old].any() and correct==distinct[mask]['upper']
        assert int(changed.sum())==distinct[mask]['cost']==mask.bit_count()
        details[mask].update(correct=correct,changed=int(changed.sum()),
                old_changed_all=int((prior[old]!=pred[old]).sum()),
                incorrect_positions=int(wrong.sum()),new_errors=int(wrong[~old].sum()),
                pred_sha=canonical(dict(argmax=pred)))
    labels=[dict(row=int(a),position=int(b),prior=int(d['forced'][a,b]),
            truth=int(d['truth'][a,b])) for a,b in zip(ix,j)]
    return dict(parent=canonical(p),teacher=canonical(t),controls=labels,power=eps,
                budgets=curve,solutions=list(details.values()))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    args=parser().parse_args()
    result=fresh(args)
    if args.verify:
        assert result==json.loads((SLOT_BASE/'budgets.json').read_text())
        print('verified distinct budget solutions by fresh Transformer forward')
    else:print(json.dumps(result,sort_keys=True,indent=2))
