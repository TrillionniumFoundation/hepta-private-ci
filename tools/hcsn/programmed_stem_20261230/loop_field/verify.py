"""Independent replay controls. No comparison result is passed into the network."""
from collections import Counter
from pathlib import Path
from time import perf_counter
import json
import sys
if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from loop_field import Network, Interval
from loop_field.weights import COUNT, LIMIT, HIT_MAX, BOUND
from loop_field.network import pack, tags
from loop_field.bridge import candidates, as_spans
from clock_spans.sensor import decode, greedy
from clock_spans.evaluate import read, readout, check_lock, counts, report, require, PINS

VARIANTS = ('loop','flat','local','last_tie')
ARMS = (*VARIANTS, 'cold', 'greedy', 'dp')


def objective(hits, ids):
    return sum(hits[i].right - hits[i].left + hits[i].weight - 9 for i in ids)


def feasible(length, hits, ids):
    prev = 0
    for i in ids:
        if not (0 <= i < len(hits) and prev <= hits[i].left < hits[i].right <= length):
            return False
        prev = hits[i].right
    return True


def reference_state(length, hits):
    """Host-only verifier using tuple comparison, called after all neural passes."""
    stop = [[] for _ in range(length+1)]
    for j,h in enumerate(hits,1):
        stop[h.right].append((j,h))
    best = [(0,0)]
    left, label = [0], [0]
    for end in range(1,length+1):
        best.append(best[-1])
        left.append(end-1)
        label.append(0)
        for i,h in stop[end]:
            s,c = best[h.left]
            q = (s+end-h.left+h.weight-9,c-1)
            if q > best[end]:
                best[end],left[end],label[end] = q,h.left,i
    return ([1+s*COUNT+c for s,c in best],left,label)


def check_registers(network, length, hits, state):
    for name, expected in zip(('score','left','ident'), reference_state(length,hits)):
        stored = state[network.block.index[name]]
        require(stored[:length+1].tolist() == expected, 'register mismatch ' + name)
        require(not stored[length+1:].any(), 'write out of address space')
    require(state[network.block.index['cursor']][0] == 0, 'bad final cursor')


def host(length,hits,solver):
    ids = {id(h):i for i,h in enumerate(hits)}
    require(len(ids) == len(hits), 'verification identities need distinct objects')
    return tuple(ids[id(h)] for h in solver(length,hits))


def run_batch(rows, nets, *, stress=False, elapsed=None):
    """Only raw public edges and lengths enter pack()."""
    lengths, controls = pack(rows)
    answers = {}
    final = None
    for name in (*VARIANTS,'cold'):
        model = nets['loop' if name == 'cold' else name]
        start = perf_counter()
        out,state,_ = model.block.run(lengths,controls,recurrent=name!='cold')
        answers[name] = tags(out)
        if elapsed is not None:
            elapsed[name] += perf_counter()-start
        if name == 'loop':
            final = state
            for i,(length,hits) in enumerate(rows):
                require(not out[:length+len(hits),i].any(), 'tag in forward phase')
                require(not out[2*length+len(hits):,i].any(), 'tag in padded reverse phase')
    for name,method in [('dp',decode),('greedy',greedy)]:
        start = perf_counter()
        answers[name] = [host(n,h,method) for n,h in rows]
        if elapsed is not None:
            elapsed[name] += perf_counter()-start
    for i,(n,hits) in enumerate(rows):
        check_registers(nets['loop'],n,hits,final[:,i])
        require(answers['loop'][i] == answers['dp'][i], 'wrong optimum or tie')
        require(all(feasible(n,hits,answers[a][i]) for a in ARMS), 'infeasible prediction')
        require(answers['cold'][i] == (), 'unexpected memory-free pulse')
        if stress:
            require(answers['loop'][i] == brute(n,hits), 'wrong brute force tie')
    return [{a:answers[a][i] for a in ARMS} for i in range(len(rows))]


def describe(nets):
    records = {}
    for name,net in nets.items():
        detail = net.block.info()
        detail['changed_entries'] = sum((a-b).nnz for a,b in zip(
            net.block.matrices,nets['loop'].block.matrices))
        records[name] = detail
    return records


def development(nets, folder, elapsed):
    check_lock()
    out = {}
    for language in ('en-US','zh-CN'):
        corpus = []
        for l,t,text,g,_ in read(folder):
            if l == language:
                n,h,pos = candidates(t,text)
                corpus.append((n,h,pos,text,g))
        corpus.sort(key=lambda z:2*z[0]+len(z[1]))
        stat = {a:Counter() for a in ARMS}
        opt = {a:Counter() for a in ARMS}
        totals = Counter()
        for offset in range(0,len(corpus),16):
            batch = corpus[offset:offset+16]
            answers = run_batch([(n,h) for n,h,*_ in batch], nets, elapsed=elapsed)
            width = max(2*n+len(h) for n,h,*_ in batch)
            for (n,h,pos,text,g), choices in zip(batch,answers):
                totals.update(rows=1,characters=n,edges=len(h),steps=2*n+len(h),
                              padded_steps=width,prefixes_checked=n+1,nonempty=int(bool(h)),
                              multi=int(len(h)>=2),overlap=int(any(
                                  a.left<b.right and b.left<a.right for j,a in enumerate(h) for b in h[j+1:])))
                ref = choices['dp']
                value = objective(h,ref)
                for name, chosen in choices.items():
                    pred = readout(as_spans(text,pos,[h[j] for j in chosen]),text)
                    stat[name].update(counts(g,pred))
                    score = objective(h,chosen)
                    opt[name].update(utility=score,regret=value-score,changed=int(ref != chosen),
                                     suboptimal=int(score<value),ties_changed=int(ref != chosen and score==value))
        out[language] = dict(totals=totals,
                            exact_spans={a:report(s) for a,s in stat.items()},objective=opt)
    return out


def brute(n,hits):
    """Independent full enumeration. Empty beats edge, earlier ID wins at tied right."""
    best = None
    for mask in range(1 << len(hits)):
        ids = tuple(sorted((i for i in range(len(hits)) if (mask >> i)&1),
                           key=lambda i: hits[i].right))
        if not feasible(n,hits,ids):
            continue
        tie = [0]*n
        for i in ids:
            tie[n-hits[i].right] = -(i+1)
        rank = (objective(hits,ids), -len(ids), tuple(tie))
        if best is None or rank > best[0]:
            best = rank,ids
    return best[1]


def small(nets):
    I = Interval
    cases = {
        'zero': (0, []),
        'sparse_gaps':(7, [I(1,3,14),I(5,6,13)]),
        'skip_preferred': (2, [I(0,1,11),I(0,2,10)]),
        'first_id_preferred': (2, [I(1,2,11),I(0,2,10)]),
        'first_id_reversed': (2, [I(0,2,10),I(1,2,11)]),
        'fewer_edges': (2, [I(1,2,10),I(0,1,10),I(0,2,11)]),
        'duplicate_edges': (3, [I(0,2,13),I(0,2,13)]),
        'chain_changes_future': (5, [I(1,4,16),I(0,2,14),I(2,3,10),I(3,5,16)]),
    }
    answers = run_batch(list(cases.values()),nets,stress=True)
    examples = {name:dict(length=n,hits=[vars(x) for x in h],zero_based_ids=a)
                for (name,(n,h)),a in zip(cases.items(),answers)}
    invalid = [(-1,[]), (LIMIT+1,[]), (2,[I(2,2,16)]), (2,[I(-1,2,16)]),
               (2,[I(1,3,11)]), (2,[I(1,2,17)]), (1,[I(0,1,9)]), (1,[I(0,1,10.)]),
               (1,[I(0,True,13)]), (True,[])]
    for n,h in invalid:
        try:
            nets['loop'].ids(n,h)
        except ValueError:
            continue
        raise ValueError('invalid input accepted')
    return dict(examples=examples,invalid_inputs_rejected=len(invalid))


def exhaustive(nets):
    total = Counter()
    changed = Counter()
    for scheme in range(3):
        universe = [Interval(i,j,10+((3*i+j)*scheme)%7)
                    for i in range(4) for j in range(i+1,5)]
        if scheme == 1:
            universe.reverse()
        for offset in range(0,1024,16):
            rows = [(4,[h for i,h in enumerate(universe) if (mask >> i)&1])
                    for mask in range(offset,offset+16)]
            for (n,h),answers in zip(rows,run_batch(rows,nets,stress=True)):
                total.update(examples=1,subsets_enumerated=1 << len(h),prefixes_checked=n+1)
                changed.update({a:int(ids!=answers['dp']) for a,ids in answers.items()})
    return dict(totals=total,changed_from_brute=changed)


def scaling(nets):
    out = {}
    rows = []
    for n in (8,16,64,256,1024):
        hits = [Interval(0,n,10)] + [Interval(i,i+1,16) for i in reversed(range(n))]
        rows.append(('cover_'+str(n),n,hits))
    for n in (16,32,64):
        hits = [Interval(i,j,10+(i*5+j*11)%7) for j in range(n,0,-1) for i in range(j)]
        rows.append(('dense_'+str(n),n,hits))
    for label,n,h in rows:
        answers = run_batch([(n,h)],nets)[0]
        out[label] = dict(length=n,edges=len(h),steps=2*n+len(h),arms={
            name:dict(count=len(ids), utility=objective(h,ids), exact=ids==answers['dp'])
            for name,ids in answers.items()})
        if label.startswith('cover'):
            require(objective(h,answers['loop']) == 8*n, 'bad cover optimum')
            require(objective(h,answers['greedy']) == n+1, 'bad greedy witness')
    return out


def run(folder):
    nets = {a:Network(a) for a in VARIANTS}
    info = describe(nets)
    budget = info['loop']['nnz']*BOUND**2
    require(budget < 2**63, 'int64 bound')
    elapsed = Counter()
    output = dict(schema='hepta.loop-field.verify.v1', capacity=LIMIT, hit_capacity=HIT_MAX,
                  max_register=BOUND, conservative_absolute_sum_bound=budget,
                  pins_uncompressed=PINS, materialized=info, controls=small(nets))
    output['development'] = development(nets,folder,elapsed)
    output['scaled'] = scaling(nets)
    output['finite'] = exhaustive(nets)
    return output,elapsed


if __name__ == '__main__':
    data,times = run(Path(sys.argv[1]) if len(sys.argv)>1 else Path('/tmp'))
    print(json.dumps(data,indent=1,sort_keys=True,allow_nan=False))
    print(json.dumps(dict(seconds=times),indent=1,sort_keys=True),file=sys.stderr)
