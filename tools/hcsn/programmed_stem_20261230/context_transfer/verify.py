"""Check aggregated metrics without loading any utterance, model or network source."""
from hashlib import sha256
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
PINS={
    'LOCK':'2317df31f50be562b1db0a3207a043c1d3ee78537253be33079d7a3c68444b3a',
    'CONTROL':'e67a372e395453648ff51408764dd9933b8aed7d862488401501a73e0ba4ae8d',
    'DECISIONS':'5ce9711d31526c7598a577a26a6a1c12ac7b65a0122c7061c8547964282d623f',
    'RESULTS':'4d13c367815ab40728020ef9148e09e13fd645bcaa39462106d266786a9f8b47'
}


def need(x):
    if not x:
        raise ValueError('inconsistent receipt')


def read(name):
    data=(ROOT/(name+'.json')).read_bytes()
    need(sha256(data).hexdigest()==PINS[name])
    obj=json.loads(data)
    need(obj['authority']=='DENY_ALL' and obj['executed'] is False)
    if name!='LOCK':
        need(obj['lock']==PINS['LOCK'])
    return obj


def audit(block,summary,arms,types):
    n=block['n']
    support=block['support']
    need(n==summary['n']==sum(support))
    need(n+sum(summary['excluded'].values())==summary['dialogues'])
    need(len(support)==8 and len(block['labels'])==8)
    scores=block['relative_field']
    kinds=block['slots']['by_kind']
    detail=block['slots']['tasks']
    totals=[0]*8
    for intent,r in block['by_source'].items():
        totals[types.get(intent,-1)]+=r['n']
    need(totals==support)
    paired=[(a,scores[a],'field') for a in arms]
    paired.extend(('child',v,k) for k,v in block['child_vs'].items())
    for name,m,base in paired:
        cm=m['confusion']
        need(len(cm)==8 and all(len(row)==8 for row in cm))
        need(list(map(sum,cm))==support)
        need(m['right']==[cm[j][j] for j in range(8)])
        need(m['right']==scores[name]['right'])
        need(m['positive_correct']==sum(m['right'][:-1]))
        need(m['false']==sum(cm[-1][:-1]))
        need(m['missed']==sum(row[-1] for row in cm[:-1]))
        need(m['wrong_action']+m['missed']+m['positive_correct']==sum(support[:-1]))
        need(sum(m['gain'])+sum(m['loss'])<=m['changed']<=n)
        need(m['introduced']==m['loss'][-1] and m['removed']==m['gain'][-1])
        for j,old in enumerate(scores[base]['right']):
            need(old+m['gain'][j]-m['loss'][j]==m['right'][j])
        need(sum(v.get(name+'_correct',0) for v in block['by_source'].values())==m['positive_correct'])
        need(sum(v.get(name+'_false',0) for v in block['by_source'].values())==m['false'])
    for name in [*arms,'oracle_task']:
        q=detail[name]
        need(q['supported']==sum(support[:-1])==q['explicit']+q['empty_expected'])
        need(sum(v for k,v in q.items() if k.startswith('status_'))==q['supported'])
        need(0<=q['exact_nonempty']<=q['explicit_action_ok']<=q['explicit'])
        need(q['exact_nonempty']<=q['exact_action_slots']<=q['supported'])
        need(q['canonical_time_exact']<=q['canonical_time_readable'])
        need(q['exact_nonempty']<=detail['oracle_task']['exact_nonempty'])
        for k,z in kinds.get(name,{}).items():
            need(0<=z['exact_with_action']<=min(z['predicted'],z['gold']))
            need(z['gold']==kinds['oracle_task'].get(k,{}).get('gold',0))
    return {a:[scores[a]['positive_correct'],scores[a]['false'],detail[a]['exact_nonempty']]
            for a in arms}


def main():
    lock=read('LOCK')
    for key,digest in lock['sha256'].items():
        if key.startswith('context_transfer/'):
            need(sha256((ROOT.parent/key).read_bytes()).hexdigest()==digest)
    control=read('CONTROL')
    spec=json.loads((ROOT/'SPEC.json').read_bytes())
    need(control['decisions']==spec['decisions'] and control['replayed']==18808)
    decisions=read('DECISIONS')
    report=read('RESULTS')
    need(report['decisions']==PINS['DECISIONS'] and decisions['control']==PINS['CONTROL'])
    for k in ('test','train'):
        print(k,audit(report['panels'][k],decisions['panels'][k],decisions['arms'],spec['actions']))


if __name__=='__main__':
    main()
