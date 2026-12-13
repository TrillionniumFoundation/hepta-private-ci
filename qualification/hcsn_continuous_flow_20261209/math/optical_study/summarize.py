import json,hashlib,statistics
from pathlib import Path
here=Path(__file__).resolve().parent
def load(name):return json.loads((here/name).read_text())
g,c=load('GPU.json'),load('REPLAY.json')
assert g['input_sha']==c['input_sha'] and g['passed'] and g['device']=='cuda'
n=matches=0
for r,a in zip(g['folds'],c['folds'],strict=True):
    assert all(r[k]==a[k] for k in ['seed','start','n','center_sha'])
    for arm,value in a['models'].items():
        u=r['models'][arm]
        assert [u[0],u[2]]==value
        matches+=1
        n+=r['n']
result={'hardware':g['hardware'],'checked_direct_cases':matches,'direct_winners':n,
        'setup_s':g['setup_ns']/1e9,'root_error':g['root_error'],'replay_root':c['root_residual'],'arms':{}}
for a in g['folds'][0]['models']:
    correct=[sum(r['models'][a][0] for r in g['folds'] if r['seed']==s) for s in (271,577,911)]
    z=[r['models'][a][1]/1e6 for r in g['folds']]
    result['arms'][a]=dict(correct=correct,percent=sum(correct)/53.91,med_ms=statistics.median(z))
if __name__=='__main__':print(json.dumps(result,indent=2))
