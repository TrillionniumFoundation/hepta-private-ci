"""Offline structural recheck of desktop aggregates. Does not reconstruct private observations."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re

HERE=Path(__file__).resolve().parent
PIN='13506dc5cfaaf3fb01dc903dbef9530f887f6fad72b7e42afa5d209fba57cbef'
CHILD='020ed1310ca313d3800387e982c2462c2b69feca2150a456aa730cc05378e15a'
OLD='20261118T043018-0003'
NEW='20261118T050027-0004'
MODELS={'Legacy16':'Legacy16','Scale16':'Scale16','Strict16':'Scale16',
        'Wide64':'Extended64','Title64':'Extended64','Strict64':'Extended64'}
OUTCOMES={'correct_action':'hit','wrong_action':'wrong','missed_action':'miss',
          'correct_reject':'stopped','false_action':'false_activation'}
POS={'hit','wrong','miss'}
GOOD={'hit','stopped'}


def need(ok,message):
    if not ok:
        raise ValueError(message)


def check_sources():
    data=(HERE/'DESKTOP_EXPAND_FROZEN.sha256').read_bytes()
    need(sha256(data).hexdigest()==PIN,'changed lock')
    for line in data.decode().splitlines():
        pin,name=line.split('  ',1)
        file=HERE/name
        if not file.is_file():
            file=HERE/'tools/hcsn/grounded_stem_20261230'/name
        need(sha256(file.read_bytes()).hexdigest()==pin,'changed source '+name)


def flatten(obj,path=()):
    if type(obj) is dict:
        for name,child in obj.items():
            yield from flatten(child,path+(name,))
    else:
        need(type(obj) is int and obj>=0,'negative or non-integer count')
        yield path,obj


def check_subset(subset):
    values=Counter(dict(flatten(subset)))
    p,n=subset['present'],subset['absent']
    cover=subset['centre_coverage']
    need(p+n==subset['n'] and p+n>0,'subset denominator')
    need(cover['Legacy16']<=p and cover['Scale16']<=cover['Extended64']<=cover['AllVisible']<=p,
         'candidate coverage')
    need(set(subset['models'])==set(MODELS),'missing model')
    for model,col in MODELS.items():
        m=subset['models'][model]
        need(sum(m[k] for k in POS)==p and m['stopped']+m['false_activation']==n,'class totals')
        need(m['correct']==m['hit']+m['stopped'],'correct total')
        need(m['unreachable']==p-cover[col] and m['reachable_failures']==cover[col]-m['hit'],
             'positive partition')
    return values


def check_transitions(table,old,new):
    before,after=Counter(),Counter()
    up=down=0
    for key,k in table['transitions'].items():
        a,b=[OUTCOMES[v] for v in key.split('->')]
        need(type(k) is int and k>0 and (a in POS)==(b in POS),'transition')
        before[a]+=k
        after[b]+=k
        if (a in GOOD)!=(b in GOOD):
            if b in GOOD:
                up+=k
            else:
                down+=k
    for k in OUTCOMES.values():
        need(before[k]==old[k] and after[k]==new[k],'transition margins')
    need((up,down)==(table['gained'],table['lost']),'paired changes')


def verify(doc,source):
    need(doc['schema']=='hepta.research.desktop.expand.v1' and doc['source']==source,'unexpected source')
    need(doc['revision']=='189e3fe109549790c5eac5962b57d17593578dbd','revision')
    need(doc['device_actions']==0 and doc['production_authority'] is False,'scope')
    for k in ('input_digest','selection','seal','prediction_digest'):
        need(re.fullmatch('[0-9a-f]{64}',doc[k]) is not None,'malformed digest')
    r=doc['results']
    all_cases=r['all_cases']
    total=check_subset(all_cases)
    size=all_cases['n']
    need(size==min(doc['eligible'],384),'sampling cardinality')
    for name in ('by_kind','by_scale'):
        actual=Counter()
        for subset in r[name].values():
            actual.update(check_subset(subset))
        need(total==actual,'strata do not partition panel')
    models=all_cases['models']
    need(set(r['strict_vs'])==set(MODELS)-{'Strict64'},'missing comparison')
    for base,table in r['strict_vs'].items():
        check_transitions(table,models[base],models['Strict64'])
    phys=doc['physical']
    need(phys['child']==CHILD and phys['parameters']==100824092 and phys['layers']==24,'child')
    need(phys['cube']['events']==512 and phys['cube']['hia_readouts']==1024,'corners')
    need(0<=phys['hia_gates']<=4*size and 0<phys['panel']['events']<=64*size,'events')
    for group in ('panel','cube'):
        a=phys[group]
        need(2*a['events']==a['decoded'] and a['mismatches']==0,'missing or mismatched readouts')
        need(0<=a['maximum_error']<a['limit']==3.269025441193785e-06,'invalid numerical bound')
    if source==OLD:
        need(sum(r['old_gap_reasons'].values())==models['Legacy16']['unreachable'],'development gaps')
    else:
        need('old_gap_reasons' not in r,'diagnostic leaked into fresh report')
    old,new=models['Legacy16'],models['Strict64']
    return dict(coverage_gain=old['unreachable']-new['unreachable'],hit_gain=new['hit']-old['hit'],
                extra_false=new['false_activation']-old['false_activation'])


def negative_checks(doc):
    changes=[(['results','all_cases','models','Strict64','hit'],0),
             (['results','strict_vs','Legacy16','gained'],-1),
             (['physical','panel','mismatches'],1),(['production_authority'],True)]
    for path,value in changes:
        clone=deepcopy(doc)
        p=clone
        for key in path[:-1]:
            p=p[key]
        p[path[-1]]=value
        try:
            verify(clone,doc['source'])
        except ValueError:
            continue
        raise ValueError('mutation escaped')
    return len(changes)


if __name__=='__main__':
    check_sources()
    seen=json.loads((HERE/'desktop_seen.json').read_bytes())
    fresh=json.loads((HERE/'desktop_fresh.json').read_bytes())
    for d,raw in [(seen,OLD),(fresh,NEW)]:
        print(raw,verify(d,raw),'mutations rejected',negative_checks(d))
    need(seen['physical']['cube']==fresh['physical']['cube'],'changed corner sweep')
    need(seen['selection']!=fresh['selection'] and seen['input_digest']!=fresh['input_digest'],
         'duplicate panel')
