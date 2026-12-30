"""Aggregate-only training replay and residual-slot diagnostics."""
from collections import Counter, defaultdict
from itertools import product
from math import factorial, prod
from pathlib import Path
import json, sys
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_history_witness import build, require, unique, STAGES, PINS, PLAIN, ALIGNED


def possibilities(xs):
    return factorial(len(xs))//prod(factorial(c) for c in Counter(xs).values())


def moves(xs):
    return {xs[:i]+(xs[i+1],xs[i])+xs[i+2:] for i in range(len(xs)-1) if xs[i]!=xs[i+1]}


def pairwise(xs):
    return tuple(sorted(xs))


def selected(signature,heads,previous):
    return signature if signature and signature[0] in heads else previous


def invoke(ad,model,vocabulary,active,form,heads,previous):
    codes={p:i+1 for i,p in enumerate(vocabulary)}
    proxy=SimpleNamespace(model=model,paths=[None]+vocabulary,
        get=lambda k:codes.get(active.get(k),0))
    return ad.Edits.select(proxy,form,heads,previous,3)


def signature(ad,model,active,form):
    if form in model.exact:return None
    for k in ad.keys(form):
        if k[0]==2 and not any(x in 'ADWGYLTRV' for x in k[1]):continue
        if active.get(k):return active[k]
    return None


def audit(folder,train,pairs):
    w,cohort,model,hist,snap=build(folder,train,pairs,True)
    import film_adapt as ad
    from film_roles import SYN
    vocabulary=sorted(set(model.exact.values()))
    heads=frozenset(p[0] for p in vocabulary)
    final=snap[-1]
    stages=[];prev=0
    for i,t in enumerate(STAGES):
        stages.append(dict(rows=t,support=sum(prev<j<=t for j in w.support_rows),
            contrary=sum(prev<j<=t for j in w.contrary_rows),
            currently_active=w.key in snap[i],total_active=len(snap[i])))
        prev=t
    # Verify all codebook head and role filters against actual selector.
    cases=Counter(t for _,t,_ in cohort)
    rolekeys={ad.keys(t)[2] for t in cases}
    raw={ad.keys(t)[0] for t in cases}
    yes={ad.keys(t)[0] for _,t,q in cohort if q==w.path}
    no=raw-yes
    require(len(raw)==2 and len(yes)==1 and len(rolekeys)==1,'raw atom count')
    require(all(final.get(ad.keys(t)[0])==q for _,t,q in cohort),'unanimity')
    require(len(cohort)==116 and len(w.support_rows)==109 and len(w.contrary_rows)==7,'counts')
    require(not any(ad.keys(t)[1]==w.key for t in model.exact),'source exact')
    baseforms={ad.keys(t)[0] for t in model.exact}
    # Restore by deleting all and only the opposing rows. This updates all three levels.
    changed=defaultdict(Counter)
    for j,t,q in cohort:
        if q!=w.path:
            for k in ad.keys(t):changed[k][q]+=1
    deleted={k:unique(c-changed.get(k,Counter())) for k,c in hist.items()}
    deleted={k:p for k,p in deleted.items() if p}
    insert=final|{w.key:w.path}
    require(set(final)-set(deleted)==no and set(deleted)-set(final)=={w.key} and
        all(deleted[k]==insert[k] for k in deleted),'unavoidable loss')
    require(all(k in final and k not in deleted for k in no),'removed all contrary raw')
    counts=Counter();checks=0
    for t,weight in cases.items():
        base=signature(ad,model,final,t)
        layer=signature(ad,model,insert,t)
        withdraw=signature(ad,model,deleted,t)
        require(base==layer and withdraw==w.path,'priority')
        require(w.candidate(t) is None,'blocked training raw')
        for event,val in (
            ('existing_raw_overrides_recovered_key',base!=w.path),
            ('change_by_normal_priority_insert',base!=layer),
            ('change_by_forced_precedence',base!=w.path),
            ('change_by_deleting_contrary',base!=withdraw),
            ('change_by_protected_residual',w.candidate(t)!=None),
            ('exact_source',t in model.exact)):
            counts[event+'_target_strings']+=int(val)
            counts[event+'_rows']+=weight*int(val)
        alternatives={p[0] for p in (base,w.path,withdraw,layer) if p}
        bits=sorted(alternatives)
        sets={frozenset(bits[k] for k in range(len(bits)) if mask>>k&1)
              for mask in range(1<<len(bits))}|{heads}
        for allowed,prior in product(sets,[None]+vocabulary):
            original=invoke(ad,model,vocabulary,final,t,allowed,prior)
            require(w.gate(t,allowed,original)==original,'observed residual')
            for data,op in [(final,base),(insert,layer),(deleted,withdraw)]:
                require(invoke(ad,model,vocabulary,data,t,allowed,prior)==
                        selected(op,allowed,prior),'selector truth table')
                checks+=1
    # Count abstract token keys, not textual spellings. The regex emits
    # only lowercase/ASCII digits or the single placeholder.
    import re
    def token(x):
        return bool(re.fullmatch(r'[a-z0-9]+|\[\]',x))
    def preimages(z):
        return sorted({x for x,f in SYN.items() if f==z and token(x)}|
                      ({z} if token(z) and z not in SYN else set()))
    fibers=[preimages(z) for z in w.key[1]]
    require(prod(map(len,fibers))==2,'finite preimage')
    variants={(0,x) for x in product(*fibers)}
    require(variants==raw,'preimage exhausted')
    rr=next(iter(yes))[1];other=next(iter(no))[1]
    require(pairwise(rr)!=pairwise(other),'raw bag distinguishes')
    two=moves(rr)
    radius2=two|{z for xs in two for z in moves(xs)}
    radius2.discard(rr)
    def coverage(candidates):
        covered={(0,x) for x in candidates}&w.protected
        return dict(reachable=len(candidates),protected=len(covered),
            unseen_after_block=len(candidates)-len(covered),
            active_conflicting=sum(k in final and final[k]!=w.path for k in covered))
    rawbucket={k for k in w.protected if pairwise(k[1])==pairwise(rr)}
    rawperm=possibilities(rr)
    synbucket={k for k in w.protected if pairwise(ad.keys(' '.join(k[1]))[1][1])==pairwise(w.key[1])}
    synperm=possibilities(w.key[1])*prod(map(len,fibers))
    def bagstat(bucket,card):
        return dict(raw_tuples=card,protected=len(bucket),unseen_after_block=card-len(bucket),
            known_active_agree=sum(final.get(k)==w.path for k in bucket),
            known_active_oppose=sum(k in final and final[k]!=w.path for k in bucket))
    # All training raw keys map deterministically to one ancestor at each level.
    global_counts=Counter();allchanges=Counter();raw_type=set();changes=set()
    for k in w.raw_seen:
        ks=ad.keys(' '.join(k[1]))
        require(ks[0]==k,'raw type normalization')
        seen_routes={final[z] for z in ks if z in final}
        global_counts['active_raw']+=int(k in final)
        global_counts['several_active_levels']+=int(sum(z in final for z in ks)>1)
        global_counts['active_levels_disagree']+=int(len(seen_routes)>1)
        raw_type.add(k)
        require(w.candidate(' '.join(k[1])) is None,'strict residual protection')
    for t,p in model.exact.items():
        ks=ad.keys(t)
        global_counts['source_exact_with_disagreeing_active_weight']+=int(
            any(k in final and final[k]!=p for k in ks))
        require(w.candidate(t) is None,'source protection')
    # A second independent pass evaluates all rows, not only active routes.
    label_substitutions=Counter()
    for line in Path(pairs).open('rb'):
        a,t=json.loads(line);q=model.exact[a]
        ks=ad.keys(t)
        known={final[z] for z in ks if z in final}
        require(known<={q},'nested training condition')
        if t in model.exact and model.exact[t]!=q:
            global_counts['source_exact_rows_opposing_projected_teacher']+=1
            changes.add(t)
        if t in model.exact:global_counts['target_rows_also_source_exact']+=1
        if ks[1]==w.key:
            label_substitutions['opposition_count']+=int(final[ks[0]]!=w.path)
        if known:global_counts['rows_with_active_key']+=1
        if ks[0] in rawbucket:
            global_counts['original_bag_training_rows']+=1
            global_counts['original_bag_opposing_rows']+=int(q!=w.path)
        if ks[0] in synbucket:
            global_counts['normalized_bag_training_rows']+=1
            global_counts['normalized_bag_opposing_rows']+=int(q!=w.path)
    require(label_substitutions['opposition_count']==len(w.contrary_rows),'complete opposition')
    global_counts.update(dict(raw_types=len(raw_type),protected_types=len(w.protected),
            source_templates=len(model.exact),source_exact_target_conflict_types=len(changes),
            rows=STAGES[-1],keys=len(hist),source_exact_raw_types=len(baseforms)))
    return dict(scope='training projections only; no graph, answers, tests or held-out queries',
         pins={**PINS,'vanilla_train_templates.txt':PLAIN,'template_pairs.jsonl':ALIGNED},
         stages=stages,cohort=dict(rows=len(cohort),raw_types=len(raw),
             strings=len(cases),source_routes=len(hist[w.key]),support=len(w.support_rows),
             contrary=len(w.contrary_rows),cross_checks=checks,**counts),
         global_projection=dict(global_counts),
         interventions=dict(delete_rows=len(w.contrary_rows),lost_raw_weights=len(no),
            recovered_weights=len(set(deleted)-set(final)),raw_tuples_at_same_order=len(raw),
            strict_residual_unseen_raw_tuples=len(variants-w.protected),
            single_adjacent_swap=coverage(two),one_or_two_adjacent_swaps=coverage(radius2),
            original_bag=bagstat(rawbucket,rawperm),
            normalized_bag=bagstat(synbucket,synperm)))

if __name__=='__main__':
    print(json.dumps(audit(*sys.argv[1:]),sort_keys=True,indent=2))
