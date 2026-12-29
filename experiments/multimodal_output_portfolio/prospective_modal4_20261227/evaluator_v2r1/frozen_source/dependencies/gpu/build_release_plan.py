"""Build new release/control/observation descriptors without changing live files."""
import ast
import copy
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
BASE=Path('/workspace/scratch/29c21622cfa1/runtime_hia_colab_encoder_execution_v1')
canonical=lambda v:json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
sha=lambda b:hashlib.sha256(b).hexdigest()
identity=lambda domain,v:sha(domain.encode()+b'\0'+canonical(v))
record=json.loads((BASE/'provenance/ORIGINAL_RELEASE_MAP_RECORD.json').read_bytes())
original=record['text'].encode();envelope=json.loads(original)
assert sha(original)=='6993bbe1787e429c6c19584ac75a164e67f7b9c06969cb3dcee614eee995ccd2'
routing=envelope['original_routing'];registry=routing['job_registry'];base=registry['releases'][registry['current']]
changed={p.name:sha(p.read_bytes()) for p in (ROOT/'adapter_overlay').glob('*.py')}
changed['owned_gpu_cli.py']=sha((ROOT/'owned_gpu_cli.py').read_bytes())
label='private-owned-gpu-encoder-29c21622-v3'
directory='/home/qian-qi/.hepta-colab-releases/'+label
new=copy.deepcopy(base);new['directory']=directory;new['files'].update(changed)
new['runner_sha256']=new['files']['remote_runner.py']
new_routing=copy.deepcopy(routing)
new_routing['job_registry']['current']=label
assert len(registry['releases'])==15 and label not in registry['releases']
new_routing['job_registry']['releases'][label]=new
control=copy.deepcopy(routing['control'])
control['label']='owned-gpu-control-29c21622-v3'
control['directory']='/home/qian-qi/.hepta-colab-releases/'+control['label']
control['base_job_release']=label
control['base_job_release_sha256']=identity('hepta.colab.job-release.v1',new)
control['files'].update(changed);control['runner_sha256']=new['runner_sha256']
control['sha256']=identity('hepta.colab.control-closure.v1',{k:v for k,v in control.items() if k!='sha256'})
new_routing['control']=control
updated=copy.deepcopy(envelope);updated['original_routing']=new_routing
observation=updated['observation']
observation['base_routing_sha256']=identity('hepta.colab.original-routing.v1',new_routing)
observation['sha256']=identity('hepta.colab.observation-closure.v1',{k:v for k,v in observation.items() if k!='sha256'})
(ROOT/'ORIGINAL_RELEASE_MAP.json').write_bytes(original)
(ROOT/'NEW_RELEASE_MAP.json').write_bytes(canonical(updated)+b'\n')
plan={'schema':'hepta.owned-gpu-release-install.v1','old_map_sha256':sha(original),
      'new_map_sha256':sha(canonical(updated)+b'\n'),'old_job_release':base,'old_control':routing['control'],
      'new_job_release':new,'new_control':control,'changed_files':changed,
      'old_releases_retained':15,'new_total_releases':16,'profile_or_ledger_changes':False,
      'runtime_allocation_or_rebind':False,'old_observation_source_files_unchanged':True}
(ROOT/'INSTALL_PLAN.json').write_bytes(canonical(plan)+b'\n')
print(json.dumps({'new_source_modules':len(new['files']),'new_control_modules':len(control['files']),
                 'new_registry_entries':16,'live_mutations':0,'new_map_sha256':plan['new_map_sha256']}))
