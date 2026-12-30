"""Independent integer score comparison. No editing decisions are made using new responses."""
from consume import *
from functools import lru_cache
@lru_cache(None)
def channel(path):
    rates,weights,_=positive_grid()
    a=np.ones(1)
    b=np.full(1,.375)
    Q=1<<24
    modes=[0]*len(rates)
    coeff=np.rint(-np.expm1(-DT*rates)*Q).astype(int).tolist()
    for symbol in path:
        b,a=step(np.array([float(2*symbol-1)]),DT,b,a)
        incoming=round(float(b[0])*Q)
        modes=[(c*(Q-g)+incoming*g)//Q for c,g in zip(modes,coeff)]
    last=sum(i*g/Q for i,g in zip(modes,weights))
    return [round(x*SCALE) for x in (4*(b[0]-.375),2*(.75-a[0]),4*(last-.375))]
def direct(a,w,h,table):
    state=[channel(tuple((v>>j)&1 for v in h)) for j in range(C)]
    x=[SCALE]+[SCALE*(1 if (w>>j)&1 else -1) for j in range(15)]
    x+=list(itertools.chain.from_iterable(zip(*state)))
    prior=UNIT if a%2 and (a//16)&20 else -UNIT
    if a not in table:return prior
    return prior+sum(v*r for v,r in zip(x,table[a],strict=True))
def error(f,*args):
    try:f(*args)
    except ValueError:return
    raise AssertionError('missing rejection')
def effects(x,y,ref):
    return dict(good_gained=int(sum((x>0)&(y>0)&(ref<0))),
        good_lost=int(sum((x<0)&(y>0)&(ref>0))),
        bad_reintroduced=int(sum((x>0)&(y<0)&(ref<0))),
        bad_blocked=int(sum((x<0)&(y<0)&(ref>0))))
def check(root):
    assert js(D/'TRANSFER.json')['seal']==sha(pack(js(D/'BLIND.json')))
    program=Local()
    init=program.snapshot()
    last=program.release(init)
    assert last.edition==50
    error(program.change,init)
    error(program.change,last)
    error(decode,last.payload[:-1])
    error(decode,last.payload+last.payload)
    error(forward,root,last,[(0,0,(1,1<<C))])
    records={}
    from cell import read,raw,active
    tag=js(OLD.parent/'fact_feedback/confirmed.json')
    prior,_=read(raw(tag))
    assert tag['sha256']==js(OLD.parent/'fact_feedback/RESULTS.json')['forward']['confirmed']['head']
    for t,name in [('dev','DEV'),('new','BLIND')]:
        z,rows,n=public(root,t)
        x,status=forward(root,last,z)
        digest=sha(x.astype('<i8').tobytes())
        assert digest==js(D/(name+'.json'))['checks']['field']['raw']
        assert not np.any(x==0)
        table=decode(last.payload)
        simple=np.array([direct(a,w,h,table) for a,w,h in z],np.int64)
        assert np.array_equal(simple,x)
        old=np.array([2*active(prior,a)-1 for a,w,h in z])
        truth=feedback(root,t,rows)
        full=effects(x,truth,old)
        grouped=defaultdict(set)
        for i,(a,w,h) in enumerate(z):grouped[a,w].add(int(truth[i]))
        subset=np.array([i for i,(a,w,h) in enumerate(z) if len(grouped[a,w])==2])
        addresses={a for a,w,h in z}
        records[t]=dict(confirmed=full,hits_in_15_collision=effects(x[subset],truth[subset],old[subset]),
                        digest=digest,items=len(x),exact_direct=int(sum(simple==x)),
                        active=len(addresses & table.keys()),old_witness_1483_in_input=1483 in addresses,
                        old_witness_1483_edited=1483 in table,hia_lerp=status['HIA_Q24_calls'])
    e=last
    for _ in range(last.edition):e=program.change(e,True)
    assert e.payload==init.payload and e.edition==100
    error(program.change,e,True)
    error(program.release,init)
    restored=program.release(e)
    assert restored.payload==last.payload and restored.edition==150
    print(pack(dict(sources=records,terminal_bytes=len(restored.payload),editions=[0,50,100,150],
              rejected=7,opaque_snapshots_intact=True,digest=sha(last.payload))).decode())
if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    check(Path(sys.argv[1]).resolve())
