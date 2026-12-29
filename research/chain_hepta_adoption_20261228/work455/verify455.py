"""Link the observed failing checkout step, later main pin and tested blob."""
from pathlib import Path
import json,hashlib
P=Path(__file__).resolve().parent
def need(v,why):
    if not v:raise ValueError(why)
def data(path):return json.loads((P/path).read_bytes())
b=data('binding455.json')
q=data('../work446/results446.json')
f=b['job']
z=b['change']
previous=data('../work443/heads443.json')['current'][1]
need(q['commit']==b['actions'][1]['commit_sha']==previous['sha'],'source pin')
need(f['run']==52496722335 and f['id']==162408115863 and f['conclusion']=='failure','job')
need(any(x['id']==f['run'] and x['conclusion']=='failure'for x in b['actions'][1]['runs']),'run')
stages={k:v for _,k,v in f['steps']}
need(stages['Install pinned numerical dependencies']=='success' and stages['Check qualification input completeness']=='failure' and
    stages['Qualify exact checked-out sources on CPU']=='skipped' and b['artifacts']==0,'CPU not run')
need(b['error']['line']==131 and b['error']['code']==128 and q['hosted_candidate_verified'] is False,'scope')
need(b['heads'][1]['base']==q['commit'] and b['heads'][1]['sha']==z['parent'],'parent')
need(len(z['refs'])==1,'one change')
name,oid=z['refs'][0]
need(name=='tools/hcsn/qualification_20261229/renewal_inputs_tests.py' and oid==q['candidate']['blob'],'candidate')
need(all(x['path']!=name for x in data('index452.json')),'unchanged source interval')
need(len(data('index452.json'))==b['heads'][1]['paths']==34,'observed delta')
paths=data('../work443/paths443.json')['hepta']
source=next(x for x in paths if x['path']==name)
need(source['sha']=='d6e4b42f39f3258707761f14c553611b65cc5ef6','prior')
print(json.dumps(dict(source=source['sha'],candidate=oid,commit=z['base'],parent=z['parent'],workflow_changed=False,
    source_step=5,hosted_cause_proven=False,hosted_fixed=False,original_cpu_run=False,ci_output_count=b['artifacts']),sort_keys=True,indent=2))
