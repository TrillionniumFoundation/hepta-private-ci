"""Consumer-only inference. No checkpoint reader, teacher, labels or case IDs."""
import os
for var in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[var]='1'
from itertools import permutations,combinations
import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.linalg import expm

if not __debug__:raise RuntimeError('assertions required')
ROUTES=np.array(list(permutations(range(4))),dtype=int)
CROSS=np.array([(0,0),*combinations(range(85),2)],dtype=int)
HOLD=np.r_[np.linspace(-1.,1.,33)[1:-1],-1.,1.]
CACHE_EPS=2.e-10
SENSOR_EPS=2.e-10
RESPONSE_EPS=2.e-10

class Refuse(ValueError):pass


def need(ok):
    if not ok:raise Refuse('ambiguous, inconsistent or out of scope')


def orient(g):
    """Enumerate all orientations of the path, using support only."""
    def adjacent(q):
        need(q.shape==(33,33) and np.isfinite(q).all())
        need(np.max(abs(q.sum(1)))<1.e-10 and np.all(q.diagonal()<0))
        edge=q>0
        out=edge.sum(1)
        active=np.flatnonzero(out==2)
        reset=np.flatnonzero(out>2)
        need(len(active)==31 and len(reset)==2)
        need(np.all(edge[np.ix_(reset,active)]) and not edge[np.ix_(reset,reset)].any())
        A=edge[np.ix_(active,active)]
        need(np.array_equal(A,A.T))
        end=active[A.sum(1)==1]
        need(len(end)==2)
        ranks=[]
        for first in end:
            path=[int(first)]
            for _ in range(30):
                left=(set(np.flatnonzero(edge[path[-1]]))&set(active))-set(path)
                need(len(left)==1)
                path.append(int(next(iter(left))))
            sinks=[]
            for z in (path[0],path[-1]):
                idx=reset[edge[z,reset]]
                need(len(idx)==1)
                sinks.append(int(idx[0]))
            need(sinks[0]!=sinks[1])
            ranks.append(tuple(path+sinks))
        return sorted(ranks)
    need(set(g)=={-1,0,1})
    answers=[adjacent(g[d]) for d in (-1,0,1)]
    need(answers[0]==answers[1]==answers[2])
    return answers[0]


def cache_reference(g):
    orient(g)
    return {(dt,d):expm(dt*g[d]) for dt in (.25,.5,.75,1.5) for d in (-1,0,1)}


def repair_cache(got,expected):
    """Assume trusted generators. Only one joint row-column swap is permitted."""
    need(set(got)==set(expected))
    bad=[]
    for k,q in got.items():
        need(q.shape==(33,33) and np.isfinite(q).all())
        if np.max(abs(q-expected[k]))>CACHE_EPS:bad.append(k)
    if not bad:return None,got
    need(len(bad)==1)
    k,=bad
    row=got[k]
    options=[]
    for i,j in combinations(range(33),2):
        p=np.arange(33)
        p[[i,j]]=p[[j,i]]
        v=row[np.ix_(p,p)]
        if np.max(abs(v-expected[k]))<=CACHE_EPS:options.append(((k,i,j),v))
    need(len(options)==1)
    event,corrected=options[0]
    out=dict(got)
    out[k]=corrected
    return event,out


def canonical(tables,order):
    return {k:m[np.ix_(order,order)]for k,m in tables.items()}


def legal(p,s):
    t=s['tick']
    if t==6:return ()
    if s['broken']:return (0,2)
    if s['budget']>0 and not s['pending'] and t+p['read_delay'][t]<=6:return (0,1)
    return (0,)


def features(p,s,T,confusion):
    t=s['tick'];wait=s['pending']
    v=[t/6,s['budget']/3,s['elapsed']/9,s['charges'],int(s['broken']),
       int(wait is not None),(wait['due_tick']-t)/2 if wait else 0,
       s['last_symbol'],s['last_reliability'],p['latency_price'],p['repair_price'],
       p['failure_probability']]
    for j in range(6):
        v.extend((p['duration'][j]/2,p['reliability'][j],p['read_price'][j],p['read_delay'][j]/2))
    v.extend(p['drive']);v.append(p['prior_distance'])
    m=np.zeros(33)
    for a in (-1,1):
        m[np.argmin(abs(HOLD[:31]-a*p['prior_distance']))]+=.5
    events={r['observation_tick']:r for r in s['history']}
    future={}
    for i in range(6):
        if i==t:now=m
        m=m@T[p['duration'][i],p['drive'][i]]
        if i+1 in events:
            r=events[i+1]['reliability'];o=events[i+1]['observation']
            likelihood=np.array([[r,1-r],[1-r,r]])@confusion
            m=m*likelihood[(HOLD>0).astype(int),o]
            m=m/m.sum()
        future[i+1]=m
    if t==6:now=m
    v.extend(now)
    for h in (min(6,t+1),min(6,t+2),6):
        v.extend(future[h]@np.stack([HOLD>a for a in (-.5,0.,.5)],axis=1))
    need(len(v)==85)
    return np.asarray(v)


def matching(expected,bus,eps=SENSOR_EPS):
    D=np.abs(expected[:,:,None]-bus[:,None,:]).max(0)
    if np.any(D.min(1)>eps):return None
    avail=D<=eps
    rows,cols=linear_sum_assignment(~avail)
    if not np.all(avail[rows,cols]):return None
    # Any second matching induces an alternating cycle, and conversely.
    edges=avail[:,cols].copy()
    np.fill_diagonal(edges,False)
    for i in range(len(edges)):edges|=edges[:,i,None]&edges[None,i,:]
    need(not np.any(np.diag(edges)))
    return cols


def decode_bus(g,tables,confusion,probes,bus,eps=SENSOR_EPS):
    need(bus.shape==(len(probes),85) and np.isfinite(bus).all())
    fits=[]
    for order in orient(g):
        T=canonical(tables,order)
        want=np.stack([features(p,s,T,confusion)for p,s in probes])
        pos=matching(want,bus,eps)
        if pos is not None:fits.append((order,pos))
    need(len(fits)==1)
    return fits[0]


def unpack(tensors):
    """Accept shuffled rank-one biases and either storage order for each matrix."""
    need(len(tensors)==4)
    mats={}
    for t in tensors:
        need(np.isfinite(t).all())
        if t.shape in ((48,),(4,)):key='b'+str(len(t))
        else:
            if t.shape in ((85,48),(48,4)):t=t.T
            need(t.shape in ((48,85),(4,48)))
            key='w'+str(t.shape[0])
        need(key not in mats)
        mats[key]=t
    need(len(mats)==4)
    return tuple(mats[k]for k in ('w48','b48','w4','b4'))


def raw_logits(tensors,bus):
    w,b,v,d=unpack(tensors)
    inputs=np.broadcast_to(bus,(len(CROSS),*bus.shape)).copy()
    k=np.arange(len(CROSS))
    a,e=CROSS.T
    inputs[k,:,a],inputs[k,:,e]=inputs[k,:,e].copy(),inputs[k,:,a].copy()
    return np.tanh(inputs@w.T+b)@v.T+d


def observations(tensors,bus,probes):
    # Index order in rows is (wire pair, output routing), excluding the polarity bit.
    out=raw_logits(tensors,bus)
    signatures=[]
    actions=[]
    for j,(p,s) in enumerate(probes):
        alive=legal(p,s)
        values=out[:,j,:][:,ROUTES].reshape(-1,4)
        t=np.tanh(.5*values[:,3])
        q=np.column_stack([np.zeros(len(t)),values[:,alive],-t,t])
        signatures.append(np.sort(q,axis=1))
        actions.append(np.argmax(q,axis=1))
    need(legal(*probes[-1])==())
    return np.hstack(signatures),t,np.stack(actions,axis=1)


def diagnose(matrix,tail,measurement,bit):
    need(bit in (0,1) and measurement.shape==(matrix.shape[1],))
    near=np.flatnonzero(np.max(abs(matrix-measurement),axis=1)<=RESPONSE_EPS)
    need(len(near)==1)
    j,=near
    need(abs(tail[j])>RESPONSE_EPS)
    sign=1 if (tail[j]>0)==bool(bit) else -1
    i,k=divmod(int(j),len(ROUTES))
    return tuple(map(int,CROSS[i])),ROUTES[k].copy(),sign


def rewire(tensors,slots,roles,polarity,bridge=(0,0)):
    """Build an ordinary actor. The optional swap emulates the live faulty bridge."""
    h,b,o,d=unpack(tensors)
    p=np.arange(85)
    a,e=bridge
    p[[a,e]]=p[[e,a]]
    s=np.array([1,1,1,polarity])
    return dict(w1=h[:,p[slots]].tolist(),b1=b.tolist(),w2=(s[:,None]*o[roles]).tolist(),
                b2=(s*d[roles]).tolist())


def decode_codes(g,tables,confusion,probes,codes,bits=9):
    need(codes.shape==(len(probes),85) and codes.dtype.kind=='i')
    fits=[]
    for order in orient(g):
        T=canonical(tables,order)
        want=np.stack([features(p,s,T,confusion)for p,s in probes])
        pos=matching(np.rint(want*(1<<bits)).astype(np.int64),codes,0)
        if pos is not None:fits.append((order,pos,want[:,np.argsort(pos)]))
    need(len(fits)==1)
    return fits[0]


def energy(q):
    need(q.shape[-1]==12)
    return np.stack([np.sum(q[...,a:b]**2,axis=-1)for a,b in ((0,4),(4,9),(9,12))],axis=-1)


def compact(packed,tail,measurement,bit,bits=24):
    from integer import S,COST
    need(len(measurement)==3 and measurement.dtype.kind=='i')
    need(np.max(abs(measurement))<(1<<(bits+6)) and 0<bits<S)
    gain=1<<(S-bits)
    good=np.flatnonzero(np.max(abs(packed-measurement*gain),axis=1)<=COST+gain//2)
    need(len(good)==1 and bit in (0,1))
    j,=good
    need(abs(tail[j])>RESPONSE_EPS)
    sign=1 if (tail[j]>0)==bool(bit) else -1
    i,k=divmod(int(j),len(ROUTES))
    return tuple(map(int,CROSS[i])),ROUTES[k].copy(),sign
