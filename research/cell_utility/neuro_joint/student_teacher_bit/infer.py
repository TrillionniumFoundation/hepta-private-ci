"""Use one restored peer count per device to update a local posterior. Preserve original prices."""
from . import law as a
from ..student_teacher_exchange import evaluate as previous

r,g,u,p = previous.r,previous.g,previous.u,previous.r.p
k,b,x,m,t,np,check = a.k,a.b,a.x,a.m,a.t,a.np,a.check


def compute(histograms,table,peers,lookup):
    check(len(histograms)==m.P and peers.shape==(m.P,) and peers.min()>=0 and peers.max()<m.P)
    start = x.source.timestamp()
    words = np.asarray([int.from_bytes(b.q.c.pack(h),"little") for h in histograms],dtype=np.int32)
    matrix = np.stack([u.relative(h) for h in histograms])
    indices = [rows[words] for rows in table.words]
    answers = np.stack([t[i] for t,i in zip(table.answers,indices,strict=True)],axis=1)
    weighted = answers.astype(np.int64)*np.asarray(a.g.a.MARGINS,dtype=np.int64)
    prices = np.column_stack([t[i] for t,i in zip(table.prices,indices,strict=True)])
    prior = np.asarray(a.BASE,dtype=k.F)/a.D
    mass = matrix*prior
    local = mass/mass.sum(axis=1,keepdims=True)
    elapsed = dict(common=p.interval(start))
    def choose(model):
        rows = u.amounts(b.rounded(model),weighted)
        return np.asarray([b.best(v)[0] for v in rows],dtype=np.int32)
    start = x.source.timestamp()
    alone = choose(local)
    elapsed["local_selection"] = p.interval(start)
    start = x.source.timestamp()
    shared = mass*lookup[peers]
    posterior = shared/shared.sum(axis=1,keepdims=True)
    informed = choose(posterior)
    elapsed["bit_selection"] = p.interval(start)
    return prices,alone,informed,elapsed


def profiles(prefix):
    check(prefix.shape==(m.P,m.B))
    return [tuple(map(int,np.bincount(row,minlength=5))) for row in prefix]


def trial(draw,law,seed,category,j,table,peers,lookup,old):
    start = x.source.timestamp()
    people = g.profiles(seed,category,j)
    actors = g.initial(seed,category,j)
    prefix,current = g.draw(draw,law,seed,category,j,people,actors,g.PREFIX)
    hist = profiles(prefix)
    preparation = p.interval(start)
    prices,alone,informed,clock = compute(hist,table,peers,lookup)
    check(np.array_equal(alone+1,old[:,len(u.METHODS)+u.MODES.index(u.SOLO)]))
    clock["first"] = preparation
    start = x.source.timestamp()
    suffix,_ = g.draw(draw,law,seed,category,j,people,current,g.CONTINUE)
    possible,_ = b.decide(table.policy,prices,suffix[:,:-1])
    slots = np.arange(m.P)
    first = np.where(alone>=0,possible[slots,alone],0)
    check(np.array_equal(first,old[:,u.METHODS.index(u.SOLO)]))
    new = np.where(informed>=0,possible[slots,informed],0)
    clock["last"] = p.interval(start)
    return np.column_stack([new,informed+1]).astype("<u2"),np.hstack((prefix,suffix)),clock
