"""Post-hoc diagnostics of support and nesting. Source, owner and task are audit metadata only."""
from collections import Counter,defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
from math import lcm
import csv
import json
from projections import D,encoder,project,need
from alias_oracle import RELATIONS,save

CHOSEN=('rich','hashed_q24','structural_full','structure_hash192','runtime_168')


def raw_membership(a,b):
    if a==b:return 0
    p,t,k,_=a
    p2,t2,k2,_=b
    if k==k2:return 1 if t==t2 else 2
    if p==p2:return 3 if t==t2 else 4
    return 5 if t==t2 else 6


def brute(rows,name,scope,expected):
    buckets=defaultdict(list)
    for i,r in enumerate(rows):buckets[r.domain,r.keys[name]].append((i,r.episode,r.target))
    total=[0]*7
    errors=[0]*7
    active=[set() for _ in range(7)]
    discord=[set() for _ in range(7)]
    for records in buckets.values():
        for (i,e,a),(j,f,b) in combinations(records,2):
            rel=raw_membership(e,f)
            total[rel]+=1
            active[rel].add(i)
            active[rel].add(j)
            if a!=b:
                errors[rel]+=1
                discord[rel].add(i)
                discord[rel].add(j)
    for i,k in enumerate(RELATIONS):
        check=expected[scope,name,k]
        need((total[i],errors[i],len(active[i]),len(discord[i]))==
             tuple(int(check[z]) for z in ('pairs','conflicting_pairs','rows_with_peer','rows_with_conflict')),
             'independent pair count')
    return dict(pairs=sum(total),discord=sum(errors),cross_teacher_pairs=sum(total[i] for i in (2,4,6)),
                cross_teacher_discord=sum(errors[i] for i in (2,4,6)))


def oracle(rows,name,scope,reference):
    # Build an independent scale via direct per-profile per-episode fractions.
    index=defaultdict(lambda:defaultdict(Counter))
    for r in rows:
        p,t,k,z=r.episode
        index[p][t][k,z]+=1
    w={}
    for p,te in index.items():
        for t,eps in te.items():
            for (k,z),n in eps.items():w[p,t,k,z]=Fraction(1,len(index)*len(te)*len(eps)*n)
    den=lcm(*(f.denominator for f in set(w.values())))
    units={k:int(f*den) for k,f in w.items()}
    need(sum(units[r.episode] for r in rows)==den,'profile units')
    scores=[]
    for level in ('projected','teacher','profile','task','episode'):
        micro=defaultdict(Counter)
        balanced=defaultdict(Counter)
        for r in rows:
            p,t,k,z=r.episode
            hint={'projected':(), 'teacher':(t,), 'profile':(t,p), 'task':(t,p,k),
                  'episode':(t,p,k,z)}[level]
            state=(r.domain,r.keys[name],hint)
            micro[state][r.target]+=1
            balanced[state][r.target]+=units[r.episode]
        correct=sum(max(v.values()) for v in micro.values())
        mass=sum(max(v.values()) for v in balanced.values())
        if level in ('projected','teacher'):
            prefix='hidden' if level=='projected' else 'source'
            item=reference[scope,name]
            need(correct==int(item[prefix+'_max_correct']) and len(micro)==int(item[prefix+'_keys']),
                 'independent micro optimum')
            need(Fraction(mass,den)==Fraction(int(item[prefix+'_max_mass']),int(item['mass_denominator'])),
                 'independent balanced optimum')
        step=correct-scores[-1]['correct'] if scores else 0
        delta=mass-scores[-1]['balanced_numerator'] if scores else 0
        need(step>=0 and delta>=0,'refinement loss')
        scores.append(dict(scope=scope,projection=name,through=level,rows=len(rows),keys=len(micro),
                           correct=correct,errors=len(rows)-correct,extra_correct=step,
                           balanced_numerator=mass,balanced_denominator=den,extra_mass=delta,
                           balanced=round(mass/den,10)))
    return scores


def decompose(table):
    out=[]
    for (scope,name),record in table.items():
        rich=table[scope,'rich']
        n=int(record['rows'])
        den=int(record['mass_denominator'])
        need(n==int(rich['rows']) and den==int(rich['mass_denominator']),'cohorts')
        r=dict(scope=scope,projection=name,rows=n,mass_denominator=den)
        for target,w in [('correct',n),('mass',den)]:
            full=w-int(rich['source_max_'+target])
            alias=int(rich['source_max_'+target])-int(record['source_max_'+target])
            extra=int(record['source_max_'+target])-int(record['hidden_max_'+target])
            need(min(full,alias,extra)>=0,'decomposition')
            need(full+alias+extra==w-int(record['hidden_max_'+target]),'total')
            r['within_rich_source_'+target]=full
            r['loss_from_coarsening_with_source_'+target]=alias
            r['loss_hiding_source_after_coarsening_'+target]=extra
        out.append(r)
    return out


if __name__=='__main__':
    evidence=json.loads((D/'ALIAS.json').read_bytes())
    for path,pin in evidence['files'].items():need(sha256((D/path).read_bytes()).hexdigest()==pin,'report')
    scores={(v['scope'],v['projection']):v for v in csv.DictReader((D/'CEILINGS.csv').open())
            if v['domain']=='joint'}
    support={(v['scope'],v['projection'],v['relation']):v for v in csv.DictReader((D/'SUPPORT.csv').open())
             if v['domain']=='joint'}
    rows,audit=project(encoder())
    need(audit==evidence['audit'],'archive changed')
    checks={}
    diagnostic=[]
    for scope in ('archive','test'):
        data=rows if scope=='archive' else [r for r in rows if r.scope==scope]
        checks[scope]={}
        for name in CHOSEN:
            checks[scope][name]=brute(data,name,scope,support)
            diagnostic.extend(oracle(data,name,scope,scores))
    files={'REFINEMENTS.csv':save('REFINEMENTS.csv',diagnostic),
           'DECOMPOSITION.csv':save('DECOMPOSITION.csv',decompose(scores))}
    print(json.dumps(dict(files=files,checked_pairs=checks,
                          use='post-hoc support diagnostics, no metadata supplied to learner'),
                     sort_keys=True,indent=2))
