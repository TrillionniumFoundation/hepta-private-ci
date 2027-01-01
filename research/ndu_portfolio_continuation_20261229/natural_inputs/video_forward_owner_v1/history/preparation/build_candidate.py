import ast
import hashlib
import json
from pathlib import Path

b=Path('/tmp/ca8ebade3ce1-natural-new-source')
p=b/'video_forward_owner_v1'
r=Path('/tmp/ndu-ca8ebade3ce1-root')
prefix='research/ndu_portfolio_continuation_20261229/natural_inputs/'
files,locations={},{}
def add(rel,path,expected=None):
    raw=path.read_bytes()
    row=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    if expected is not None:
        assert row==expected,(path,row,expected)
    if path.suffix=='.py':
        ast.parse(raw)
    files[rel],locations[rel]=row,str(path)
old=json.loads((b/'completion_ndu_control_v1/SOURCE_FREEZE.json').read_text())['files']
for rel,row in old.items():
    if '/completion_ndu_control_v1/' in rel:
        continue
    if rel.startswith('experiments/'):
        path=r/'shared_budget_v1'/Path(rel).name
    elif rel.startswith('tools/'):
        path=r/'video_v2/pinned_upstream'/Path(rel).name
    else:
        path=b/rel.removeprefix(prefix)
        if not path.exists():
            path=Path('/workspace/scratch/ca8ebade3ce1/hepta-private-ci')/rel
    add(rel,path,row)
for folder,names in {'durable_state_v1':['__init__.py','budget_types.py','shared_budget.py','durable_owner.py'],
        'durable_real_forward_v1':['__init__.py','durable_bridge.py']}.items():
    for name in names:
        add(prefix+folder+'/'+name,r/folder/name)
modelrel=prefix+'video_forward_owner_v1/original_video_v2/patch_models.py'
for name in ('patch_models.py','pinned_upstream/config.py','pinned_upstream/model.py'):
    add(prefix+'video_forward_owner_v1/original_video_v2/'+name,r/'video_v2'/name)
deps=dict(files)
names=('video_adapter.py','video_store.py','prepare_video_inputs.py','forward_common.py','forward_meter.py',
       'forward_negatives.py','forward_child.py','forward_full.py','qualify_video_forward.py','PROTOCOL_V1_ZH.md')
for name in names:
    add(prefix+'video_forward_owner_v1/'+name,p/name)
def out(name,obj):
    raw=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    (p/name).write_bytes(raw)
    row=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    print(name,json.dumps(row))
    return row
c=out('CANDIDATE_V1.json',dict(schema='hepta.video-durable-forward-candidate.v1',
    new_sources={n:files[prefix+'video_forward_owner_v1/'+n] for n in names},frozen_dependencies=deps,
    original_video_model_relative=modelrel,scientific_execution_started=False,data_preparation_started=False,
    parent_rejection_cases=15,resume_rejection_cases=2,actual_new_stop_cases=1,complete_model_actions=44,
    scope='source-only; four independent requests, original selected weights, actual DB-only recovery qualification'))
out('SOURCE_FREEZE_V1.json',dict(schema='hepta.video-durable-forward-source-freeze.v1',files=files,
    original_video_model_relative=modelrel,candidate=c,private_input_manifest_to_bind_in_separate_run_freeze=True,
    old_input_manifest_sha256='b6d2861c39b179be92944c1842d0c64b5b23891ef7f0e81fa43b5845c487b998',
    scientific_execution_started=False,historical_scientific_sources_modified=False,
    limits=dict(whole_scientific_tree_seconds=240,per_child_seconds=45,per_process_boundary_seconds=180,
        per_process_as_bytes=2147483648,maximum_affinity_cpus=2,torch_threads=2,interop_threads=1)))
out('SOURCE_LOCATIONS_V1.json',dict(schema='hepta.video-forward-source-locations.v1',locations=locations))
print(dict(new_files=len(names),dependencies=len(deps),total_files=len(files),bytes=sum(x['bytes'] for x in files.values())))
