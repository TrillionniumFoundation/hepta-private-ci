"""Offline receipt consistency checks. Does not load the model or access the network."""
from hashlib import sha256
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
PINS={
    "LOCK": "d26e22d25fb3aaa8a7b531b3dd3095752161ab2f251d363085ed45d8e286e864",
    "CONFIRM_LOCK": "a45f425f11252bf647d7721c06fb315712403167dcc63ab33a9be51e780b5815",
    "CONFIRM_FIX": "022fa29ea56496834a3f43d125bafbe62d91d6b0606213923923e4a4b812aa5c",
    "CONFIRM": "4a9090d16282f0b4d2b4c3ce8776b4f2fd343d95276ec20cf3cbb5550fe70057",
    "TEST": "fcc444bfb21e426b90362f77ffe01d750c489cc9ceeab52485eefd93c7d9bc9b",
    "SIMULATION": "2602f9a390e4ff435e15457a2d1e6d4195a06e694c4c1f052c8e0ce7b05d1067",
    "DECISIONS": "7b97dd2c816e4dcf0fa3449aa6f4248edcb2c774e776b1328f6303b4f1f0aadd",
    "RESULTS": "7f50437dd48fb05872dc2b88b2419e1faa2dd6f079ff96a6656de4c3711267b2"
}


def must(test):
    if not test:
        raise ValueError('receipt mismatch')


def read(k):
    raw=(ROOT/(k+'.json')).read_bytes()
    must(sha256(raw).hexdigest()==PINS[k])
    d=json.loads(raw)
    must(d['authority']=='DENY_ALL' and d['executed'] is False)
    return d


def lock(k):
    a=read(k)
    for fn,h in a['sha256'].items():
        must(sha256((ROOT/fn).read_bytes()).hexdigest()==h)
    return a


def simulated():
    base=read('SIMULATION')
    fix=read('CONFIRM')
    must(base['lock']==PINS['LOCK'] and fix['lock']==PINS['CONFIRM_FIX'])
    must(fix['tests']==8)
    for record,modes in ((base,5),(fix,8)):
        keys=record['groups']
        old=keys['all']
        must(len(old)==modes)
        for group,g in keys.items():
            must(set(g)==set(old))
            for mode,v in g.items():
                n=v['n']
                must(v['utility']==100*v['exact']-200*v['wrong']-v['questions'])
                must(v['exact']+v['wrong']<=n)
                must(0<=v['questions']<=5*n)
                if group.startswith('budget_'):
                    must(v['questions']<=n*int(group[-1]))
                if record is base:
                    must(v['ready']==v['wrong']+v['exact']==n-v['incomplete'])
                    must(0<=v['hits']<=v['required'])
                    for ref in ('direct','flat','weighted_rules','no_retry'):
                        for k in ('exact','wrong'):
                            must(v[k]==g[ref][k]+v[k+'_gain_'+ref]-v[k+'_loss_'+ref])
                else:
                    for k in ('exact','wrong'):
                        must(v[k]==g['old'][k]+v[k+'_gain']-v[k+'_loss'])
                    for k in ('exact','wrong','questions','hits','utility'):
                        must(g['old'][k]==base['groups'][group]['edited'][k])
        for mode,v in old.items():
            must(v['n']==1280)
            for k in v:
                must(v[k]==sum(keys['budget_'+str(i)][mode][k] for i in (0,2,4,5)))
                must(v[k]==sum(keys['task_'+str(i)][mode][k] for i in (1,4)))
    print('old, confirm, blind',*[a['exact'] for a in (
        base['groups']['all']['edited'],fix['groups']['all']['confirm'],fix['groups']['all']['blind_yes'])])


def replay():
    d,r=read('DECISIONS'),read('RESULTS')
    must(r['decisions']==PINS['DECISIONS'] and r['lock']==d['lock']==PINS['LOCK'])
    must(len(r['panels'])==9 and set(d['panels'])==set(r['panels']))
    for name,item in {**r['panels'],**r['groups']}.items():
        a=item['counts']
        total=a['n']-a.get('clipped',0)
        if name in d['panels']:
            must(a['n']==d['panels'][name]['n'])
        positive=a.get('supported',0)
        outside=a.get('outside',0)
        must(positive+outside==total)
        for m,v in item['by'].items():
            must(v['ready']==v['exact']+v['unproven']<=total)
            must(v['exact']<=a['visible_complete']<=positive)
            must(v['false']<=outside and v['correct']<=positive)
            must(v['hits']<=min(v['written'],a['explicit_required_rows']))
            must(v['previous_rows']==v['stale_rows']+v['copied_exact'])
            must(v['aligned_missing_reply']<=v['reply_overlap']<=v['request_match']<=v['proposed'])
            must(v['request_match']<=a['request'] and v['reply_overlap']<=a['request_answer'])
            must(v['request_match']==v['flat_match']+v['good_rank_change']-v['bad_rank_change'])
            must(v['questions']<=5*total)
            for ref in ('current','direct','guard'):
                for k in ('exact','unproven','false','request_match'):
                    must(v[k]==item['by'][ref][k]+v[k+'_plus_'+ref]-v[k+'_minus_'+ref])
        print(name,a['n'],item['by']['guard']['exact'])
    for key in ('response','switch','later'):
        parts=[v for k,v in r['panels'].items() if k.startswith(key+'_')]
        units=[v for k,v in r['groups'].items() if k.startswith(key+'_')]
        must(len(parts)==3)
        must(sum(z['counts']['n'] for z in parts)==sum(z['counts']['n'] for z in units))
        for m,v in parts[0]['by'].items():
            for k in v:
                must(sum(z['by'][m][k] for z in parts)==sum(z['by'][m][k] for z in units))


def run():
    lock('LOCK')
    a=lock('CONFIRM_LOCK')
    b=lock('CONFIRM_FIX')
    must(a['previous']==PINS['LOCK'] and a['baseline']==PINS['SIMULATION'])
    must(b['previous']==PINS['CONFIRM_LOCK'])
    t=read('TEST')
    must(t['states']==6561 and t['refusals']==25 and t['lock']==PINS['LOCK'])
    simulated()
    replay()


if __name__=='__main__':
    run()
