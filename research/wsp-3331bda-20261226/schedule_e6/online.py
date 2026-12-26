"""Online E6 same-boundary reordering. Runtime depends only on streaming.py."""
from pathlib import Path
from hashlib import sha256
import sys

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'neuron_evidence' / 'streaming.py'
if sha256(SOURCE.read_bytes()).hexdigest() != 'ac609fe72cb58d0df041f7f34f2410b84039a7870c07fb0f43788970bc910c6c':
    raise RuntimeError('unexpected E6 stream')
sys.path.insert(0, str(SOURCE.parent))
import streaming as original
from streaming import np, CTX, ACTOR, POS
if Path(original.__file__).resolve() != SOURCE or np.count_nonzero(ACTOR.network['w1'][:,3]):
    raise RuntimeError('wrong E6 feature semantics')


def tariff(public):
    """Snapshot all inputs needed for the swap before accepting any feedback."""
    delays = tuple(public['read_delay'])
    if any(type(x) is not int for x in delays):
        raise ValueError('request delays must be integer ticks')
    prices = tuple(public['read_price'])
    fees = prices+(public['latency_price'],public['repair_price'])
    if any(type(x) not in (int,float) for x in fees+tuple(public['duration'])):
        return None
    scale = max(1.,*fees)
    if scale > 2.**950:
        return None
    return delays, prices, scale*2.**-35


def reorder(block, due, rates):
    """Consume only a complete action block from the pinned E6 stream."""
    if rates is None or len(block) < 2:
        return block
    a,b = block[-2:]
    if (a,b) not in ((1,2),(2,1)):
        return block
    delays, prices, tol = rates
    i = due-2
    if delays[i] != 2 or delays[i+1] != 1:
        return block
    earlier, later = prices[i], prices[i+1]
    saving = earlier-later if a == 2 else later-earlier
    return block[:-2]+(b,a) if saving > tol else block


def stream(public, *, early=True, verify=False):
    """Drop-in adapter for streaming.stream. One response per due boundary."""
    rates = tariff(public)
    shadow = original.stream(public, early=early, verify=verify)
    try:
        block,due = next(shadow)
        while due is not None:
            event = yield reorder(block,due,rates),due
            block,due = shadow.send(event)
        yield block,None
    finally:
        shadow.close()


def _event(reply,due):
    if type(reply) is not dict or type(reply.get('observation_tick')) is not int or reply['observation_tick'] != due:
        raise ValueError('wrong observation boundary')
    if set(reply) == {'failure','observation_tick'} and reply['failure'] is True:
        return None
    if (set(reply) == {'observation','observation_tick'} and
            type(reply['observation']) is int and reply['observation'] in (0,1)):
        return reply['observation']
    raise ValueError('invalid observation')


def compact(public, *, early=True, verify=False, reschedule=True):
    """Specialize the E6 shadow state to scalars. No simulated future event."""
    state = CTX.initial(public)
    rates = tariff(public)
    if not reschedule:
        rates = None
    p = dict(public)
    for field in ('duration','drive','read_price','reliability','read_delay'):
        p[field] = list(p[field])
    net = ACTOR.network
    x = np.empty(85,dtype=np.float64)
    x[:43] = CTX.public_features(p,state)
    mass, tail = [None]*7, [None]*7
    mass[0] = CTX.deploy['prior_mass'](ACTOR.n_grid,p['prior_distance'])
    budget, due, broken, symbol, reliability = 3,0,False,0,.5
    elapsed = fee = 0.
    pending = []
    refresh = True
    for t in range(7):
        if refresh:
            for k in range(t,6):
                mass[k+1] = mass[k] @ ACTOR.tables[p['duration'][k],p['drive'][k]]
            for k in range(t,7):
                tail[k] = mass[k] @ ACTOR.mask
            refresh = False
        x[:9] = (t/6,budget/3,elapsed/9,fee,broken,bool(due),(due-t)/2 if due else 0.,symbol,reliability)
        x[43:76] = mass[t]
        x[76:79] = tail[min(t+1,6)]
        x[79:82] = tail[min(t+2,6)]
        x[82:] = tail[6]
        z = net['w2'] @ np.tanh(net['w1'] @ x + net['b1']) + net['b2']
        belief = float(ACTOR.sigmoid(z[3]))
        q = (0.,z[0],z[1],z[2],1-2*belief,2*belief-1)
        if not np.isfinite(q).all():
            raise ArithmeticError('nonfinite policy')
        before = t < 6
        can_read = before and budget > 0 and not broken and not due and t+p['read_delay'][t] <= 6
        legal = (True,before,can_read,before and broken,True,True)
        a = int(np.argmax(np.where(legal,q,-np.inf)))
        if verify:
            ref = ACTOR.predict(p,state)
            if tuple(CTX.legal(p,state)) != legal:
                raise ArithmeticError('legal mask mismatch')
            for u,v in ((x[:43],CTX.public_features(p,state)),(x[43:76],ref['mass']),
                        (x[76:],ref['bank']),(q,ref['q'])):
                if np.asarray(u,dtype='<f8').tobytes() != np.asarray(v,dtype='<f8').tobytes():
                    raise ArithmeticError('shadow mismatch')
        if a in (0,4,5):
            yield ((a,) if early else tuple(pending+[a])),None
            return
        pending.append(a)
        if a == 2:
            budget -= 1
            due = t+p['read_delay'][t]
            fee += p['read_price'][t]
        elif a == 3:
            broken = False
            fee += p['repair_price']
        elapsed += p['duration'][t]
        fee += p['latency_price']*p['duration'][t]
        reply = None
        if due == t+1:
            reply = yield reorder(tuple(pending),due,rates),due
            y = _event(reply,due)
            pending = []
            due = 0
            if y is None:
                broken = True
            else:
                symbol, reliability = 2*y-1,p['reliability'][t]
                r = reliability
                emission = (np.array([[r,1-r],[1-r,r]])@ACTOR.confusion)[POS,y]
                mass[t+1] *= emission
                total = mass[t+1].sum()
                if not total > 0:
                    raise ArithmeticError('impossible observation')
                mass[t+1] /= total
                refresh = True
        if verify:
            state = CTX.successor(p,state,a,reply)
    raise ArithmeticError('policy did not settle')
