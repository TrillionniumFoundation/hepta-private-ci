"""Independent aggregate checks for the pointer-before-state trial, standard library only."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from semantic_verify import HERE,CHILD,FINAL,check_transitions,flatten,need,sources,physical

NEW='20261118T053025-0008'
PIN='7327effbb357053a987a04f7fb1d4e916fc2e7ad0865f1cd2b2d0f2bdec9b5f5'
MODELS={'Relation','PointerVeto','Strict64','NoStateVeto'}


def check_source():
    sources()
    raw=(HERE/'REFUSAL_FROZEN.sha256').read_bytes()
    need(sha256(raw).hexdigest()==PIN,'source manifest')
    for line in raw.decode().splitlines():
        pin,name=line.split('  ',1)
        need(sha256((HERE/name).read_bytes()).hexdigest()==pin,'dependency drift')


def group(rows):
    counts=Counter(dict(flatten(rows)))
    pos,neg,n,ceiling=(rows[k] for k in ('present','absent','n','centre_coverage'))
    need(0<n==pos+neg and ceiling<=pos,'invalid denominator')
    m=rows['models']
    need(set(m)==MODELS,'missing model')
    for row in m.values():
        need(row['miss']+row['hit']+row['wrong']==pos and row['stopped']+row['false_activation']==neg,
             'invalid class count')
        need(row['correct']==row['hit']+row['stopped'] and row['unreachable']==pos-ceiling and
             row['reachable_failures']==ceiling-row['hit'],'invalid outcomes')
    for name in ('hit','wrong','false_activation'):
        need(m['Strict64'][name]<=m['PointerVeto'][name]<=min(m['Relation'][name],m['NoStateVeto'][name]),
             'proposal subset')
    return counts


def verify(doc,name):
    need(doc['schema']=='hepta.research.functional.refusal.v1' and doc['lock']==PIN and
         doc['device_actions']==0 and doc['production_authority'] is False,'scope or schema')
    need(doc['physical']['child']==CHILD and doc['revision']=='189e3fe109549790c5eac5962b57d17593578dbd',
         'source revision')
    panel=doc['panel']
    r=panel['results']
    top=r['all_cases']
    m=top['models']
    size=top['n']
    need(name==panel['source'] and size==min(384,panel['eligible']),'source assignment')
    expected=group(top)
    actual=Counter()
    for sub in r['by_kind'].values():
        actual.update(group(sub))
    need(expected==actual,'category partition')
    info=panel['measurements']
    physical(info)
    need(info['events']<=info['candidates']<=64*size and sum(info['dispatch'].values())==size and
         info['hia_executions']<=info['hia_calls']<=size+2*info['dispatch'].get('fallback',0),'event count')
    need(set(r['paired'])==MODELS-{'PointerVeto'},'unpaired')
    for k,tab in r['paired'].items():
        check_transitions(tab,m[k],m['PointerVeto'])
    outcomes=Counter()
    for entry,v in r['paired']['Relation']['transitions'].items():
        old,new=entry.split('->')
        if old!=new:
            need((old in ('correct_action','wrong_action') and new=='missed_action') or
                 (old=='false_action' and new=='correct_reject'),'unexpected reassignment')
            outcomes[old]+=v
    need(dict(outcomes)==r['withdrawals_by_outcome'] and sum(outcomes.values())==sum(r['withdrawals'].values())
         and set(r['withdrawals'])<={'disabled_pointer','tie'},'withdrawals')
    if name==FINAL:
        prior=json.loads((HERE/'semantic_fresh.json').read_bytes())['panels'][0]
        need(prior['selection']==panel['selection'] and prior['observations']==panel['observations'],
             'old replay alignment')
        for k in MODELS-{'PointerVeto'}:
            need(m[k]==prior['results']['all_cases']['models'][k],'old replay')
        need(len(r['prior_wrong_withdrawals'])==outcomes['wrong_action'],'old withdrawals')
    else:
        need('prior_wrong_withdrawals' not in r,'prior details on new panel')
    return dict(stopped_wrong=outcomes['wrong_action'],stopped_false=outcomes['false_action'],
                lost_hits=outcomes['correct_action'])


def tests(doc):
    for mutation in range(4):
        v=deepcopy(doc)
        r=v['panel']['results']
        if mutation==0:
            r['all_cases']['models']['PointerVeto']['hit']+=1
        elif mutation==1:
            r['withdrawals']['tie']=r['withdrawals'].get('tie',0)+1
        elif mutation==2:
            v['panel']['measurements']['mismatches']=1
        else:
            v['production_authority']=True
        try:
            verify(v,NEW)
        except ValueError:
            continue
        raise ValueError('mutation accepted')
    return 4


if __name__=='__main__':
    check_source()
    old=json.loads((HERE/'refusal_seen.json').read_bytes())
    new=json.loads((HERE/'refusal_fresh.json').read_bytes())
    print(FINAL,verify(old,FINAL))
    print(NEW,verify(new,NEW))
    need(old['physical']==new['physical'],'different physical model')
    print('negative controls rejected',tests(new))
