"""Checked composition of 16-state operations. No model, corpus or device access."""
from hashlib import sha256
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from meta_physical import VM, SOURCE

GRAPH = 'e365dff10c37a36858a37863ecc28c5495c5ceb749fb941e9f0266d3dbffb236'
WEIGHTS = 'bcfcd94093175f95b67d1ca095d751955cebe593e2f3da3a88ee2e05e823441c'
PAIR = '4e818e552c88b906f0a7443d2242b929b0aa2427c41743563c8163ec0b8ac665'


def _need(ok, text):
    if not ok:
        raise RuntimeError(text)


def _array(v, n, lo=0, hi=16):
    return (type(v) in (list, tuple) and (n is None or len(v)==n)
            and all(type(t) is int and lo<=t<hi for t in v))


def _bank(weights):
    if (type(weights) not in (list, tuple) or len(weights)!=8
            or not all(_array(row, 16) for row in weights)):
        raise ValueError('expected 8 by 16 nibbles')


def load_weights():
    """Return the pinned editable map and the proposed F32 layout."""
    raw = (HERE/'compose_cell_weights.json').read_bytes()
    _need(sha256(raw).hexdigest()==WEIGHTS, 'operation weight pin')
    data = json.loads(raw)
    _bank(data['weights'])
    return data


def compile_ops():
    """Return compose(first, then) and an aggregate log. Each call runs the pinned VM."""
    raw = (HERE/'compose_cell_hia.json').read_bytes()
    _need(sha256(raw).hexdigest()==GRAPH, 'composition graph pin')
    program = VM.verify_program(raw)
    _need(program.canonical_bytes==raw, 'noncanonical graph')
    SOURCE.check()
    log = dict(program=program.sha256, source=GRAPH, bytes=len(raw), good=0,
               denied=0, bounds=0, invalid_type=0, steps=0, peak_steps=0)

    def compose(first, then):
        if not all(_array(a, 16, -(1<<63), 1<<63) for a in (first, then)):
            log['denied'] += 1
            log['invalid_type'] += 1
            raise ValueError('expected i64 vectors')
        try:
            r = VM.execute_program(program, 'compose', list(first)+list(then), max_steps=768)
        except Exception as e:
            if getattr(e, 'code', None)!='bounds':
                raise
            log['denied'] += 1
            log['bounds'] += 1
            raise ValueError('composition bounds') from e
        _need(r['status']=='returned' and r['word_bits']==64
              and r['program_sha256']==program.sha256 and _array(r['values'], 16),
              'composition receipt')
        log['good'] += 1
        log['steps'] += r['steps']
        log['peak_steps'] = max(log['peak_steps'], r['steps'])
        return list(r['values'])

    return compose, log


def prefix(weights, word, compose):
    """Return maps of all nonempty prefixes. Project row i onto start s for state i+1."""
    _bank(weights)
    if not _array(word, None, 0, 8):
        raise ValueError('command vector')
    active = [list(weights[t]) for t in word]
    d = 1
    while d<len(active):
        active = [v if i<d else compose(active[i-d], v) for i,v in enumerate(active)]
        d *= 2
    return active


def synthesize(weights, budget):
    """Find shortest plans to deliver, allowing only commands 0..5, ties by command ID."""
    _bank(weights)
    if type(budget) is not int or budget<0:
        raise ValueError('invalid budget')
    plans = [None]*16
    for _ in range(min(budget, 16)):
        new = plans.copy()
        for s in range(16):
            if plans[s] is not None:
                continue
            for t in range(6):
                v = weights[t][s]
                if s==11 and t==5 and v==3:
                    new[s] = [t]
                    break
                if plans[v] is not None:
                    new[s] = [t, *plans[v]]
                    break
        plans = new
    return plans


def infer(weights, start, word, observed):
    """One local change implied by a complete deterministic trace, else None."""
    _bank(weights)
    if (type(start) is not int or not 0<=start<16 or not _array(word, None, 0, 8)
            or not word or not _array(observed, len(word))):
        return None
    seen = {}
    patch = None
    s = start
    for t, q in zip(word, observed, strict=True):
        if seen.setdefault((t,s), q)!=q:
            return None
        if weights[t][s]!=q:
            if patch and (patch['action'], patch['state'])!=(t,s):
                return None
            patch = {'action':t, 'state':s, 'from':weights[t][s], 'to':q}
        s = q
    return patch


def selftest():
    doc = load_weights()
    old = doc['weights']
    first = synthesize(old, 16)[0]
    observed = [8,9,9,9,9]
    p = infer(old, 0, first, observed)
    _need(p==doc['edit'] and first==[4,0,0,0,5], 'repair')
    for bad in ([8,9,10,11,3],[8,9,9,10,10],[8,9,9,9,4],[8,9,9,9],[8,9,9,9,16]):
        _need(infer(old, 0, first, bad) is None, 'unjustified proposal')
    new = [v.copy() for v in old]
    new[p['action']][p['state']] = p['to']
    compose, log = compile_ops()
    controls = []
    for w in (old, new):
        for left in w:
            for right in w:
                got = compose(left, right)
                _need(got==[right[s] for s in left], 'map composition')
                controls.append(got)
    stamp = sha256(json.dumps(controls,separators=(',',':')).encode('ascii')).hexdigest()
    _need(len(controls)==128 and stamp==PAIR, 'cross-runtime mismatch')
    ident = list(range(16))
    for i in range(32):
        for v in (-1,16,-(1<<63),(1<<63)-1):
            bad = ident*2
            bad[i] = v
            try:
                compose(bad[:16],bad[16:])
            except ValueError as e:
                _need(str(e)=='composition bounds','wrong rejection')
                continue
            raise RuntimeError('out of range')
    for v in (ident[:-1],ident+[0],[False]+ident[1:],[1<<63]+ident[1:]):
        try:
            compose(v, ident)
        except ValueError as e:
            _need(str(e)=='expected i64 vectors', 'host rejection')
            continue
        raise RuntimeError('invalid input accepted')
    _need((log['bounds'],log['invalid_type'])==(128,4), 'rejections')
    revised = synthesize(new, 7)[0]
    _need(revised==[4,0,1,0,0,3,5] and synthesize(new,6)[0] is None, 'plan')
    for w,word,want in ((old,first,[8,9,10,11,3]),(new,first,observed),
                        (new,revised,[8,9,13,14,15,11,3])):
        got = prefix(w,word,compose)
        _need([r[0] for r in got]==want, 'start zero')
        state = ident
        for v,t in zip(got,word,strict=True):
            state = [w[t][s] for s in state]
            _need(state==v, 'other starts')
    _need(log['good']==158, 'unmemoized VM calls')
    SOURCE.check()
    return dict(shared=len(controls), pair_sha=stamp, log=log, revised=revised)


if __name__=='__main__':
    print(json.dumps(selftest(),sort_keys=True,separators=(',',':')))
