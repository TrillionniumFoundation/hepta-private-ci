"""Cross-page feedback, finite-state migration and loss of time resolution on synthetic events."""
from collections import Counter
from dataclasses import replace
from fractions import Fraction
from itertools import product
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import numpy as np

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D))
if not __debug__:
    raise RuntimeError('tests require assertions')
from bridge import Kernel, Page, Owner, Engine, Timeline, NeedReplay, STATE, sha, audit_digest
from bridge import make_engine, run_all, scale
assert sha((D.parent/'joint_temporal/controls.py').read_bytes()) == (
    '7766e4ba25c66f07292d35b572993f409086950b094ad42e73bb16c41e877eab')
from controls import local, decode, horizon
from companion import compare

PAGES = [
    "27608d688245d88ba4d41f1c9142a93b99b011743e4d3023a49ca674aa87ca44",
    "894cd46ede82b505925fb95f2aaf05d26b56afa175e5734b1495ceaa8941a68a",
    "96a0381bbfe56394b1e89e8e428cca0e389d471764413abae0b7c9b3b8104f76",
    "e4fee954f9fff8602a441113bf43af53aee7bad3e22fdd31abb0f5214b4682e3",
    "d9fa7a3a61f397f929275920184108c0e30bc45de0a4ef2be7be1809a37607a0",
    "615a28d5a48378f74af038153b8b73467dc5b91d389a13a201f9e72d4b92c5e4",
    "e94882c318f57520f5e12343d11029647ba26f01f17fb7271bb6858357a678e5",
    "e98536f74f8e651ce371d146663a23ebe46f2954c6b5c6d822865c4688f2b29f",
    "476e9676372da3611c385f199a91b1254206101ab6131b44e18afb758b7620c3"
]
ACTUAL = '196a6a95bfc000c8a4b97036a5d5a296c3aca3d9a76fe67a18cf4245c67ed0af'


def reject(fn,*args,exc=ValueError,**kwargs):
    try:
        fn(*args,**kwargs)
    except exc:
        return
    raise AssertionError('unexpected acceptance')


def durations(raw):
    tail = np.packbits(np.frombuffer(raw,'u1'),bitorder='little').tobytes()[654:]
    choices = [3 << (18-j) for j in range(16)]
    return [choices.index(int.from_bytes(tail[i:i+3],'little')) for i in range(0,len(tail),3)]


def historical(kernel,work,bits):
    origin = Engine(kernel.events,bits)
    origin.run([(0,1,3,0),(0,1,2,0),(0,1,0,17)])
    images = []
    for i,key in enumerate(PAGES):
        raw = (work/'expiry'/f'robust{i}.u8').read_bytes()
        p = Page(kernel.policy,raw,5+i,key)
        remaining = sum(p.ask(c) is not None for c in range(32))
        images.append(remaining)
        if remaining:
            reject(kernel.bridge,p,origin,Fraction(1))
        else:
            updated,body = kernel.bridge(p,origin,Fraction(1))
            assert body==origin.state[40:]
            assert durations(updated)==[p.state(c)[1]%16 for c in range(32)]
    assert images == [32,32,32,32,32,32,28,2,0]
    return dict(remaining=images,terminal_image=sha(updated),state_unchanged=True)


def train(owner,limits,arm):
    # Only the independent synthetic station has the true limits. It sends one Boolean.
    rng = np.random.default_rng(420109)
    faults = np.random.default_rng(380201).integers(0,6,32)
    answers,errors = 0,0
    journal = []
    for j in range(8):
        pairs = {}
        for c in map(int,rng.permutation(32)):
            task,station = owner.bind(c)
            ticket = owner.ask(task)
            if ticket is not None:
                pairs[c] = task,station,ticket
        if not pairs:
            break
        responses = {}
        for c in map(int,rng.permutation(list(pairs))):
            _,source,ticket = pairs[c]
            flip = bool((arm=='one' and faults[c]==j) or (arm=='two' and j<2))
            reply = (limits[c] >= ticket.query.age) != flip
            responses[c] = owner.observe(source,ticket,reply)
            answers += 1
            errors += int(flip)
        for c in map(int,rng.permutation(list(pairs))):
            task,_,t = pairs[c]
            owner.receive(task,t,responses[c])
        current = owner.commit(owner.preview())
        journal.append([j+1,len(pairs),current.digest])
    page = owner.snapshot()
    assert all(page.ask(c) is None for c in range(32))
    return dict(queries=answers,errors=errors,history=journal,epoch=page.epoch)


def activate(app,owner,rate=Fraction(1),**kwargs):
    q = app.prepare(owner,rate,**kwargs)
    app.commit(q)
    return q


def project(s,lold,lnew):
    if s<3:
        return s
    band,age = divmod(s-3,lold+1)
    return 1 if age>lnew else 3+band*(lnew+1)+age


def table_state(events,limit):
    s = 0
    for _,_,role,dt in events:
        s = local(limit,s,role,dt)
    return s


def quotient_bound(limits):
    old = [horizon(c) for c in range(32)]
    states = [4*l+7 for l in old]
    sizes = [1+4*max(0,k-l) for k,l in zip(limits,old,strict=True)]
    maximal = [1+4*(15-l) for l in old]
    ceiling = lambda n:(n-1).bit_length()
    return dict(old_bits=ceiling(math.prod(states)**2),
                all_limits_bits=ceiling(67**64),
                side_information_for_this_update_bits=ceiling(math.prod(sizes)**2),
                side_information_for_all_limits_bits=ceiling(math.prod(maximal)**2))


def migrations(kernel,bits,owner,truth):
    changes = Counter()
    variants = {k:Counter() for k in ('HIA','replay','old_table','max_table','no_edit','reset')}
    for c in range(32):
        old,new = horizon(c),truth[c]
        direction = 'longer' if new>old else 'shorter' if new<old else 'same'
        changes[direction] += 1
        for g,r,t,early in product((0,1),(1,2),range(17),(False,True)):
            prefix = [(c,g,r,0)]+([(c,g,3,0)] if early else [])+[(c,g,0,t)]
            suffix = [(c,g,0 if early else 3,0)]
            app = Timeline(kernel,bits)
            app.run(prefix)
            start = app.snapshot()
            plan = activate(app,owner)
            assert plan.replayed == 0 and start[40:] == app.snapshot()[40:]
            after = int(app.run(suffix)[0,0])
            engine = make_engine(kernel,plan.bits)
            run_all(engine,prefix,plan.rate)
            assert engine.state == plan.state
            full = int(engine.run(suffix)[0,0])
            assert app.snapshot() == engine.state
            # Preserve all known live ages and keep dead states absorbing.
            def from_prior(limit):
                s = table_state(prefix,limit)
                s = project(s,limit,new)
                return decode(new,local(new,s,suffix[0][2],0))
            outcomes = dict(HIA=after,replay=full,old_table=from_prior(old),max_table=from_prior(15),
                            no_edit=decode(old,table_state(prefix+suffix,old)),
                            reset=decode(new,table_state(suffix,new)))
            expected = r-1 if t<=new else 2
            for name,y in outcomes.items():
                a = variants[name]
                a['n'] += 1
                a['wrong'] += int(y!=expected)
                a['false_active'] += int(y in (0,1) and y!=expected)
                a['missed_active'] += int(y not in (0,1) and expected in (0,1))
                a['after_late_ack'] += int(not early and y!=expected)
    assert variants['HIA']['wrong']==variants['replay']['wrong']==variants['max_table']['wrong']==0
    assert variants['old_table']['wrong']==8*sum(max(0,v-horizon(c)) for c,v in enumerate(truth))
    return dict(directions=changes,arms=variants,bound=quotient_bound(truth))


def changed_history(kernel,bits,owner):
    rng = np.random.default_rng(910077)
    answers = frozen_errors = restored = 0
    for _ in range(32):
        prefix = rng.integers(0,[32,2,5,2],(12,4)).tolist()
        suffix = rng.integers(0,[32,2,5,2],(20,4)).tolist()
        app = Timeline(kernel,bits)
        app.run(prefix)
        old_snapshot = app.snapshot()
        q = activate(app,owner)
        actual = app.run(suffix)
        replay = make_engine(kernel,q.bits)
        replay.run(prefix)
        assert np.array_equal(actual,replay.run(suffix)) and app.snapshot()==replay.state
        undo = activate(app,owner,undo=True)
        ref = Engine(kernel.events,bits)
        ref.run(prefix+suffix)
        assert app.snapshot()==ref.state and undo.bits==bits.tobytes()
        detached = Engine(kernel.events,bits)
        detached.state = old_snapshot
        queries = [(c,0,0,0) for c in range(32)]
        expected = ref.run(queries)
        assert np.array_equal(app.run(queries),expected)
        frozen_errors += int(np.sum(detached.run(queries)[:,0]!=expected[:,0]))
        answers += len(queries)
        restored += 1
    return dict(episodes=restored,after_undo=answers,wrong_current=0,wrong_frozen=frozen_errors)


def scale_tests(kernel,bits,owner,limits):
    c = limits.index(15)
    results = []
    for rate in [Fraction(2),Fraction(1),*(Fraction(1,k) for k in (2,4,16,64,71,72,128,512))]:
        counts = Counter()
        k = rate.denominator
        for t in sorted({*range(18),math.ceil(1075/k),math.ceil(1075/k)+1,1074,1075}):
            # Canonical stream ticks are exact multiples of the denominator.
            records = [(c,0,2,0),(c,0,3,0),(c,0,0,t*k)]
            app = Timeline(kernel,bits)
            app.run(records)
            start = app.snapshot()
            replay = False
            try:
                plan = activate(app,owner,rate)
            except NeedReplay:
                assert app.snapshot() == start
                replay = True
                plan = activate(app,owner,rate,evidence=(records,audit_digest(records)))
            assert replay == (rate<1 and t*k>=1075)
            reference = make_engine(kernel,plan.bits)
            assert app.snapshot() == run_all(reference,records,rate)
            answer = int(app.run([(c,0,0,0)])[0,0])
            assert answer == (1 if t*rate.numerator <= 15 else 2)
            counts['streams'] += 1
            counts['needed_replay'] += int(replay)
            if replay:
                guessed = math.ceil(1075/k)
                # Forced clamped-age interpretation, still evaluated by the real HIA reader.
                fields = list(STATE.unpack(app.snapshot()))
                j = 3+2*c
                fields[j] = (fields[j]&1023)|(guessed<<10)
                forced = make_engine(kernel,plan.bits)
                forced.state = STATE.pack(*fields)
                y = int(forced.run([(c,0,0,0)])[0,0])
                counts['forced_wrong'] += int(y!=answer)
        results.append(dict(rate=str(rate),counts=counts))
    return results


def loss(kernel,bits,owner,limits):
    c = limits.index(15)
    def history(m):
        age = 128*m
        return [(c,0,0,4096),(c,0,0,2048-age),(c,0,2,0),(c,0,3,0),
                (c,0,0,age-128),(c,0,0,128)]+[(c,0,0,0)]*32
    snapshots = set()
    summaries = set()
    outcomes = set()
    clues = {}
    rate = Fraction(1,128)
    for age in range(9,17):
        x = history(age)
        app = Timeline(kernel,bits)
        app.run(x)
        snapshots.add(app.snapshot())
        summaries.add((len(x),sum(v[3] for v in x),app._gcd,app._max))
        reject(app.prepare,owner,rate,exc=NeedReplay)
        q = activate(app,owner,rate,evidence=(x,audit_digest(x)))
        assert q.replayed==len(x)
        answers = tuple(int(v) for v in app.run([(c,0,0,0)]+[(c,0,0,128)]*7)[:,0])
        assert answers == tuple(1 if age+t<=15 else 2 for t in range(8))
        outcomes.add(answers)
        clues[age] = list(answers)
    assert len(snapshots)==len(summaries)==1 and len(outcomes)==8

    app = Timeline(kernel,bits)
    app.run(history(16))
    reject(app.prepare,owner,rate,evidence=(history(9),audit_digest(history(16))))
    # A caller that supplies both the wrong matching transcript and its own digest is indistinguishable.
    activate(app,owner,rate,evidence=(history(9),audit_digest(history(9))))
    wrong = int(app.run([(c,0,0,0)])[0,0])
    assert wrong==1
    return dict(context=c,old_state=sha(next(iter(snapshots))),common=next(iter(summaries)),
                suffix_labels=clues,minimum_extra_bits=3,false_log_observed=wrong,false_log_expected=2)


def stale_and_undo(kernel,bits,owner):
    app = Timeline(kernel,bits)
    old = app.snapshot()
    stale = app.prepare(owner)
    app.run([(0,0,1,2)])
    reject(app.commit,stale)
    p = app.prepare(owner)
    reject(app.commit,replace(p))
    app.commit(p)
    reject(app.commit,p)
    engine = make_engine(kernel,p.bits)
    engine.state = old
    reject(engine.run,[(0,0,0,0)])
    assert app.generation==1
    # One post-edit event would be erased by restoring the historical checkpoint.
    app.run([(1,1,2,0),(1,1,3,0)])
    activate(app,owner,undo=True)
    assert int(app.run([(1,0,0,0)])[0,0])==1
    reject(app.prepare,owner,undo=True)

    app = Timeline(kernel,bits)
    x = [(0,1,1,0),(0,1,3,0),(0,1,0,600)]
    app.run(x)
    before = app.snapshot()
    activate(app,owner,Fraction(2))
    reject(app.prepare,owner,undo=True,exc=NeedReplay)
    q = activate(app,owner,undo=True,evidence=(x,audit_digest(x)))
    assert app.snapshot()==before and q.replayed==3

    app = Timeline(kernel,bits)
    app.run([(0,0,0,1),(0,0,0,1)])
    reject(app.prepare,owner,Fraction(1,2))
    app.run([(0,0,0,1000000)])
    reject(app.prepare,owner,Fraction(2))
    return dict(stale_rejected=True,cross_page_rejected=True,post_edit_event_preserved=True,
                slow_undo_replayed=q.replayed,nonintegral_rejected=True,excess_dt_rejected=True)


def aliased_table(limits):
    c = next(c for c,d in enumerate(limits) if d>horizon(c))
    old,new = horizon(c),limits[c]
    # At the old deadline, a cancelled and a merely late ticket are both dead in the table.
    a = [(c,0,2,0),(c,0,3,0),(c,0,0,old+1)]
    b = [(c,0,2,0),(c,0,3,0),(c,0,4,old+1)]
    assert table_state(a,old)==table_state(b,old)==1
    assert decode(new,table_state(a,new))==1 and decode(new,table_state(b,new))==2
    return dict(context=c,old=old,new=new,before=[2,2],after=[1,2])


def score(kernel,owner,bits,truth):
    arr = Timeline(kernel,bits)
    plan = activate(arr,owner)
    predicted = durations(plan.bits)
    changed = np.flatnonzero(bits!=np.frombuffer(plan.bits,'u1'))
    assert len(changed) and int(changed.min())>=654*8
    errors = 0
    for c,r in product(range(32),(1,2)):
        engine = make_engine(kernel,plan.bits)
        rows = engine.run([(c,1,r,0),(c,1,3,0)]+[(c,1,0,1)]*16)[1:,0]
        errors += sum(int(value!=(r-1 if j<=truth[c] else 2)) for j,value in enumerate(rows))
    return dict(image=sha(plan.bits),wrong_limits=sum(a!=b for a,b in zip(predicted,truth,strict=True)),
                changed_bits=len(changed),events=32*2*17,wrong_events=errors)


def run(work):
    bits = np.fromfile(work/'binding/events.u8','u1')
    assert sha(bits.tobytes())==ACTUAL
    seed = (work/'expiry/robust0.u8').read_bytes()
    limits = np.random.default_rng(103183).permutation(np.tile(np.arange(16),2)).tolist()
    with tempfile.TemporaryDirectory(dir=D) as tmp:
        os.environ['TMPDIR'] = tempfile.tempdir = tmp
        root = Path(tmp)
        kernel = Kernel(work/'deps',root)
        result = dict(physical_temporal=ACTUAL,physical_policy=PAGES[0],
                      migration=kernel.identity,historical=historical(kernel,work,bits),deployed=False)
        table = {}
        for arm in ('honest','two','one'):
            with Owner(root/(arm+'.sqlite'),kernel.policy,seed=seed) as owner:
                reject(Timeline(kernel,bits).prepare,owner)
                data = train(owner,limits,arm)
                measured = score(kernel,owner,bits,limits)
                table[arm] = dict(**data,**measured)
                assert measured['wrong_limits'] == (32 if arm=='two' else 0)
                if arm=='one':
                    assert measured['image']==table['honest']['image']
                    result['transfer'] = migrations(kernel,bits,owner,limits)
                    result['undo'] = changed_history(kernel,bits,owner)
                    result['old_collision'] = aliased_table(limits)
                    result['clock'] = scale_tests(kernel,bits,owner,limits)
                    result['saturated_collision'] = loss(kernel,bits,owner,limits)
                    result['companion'] = compare(kernel,bits,owner,limits)
                    result['controls'] = stale_and_undo(kernel,bits,owner)
                    app = Timeline(kernel,bits)
                    proposal = app.prepare(owner)
                    owner.undo(owner.snapshot())
                    reject(app.commit,proposal)
                    assert app.generation==0
                    result['stale_page_rejected'] = True
        result['feedback'] = table
        return result


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]).resolve()),sort_keys=True,indent=1))
