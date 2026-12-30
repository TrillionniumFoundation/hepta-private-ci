"""No-network consistency checks on the two seen panels and the preregistered panel."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from desktop_verify import check_sources,check_transitions,flatten,need,HERE,OLD,NEW

LOCK='df4ebaf7fab9d5c7727a9d37a546d44a234707539873d63dccb09c4c34797c6b'
FINAL='20261118T050703-0006'
MODELS={'Strict64','Dictionary','Morphology','Relation','LowThreshold','NoStateVeto'}
CHILD='57566dc943112b3779c10ebc36e986fba57cbd8ac3812ca82ba1420b8e352541'


def sources():
    check_sources()
    manifest=(HERE/'SEMANTIC_FROZEN.sha256').read_bytes()
    need(sha256(manifest).hexdigest()==LOCK,'source lock')
    for line in manifest.decode().splitlines():
        wanted,name=line.split('  ',1)
        need(sha256((HERE/name).read_bytes()).hexdigest()==wanted,'source change '+name)


def group(table):
    flat=Counter(dict(flatten(table)))
    pos,neg=table['present'],table['absent']
    n=table['n']
    ceiling=table['centre_coverage']
    need(pos+neg==n and n>0 and ceiling<=pos,'denominator')
    need(set(table['models'])==MODELS,'missing strategy')
    old=table['models']['Strict64']
    for method in table['models'].values():
        need(method['hit']+method['miss']+method['wrong']==pos and
             method['false_activation']+method['stopped']==neg,'classes')
        need(method['hit']+method['stopped']==method['correct'],'total correct')
        need(method['unreachable']==pos-ceiling and method['reachable_failures']==ceiling-method['hit'],
             'coverage split')
        for key in ('hit','wrong','false_activation'):
            need(method[key]>=old[key],'overrode an earlier action')
    return flat


def physical(info):
    need(info['decoded']==4*info['events'] and info['mismatches']==0
         and 0<=info['max_error']<info['limit']==3.269025441193785e-06,'physical mismatch')


def panel(p):
    name=p['source']
    meta=p['dictionary']
    expected={OLD:([NEW],79),NEW:([OLD],24),FINAL:([OLD,NEW],103)}
    need((meta['sources'],meta['examples'])==expected[name] and
         0<meta['entries']<=meta['examples']-meta['ambiguous'],'dictionary source')
    r=p['results']
    top=r['all_cases']
    size=top['n']
    need(size==min(384,p['eligible']),'sample size')
    data=group(top)
    summed=Counter()
    for v in r['by_kind'].values():
        summed.update(group(v))
    need(summed==data,'by-kind partition')
    m=top['models']
    need(set(r['relation_vs'])==MODELS-{'Relation'},'comparison coverage')
    for k,v in r['relation_vs'].items():
        check_transitions(v,m[k],m['Relation'])
    info=p['measurements']
    physical(info)
    dispatch=info['dispatch']
    need(sum(dispatch.values())==size and dispatch.get('prior_proposal',0)==sum(
          m['Strict64'][k] for k in ('hit','wrong','false_activation')),'dispatch')
    need(info['events']<=info['logical_event_uses']==info['candidates']*3<=size*64*3,'event count')
    need(0<=info['hia_executions']<=info['hia_uses']<=size+5*dispatch.get('fallback_attempt',0),
         'HIA measurements')
    if name!=FINAL:
        file='desktop_seen.json' if name==OLD else 'desktop_fresh.json'
        previous=json.loads((HERE/file).read_bytes())
        need(previous['selection']==p['selection'] and previous['physical']['panel']['events']==info['candidates']
             and previous['results']['all_cases']['models']['Strict64']==m['Strict64'],'prior result')
    function=r['by_kind'].get('function')
    if not function or not function['present'] or not top['absent']:
        return None
    f=function['models']
    return dict(function_hit_gain_vs_dictionary=f['Relation']['hit']-f['Dictionary']['hit'],
                function_hit_gain_vs_strict=f['Relation']['hit']-f['Strict64']['hit'],
                function_hit_gain_vs_morphology=f['Relation']['hit']-f['Morphology']['hit'],
                extra_wrong=m['Relation']['wrong']-m['Strict64']['wrong'],
                extra_false=m['Relation']['false_activation']-m['Strict64']['false_activation'])


def verify(report,expected):
    need(report['schema']=='hepta.research.functional.v1' and report['lock']==LOCK and
         report['revision']=='189e3fe109549790c5eac5962b57d17593578dbd','revision')
    need([p['source'] for p in report['panels']]==expected,'source assignment')
    need(report['device_actions']==0 and report['production_authority'] is False,'scope')
    model=report['physical']
    need(model['child']==CHILD and model['changed_vs_prior']==5099 and model['parameters']==100824092,
         'wrong physical child')
    basis=model['basis']
    physical(basis)
    need((basis['old_cube'],basis['added_with_state_cube'],basis['events'],basis['hia_scores'])==
         (512,2048,2558,10232),'binary subspaces')
    return [panel(p) for p in report['panels']]


def negative_checks(fresh):
    for i in range(5):
        bad=deepcopy(fresh)
        p=bad['panels'][0]
        if i==0:
            p['dictionary']['sources']=[FINAL]
        elif i==1:
            p['results']['all_cases']['models']['Relation']['miss']+=1
        elif i==2:
            p['measurements']['events']+=1
        elif i==3:
            p['results']['relation_vs']['Dictionary']['lost']+=1
        else:
            bad['production_authority']=True
        try:
            verify(bad,[FINAL])
        except ValueError:
            continue
        raise ValueError('accepted mutation')
    return 5


if __name__=='__main__':
    sources()
    old=json.loads((HERE/'semantic_seen.json').read_bytes())
    new=json.loads((HERE/'semantic_fresh.json').read_bytes())
    print('seen',verify(old,[OLD,NEW]))
    print('fresh',verify(new,[FINAL]))
    need(old['physical']==new['physical'] and old['relations_digest']==new['relations_digest'],'changed model')
    print('negative controls rejected',negative_checks(new))
