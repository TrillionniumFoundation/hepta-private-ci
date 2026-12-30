"""Re-evaluate the exact criteria in STORY_PLAN_ZH.md using only released aggregates."""
from pathlib import Path
import json,sys,hashlib
def check(v):
    if not v:raise ValueError('babi contract')
def run(base):
    load=lambda name:json.loads((base/name).read_bytes())
    for file,sha in load('babi_score_sha256.json').items():
        check(hashlib.sha256((base/file).read_bytes()).hexdigest()==sha)
    p=load('babi_primary.json')
    v=load('babi_independent.json')
    seal=load('story_seal.json')
    receipt=load('babi_receipt.json')
    check(v['checked'] and v['records']==20000 and v['seal']==p['seal']==receipt['seal'])
    check(seal['outputs']==p['prediction_sha256'] and len(seal['outputs'])==12)
    check(seal['program']==p['program']==receipt['program_declared_by_sha256'])
    check(seal['input']==p['input']==receipt['input'])
    a=p['arms']; c=p['contrasts']
    groups=['qa%02d'%i for i in range(1,21)]
    for arm in a.values():
        check(all(arm[q]['n']==1000 for q in groups))
        check(sum(arm[q]['correct']for q in groups)==arm['all']['correct'])
    pairs=['main/seed','visit/seed','main/visit','main/greedy']
    for key in pairs:
        x,y=key.split('/')
        for group in groups+['all','train_unseen','unique_unseen']:
            r=c[key][group]
            check(a[x][group]['correct']-a[y][group]['correct']==r['delta']==r['gain']-r['loss'])
    checks={k:c[k]['all']['gain']>0 and c[k]['all']['loss']==0 for k in pairs}
    n95=sum(a['main'][k]['correct']>=950 for k in groups)
    checks.update(unseen=all(c['main/seed'][k]['delta']>0 for k in ['train_unseen','unique_unseen']),
           task_min=all(c['main/seed'][k]['delta']>=0 for k in groups),at_least_18_ge95=n95>=18,
           host_exact=seal['outputs']['main']==seal['outputs']['host'] and c['main/host']['all']['changed_strings']==0)
    return dict(exact_criteria=checks,passed=all(checks.values()),tasks_ge95=n95,
         exact={k:a[k]['all']['correct']for k in a},
         unordered_last_step=a['main']['all']['qa8_unordered_only_correct']-a['visit']['all']['qa8_unordered_only_correct'],
         host_accuracy_gain=a['main']['all']['correct']-a['host']['all']['correct'])
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1])),indent=1,sort_keys=True))
