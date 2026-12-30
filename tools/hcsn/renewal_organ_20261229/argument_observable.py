"""Retrospective SGD observability bounds. Only aggregate counts leave memory.
Run from the directory containing the pinned sgd_tree.json and argument_score.py.
Python 3.10+, standard library, no model, device, or service invocation.
"""
import argparse
from collections import Counter
from hashlib import sha1,sha256
from itertools import product
import json
from pathlib import Path
import argument_score as a

SCORER_SHA='74539cf4cc6c77e3ba0760a1a6fb39ebb752fa6efaa792bf2f8c59084d754c8b'
VIEWS=('current','users','dialogue')
# Per field, never require distinct offsets across fields.
TESTS=('literal','casefold','raw_bag','folded_bag','digit_bag','digit_types')
POPS=('all','nonempty')
PHASES=('first','later')
need=a.need


def _views(records):
    """Exact ordered tuples, no delimiter joins. Alternation fixes speaker roles."""
    for record in records:
        turns=record['turns']
        users=[]
        history=[]
        for ti,turn in enumerate(turns):
            text=turn['utterance']
            need(type(text) is str and turn['speaker']==('USER' if ti%2==0 else 'SYSTEM'),'turn')
            history.append(text)
            if ti%2==0:
                users.append(text)
                yield ('first' if ti==0 else 'later'), ((text,), tuple(users), tuple(history))


def _evidence(obs, args):
    """Per field necessary conditions, independent character reuse across fields."""
    folded=tuple(s.casefold() for s in obs)
    raw_counts=Counter(''.join(obs))
    folded_counts=Counter(''.join(folded))
    result=[]
    for _,v in args:
        vf=v.casefold()
        digits=Counter(c for c in vf if '0'<=c<='9')
        literal=any(v in s for s in obs)
        casefold=any(vf in s for s in folded)
        raw_bag=Counter(v)<=raw_counts
        folded_bag=Counter(vf)<=folded_counts
        digit_bag=digits<=folded_counts
        digit_types=digits.keys()<=folded_counts.keys()
        need(literal<=casefold<=folded_bag<=digit_bag<=digit_types and
             literal<=raw_bag<=folded_bag,'field implication')
        result.append((literal,casefold,raw_bag,folded_bag,digit_bag,digit_types))
    return tuple(result)


def _empty():
    return {v:{} for v in VIEWS}


def _add(groups,obs,gold):
    # A key with None stores one or more turns outside the strict target scope.
    for view,o in zip(VIEWS,obs,strict=True):
        d=groups[view]
        if o not in d:
            d[o]=None if gold is None else [False,Counter({gold:1})]
        elif gold is not None:
            if d[o] is None:
                d[o]=[True,Counter()]
            d[o][1][gold]+=1
        elif d[o] is not None:
            d[o][0]=True


def _population():
    return dict(calls=0,patterns=0,conflict_patterns=0,conflict_calls=0,
                unrestricted=0,unavoidable_errors=0,
                also_outside_calls=0,no_outside_emission_ceiling=0,
                feasible={k:0 for k in TESTS},deterministic={k:0 for k in TESTS})


def _update(stat, votes, flags, outside, nonempty):
    keep=[y for y in votes if not nonempty or y[1]]
    if not keep:
        return
    n=sum(votes[y] for y in keep)
    best=max(votes[y] for y in keep)
    stat['calls']+=n
    stat['patterns']+=1
    stat['conflict_patterns']+=int(len(keep)>1)
    stat['conflict_calls']+=n if len(keep)>1 else 0
    stat['unrestricted']+=best
    stat['unavoidable_errors']+=n-best
    stat['also_outside_calls']+=n if outside else 0
    stat['no_outside_emission_ceiling']+=0 if outside else best
    for i,name in enumerate(TESTS):
        allowed=[votes[y] for y in keep if flags[y][i]]
        stat['feasible'][name]+=sum(allowed)
        stat['deterministic'][name]+=max(allowed,default=0)


def _entry():
    return {k:0 for k in ('calls','nonempty','fields','numeric_fields','numeric_calls',
                          'literal_nonempty','casefold_nonempty','digit_bag_deficit_calls')}


def _field_counts():
    return {key:0 for key in ('values','literal','casefold','folded_bag','with_digits',
                              'digit_bag_deficit','digit_types_deficit','only_literal_failure')}


def _summarize(groups,include_fields):
    result={pop:_population() for pop in POPS}
    fields=dict(total=0,with_ascii_digits=0,feasible={k:0 for k in TESTS})
    by_api={}
    result['fields']=fields
    result['api']=by_api
    for obs,bucket in groups.items():
        if bucket is None:
            continue
        outside,votes=bucket
        flags={}
        for y,n in votes.items():
            api,args=y
            row=_evidence(obs,args)
            v=tuple(all(f[i] for f in row) for i in range(len(TESTS)))
            flags[y]=v
            for i,name in enumerate(TESTS):
                fields['feasible'][name]+=n*sum(f[i] for f in row)
            numbers=sum(any('0'<=c<='9' for c in value) for _,value in args)
            fields['total']+=n*len(args)
            fields['with_ascii_digits']+=n*numbers
            entry=by_api.setdefault('.'.join(api),_entry())
            if include_fields:
                per_field=entry.setdefault('by_field',{})
                failed=sum(not f[0] for f in row)
                for (k,x),f in zip(args,row,strict=True):
                    fc=per_field.setdefault(k,_field_counts())
                    fc['values']+=n
                    fc['literal']+=n*f[0]
                    fc['casefold']+=n*f[1]
                    fc['folded_bag']+=n*f[3]
                    fc['with_digits']+=n*any('0'<=c<='9' for c in x)
                    fc['digit_bag_deficit']+=n*(not f[4])
                    fc['digit_types_deficit']+=n*(not f[5])
                    fc['only_literal_failure']+=n*(failed==1 and not f[0])
            entry['calls']+=n
            entry['nonempty']+=n*bool(args)
            entry['fields']+=n*len(args)
            entry['numeric_fields']+=n*numbers
            entry['numeric_calls']+=n*(numbers>0)
            entry['literal_nonempty']+=n*(bool(args) and v[0])
            entry['casefold_nonempty']+=n*(bool(args) and v[1])
            entry['digit_bag_deficit_calls']+=n*(not v[4])
        for pop in POPS:
            _update(result[pop],votes,flags,outside,pop=='nonempty')
    for pop in POPS:
        stat=result[pop]
        need(stat['calls']==stat['unrestricted']+stat['unavoidable_errors'] and
             stat['no_outside_emission_ceiling']<=stat['unrestricted'],'votes')
        for k in TESTS:
            need(stat['deterministic'][k]<=min(stat['feasible'][k],stat['unrestricted']),'bounds')
    need(result['all']['calls']==sum(d['calls'] for d in by_api.values()) and
         result['nonempty']['calls']==sum(d['nonempty'] for d in by_api.values()) and
         result['nonempty']['feasible']['literal']==sum(d['literal_nonempty'] for d in by_api.values()),
         'API accounting')
    if include_fields:
        fc=[c for item in by_api.values() for c in item['by_field'].values()]
        need(fields['total']==sum(c['values'] for c in fc) and
             fields['with_ascii_digits']==sum(c['with_digits'] for c in fc) and
             all(sum(c[m] for c in fc)==fields['feasible'][m] for m in ('literal','casefold','folded_bag')),
             'field accounting')
    return result


def _report(groups,include_fields=False):
    data={v:_summarize(groups[v],include_fields and v=='dialogue') for v in VIEWS}
    for x,y in zip(VIEWS,VIEWS[1:]):
        old,new=data[x],data[y]
        for pop in POPS:
            lo,hi=old[pop],new[pop]
            need(lo['calls']==hi['calls'] and lo['unrestricted']<=hi['unrestricted'] and
                 lo['no_outside_emission_ceiling']<=hi['no_outside_emission_ceiling'],'refinement')
            for method in ('feasible','deterministic'):
                need(all(lo[method][k]<=hi[method][k] for k in TESTS),'monotonic visibility')
    return data


def audit(split,root,pooled=None):
    groups=_empty()
    plan=a.load_plan(split)
    phases={p:dict(users=0,calls=0,nonempty=0,literal_nonempty={v:0 for v in VIEWS}) for p in PHASES}
    uid_hash=sha256()
    for path,oid,size in plan:
        raw=(Path(root)/path).read_bytes()
        need(len(raw)==size and sha1(b'blob %d\0'%size+raw).hexdigest()==oid,'dialogue pin')
        records=json.loads(raw,object_pairs_hook=a.unique)
        target_rows=a._rows(split,records,path)
        for (uid,phase,reason,gold),(phase2,obs) in zip(target_rows,_views(records),strict=True):
            need(phase==phase2 and (reason is None)==(gold is not None),'alignment')
            uid_hash.update(uid.encode())
            _add(groups,obs,gold)
            if pooled is not None:
                _add(pooled,obs,gold)
            stats=phases[phase]
            stats['users']+=1
            if gold is None:
                continue
            stats['calls']+=1
            if gold[1]:
                stats['nonempty']+=1
                for v,texts in zip(VIEWS,obs,strict=True):
                    stats['literal_nonempty'][v]+=all(any(x in text for text in texts) for _,x in gold[1])
    data=_report(groups,include_fields=True)
    counts={k:sum(p[k] for p in phases.values()) for k in ('users','calls','nonempty')}
    if split=='test':
        need((counts['users'],counts['calls'],counts['nonempty'])==(42297,2190,1977),'test coverage')
    for v in VIEWS:
        need(data[v]['all']['calls']==counts['calls'] and data[v]['nonempty']['calls']==counts['nonempty']
             and data[v]['nonempty']['feasible']['literal']==sum(p['literal_nonempty'][v] for p in phases.values()),
             'phase coverage')
    return dict(counts=counts,phases=phases,files=len(plan),uids_sha256=uid_hash.hexdigest(),views=data)


def self_test():
    def y(value):
        return (('Weather_1','GetWeather'),(('city',value),))
    source=[dict(turns=[dict(speaker=s,utterance=v) for s,v in
                       [('USER','A'),('SYSTEM','B'),('USER','C'),('SYSTEM','D')]])]
    first,second=list(_views(source))
    need(first==('first',(('A',),('A',),('A',))) and
         second==('later',(('C',),('A','C'),('A','B','C'))),'future leakage')
    need(_evidence(('A','B'),y('AB')[1])[0]==(False,False,True,True,True,True),'no joined copy')
    need(_evidence(('A1',),y('a1')[1])[0]==(False,True,False,True,True,True),'casefold only')
    need(_evidence(('1',),y('11')[1])[0]==(False,False,False,False,False,True),'multiplicity')
    need(not any(_evidence(('1',),y('2')[1])[0]),'digit type absent')
    g=_empty()
    for v,targets in [('A','AAAB'),('B','AAC'),('C','BC'),('D','DD')]:
        for t in targets:
            _add(g,((v,),)*3,y(t))
    _add(g,(('D',),)*3,None)
    _add(g,(('A',),)*3,None)
    _add(g,(('F',),)*3,None)
    _add(g,(('F',),)*3,y('F'))
    rows=_report(g)['current']['all']
    # Exhaust every dominant candidate in a deliberately tiny finite alphabet.
    keys=list(g['current'])
    choices=[*map(y,'ABCDF'),None]
    best=[0,0,0]
    for output in product(choices,repeat=len(keys)):
        sums=[0,0,0]
        for o,t in zip(keys,output,strict=True):
            outside,votes=g['current'][o]
            sums[0]+=votes[t]
            sums[1]+=votes[t] if t is not None and t[1][0][1] in o[0] else 0
            sums[2]+=votes[t] if not outside else 0
        best=list(map(max,best,sums))
    need(best==[rows['unrestricted'],rows['deterministic']['literal'],
                rows['no_outside_emission_ceiling']],'enumerated decoder bound')
    return dict(checked_functions=len(choices)**len(keys),passed=True)


def main(test,dev,specs=None):
    need(a.digest(Path(a.__file__).read_bytes())==SCORER_SHA,'argument_score pin')
    checks=self_test()
    combined=_empty()
    result=dict(source=dict(commit=a.COMMIT,scorer_sha256=SCORER_SHA,inventory_sha256=a.TREE_SHA,
                schema_sha256=a.SCHEMA_SHA,script_sha256=a.digest(Path(__file__).read_bytes()),
                schema_verified=specs is not None,service_calls_executed=0),synthetic=checks)
    if specs is not None:
        a.schema_check(specs)
    result['test']=audit('test',test,combined)
    result['dev']=audit('dev',dev,combined)
    result['pooled_without_split_hint']=_report(combined)
    for v in VIEWS:
        for pop in POPS:
            pooled=result['pooled_without_split_hint'][v][pop]
            parts=[result[s]['views'][v][pop] for s in ('test','dev')]
            need(pooled['calls']==sum(p['calls'] for p in parts) and
                 pooled['unrestricted']<=sum(p['unrestricted'] for p in parts),'pooled')
    return result


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('test',type=Path)
    cli.add_argument('dev',type=Path)
    cli.add_argument('--specs',type=Path)
    args=cli.parse_args()
    print(json.dumps(main(args.test,args.dev,args.specs),sort_keys=True,indent=2,allow_nan=False))
