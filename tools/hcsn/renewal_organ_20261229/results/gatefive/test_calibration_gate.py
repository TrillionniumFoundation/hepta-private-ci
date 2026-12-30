"""Synthetic independent verifier. No corpus, model, labels or network inputs."""
from itertools import combinations
from random import Random
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from math import prod, comb
import json
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from calibration_gate import (Cell, Certificate, F, Row, Price, certify, compressed, masses, lower_tail,
                              unseen_upper, review, advance, choose, need)


def exact_small():
    cases = assignments = tails = levels = 0
    worst_fraction = F(0)
    for N in range(1,9):
        for n in range(N+1):
            subsets = tuple(combinations(range(N),n))
            m = N-n
            for t in range(N+1):
                for g in (F(1), F(3,2), F(3)):
                    cases += 1
                    # A bounded but heterogeneous selection design, and the
                    # extremal design with the largest possible lower tail.
                    mix, hard = Counter(), Counter()
                    for a in subsets:
                        assignments += 1
                        k = sum(i < t for i in a)
                        mix[k] += prod(g if (i*3+t)%5 < 2 else 1 for i in a)
                        hard[k] += g**(n-k)
                    d1,d2 = F(sum(mix.values())),F(sum(hard.values()))
                    lo,v = masses(n,m,t,g)
                    for k in range(n+1):
                        tails += 1
                        w = sum(hard[j] for j in hard if j <= k)/d2
                        z = sum(mix[j] for j in mix if j <= k)/d1
                        need(z <= w == lower_tail(n,m,t,k,g), 'tail ordering')
                        need(w == F(sum(v[:max(0,k-lo+1)]),sum(v)), 'mass recurrence')
                    for a in (F(1,80), F(1,20), F(1,3)):
                        levels += 1
                        errs = [k for k in hard if t-k > unseen_upper(n,m,k,a,g)]
                        for law,total in ((mix,d1),(hard,d2)):
                            fail = sum(law[k] for k in errs)/total
                            need(fail <= a, 'undercoverage')
                            worst_fraction = max(worst_fraction, fail/a)
    return dict(cases=cases, calibration_subsets=assignments,
                tail_checks=tails, design_level_pairs=2*levels,
                greatest_failure_to_budget=str(worst_fraction))


def replay_small():
    # Exhaustively compare the ledger to every allocation of hidden errors,
    # with arbitrary repeated accesses and inactive keys.
    cases = worlds = 0
    for m in range(1,9):
        options = tuple((str(i), 1, 0) for i in range(m))
        for r in range(m+1):
            pool = Certificate(tuple((k,0) for k,_,_ in options), options,
                               (Cell(0,0,m,r),), 0, m, F(1,80), 1)
            for mask in range(1, 1 << m):
                visits = {str(i): 1+((7*i+mask)%11) for i in range(m) if mask >> i & 1}
                value = review(pool, visits)
                maxima = []
                for errors in combinations(range(m),r):
                    worlds += 1
                    maxima.append(sum(visits.get(str(i),0) for i in errors))
                need(value.bad_exposures == max(maxima), 'exposure maximum')
                cases += 1
    return dict(schedules=cases, error_placements=worlds)


def impossible():
    n,m,t,K = 598,900,6,64
    a = F(1,20)
    p = lower_tail(n,m,t,0)
    q = lower_tail(n,m,t,0,2)
    u = unseen_upper(n,m,0,a,1)
    adjusted = unseen_upper(n,m,0,a/K,1)
    need(p <= a < q and u < t <= adjusted, 'selection witness')
    bad = 1-(1-p)**K
    need(bad > F(94,100), 'missed repeated testing witness')
    thresholds = {}
    for gamma in (1,2,4):
        k = n//(79*gamma)
        need(unseen_upper(n,k,0,F(1,80),gamma) == 0, 'safe limit')
        need(unseen_upper(n,k+1,0,F(1,80),gamma) > 0, 'unsafe limit')
        thresholds[str(gamma)] = dict(largest_zero=k,
                  unseen900=unseen_upper(n,m,0,F(1,80),gamma))
    return dict(calibration=n,pool=m,errors_per_model=t,models=K,
                single_uniform=str(p),single_odds_two=str(q),
                unadjusted_upper=u,adjusted_upper=adjusted,
                family_failure_floor_ppm=int(bad*10**6), zero_error_limits=thresholds)


def synthetic():
    # The graph always allows both the old and proposed classes. The audio
    # and HIA votes are identical whenever a cell can be edited. All mistakes
    # on these eligible rows are regressions, making the utility bound tight.
    rows, hidden = [], {}
    for j,(size,errors) in enumerate(((520,2),(400,14),(300,32),(200,74),(78,0))):
        for i in range(size):
            k = f'synthetic-{len(rows):04}'
            p = (i*29+3*j)%49
            old = (p+1)%49
            graph = (1<<p)|(1<<old)
            if j >= 2:
                graph |= 1<<((p+2)%49)
            gap = 1 if j%2 else 8
            row = Row(k,old,p,p if j < 4 else old,graph,gap,gap+1)
            need(row.cell() == (j if j < 4 else None), 'wrong gate')
            rows.append(row)
            hidden[k] = old if i < errors else p
    return tuple(rows), hidden


def policy_keys(cert):
    out = {}
    for name in ('all_agree', 'multiply_views', 'empirical'):
        def ok(j):
            c = cert.cells[j]
            if name == 'all_agree':
                return True
            if not c.n:
                return False
            return F(c.x,c.n)**(2 if name == 'multiply_views' else 1) <= F(1,20)
        out[name] = tuple(k for k,_,j in cert.choices if ok(j))
    return out


def trial(rows, hidden, seed, detailed=False):
    labels = {r.key:hidden[r.key] for r in Random(seed).sample(rows,598)}
    cert = certify(rows, labels, gamma=1)
    skew = certify(rows, labels, gamma=2)
    work = policy_keys(cert)
    for tag,obj in [('uniform',cert), ('odds_two',skew)]:
        state = choose(obj)
        work[tag] = tuple(dict(state.schedule)) if state else ()
    # Only this point sees any outcomes outside the calibration sample.
    choices = {k:(v,j) for k,v,j in cert.choices}
    errors = Counter(j for k,(v,j) in choices.items() if hidden[k] != v)
    measured = {}
    for name,keys in work.items():
        e = sum(choices[k][0] != hidden[k] for k in keys)
        used = {choices[k][1] for k in keys}
        wrong = sum(20*errors[j] > cert.cells[j].m for j in used)
        measured[name] = dict(writes=len(keys), errors=e,
                              global_over=int(20*e > len(keys)),
                              any_cell_over=int(wrong > 0))
    uncovered = any(errors[j] > c.upper for j,c in enumerate(cert.cells))
    if not detailed:
        return measured, uncovered
    info = dict(seed=seed,calibration=cert.n,pool=cert.m,per_test=str(cert.per_test),
                cells=[dict(asdict(c), upper_g2=skew.cells[j].upper, actual=errors[j])
                       for j,c in enumerate(cert.cells)], measured=measured)
    for tag,obj in [('uniform',cert),('odds_two',skew)]:
        answer = choose(obj)
        info[tag] = asdict(answer.receipt) if answer else None
    return info, cert, labels


def lifecycle(rows, labels, cert):
    first = choose(cert)
    need(first and first.receipt.bad_keys > 0, 'need nontrivial first write')
    root = dict(cert.before)
    active = dict(first.schedule)
    k = next(iter(active))
    old = first.responses()
    second = advance(cert, active, previous=first)
    need(second and second.previous == first and second.responses() == old, 'replay')
    need(second.previous.responses() == old and dict(cert.before) == root, 'undo')
    need(all(old[x] == root[x] for x in labels), 'calibration drift')
    wrong_schedule = dict(active)
    wrong_schedule[k] = 1000
    rejected = review(cert, wrong_schedule)
    need(not rejected.ok and advance(cert,{k:1},previous=first) is None, 'concentration')
    need(choose(certify(rows, labels)) is None, 'missing design must reject')
    stops = [k]
    frozen = certify(rows, labels, gamma=1, protected=stops)
    need(k not in {x for x,_,_ in frozen.choices}, 'anchor overwritten')
    invalid = [lambda: certify(rows+(rows[0],),labels,gamma=1),
               lambda: certify(rows,dict(labels,unexpected=0),gamma=1),
               lambda: certify(rows,labels,gamma=F(9,10)),
               lambda: certify(rows,labels,arms=0),
               lambda: advance(cert,{k:0}),
               lambda: advance(cert,{k:1},price=Price(risk=F(1,10)),previous=first),
               lambda: advance(cert,{next(iter(labels)):1}),
               lambda: advance(frozen,active,previous=first),
               lambda: Row('id',0,False,1,1,1,1),
               lambda: Price(risk=1)]
    for invalid_input in invalid:
        try:
            invalid_input()
        except ValueError:
            continue
        raise ValueError('invalid accepted')
    replay = second.responses()
    return dict(old_action_drift=sum(old[x]!=root[x] for x in root if x not in active),
                replay_drift=sum(replay[x]!=old[x] for x in labels),
                second_total=asdict(second.receipt),
                concentrated=asdict(rejected),fail_closed=len(invalid),
                rollback_exact=True,no_design_writes=0)


def adaptive_counterexample():
    # Miscalibration when the parent can detect a record it was trained on.
    # Synthetic reference is parity. No unlabelled reference is supplied.
    rows, labels = [], {}
    for i in range(1498):
        k = str(i)
        if i < 598:
            labels[k] = i%2
            old = 1-labels[k]
        else:
            old = i%2
        rows.append(Row(k,old,0,0,3,8,8))
    unsafe = certify(rows, labels, gamma=1, adaptive_parent=False)
    safe = certify(rows, labels, gamma=1)
    bad, good = choose(unsafe), choose(safe)
    need(bad and not good, 'adaptive parent selection')
    writes = dict(bad.schedule)
    errors = sum(int(k)%2 for k in writes)
    need(errors == len(writes) == 450, 'wrong selective split')
    # This witness is common, not one unlikely split. For a uniform sample,
    # let h count odd-numbered rows in calibration. Parent-based early
    # selection leaves 598-h sampled correct rows and 749-h unlabelled errors.
    failed = 0
    for h in range(599):
        n,m = 598-h,749-h
        r = m//20+1
        if 80*comb(m,r) <= comb(n+m,r):
            failed += comb(749,h)*comb(749,n)
    lower = F(failed, comb(1498,598))
    need(lower > F(999999,10**6), 'rare assignment')
    return dict(early_failure_floor_ppm=int(lower*10**6),
                invalid_early_parent_cell=asdict(unsafe.cells[0]),
                valid_late_parent_cell=asdict(safe.cells[0]), early_writes=len(writes),
                early_errors=errors, late_writes=0)


def decoder(rows, support):
    need(len(support) == 1 and all(r.before == -1 for r in rows), 'excess input')
    key, y = support[0]
    shift = (y-next(r.audio for r in rows if r.key == key))%49
    for r in rows:
        yield Row(r.key,-1,(r.audio+shift)%49,(r.hia+shift)%49,
                  r.graph_mask,r.audio_gap,r.hia_gap)


def compression_test():
    rows, answer = [], {}
    for i in range(1498):
        k = str(i)
        p = (37*i)%49
        before = (p+1)%49
        answer[k] = before if i%117 == 0 else p
        raw = (p+3)%49
        rows.append(Row(k,before,raw,raw,(1<<p)|(1<<before),6,8))
    labels = {r.key:answer[r.key] for r in Random(82031).sample(rows,598)}
    # Choice is deliberately made using *all* calibration labels.
    rows_by_id = {r.key:r for r in rows}
    offsets = {k:(y-rows_by_id[k].audio)%49 for k,y in labels.items()}
    hist = Counter(offsets.values())
    source = min(offsets,key=lambda k:(-hist[offsets[k]],k))
    c = compressed(rows,labels,[source],decoder,size=1,gamma=1)
    need(c.per_test == F(1,80*598) and c.cells[0].n == 597, 'support cost')
    answer_state = choose(c)
    need(answer_state is not None, 'synthetic transfer rejected')
    outputs = answer_state.responses()
    total = sum(answer[k]!=outputs[k] for k in dict(answer_state.schedule))
    zero = {r:unseen_upper(598-r,900,0,F(1,80*comb(598,r)),1)
            for r in (0,1,2,4,8,16,32,64,128,256,598)}
    return dict(support=1,per_test=str(c.per_test),cell=asdict(c.cells[0]),
                total_wrong=total,receipt=asdict(answer_state.receipt),
                zero_error_upper=zero)


def compressed_enumeration():
    # Enumerate a precommitted family with adaptive support choices. Count
    # failure whenever any support subset violates its upper bound.
    cases = allocations = 0
    worst = F(0)
    for N in range(3,9):
        for n in range(1,N):
            for r in range(0,min(2,n)+1):
                for g in (F(1),F(2)):
                    cases += 1
                    rows = list(range(N))
                    subsets = tuple(combinations(rows,n))
                    a = F(1,4)
                    local = a/comb(n,r)
                    thresholds = [unseen_upper(n-r,N-n,x,local,g) for x in range(n-r+1)]
                    fail = total = F(0)
                    for cal in subsets:
                        allocations += 1
                        w = g**sum(i%2 for i in cal)
                        total += w
                        for support in combinations(cal,r):
                            errors = [i for i in rows if (i*5+sum(support)*3+N)%7<3]
                            x = sum(i in errors and i not in support for i in cal)
                            m = sum(i not in cal for i in errors)
                            if m > thresholds[x]:
                                fail += w
                                break
                    need(fail <= a*total, 'adaptive support correction')
                    worst = max(worst,fail/(a*total))
    return dict(cases=cases,assignments=allocations,max_fraction=str(worst))

def main():
    rows, hidden = synthetic()
    first, cert, labels = trial(rows,hidden,71000,True)
    summary = dict(synthetic_only=True, small=exact_small(), costs=replay_small(),
                   counterexamples=impossible(), first=first,
                   retention=lifecycle(rows,labels,cert),
                   adaptive_parent=adaptive_counterexample(),
                   compressed=compression_test(),compression_small=compressed_enumeration())
    repeats = {}
    miss = 0
    for seed in range(71001,71129):
        result, failure = trial(rows,hidden,seed)
        miss += failure
        for method,metrics in result.items():
            repeats.setdefault(method,Counter()).update(metrics)
    summary['more_splits'] = dict(first_seed=71001,last_seed=71128,splits=128,
        fixed_population=True,total_target_exposures=900*128,
        any_uniform_count_bound_failure=miss, totals=repeats)
    print(json.dumps(summary,default=str,sort_keys=True,indent=2))


if __name__ == '__main__':
    main()
