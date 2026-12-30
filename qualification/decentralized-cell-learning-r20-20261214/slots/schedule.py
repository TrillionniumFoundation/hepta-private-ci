"""Independent declarations of old corrections, immutable member IDs and reversible recomposition."""
from compact import *
import random
MASK_LIMIT=1<<19

def wire(mask):
    if type(mask)!=int or not 0<=mask<MASK_LIMIT:raise ValueError('out of range')
    return mask.to_bytes(3,'little')

def mask_from(raw):
    if type(raw)!=bytes or len(raw)!=3 or raw[2]>=8:raise ValueError('invalid declaration')
    return int.from_bytes(raw,'little')

def resolve(events):
    removed=set()
    votes={}
    for key,payload in events:
        if payload is None:
            removed.add(key)
        else:
            v=mask_from(payload)
            if votes.setdefault(key,v)!=v:raise ValueError('conflicting contribution')
    live={key:v for key,v in votes.items() if key not in removed}
    result=0
    for v in live.values():result|=v
    return result if live else None

def rebuild(t,W,R,events):
    mask=resolve(events)
    return t if mask is None else assign(t,emit(W,R,POWER,mask))

def decode_at(H,Y,F,W,R,expected):
    ix,j=np.nonzero(Y!=F)
    marks=np.array([bool((expected>>a)&1) for a in range(19)])
    target=F.copy()
    target[ix[marks],j[marks]]=Y[ix[marks],j[marks]]
    weights=emit(W,R,POWER,expected)
    state,_,_=quantify(H,np.arange(len(H)),target,weights,0)
    assert state['bad_rows']==0
    return state

def checks(args):
    H,d=aligned(args.work)
    Y,F=d['truth'],d['forced']
    p,t,*_=inputs(args.archive,args.index)
    W,R=obtain()
    source=json.loads((SLOT_BASE/'budgets.json').read_text())
    assert canonical(t)==source['teacher']
    options=json.loads((SLOT_BASE/'compact.json').read_text())
    chosen=min((int(k) for k,r in options.items() if r['valid']),key=lambda x:options[str(x)]['codebook_bytes'])
    b=encode(W,R,chosen)
    assert hashlib.sha256(b).hexdigest()==options[str(chosen)]['codebook_sha']
    small,axes=decode(b,chosen)
    # Without a live declaration we return to t. A live zero declaration still chooses the protected head.
    assert canonical(rebuild(t,small,axes,[]))==canonical(t)
    assert canonical(rebuild(t,small,axes,[('k',wire(0))]))!=canonical(t)
    # Two contributors may make the same correction. Retraction of one leaves the other intact.
    assert resolve([('b',wire(3)),('a',wire(1)),('b',None)])==1
    assert resolve([('a',None),('a',wire(3))]) is None
    for payload in [b'',b'\x00',b'\0\0\0\0',b'\0\0\x08',b'\0\0\xff']:
        try:mask_from(payload)
        except ValueError:continue
        raise AssertionError('accepted invalid encoding')
    try:resolve([('a',wire(0)),('a',wire(2))])
    except ValueError:pass
    else:raise AssertionError('accepted conflicting identity')
    assert all(mask_from(wire(i))==i for i in range(MASK_LIMIT))
    rng=random.Random(12915)
    # 19 single-flag specialists and six with overlap, plus duplicates and early retractions.
    adds=[(i,wire(1<<i)) for i in range(19)]+[(19+i,wire(3<<(2*i))) for i in range(6)]
    revoked=list(range(0,19,2))+[19,21,23]
    withdrawals=[(i,None) for i in revoked]
    seen=adds+withdrawals
    wanted=resolve(seen)
    assert wanted==sum(1<<i for i in range(19) if i not in revoked or i in (2,6,10))
    reference=canonical(rebuild(t,small,axes,seen))
    for rep in range(256):
        events=seen+rng.choices(seen,k=20)
        rng.shuffle(events)
        assert resolve(events)==wanted
        assert canonical(rebuild(t,small,axes,events))==reference
        events+=[(i,None) for i in range(25)]
        rng.shuffle(events)
        assert canonical(rebuild(t,small,axes,events))==canonical(t)
    masks={0,MASK_LIMIT-1,wanted,0x55555,0x2AAAA}
    masks.update(q['mask'] for q in source['solutions'])
    counts=[]
    for mask in sorted(masks):
        v=decode_at(H,Y,F,small,axes,mask)
        m=assign(t,emit(small,axes,POWER,mask))
        patch=receipt(t,m)
        assert canonical(replay(patch,replay(patch,t),True))==canonical(t)
        counts.append(dict(mask=mask,model=canonical(m),words=patch['count'],**v))
    return dict(profile=chosen,codebook_sha=hashlib.sha256(b).hexdigest(),codebook_bytes=len(b),
           teacher=canonical(t),valid_wires=MASK_LIMIT,source_events=len(seen),duplicates_per_run=20,
           reorders=256,tombstoned=len(revoked),joint_mask=wanted,shared_model=reference,
           direct_scores=counts)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    args=parser().parse_args()
    q=checks(args)
    if args.verify:
        assert q==json.loads((SLOT_BASE/'schedule.json').read_text())
        print('verified 19-bit encoding, contribution order, withdrawals and compact reads')
    else:print(json.dumps(q,indent=2,sort_keys=True))
