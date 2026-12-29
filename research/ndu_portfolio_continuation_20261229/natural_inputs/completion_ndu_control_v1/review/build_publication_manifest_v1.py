"""Build a public-only, exact-byte publication proposal; does not use Git."""
from pathlib import Path
import hashlib
import json
import shutil

LOCAL = Path('/tmp/ca8ebade3ce1-natural-new-source')
REVIEW = LOCAL/'completion_control_actual_review_v1'
STAGE = '/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229'
ACTUAL = STAGE+'/execution/completion_control_actual_rog_v1'
REMOTE_REVIEW = STAGE+'/natural_inputs/completion_control_actual_review_v1'
PREFIX = 'research/ndu_portfolio_continuation_20261229/natural_inputs/completion_ndu_control_v1'
ASSETS = REVIEW/'publication_assets'
ASSETS.mkdir(exist_ok=True)
entries=[]


def identity(path):
    data=path.read_bytes()
    return dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())


def entry(group,source,target,record):
    assert not target.startswith('/') and '..' not in Path(target).parts
    assert Path(target).suffix.lower() not in ('.pt','.npz','.sqlite','.wav','.jpg','.png','.zip')
    entries.append(dict(group=group,source_path=source,repo_path=PREFIX+'/'+target,**record))


def asset(group,path,target):
    destination=ASSETS/target;destination.parent.mkdir(parents=True,exist_ok=True)
    if destination.exists(): assert destination.read_bytes()==path.read_bytes()
    else: shutil.copyfile(path,destination)
    entry(group,REMOTE_REVIEW+'/publication_assets/'+target,target,identity(path))


audit=json.loads((REVIEW/'INDEPENDENT_REVIEW_V1.json').read_text())
for row in audit['public_files']:
    relative=row['relative_path'];record={k:row[k] for k in ('bytes','sha256')}
    if relative.startswith('sources/'):
        entry('01_frozen_science',ACTUAL+'/public_review/'+relative,'science_repo/'+relative[len('sources/'):],record)
    else:
        group='06_actual_common'
        for n,budget in enumerate((1000000,1300000,1610000),3):
            if f'/b{budget}-' in relative or f'/audit_{budget}/' in relative: group=f'{n:02d}_actual_budget_{budget}'
        entry(group,ACTUAL+'/public_review/'+relative,'actual_rog_v1/'+relative,record)

asset('00_readme',REVIEW/'README_ZH.md','README_ZH.md')
for name in ('INDEPENDENT_REVIEW_V1.json','REVIEW_EXECUTION_RECEIPT.json','audit_completion_actual_v1.py'):
    asset('07_independent_review',REVIEW/name,'review/'+name)
asset('07_independent_review',Path(__file__),'review/'+Path(__file__).name)

science=LOCAL/'completion_ndu_control_v1'
for name in ('CANDIDATE_V1.json','CANDIDATE_V2.json','SOURCE_REVISION_V2.json','REVISION_V2.patch',
             'SOURCE_REVISION_V3.json','REVISION_V3.patch','NOMINAL_TYPE_PREFLIGHT_V3.json','METADATA_PREFLIGHT_V2.json'):
    asset('08_scientific_revision_history',science/name,'history/scientific/'+name)

for name in ('completion_ndu_control_transport_v2.py','completion_control_transport_revision_v2.patch',
             'COMPLETION_TRANSPORT_CANDIDATE_V2.json','qualify_completion_supervisor_v2.py',
             'completion_supervisor_fixture_revision_v2.json'):
    asset('09_transport_and_supervision',LOCAL/name,'transport/'+name)
asset('09_transport_and_supervision',LOCAL/'completion_control_bundle_v1/BUNDLE_FREEZE_V1.json','transport/BUNDLE_FREEZE_V1.json')
asset('10_transport_failure_history',LOCAL/'completion_ndu_control_transport_v1.py','history/transport/transport_c5f4_unexecuted.py')
asset('10_transport_failure_history',LOCAL/'qualify_completion_supervisor_v1.py','history/transport/qualify_completion_supervisor_v1.py')
for path in sorted((LOCAL/'completion_control_transport_history_v1').iterdir()):
    if path.is_file():asset('10_transport_failure_history',path,'history/transport/direct_tree/'+path.name)
for name in ('completion_control_transport_tree_fixture_v3_LOCAL.json','completion_control_transport_tree_fixture_v4_LOCAL.json'):
    asset('10_transport_failure_history',LOCAL/name,'history/transport/direct_tree/'+name)
for version in ('v1','v2'):
    folder=LOCAL/('completion_supervisor_fixture_local_'+version)
    asset('11_supervisor_actual_fixtures',folder/'QUALIFICATION.json','transport/fixtures_'+version+'/QUALIFICATION.json')
    for case in ('normal','exit7','orphan_writer','timeout_writer'):
        asset('11_supervisor_actual_fixtures',folder/case/'SUPERVISOR_RECEIPT.json','transport/fixtures_'+version+'/'+case+'/SUPERVISOR_RECEIPT.json')

outer=REVIEW/'outer_evidence'
for name in ('ROG_SUPERVISOR_V2.py','ROG_CONFIG.json','ROG_OUTER_REVISION_V2.patch','ROG_OUTER_REVISION_V2.json','PREPARE_RECEIPT.json','ROG_SUPERVISOR.py'):
    entry('12_actual_rog_outer',STAGE+'/execution/completion_control_rog_transport_v1/'+name,'transport/rog/'+name,identity(outer/name))
for name in ('HEPTA_EXECUTION_START_RAW.json','HEPTA_EXECUTION_STATUS_RAW.json','ARTIFACT_REVIEWER.py','HEPTA_ARTIFACT_REVIEW_STATUS_RAW.json'):
    entry('06_actual_common',ACTUAL+'/'+name,'actual_rog_v1/'+name,identity(outer/name))
entry('06_actual_common',ACTUAL+'/ARTIFACT_REVIEW.json','actual_rog_v1/ARTIFACT_REVIEW.json',identity(REVIEW/'ARTIFACT_REVIEW.json'))
bundle=STAGE+'/natural_inputs/completion_ndu_control_v1/transport_bundle_v1'
for name in ('PRIVATE_PROFILE_COMPATIBILITY.json','ROG_PRIVATE_INPUTS_V1.json','MATERIALIZATION_RECEIPT_V1.json'):
    relative='routing/'+name if name.startswith('PRIVATE_PROFILE') else name
    target=relative if name.startswith('PRIVATE_PROFILE') else 'transport/'+name
    entry('13_route_and_materialization',bundle+'/'+relative,target,identity(outer/name))

ensure_unique=[r['repo_path'] for r in entries]
assert len(set(ensure_unique))==len(ensure_unique)
groups=[]
for group in sorted({r['group'] for r in entries}):
    rows=sorted((r for r in entries if r['group']==group),key=lambda r:r['repo_path'])
    groups.append(dict(name=group,commit_message='research: preserve completion NDU '+group.split('_',1)[1].replace('_',' '),files=rows))
manifest=dict(schema='hepta.completion-publication-groups.v1',target_prefix=PREFIX,
    source_snapshot_count=32,actual_result_count=sum(r['repo_path'].startswith(PREFIX+'/actual_rog_v1/results/') for r in entries),
    total_files=len(entries),total_bytes=sum(r['bytes'] for r in entries),groups=groups,
    no_private_payload=True,no_native_binary=True,no_zip_duplication=True,
    scientific_source_exact_bytes=True,source_snapshot_preserves_original_relative_imports=True,
    historical_v1_v2_full_sources_retained_on_rog=True,
    historical_v1_v2_reconstructible_from_frozen_v3_and_reverse_patches=True,
    original_source_packet_retained_on_rog_and_identified_by_bundle_freeze=True,
    publication_only_no_science_rerun=True)
destination=REVIEW/'PUBLICATION_GROUPS_V1.json'
destination.write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n')
print(json.dumps(dict(manifest=str(destination),identity=identity(destination),files=len(entries),
    total_bytes=manifest['total_bytes'],assets=len([p for p in ASSETS.rglob('*') if p.is_file()]),
    groups=[dict(name=g['name'],files=len(g['files'])) for g in groups])))
