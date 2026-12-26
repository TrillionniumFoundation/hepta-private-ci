"""Choose on exactly 32 synthetic public codes from each device."""
from functools import lru_cache

from . import generator as g

b,x,m,t,np,check = g.b,g.x,g.m,g.t,g.np,g.check
p,k,q,a = b.p,b.k,b.q,b.a
PEER,SOLO,NEAR_PEER,NEAR_SOLO,ANCHOR,FIXED,HALF = METHODS = (
    "peer_value","local_value","peer_nearest","local_nearest","after_244","fixed_244","peer_half")
MODES = METHODS[:4]
LIMB = 1<<12
check(96*LIMB*max(map(abs,a.MARGINS))*b.l.SHORT*a.VALUES<1<<63)
check(k.SCALE==LIMB**3)


@lru_cache(maxsize=q.c.LIMIT)
def relative(hist):
    row = k.array([q.p.prior.relative(hist)])[0]
    row.setflags(write=False)
    return row


def amounts(weights,weighted):
    check(weights.shape==(m.P,a.COUNT) and weighted.shape==(m.P,m.K,a.COUNT))
    check(weights.dtype==weighted.dtype==np.int64)
    check(weights.min()>=0 and weights.max()<=k.SCALE)
    check(np.abs(weighted).max()<=max(map(abs,a.MARGINS))*b.l.SHORT*a.VALUES)
    low,mid,high = [np.einsum("ij,ikj->ik",v,weighted).tolist() for v in
                    (weights%LIMB,(weights//LIMB)%LIMB,weights//(LIMB**2))]
    return [[i+LIMB*(j+LIMB*k) for i,j,k in zip(*rows,strict=True)]
            for rows in zip(low,mid,high,strict=True)]


def select(table,fn,prefix):
    check(prefix.shape==(m.P,m.B) and prefix.min()>=0 and prefix.max()<=4)
    start = x.source.timestamp()
    hist = [tuple(map(int,np.bincount(row,minlength=5))) for row in prefix]
    frames = [q.c.pack(h) for h in hist]
    matrix = np.stack([relative(h) for h in hist])
    words = np.asarray([int.from_bytes(v,"little") for v in frames],dtype=np.int32)
    lookup = [index[words] for index in table.words]
    answers = np.stack([t[i] for t,i in zip(table.answers,lookup,strict=True)],axis=1)
    weighted = answers.astype(np.int64)*np.asarray(a.MARGINS,dtype=np.int64)
    prices = np.column_stack([t[i] for t,i in zip(table.prices,lookup,strict=True)])
    prior = np.asarray(q.p.prior.BASE,dtype=k.F)/576
    rows = matrix*prior
    marginal = rows.sum(axis=1)
    solo = rows/marginal[:,None]
    meter = dict(shared=p.interval(start))
    start = x.source.timestamp()
    local = np.asarray([b.best(row)[0] for row in amounts(b.rounded(solo),weighted)],dtype=np.int32)
    meter["local_choice"] = p.interval(start)
    start = x.source.timestamp()
    # One batched posterior computation after the 48 messages. Receivers could all
    # replicate this computation. Only confirmed, decoded histograms may be pooled.
    check([q.c.unpack(v) for v in frames]==hist)
    mass = matrix.prod(axis=0)*prior
    total = mass.sum()
    one = total,np.broadcast_to(mass/total,matrix.shape)
    mixed = k.evaluate(fn,matrix,False)
    combined,_ = k.average(one,mixed,(marginal.prod(),solo))
    meter["peer_posterior"] = p.interval(start)
    start = x.source.timestamp()
    peer = np.asarray([b.best(row)[0] for row in amounts(b.rounded(combined),weighted)],dtype=np.int32)
    meter["peer_choice"] = p.interval(start)
    start = x.source.timestamp()
    close = [np.asarray([p.closest(v) for v in k.means(prob)],dtype=np.int32) for prob in (combined,solo)]
    arms = np.column_stack((peer,local,*close))
    half = k.projected(combined)+np.asarray(q.p.prior.FIXED,dtype=np.int64)
    meter["other_choice"] = p.interval(start)
    return (arms,half,prices),meter


def finish(plan,chosen,codes):
    arms,half,prices = chosen
    check(codes.shape==(m.P,m.N) and codes.min()>=0 and codes.max()<=4)
    start = x.source.timestamp()
    idx = codes[:,m.B:b.l.PERIODS]
    check(arms.min()>=-1 and arms.max()<m.K)
    stops,_ = b.decide(plan,prices,idx)
    restricted = np.where(arms>=0,stops[np.arange(m.P)[:,None],arms],0)
    meter = dict(replay_all_arms=p.interval(start))
    start = x.source.timestamp()
    raw = x.weights()[m.ANCHOR,codes].cumsum(axis=1)
    over = raw>x.TARGET
    fixed = np.where(over.any(axis=1),over.argmax(axis=1)+1,0)
    mix,_ = m.decisions(m.tabulate(m.reference_tape(codes)),half)
    events = np.column_stack((restricted,stops[:,m.ANCHOR],fixed,mix))
    check((events<=m.N).all() and (events[events>0]>m.B).all())
    meter["other_replay"] = p.interval(start)
    return np.column_stack((events,arms+1)).astype("<u2"),meter
