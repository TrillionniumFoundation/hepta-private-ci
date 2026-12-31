"""Check exact logical transitions, address binding, long prefixes and measured controls."""
from collections import Counter
from hashlib import sha256
import importlib.util
from itertools import permutations
import json
import math
import os
from pathlib import Path
import sys
import tempfile
from time import perf_counter_ns

import numpy as np

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D))
if not __debug__:
    raise RuntimeError('requires assertions')
from model import Reader,build,edit_duration,bipolar,OFFSET,BITS
from controls import horizon,oracle,Table,Attention,local,decode,prefer,distinguish

PINS = {
    'binding/events.u8':'196a6a95bfc000c8a4b97036a5d5a296c3aca3d9a76fe67a18cf4245c67ed0af',
    'joint/read10.u8':'cba842bfdda5118b9791e83689dc19081d17585a083d084f108d116762173ce8',
    'binding/symbolic34.u8':'a072d66045556edb92f0df12da0b9fa31552ec95dd54c86761dd34b3ae697fd8'}
SOURCES = {
    'joint_temporal/model.py':'d63c187fa42bcc141455ae4c2a52d103a95f8d49098d7001427823a551f333a1',
    'joint_temporal/controls.py':'7766e4ba25c66f07292d35b572993f409086950b094ad42e73bb16c41e877eab',
    'joint_noisy_hia/check.py':'404daaae4fbd79a977ec9796ed12eb7d248d1fb6bf08e352e71e3de206d5eacd',
    'joint_noisy_hia/native.py':'cefcaa241e5aaeb6ecc7e91a920e25f37e12c0246a973d99a22b94b1a6314b18',
    'action_native/probe.py':'368e7154d0f027e7a6f65e5b1a042e5633f3322041801e33ac588ef3777a3c1a',
    'action_native/DEPENDENCIES.json':'d6ecf468c04549bd84317aa3c4704c6e490c1145746e41d26b6f6460e59ad7ad'}


def inputs(work,tmp):
    for path,expected in PINS.items():
        assert sha256((work/path).read_bytes()).hexdigest() == expected,path
    for path,expected in SOURCES.items():
        assert sha256((D.parent/path).read_bytes()).hexdigest() == expected,path
    bits = np.frombuffer((work/'binding/events.u8').read_bytes(),'u1')
    original = np.frombuffer((work/'binding/symbolic34.u8').read_bytes(),'u1')
    assert len(original)==71680 and not original[OFFSET:].any() and np.array_equal(build(),bits)
    module = D.parent/'joint_noisy_hia/check.py'
    spec = importlib.util.spec_from_file_location('verified_ancestor',module)
    prior = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prior)
    sys.path.insert(0,str(D.parent/'action_native'))
    from probe import prepare
    prepare(work/'deps')
    old,native,identity = prior.checked_ancestor(work,tmp)
    return bits,old,native,identity


def example(l,s):
    if s == 0:
        return []
    if s == 1:
        return [(4,0)]
    if s == 2:
        return [(3,0)]
    band,age = divmod(s-3,l+1)
    return [(1+band%2,0),(3 if band>=2 else 0,age)]


def quotient(l,b,a):
    neg,pos,ack,kill = map(int,a[[0,2,1,5]])
    assert ack == a[3]
    assert bool(b[0] or b[1]) == (neg and ack)
    assert bool(b[2] or b[3]) == (pos and ack)
    if kill or neg and pos:
        return 1
    if not (neg or pos):
        assert a[4]==1 and b[4]==0
        return 2 if ack else 0
    if b[4] < .75*2**(-l):
        return 1
    age = 1-math.frexp(b[4])[1]
    assert 0<=age<=l and b[4]==2.**(-age)
    return 3+(2*ack+pos)*(l+1)+age


def certify(bits,native):
    cell = Reader(bits,native)
    starts = native.calls
    representatives = []
    pairs = 0
    for l in range(16):
        c = next(c for c in range(32) if horizon(c)==l)
        group = []
        for s in range(4*l+7):
            cell.reset()
            for role,dt in example(l,s):
                cell.step(c,0,role,dt)
            b,a = cell.b[2*c].copy(),cell.a[2*c].copy()
            assert quotient(l,b,a) == s and cell.logits(c).argmax()==decode(l,s)
            representatives.append((l,s,b,a))
            group.append((b,a))
        for i,(b0,a0) in enumerate(group):
            for j,(b1,a1) in enumerate(group):
                cell.b[2*c:2*c+2] = [b0,b1]
                cell.a[2*c:2*c+2] = [a0,a1]
                assert cell.logits(c).argmax()==prefer(decode(l,i),decode(l,j))
                pairs += 1
    base_b = np.stack([r[2] for r in representatives])
    base_a = np.stack([r[3] for r in representatives])
    tests = 0
    # A local HIA step batched over an independent representative of every abstract state.
    for dt in (*range(17),31,1074,1075,1000000):
        for role in range(5):
            ctrl = np.broadcast_to(cell.control[role],(len(representatives),5,6)).copy()
            ctrl[:,0] *= np.where(cell.decay == 1,math.ldexp(1.,-min(dt,1075)),1.)
            db,g,rb,da,ra = np.moveaxis(ctrl,1,0)
            b,a = native.step(base_b,base_a,dict(db=db,g=g,rb=rb,da=da,ra=ra))
            assert np.array_equal(b,db*base_b+g*base_a+rb)
            assert np.array_equal(a,da*base_a+ra)
            for j,(l,s,_,_) in enumerate(representatives):
                assert quotient(l,b[j],a[j]) == local(l,s,role,dt)
                tests += 1
    return dict(bound=distinguish(),representatives=len(representatives),
                transitions=tests,paired_readouts=pairs,hia_calls=native.calls-starts)


def cases():
    for c in range(32):
        low = 1+c%2
        high = 3-low
        l = horizon(c)
        yield 'delay',[(c,0,3,1),(c,0,low,0),(c,1,high,0),(c,1,3,0),
                       (c,1,4,0),(c,1,3,0),(c,0,low,l),(c,0,low,1),
                       (c,0,3,0),(c,1,high,0),(c,0,0,1000000)]
        yield 'conflict',[(c,1,4,0),(c,1,high,0),(c,1,3,0),(c,0,low,0),
                          (c,0,high,0),(c,0,3,0),(c,0,0,1074),(c,0,0,1)]
    items = ((0,1),(0,3),(1,2),(1,3),(1,4))
    for order in permutations(items):
        yield 'permutations',[(13,g,r,0) for g,r in order]
    rng = np.random.default_rng(191209)
    for i in range(40):
        yield 'random',[(int(c),int(g),int(r),int(dt)) for c,g,r,dt in
                        rng.integers(0,[4,2,5,3],(32,4))]
    for c in range(16):
        d = c+16
        for sign in (1,2):
            yield 'same_suffix',[(c,1,sign,0),(c,1,3,0),(d,0,2,0),(d,0,3,0)]+[
                                  (d,0,0,0)]*16+[(c,0,0,0)]
    yield 'large_stamp',[(2,0,0,1000000)]*16+[(2,0,0,777216),(9,1,2,0),
                                            (9,1,3,0),(9,1,0,1)]
    yield 'long_index',[(0,0,0,0)]*513+[(2,0,1,0),(2,0,3,0),(2,0,0,1)]


def classify(counter,truth,pred):
    assert len(truth)==len(pred)
    counter[0] += len(pred)
    for u,v in zip(truth,pred,strict=True):
        if v != u:
            counter[1] += 1
            counter[2] += int(v in (0,1))
    counter[3] += int(truth[-1]!=pred[-1])


def ancestor(old,native,events):
    state = old.initial()
    ans = []
    for c,g,role,dt in events:
        x = np.zeros(32)
        x[0] = (0,-1,1,0,0)[role]
        x[1:7] = bipolar(2*c+g)
        x[7+role] = 1
        y,state,_ = old.step(x,state,elapsed=dt,native=native)
        ans.append(int(y[20:24].argmax()))
    return ans


def models(bits,old,native):
    readers = {arm:Reader(bits,arm=arm)
               for arm in ('coupled','no_bridge','no_reverse','no_clock','refresh',
                           'no_cancel','no_context','no_ticket','latest_event')}
    readers['hia'] = Reader(bits,native)
    readers['table'] = Table()
    attn = {arm:Attention(arm) for arm in ('first','flat','last','window8','broad','no_value','no_key')}
    attn['float32'] = Attention(dtype='f4')
    score,finals,counts = {},{},Counter()
    bound = 0
    start = native.calls
    slots,legacy = 0,0
    for group,events in cases():
        answers = oracle(events)
        counts[group] += 1
        bound += len(events)
        preds = {}
        for key,r in readers.items():
            r.reset()
            preds[key] = []
        for row in events:
            for key,r in readers.items():
                preds[key].append(r.step(*row))
            x,y = readers['hia'],readers['coupled']
            assert np.array_equal(x.a,y.a) and np.array_equal(x.b,y.b)
            assert np.array_equal(x.scores,y.scores)
        slots += len(events)*768
        for key,net in attn.items():
            preds['attn_'+key] = net.run(events)
        preds['kv_first'] = attn['first'].stream(events)
        assert preds['kv_first']==preds['attn_first']
        before = native.calls
        preds['original_receipt'] = ancestor(old,native,events)
        legacy += native.calls-before
        assert preds['table'] == preds['hia'] == answers
        assert preds['attn_broad'] == answers
        for key,values in preds.items():
            data = score.setdefault(key,{})
            for section in (group,'all'):
                classify(data.setdefault(section,[0]*4),answers,values)
        if group in ('long_index','large_stamp'):
            finals[group] = dict(target=answers[-3:],first=preds['attn_first'][-3:],
                                 broad=preds['attn_broad'][-3:],float32=preds['attn_float32'][-3:])
    assert native.calls-start == slots+legacy
    return dict(event_count=bound,episodes=counts,score=score,diagnostics=finals,
                hia_event_calls=slots,original_calls=legacy)


def intervention(bits):
    # One local duration edit in the recovered in-memory copy, no new F32 projection.
    changed = edit_duration(bits,2,0)
    restored = edit_duration(changed,2,horizon(2))
    assert np.array_equal(restored,bits)
    original,new,back = map(Reader,(bits,changed,restored))
    unaffected = changed_labels = total = 0
    for c in range(32):
        for g in range(2):
            for sign in (1,2):
                for m in (original,new,back):
                    m.reset()
                for event in [(c,g,sign,0),(c,g,3,0)]+[(c,g,0,1)]*16:
                    a,b,d = (m.step(*event) for m in (original,new,back))
                    assert a == d
                    if c != 2:
                        unaffected += 1
                        assert a == b
                    changed_labels += int(a != b)
                    total += 1
    assert changed_labels == 4*horizon(2)
    return dict(context=2,old=horizon(2),new=0,events=total,other_contexts=unaffected,
                changed_answers=changed_labels,
                layer_bit_flips=[OFFSET+int(i) for i in np.flatnonzero(bits!=changed)],
                reversed_bytes=bool(np.array_equal(restored,bits)))


def footprint(bits):
    r = Reader(bits)
    t = Table()
    a = Attention()
    sizes = lambda model,skip:sum(v.nbytes for k,v in vars(model).items()
                                if isinstance(v,np.ndarray) and k not in skip)
    return dict(raw_bits=BITS,packed_bytes=BITS//8,offset=OFFSET,reserved_after=71680-OFFSET-BITS,
                loaded_weight_arrays=sizes(r,('b','a')),state_bytes=r.a.nbytes+r.b.nbytes,
                direct_table_bytes=sizes(t,('state',)),direct_state_bytes=t.state.nbytes,
                attention_bytes=sizes(a,()),attention_kv_bytes_per_token=8*(11+2)*8)


def measure(bits,native):
    data = next(seq for label,seq in cases() if label=='random')
    answers = oracle(data)
    network = Attention()
    def history(reader):
        def infer():
            reader.reset()
            return [reader.step(*ev) for ev in data]
        return infer
    runners = {'hia':history(Reader(bits,native)),'numpy':history(Reader(bits)),
               'table':history(Table()),'attn_batch':lambda:network.run(data),
               'attn_kv':lambda:network.stream(data)}
    times = {k:[] for k in runners}
    for j in range(8):
        keys = list(runners)
        for name in keys[j%5:]+keys[:j%5]:
            start = perf_counter_ns()
            out = runners[name]()
            dt = perf_counter_ns()-start
            assert answers == out
            if j:
                times[name].append(dt)
    return dict(events=len(data),median_ns={k:int(np.median(v)) for k,v in times.items()},
                raw_ns=times)


def run(work,bench=False):
    with tempfile.TemporaryDirectory(dir=D) as tmp:
        os.environ['TMPDIR'] = tempfile.tempdir = tmp
        bits,old,native,identity = inputs(work,Path(tmp))
        if bench:
            return measure(bits,native)
        cert = certify(bits,native)
        result = models(bits,old,native)
        return dict(readback=PINS['binding/events.u8'],library=identity,
                    proof=cert,control=result,resources=footprint(bits),
                    edit=intervention(bits),deployed=False,native_calls=native.calls)


if __name__ == '__main__':
    print(json.dumps(run(Path(sys.argv[1]).resolve(),'--time' in sys.argv[2:]),indent=1,sort_keys=True))
