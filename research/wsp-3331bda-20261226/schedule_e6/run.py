"""Sealed path audit followed by two-law scoring and separate interleaved timing."""
from __future__ import annotations
from online import original, stream, compact, HERE, CTX, ACTOR, sha256, np
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
from fractions import Fraction as F
import json
import sys
import time

PINS = {
    'PROTOCOL.md':'2c47e34df0fa8b2716ff28ef3ad6125f384f191b130f74e1ecf9282b11369d9d',
    '../innovation_e6/confirm.py':'60170154145e5831378b191c9c04558db49b823634ab627b0fa26b3a39374d31',
    '../innovation_e6/edits.py':'a93bd83674023619045579efc9b3ad493badcb046b5ab3ccd4bd12be67a56978',
    '../innovation_e6/evaluate.py':'02d26b8eaf7c75c3a77e118a93790a8e541d9bba6dd6c756e5326d22ec75182a',
    '../innovation_e6/plans.py':'c3884f84fad78055c19e15d560ed6c456a5bba13012b53e3e7eab4e5b5a23dc0',
}
if not __debug__:
    raise RuntimeError('enable assertions')
assert all(sha256((HERE/k).read_bytes()).hexdigest() == v for k,v in PINS.items())
sys.path.insert(0,str(HERE.parent/'innovation_e6'))
import confirm as previous
import edits as e
import evaluate as ev

SEED, DRAW, ORDER = 53419987281,53419987282,53419987283
ARMS = ('e6','streaming','previous','adapter','compact')
TIMED = (*ARMS,'tree','compact_unmodified')
BLOCK = 16


def as_event(t,y):
    return dict(observation_tick=t,**({'failure':True} if y == e.FAIL else {'observation':y}))


def events(path):
    return tuple(as_event(i+1,y) for i,(_,y) in enumerate(path) if y != e.NONE)


def direct(p):
    s = CTX.initial(p)
    block = []
    while True:
        a = e.action(p,s,ACTOR.predict(p,s))
        block.append(a)
        if a in (0,4,5):
            yield tuple(block),None
            return
        due = CTX.due_request(p,s,a)
        reply = None
        if due is not None:
            reply = yield tuple(block),due
            block = []
        s = CTX.successor(p,s,a,reply)


def last_version(p):
    s = CTX.initial(p)
    while True:
        block = previous.next_block(p,s,'decoder',[],None)
        if block[0] in (0,4,5):
            yield block,None
            return
        due = s['tick']+len(block)
        reply = yield block,due
        for a in block[:-1]:
            s = CTX.successor(p,s,a)
        s = CTX.successor(p,s,block[-1],reply)


def full_tree(p):
    # Select a branch using only the replies delivered so far.
    plans, *_ = previous.stream_tree(p,'decoder')
    past = ()
    start = 0
    while True:
        obs = next(k for k in plans if k[:len(past)] == past)
        trace,a = plans[obs]
        if obs == past:
            yield (a,),None
            return
        due = obs[len(past)][0]
        reply = yield tuple(x for x,_ in trace[start:due]),due
        past += ((due,reply.get('observation',e.FAIL)),)
        start = due


GENERATORS = dict(e6=direct, streaming=original.stream, previous=last_version,
                  adapter=stream, compact=compact, tree=full_tree,
                  compact_unmodified=lambda p:compact(p,reschedule=False))


def consume(source,observations):
    blocks = []
    try:
        pair = next(source)
        for reply in observations:
            if pair[1] != reply['observation_tick']:
                raise ValueError('unexpected event time')
            blocks.append(pair)
            pair = source.send(reply)
        if pair[1] is not None:
            raise ValueError('missing event')
        blocks.append(pair)
        return tuple(blocks)
    finally:
        source.close()


def physical(p,blocks,observations):
    """Use real E6 legal masks, delivery boundaries, charges and successor fields."""
    s = CTX.initial(p)
    expense = F(0)
    count = 0
    trace = []
    for i,(block,due) in enumerate(blocks):
        assert block
        for j,a in enumerate(block):
            assert CTX.legal(p,s)[a]
            last = j+1 == len(block)
            assert CTX.due_request(p,s,a) == (due if last else None)
            event = observations[i] if last and due is not None else None
            if event is not None:
                assert event['observation_tick'] == due == s['tick']+1
            z = CTX.successor(p,s,a,event)
            assert z['charges'] >= s['charges'] and z['budget'] >= 0
            expense += F(z['charges']-s['charges'])
            trace.append(a)
            count += 1
            s = z
    assert s['terminal'] and s['submitted'] in (0,1) and count <= 7 and s['pending'] is None
    return tuple(trace),expense,s


def audit(p):
    counts = Counter(worlds=1)
    rows, seal = [], []
    tree, *_ = previous.stream_tree(p,'decoder')
    for path,_,a,_ in e.tree(p):
        replies = events(path)
        obs = tuple((r['observation_tick'],r.get('observation',e.FAIL)) for r in replies)
        cutoff = obs[-1][0] if obs else 0
        old_trace, old_a = tree[obs]
        assert old_a == a
        sequence = tuple(x for x,_ in path)+(a,)
        shortened = sequence[:cutoff]+(a,)
        changed = tuple(x for x,_ in old_trace)+(a,)
        counts['paths'] += 1
        counts['observations'] += len(obs)
        counts['failure_events'] += sum(y == e.FAIL for _,y in obs)
        counts['repair_steps'] += sequence.count(3)
        counts['early_paths'] += int(len(shortened) < len(sequence))
        counts['reordered_paths'] += int(changed != shortened)
        counts['joint_paths'] += int(len(shortened) < len(sequence) and changed != shortened)
        counts['raw_forwards_across_paths'] += len(sequence)
        blocks = {k:consume(GENERATORS[k](p),replies) for k in ARMS}
        assert blocks['adapter'] == blocks['compact'] == blocks['previous']
        assert blocks['adapter'] == consume(stream(p,verify=True),replies)
        assert blocks['compact'] == consume(compact(p,verify=True),replies)
        assert blocks['streaming'] == consume(compact(p,reschedule=False),replies)
        assert blocks['e6'] == consume(original.stream(p,early=False),replies)
        uncut = consume(stream(p,early=False),replies)
        assert uncut == consume(compact(p,early=False),replies)
        unc_seq,unc_fee,unc_state = physical(p,uncut,replies)
        assert unc_seq == changed[:-1]+sequence[cutoff:]
        physicals = [physical(p,blocks[k],replies) for k in ARMS]
        base, early, old, new, quick = physicals
        assert base[0] == sequence and early[0] == shortened and old[0] == changed
        assert new == old == quick
        assert new[1] <= early[1] <= base[1] and unc_fee <= base[1]
        assert new[2]['charges'] <= early[2]['charges'] <= base[2]['charges']
        assert unc_state['charges'] <= base[2]['charges']
        assert all(s['submitted'] == a-4 for _,_,s in physicals)
        assert previous.comparable(early[2]) == previous.comparable(new[2])
        assert previous.comparable(base[2]) == previous.comparable(unc_state)
        if changed != shortened:
            assert new[1] < early[1] and new[2]['charges'] < early[2]['charges']
        rows.append((path,tuple((actions[-1],len(actions),fee) for actions,fee,_ in physicals)))
        seal.append([path,blocks,uncut,[str(fee) for _,fee,_ in physicals]])
    assert counts['paths'] == len(tree)
    return p,rows,ev.digest([p,seal]),counts


def dense(i,p):
    return dict(p,read_delay=[2,1]*3,read_price=([.12,.01] if i%2 else [.01,.12])*3)


def panel(result):
    metrics = {}
    for law in ev.LAWS:
        values, ref = {}, {}
        for j,name in enumerate(ARMS):
            dists = [ev.distribution(r[law],j) for r in result]
            if name in ('e6','streaming'):
                ref[name] = dists
            for base in ref.values():
                assert all(all(ev.compare(x,y)) for x,y in zip(base,dists,strict=True))
            values[name] = ev.aggregate(dists)
        assert values['previous'] == values['adapter'] == values['compact']
        metrics[law] = {name:dict(absolute={k:float(v) for k,v in row.items()},
                                     vs_e6=ev.verdict(row,values['e6']),
                                     vs_streaming=ev.verdict(row,values['streaming']))
                        for name,row in values.items()}
    return metrics


def profile(records):
    """Count sigmoid entries as one per E6 forward, outside the CPU measurement."""
    codes = {ACTOR.sigmoid.__code__,e.BASE.sigmoid.__code__}
    totals = Counter()
    n = 0
    def count(frame,event,arg):
        nonlocal n
        if event == 'call' and frame.f_code in codes:
            n += 1
    trace = sys.getprofile()
    try:
        sys.setprofile(count)
        for p,obs in records:
            outputs = {}
            for mode in TIMED:
                n = 0
                outputs[mode] = consume(GENERATORS[mode](p),obs)
                totals[mode] += n
                if mode == 'e6':
                    assert n == sum(len(block) for block,_ in outputs[mode])
            assert outputs['adapter'] == outputs['compact'] == outputs['tree'] == outputs['previous']
            assert outputs['streaming'] == outputs['compact_unmodified']
    finally:
        sys.setprofile(trace)
    assert all(totals[k] == totals['e6'] for k in ('streaming','adapter','compact','compact_unmodified'))
    return totals


def bench(records,rounds):
    assert len(records)%BLOCK == 0
    forward = profile(records)
    def measure(k,batch):
        generator = GENERATORS[k]
        t0 = time.process_time_ns()
        for public,replies in batch:
            consume(generator(public),replies)
        return (time.process_time_ns()-t0)/len(batch)/1000
    for k in TIMED:
        measure(k,records[:32])
    rng = np.random.default_rng(ORDER)
    data = {k:np.empty((rounds,len(records)//BLOCK)) for k in TIMED}
    for i in range(rounds):
        rng.shuffle(records)
        for j in range(len(records)//BLOCK):
            sample = records[j*BLOCK:(j+1)*BLOCK]
            for k in rng.permutation(TIMED):
                data[k][i,j] = measure(k,sample)
    table = {}
    for k in TIMED:
        times = data[k].mean(axis=1)
        table[k] = dict(forwards=forward[k],forward_mean=forward[k]/len(records),round_us=times.tolist(),
                        median_cpu_us=float(np.median(times)),paired={})
        for other in ('streaming','previous','adapter','compact_unmodified'):
            delta = data[k]-data[other]
            table[k]['paired'][other] = dict(median_round_delta_us=float(np.median(delta.mean(axis=1))),
                                             faster_blocks=float(np.mean(delta < 0)))
    return dict(n=len(records),draw=DRAW,order=ORDER,rounds=rounds,block=BLOCK,methods=table)


def run(smoke=False):
    seed,n,m,rounds = (3178544,32,16,2) if smoke else (SEED,2048,512,7)
    worlds = e.worlds.sample(seed,n,'schedule')
    panels = {'iid':worlds,'stress':[ev.stress(p) for p in worlds[:m]],
              'dense':[dense(i,p) for i,p in enumerate(worlds[:m])]}
    known = {ev.signature(p) for s,k in ((ev.TRAIN,512),(ev.TEST,2048),(previous.SEED,2048))
             for p in e.worlds.sample(s,k,'seen')}
    assert not known.intersection(ev.signature(p) for p in worlds)
    sources = {**PINS,**{k:sha256((HERE/k).read_bytes()).hexdigest() for k in ('online.py','run.py')}}
    outputs,records = {},{}
    with ProcessPoolExecutor(3) as pool:
        for name,panel_data in panels.items():
            rec = list(pool.map(audit,panel_data,chunksize=8))
            counts = Counter()
            for row in rec:
                counts.update(row[-1])
            outputs[name] = dict(counts=dict(counts),actions=ev.digest([r[2] for r in rec]))
            records[name] = rec
    assert outputs['stress']['counts']['reordered_paths'] == 0
    seal = ev.digest([sources,outputs])
    print('Sealed',seal,file=sys.stderr,flush=True)
    timing = []
    with ProcessPoolExecutor(3,initializer=ev.load_law) as pool:
        for name,rec in records.items():
            scored = list(pool.map(ev.score,rec,chunksize=12))
            outputs[name]['metrics'] = panel(scored)
            if name == 'iid':
                for i,row in enumerate(scored):
                    rng = np.random.default_rng([DRAW,i])
                    cases = row['independent']
                    prob = np.array([float(r[1]) for r in cases])
                    chosen = int(rng.choice(len(cases),p=prob/prob.sum()))
                    timing.append((worlds[i],events(cases[chosen][3])))
    sampled = ev.digest([obs for _,obs in timing])
    return dict(sources=sources,smoke=smoke,seed=seed,seal=seal,
                archive=original.codec.pin(original.RAW),panels=outputs,
                sampled_trace=sampled,timing=bench(timing,rounds),deployed=False)


if __name__ == '__main__':
    assert sys.argv[1:] in ([],['--smoke'])
    print(json.dumps(run(bool(sys.argv[1:])),sort_keys=True,indent=2,allow_nan=False))
