"""A rational action gate and a separate actual NumPy actor replay."""
from source import *

PARENT=np.r_[O.ravel(),H.ravel()]
M=F(1,1<<15)
DIGITS=10**15


def prediction(pre,W):
    hidden=[tanh_bounds(z) for z in pre]+[(F(1),F(1))]
    logits=[]
    for row in W:
        a=b=F()
        for w,(lo,hi) in zip(row,hidden,strict=True):
            lower,upper=(lo,hi) if w>=0 else (hi,lo)
            a+=w*lower
            b+=w*upper
        logits.append((a,b))
    lo,hi=logits[3]
    a=tanh_bounds(lo/2)[0]
    b=tanh_bounds(hi/2)[1]
    return [(F(),F()),*logits[:3],(-b,-a),(a,b)]


@lru_cache(maxsize=2)
def base_data(key):
    p,t,c,*_=sample(key)
    states,actions,answers=check(p,t)
    actions.update({k:4+int(q) for k,q in answers.items()})
    assert len(states)==30
    X=array(c.features)
    Hf=array(H)
    before=[]
    for row,(k,state) in zip(X,states.items(),strict=True):
        mass,bank,public=BASE.represent(p,state)
        assert row==list(map(F,np.r_[public,mass,bank,1]))
        z=[sum(a*b for a,b in zip(row,w,strict=True)) for w in Hf]
        legal=CTX.legal(p,state)
        assert legal[actions[k]] and all(legal[a] for a in (0,4,5))
        before.append((row,z,legal,actions[k],state))
    return p,t,before


def altered(x):
    assert np.all(np.isfinite(x)) and x.shape==(4324,)
    dest=PARENT.copy()
    dest[x!=0]+=x[x!=0]
    ids=np.flatnonzero(PARENT!=dest)
    moves={int(j):F(dest[j])-F(PARENT[j]) for j in ids}
    value=sum(w*w for w in moves.values())
    return dest,moves,value


def gap_bounds(scores,legal,a):
    rivals=[s for j,s in enumerate(scores) if legal[j] and j!=a]
    return (scores[a][0]-max(x[1] for x in rivals),
            scores[a][1]-max(x[0] for x in rivals))


def verify(key,x,include_cpu=True):
    p,t,states=base_data(key)
    dest,moves,cost=altered(x)
    early=[(*divmod(i-196,86),v)for i,v in moves.items()if i>=196]
    W=array(dest[:196].reshape(4,49))
    rows=[]
    for row,pre,mask,act,state in states:
        z=pre.copy()
        for i,j,m in early:z[i]+=row[j]*m
        scores=prediction(z,W)
        rows.append(gap_bounds(scores,mask,act))
    lower=min(a for a,b in rows)
    upper=min(b for a,b in rows)
    assert upper-lower<F(1,10**21)
    out=dict(hidden=len(early),readout=len(moves)-len(early),total=len(moves),
             cost=str(cost),radius=float(np.sqrt(float(cost))),
             certified=bool(cost<=RAD**2 and lower>=M),
             min_gap_times_1e15=[floor(lower*DIGITS),ceil(upper*DIGITS)],
             failed_states=[j for j,(a,b)in enumerate(rows) if b<M],
             ambiguous=[j for j,(a,b)in enumerate(rows) if a<M<=b],
             delta_words=tag([[i,dest[i].hex()]for i in moves]))
    if include_cpu and cost<=RAD**2:
        actor,record=joint_read(x)
        assert F(record['cost'])==cost and record['words']==len(moves)
        g=[]
        for row,pre,mask,act,state in states:
            q=actor.predict(p,state)['q']
            g.append(q[act]-max(v for j,v in enumerate(q) if mask[j] and j!=act))
        equal=present(p,actor)==t
        proof=joint_check(p,t,x)
        assert bool(proof)==bool(equal and min(g)>=LIMIT)
        out.update(actor_pass=bool(proof),same_tree=equal,actor_min=min(g),
                   actor_restored=record['restored'],archive=record['archive'])
    out['accepted']=bool(out['certified'] and out.get('actor_pass'))
    return out


def round_edited(x,precision=np.float16,all_words=False):
    w=PARENT+x
    dst=w.astype(precision).astype(float)
    changed=np.ones(len(x),bool) if all_words else x!=0
    out=np.where(changed,dst-PARENT,0.)
    assert np.array_equal((PARENT+out)[changed],dst[changed])
    return out


def packed_patch(delta):
    dest,moves,cost=altered(delta)
    code=dest.astype('>f2')
    offset=lambda i:code[i:i+1].tobytes().hex()
    raw=''.join(f'{i:04x}'+offset(i) for i in moves)
    assert np.array_equal(altered(read_patch(raw))[0],dest)
    return raw


def read_patch(raw):
    assert len(raw)%8==0
    proposal=np.zeros_like(PARENT)
    prior=-1
    for i in range(0,len(raw),8):
        j=int(raw[i:i+4],16)
        value=float(np.frombuffer(bytes.fromhex(raw[i+4:i+8]),dtype='>f2')[0])
        assert j>prior and j<len(proposal) and np.isfinite(value)
        proposal[j]=value-PARENT[j]
        assert proposal[j]!=0 and PARENT[j]+proposal[j]==value
        prior=j
    return proposal


def calibrated(key):
    p,t,c,x,receipt=sample(key)
    initial=round_edited(x)
    slots=np.flatnonzero(x[196:])
    changes=initial[196+slots]
    history=[]
    for j in range(8,21):
        m=LIMIT*j/4
        proposal=solve_hidden(c,slots,changes,margin=m)[0]
        coded=round_edited(proposal)
        provisional=float(forward(c,coded)[0].min())
        history.append([j,provisional,float(np.linalg.norm(coded))])
        if provisional<LIMIT or np.linalg.norm(coded)>R:
            continue
        report=verify(key,coded)
        if report['accepted']:
            return report,packed_patch(coded),history
    raise ArithmeticError('no patch')


def main():
    output={}
    for key in ('627','10'):
        p,t,c,x,receipt=sample(key)
        record={'raw':verify(key,x),'fp32':verify(key,round_edited(x,np.float32)),
                'fp16':verify(key,round_edited(x)),'whole_fp16':verify(key,round_edited(x,all_words=True))}
        assert record['raw']['archive']==receipt['archive']
        assert record['raw']['accepted'] and record['fp32']['accepted']
        assert not record['fp16']['accepted']
        revised,patch,attempts=calibrated(key)
        assert revised['hidden']==len(receipt['locations'])
        record.update(adapted_fp16=revised,patch=patch,search=attempts)
        output[key]=record
    return dict(results=output,source={f:digest(HERE/f) for f in ('source.py','proof_read.py',
                                 '../e6_minimum/upper.json','../e6_minimum/first.json')})


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=2,allow_nan=False))
