"""Second computation from dot products and labels. No call to solve.py."""
from itertools import combinations
from functools import lru_cache
from math import comb
import json
import sys
from pathlib import Path
import numpy as np

from problem import HERE,load,require,digest


def bitarray(test):
    return int.from_bytes(np.packbits(test,bitorder='little').tobytes(),'little')


def classify(g,y,keys):
    owner = np.array(keys)
    s = np.stack([g[:,owner[y[owner]==d]].max(1) for d in range(10)],1)
    correct = s[np.arange(len(g)),y]
    rival = np.where(np.arange(10)[None,:]==y[:,None],-(1<<60),s).max(1)
    return correct>rival,correct,rival,s


def check_path(g,x,y,base,path,strict):
    old = classify(g,y,base)[0]
    keys = list(base)
    for step in path['steps']:
        if strict:
            require(not old[step['group']].any(),'late own key')
        keys.extend(step['group'])
        new,_,_,s = classify(g,y,keys)
        require(not (old&~new).any(),'dropped')
        require(np.flatnonzero(new&~old).tolist()==step['gained'],'gain')
        require(digest(s)==step['score'] and int(new.sum())==step['total'],'trace')
        old = new
    require(digest(x[keys])==path['keys'] and digest(y[keys])==path['labels'],'archive')
    require(np.flatnonzero(~old).tolist()==path['missing'],'misses')
    return len(path['steps'])


def count(g,y,root,pool):
    # Count every positive no-loss subset up to three. Any success must contain
    # at least one row with a strict improvement over the old class scores.
    held,best,other,_ = classify(g,y,root)
    bad = np.flatnonzero(~held)
    match = y[bad,None]==y[pool]
    useful = (match&(g[bad][:,pool]>other[bad,None])).any(0)
    order = np.r_[pool[useful],pool[~useful]]
    m = len(order)
    good = int(useful.sum())
    matrix = g[:,order]
    foreign = y[:,None]!=y[order]
    # bad_pair[j] stores the set of possible last keys rescuing each threat j creates.
    damage = held[:,None]&foreign&(matrix>=best[:,None])
    dependencies = [[] for _ in order]
    for i,j in zip(*np.nonzero(damage)):
        deps = bitarray((~foreign[i])&(matrix[i]>matrix[i,j]))
        dependencies[j].append(deps)
    edges = [(1<<j,d) for j,row in enumerate(dependencies) for d in row]
    all_mask = (1<<m)-1
    ans = [[0]*len(bad) for _ in range(4)]

    @lru_cache(None)
    def acceptable(i,projected,foe):
        if projected>foe:
            return all_mask^bitarray(foreign[i]&(matrix[i]>=projected))
        return bitarray((~foreign[i])&(matrix[i]>foe))

    def finish(prefix):
        selected = sum(1<<i for i in prefix)
        # A lexicographic order starting with useful keys avoids double counting.
        last = all_mask^((1<<(prefix[-1]+1))-1)
        viable = True
        for j in prefix:
            for allowed in dependencies[j]:
                if not selected&allowed:
                    viable = False
                    last &= allowed
        if last:
            veto = 0
            for bit,recover in edges:
                if not selected&recover:
                    veto |= bit
            last &= ~veto
        if not viable and not last:
            return
        scalar = 0
        bins = [last]+[0]*len(bad)
        for p,i in enumerate(bad):
            actual,rival = best[i],other[i]
            for j in prefix:
                if foreign[i,j]:
                    rival = max(rival,matrix[i,j])
                else:
                    actual = max(actual,matrix[i,j])
            scalar += int(actual>rival)
            if last:
                winners = acceptable(i,actual,rival)
                for b in range(p,-1,-1):
                    change = bins[b]&winners
                    bins[b] ^= change
                    bins[b+1] |= change
        k = len(prefix)
        if viable and scalar:
            ans[k][scalar-1] += 1
        for i,mask in enumerate(bins[1:]):
            ans[k+1][i] += mask.bit_count()

    for i in range(good):
        finish((i,))
        for j in range(i+1,m):
            finish((i,j))
    return dict(pool=m,initial_seed_keys=good,threats=len(edges),
                all_subsets=[comb(m,k) for k in (1,2,3)],positive_by_gain=ans[1:])


def lower_bounds(g,y,base,doc):
    fixed,own,against,_ = classify(g,y,base)
    all_ids = np.arange(len(g))
    orig = all_ids[~fixed]
    full = np.setdiff1d(all_ids,base)
    eliminated = set()
    for drop,threat in doc['restricted']['elimination']['blocked_by_round'][0]:
        require(drop in orig and fixed[threat] and y[drop]!=y[threat],'threat')
        required = g[threat,drop]
        require(required>=own[threat] and
                not np.any((y[orig]==y[threat])&(g[threat,orig]>required)),'forbidden')
        eliminated.add(drop)
    strict = np.array([i for i in orig if i not in eliminated])
    missed = [int(i) for i in orig if not
              np.any((y[strict]==y[i])&(g[i,strict]>against[i]))]
    require(missed==doc['restricted']['optimum']['missing'],'unattainable')
    for mode,allow in (('restricted',strict),('expanded',full)):
        p = doc[mode]['packing']
        witnesses = p['indices']
        mask = (y[witnesses,None]==y[allow])&(g[witnesses][:,allow]>against[witnesses,None])
        require((~fixed[witnesses]).all() and mask.sum(0).max()==1
                and mask.sum(1).min()>0,'disjoint')
    # Exhaust the two-class-4 + one-class-9 allocation forced at total budget twelve.
    class4 = full[y[full]==4]
    class9 = full[y[full]==9]
    points4 = np.flatnonzero((y==4)&~fixed)
    valid_pairs = 0
    triples = 0
    for i,j in combinations(class4,2):
        if not np.all(np.maximum(g[points4,i],g[points4,j])>against[points4]):
            continue
        valid_pairs += 1
        points9 = np.flatnonzero(y==9)
        bad = np.maximum(against[points9],np.maximum(g[points9,i],g[points9,j]))
        usable = np.maximum(own[points9,None],g[points9][:,class9])>bad[:,None]
        triples += int(np.sum(usable.all(0)))
    require(valid_pairs==1 and triples==0,'12-key witness')
    return dict(full_class4_pairs=comb(len(class4),2),pairs_meeting_all4=valid_pairs,
                full_class9_options=len(class9),triples_passing=triples,
                original_unsupported=missed)


def main(root):
    full,ids,traces = load(root)
    x,y = full['optical']
    rows = np.arange(len(y))
    require(((x*x).sum(1)<=(2**24+10)**2).all(),'norm')
    # Exact in binary64 by the sum of absolute products bound in the report.
    g = (x.astype('f8')@x.astype('f8').T).astype('i8')
    require(np.array_equal(g,x@x.T),'Gram')
    parent = np.array(ids['optical']['gain']).T.ravel().tolist()
    frozen = parent+traces['guarded']['optical']['add']
    report = json.loads((HERE/'RESULTS.json').read_bytes())
    d = report['parent']
    end = report['stopped']['expanded']
    total = sum(check_path(g,x,y,start,path,strict) for start,path,strict in (
        (parent,d['restricted']['optimum'],True),(parent,d['expanded']['optimum'],False),
        (parent,d['expanded']['greedy'],False),(frozen,end['positive_singles'],False),
        (frozen,end['positive_pairs'],False),(frozen,end['neutral_allowed'],False)))
    old = classify(g,y,frozen)[0]
    pool = rows[~old]
    attempts = 0
    for k in range(1,len(pool)+1):
        for subset in combinations(pool,k):
            after = classify(g,y,frozen+list(subset))[0]
            require(np.any(old&~after),'safe strict subset')
            attempts += 1
    expanded = count(g,y,frozen,np.setdiff1d(rows,frozen))
    for k,expect in enumerate((2,3,5)):
        require(max(i+1 for i,c in enumerate(expanded['positive_by_gain'][k]) if c)==expect,
                'maximum positive gain')
    return dict(gram_pairs=int(g.size),lower_bound=lower_bounds(g,y,parent,d),
                strict_subsets_with_loss=attempts,expanded=expanded,
                path_steps_compared=total,external_actions=0)


if __name__=='__main__':
    print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,indent=1))
