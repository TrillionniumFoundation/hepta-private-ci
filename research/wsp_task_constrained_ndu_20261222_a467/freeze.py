from pathlib import Path
import hashlib,json,shutil,tarfile
HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'wsp_ndu_exact_oracle_20261222_a467/original'
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
for name in ('oracle.py','pinned_value_core.py','PREPARATION_RESULT.json'):
    target=HERE/name;assert not target.exists();target.write_bytes((OLD/name).read_bytes())
shutil.copytree(OLD/'inputs',HERE/'inputs')
assert json.loads((HERE/'QUALIFICATION.json').read_text())['completed']
sources=['constrained.py','worker.py','coordinator.py','qualify.py','QUALIFICATION.json','THEORY.md','freeze.py',
         'oracle.py','pinned_value_core.py','PREPARATION_RESULT.json']
sources+=sorted(str(p.relative_to(HERE)) for p in (HERE/'inputs').rglob('*') if p.is_file())
jobs=[{'id':law+'_k'+str(i)+'_c'+str(j),'law':law,'kappa':k,'call_cost':cost}
      for law in ('learned','independent') for i,k in enumerate(('0','1/4','1'))
      for j,cost in enumerate(('0','1/100'))]
protocol={'schema':'hepta.ndu.task-constrained-pooled-oracle.v1','jobs':jobs,
          'development_cases':['development_000','development_001'],'confirmation_cases_used':0,
          'world_weights':['1/2','1/2'],'tail':'1/20','tolerance':'1/1000000000',
          'maximum_pricing_iterations_per_knot':20,'column_cap':2048,
          'constraints':['mean>=parent_mean','completion>=parent_completion','calls<=parent_calls'],
          'scope':'each transition law separately; no single shared neural policy or heldout claim',
          'limits':{'CPU_per_child_seconds':450,'wall_per_child_seconds':600,'address_space_per_child_bytes':2*1024**3,
                    'per_result_bytes':8*1024**2,'parallelism':2,'epoch_wall_seconds':4200},
          'selection':'all 12 predeclared coefficients reported; no neural selection',
          'files':{name:pin((HERE/name).read_bytes()) for name in sources}}
raw=(json.dumps(protocol,sort_keys=True,indent=2)+'\n').encode()
with (HERE/'PROTOCOL.json').open('xb') as f:f.write(raw)
archive=HERE/'FROZEN_INPUTS.tar.xz'
with tarfile.open(archive,'w:xz') as f:
    for name in sources+['PROTOCOL.json']:f.add(HERE/name,arcname=name,recursive=False)
print(json.dumps({'protocol':pin(raw),'archive':pin(archive.read_bytes()),'files':len(sources)+1,'jobs':len(jobs)}))
