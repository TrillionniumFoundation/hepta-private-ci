"""Generate dual-Horn protection clauses and verifiable covering lower bounds."""
from itertools import combinations
import json
from pathlib import Path
import sys
import numpy as np
from problem import (Problem,REVISION,PINS,load,require,ix,digest,
                     STRICT10,WIDE13,END5,singles,materialize)


def support(p,s,pool,rows):
    # A newly correct row must end above its original best competing class.
    return {i:set(j for j in pool if p.y[i]==p.y[j] and p.gram[i,j]>s[i].max())
            for i in rows}


def obligations(p,s,pool):
    # Every damaging foreign key creates a positive repair obligation.
    held = p.kept(s)
    out = {}
    a = np.array(pool,dtype=int)
    best = s.max(1)
    rows,cols = np.nonzero((p.gram[:,a]>=best[:,None])&(p.y[:,None]!=p.y[a])&held[:,None])
    for i,pos in zip(map(int,rows),map(int,cols),strict=True):
        j = pool[pos]
        rescue = {pool[t] for t in ix((p.y[a]==p.ref[i])&(p.gram[i,a]>p.gram[i,j]))}
        out.setdefault(j,[]).append((i,rescue))
    return out


def eliminate(p,s,pool):
    # Greatest no-loss subset. Frozen base scores cannot rescue a threatening key.
    conditions = obligations(p,s,pool)
    left = set(pool)
    removed = []
    while True:
        blocked = {j:min(i for i,d in terms if not (d&left)) for j,terms in conditions.items()
                   if j in left and any(not (d&left) for i,d in terms)}
        if not blocked:
            break
        removed.append([[j,blocked[j]] for j in sorted(blocked)])
        left -= set(blocked)
    updated = p.append(s,sorted(left))
    require(not np.any(p.kept(s)&~p.kept(updated)),'greatest set safety')
    needs = support(p,s,left,ix(~p.kept(s)))
    impossible = [i for i,w in needs.items() if not w]
    return left,dict(size=len(pool),protected=int(p.kept(s).sum()),retained=len(left),
                  clauses=sum(map(len,conditions.values())),blocked_by_round=removed,
                  unreachable=impossible,misses_with_all_survivors=ix(~p.kept(updated)))


def packing(need,indices):
    seen = set()
    for q in indices:
        options = need[q]
        require(options and not options&seen,'packing')
        seen.update(options)
    return dict(indices=indices,options=[len(need[i]) for i in indices],bound=len(indices))


def from_parent(p):
    s = p.initial
    missing = ix(~p.kept(s))
    left,strict = eliminate(p,s,missing)
    require(len(missing)==62 and len(left)==51,'initial size')
    require(strict['unreachable']==strict['misses_with_all_survivors']==ix(~p.kept(p.current)),
            'initial impossibility')
    lower = packing(support(p,s,left,missing),[217,231,367,383,813,593,689,692,733,574])
    strict_path = p.paths(p.base,singles(STRICT10),own=True)
    require(strict_path['count']==lower['bound'] and strict_path['missing']==strict['unreachable'],
            'restricted optimum')

    pool = sorted(set(range(p.n))-set(p.base))
    needs = support(p,s,pool,missing)
    wide = packing(needs,[217,231,382,383,422,516,642,563,723,692,575,1064])
    target4 = [i for i in missing if p.ref[i]==4]
    target9 = [i for i in missing if p.ref[i]==9]
    require(len(target4)==7 and target9==[1064],'labels')
    choices = sorted(set.union(*(needs[i] for i in target4)))
    covers = [list(pair) for pair in combinations(choices,2)
              if all(set(pair)&needs[i] for i in target4)]
    require(covers==[[379,382]],'two class 4 keys')
    weakened = p.append(s,covers[0])
    threatened = ix(p.kept(s)&~p.kept(weakened))
    require(threatened==[1074,1078] and all(p.ref[i]==9 for i in threatened),'class 9 hazards')
    viable9 = [j for j in pool if p.y[j]==9 and
               all(p.gram[i,j]>weakened[i].max() for i in threatened+target9)]
    require(not viable9,'12-key contradiction')
    wide_path = p.paths(p.base,singles(WIDE13))
    require(wide_path['count']==wide['bound']+1 and not wide_path['missing'],'unrestricted optimum')
    x,y = materialize(p)
    require(digest(x)==wide_path['keys'] and digest(y)==wide_path['labels'],'Q24 digest')
    return dict(restricted=dict(elimination=strict,packing=lower,optimum=strict_path),
                expanded=dict(packing=wide,class4_pairs=covers,class4_useful=len(choices),
                              threatened=threatened,class9_alone=sorted(needs[1064]),
                              class9_joint=viable9,optimum=wide_path,
                              optical_q24_shape=list(x.shape),optical_q24_bytes=x.nbytes,
                              greedy=p.greedy(False)))


def stopped(p):
    s = p.current
    missing = ix(~p.kept(s))
    pool = sorted(set(range(p.n))-set(p.frozen))
    left,strict = eliminate(p,s,missing)
    require(not left,'no feasible original batch')
    needs = support(p,s,pool,missing)
    conditions = obligations(p,s,pool)
    firsts = sorted(set.union(*needs.values()))
    threats = {j:[i for i,_ in conditions.get(j,[])] for j in firsts}
    certificate = {}
    for i in (420,422):
        conflicts = {}
        for j in sorted(needs[i]):
            rows = [q for q in threats[j] if p.ref[q]==8]
            require(rows,'escape from class 8')
            conflicts[j] = rows[0]
        certificate[i] = conflicts
    require(8 not in p.ref[missing],'neutral helper needed')
    pack = packing(needs,[378,420,516,1064])
    require(pack['bound']==4,'fifth key needed')
    # Class capacities 2,3,1,1. More than one class-5 gain needs class-8 support.
    require(sorted(np.bincount(p.ref[missing])[np.bincount(p.ref[missing])>0])==[1,1,2,3],
            'gains by label')
    rows = [[],[376],[430,970],[376,430,970],[376,430,970,504],END5]
    attainable = []
    for path,expected in zip(rows,[0,2,3,5,6,7],strict=True):
        record = p.paths(p.frozen,[path] if path else [])
        require(len(missing)-len(record['missing'])==expected,'budget')
        attainable.append([path,expected])
    positive = p.paths(p.frozen,singles([376,418,504,1060]))
    require(positive['missing']==[420,422],'single endpoint')
    paired = p.paths(p.frozen,[[430,970],[376],[504],[1060]])
    zero = p.paths(p.frozen,singles([970,430,376,504,1060]),positive=False)
    require(not paired['missing'] and not zero['missing'],'pair path')
    require(not zero['steps'][0]['gained'],'neutral first')
    require(len(firsts)==25 and len(conditions)==322,'expanded counts')
    rescue = sorted(set.intersection(*(d for i,d in conditions[430])))
    require(rescue==[776,970,980],'joint cover')
    joint = [j for j in rescue if not np.any(p.kept(s)&~p.kept(p.append(s,[430,j])))]
    require(joint==[970,980],'mutual preservation')
    return dict(strict=strict,expanded=dict(size=len(pool),damaging_keys=len(conditions),
        obligations=sum(map(len,conditions.values())),support={i:sorted(w) for i,w in needs.items()},
        individually_safe_useful=sorted(set(firsts)-set(conditions)),block_by_8=certificate,
        packing=pack,one_round=attainable,positive_singles=positive,positive_pairs=paired,
        neutral_allowed=zero,key430_threats=threats[430],key430_rescue=rescue,
        key430_safe_partners=joint))


def run(archive):
    full,ids,report = load(archive)
    out = {}
    for mode in ('pen','optical','voice'):
        trace = report['guarded'][mode]
        m = Problem(full[mode],ids[mode],trace)
        original = m.greedy(True)
        require(trace['add']==report['net'][mode]['add'],'original additions')
        out[mode] = dict(n=m.n,first=int(m.kept(m.initial).sum()),after=trace['last'],
                         appends=original['appended'],missing=original['missing'],
                         original_replayed=True)
        if mode=='optical':
            optical = dict(parent=from_parent(m),stopped=stopped(m))
    return dict(schema='hepta.rehearsal-path.v1',authority='DENY_ALL',external_actions=0,
                observations_read=0,revision=REVISION,sources=PINS,original=out,**optical)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True))
