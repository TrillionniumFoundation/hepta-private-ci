"""Complete compact delivery: preserve each phase's original bundles and receipts."""
import hashlib,json,zipfile
from pathlib import Path
B=Path(__file__).resolve().parent;W=B.parent;files={}
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def add(name,path):
    assert name not in files;files[name]=path.read_bytes()
for name in ['BIAS3_V4_RESULTS.zh.md','BIAS3_V4_RESULT.public.json','BIAS3_V4_DESIGN.zh.md',
    'BIAS3_V4_EXECUTION_ORIGIN.json','BIAS3_V4_FUNCTIONAL_QUALIFICATION.json',
    'BIAS3_V4_FUNCTIONAL_QUALIFICATION_initial.json','BIAS3_V4_QUALIFICATION_NOTE.zh.md']:
    add('reports/'+name,B/name)
for path in sorted((B/'bias3_v4').rglob('*.py')):add('source/'+path.relative_to(B/'bias3_v4').as_posix(),path)
for name in ['prepare_bias3_v4.py','build_bias3_v4_next.py','execute_bias3_v4_local_stage.py',
    'qualify_bias3_v4.py','summarize_bias3_v4.py','pack_bias3_v4.py']:
    add('host/'+name,B/name)
for path in sorted((B/'cloud_bias3_v4_programs').iterdir()):add('initial_packet/'+path.name,path)
for phase in ('programs','select','materialize','evaluate'):
    folder=B/'bias3_v4_local_run'/phase
    for path in sorted((folder/'results').iterdir()):add('stages/'+phase+'/outputs/'+path.name,path)
    for name in ['LOCAL_STAGE_COMPLETE.json',phase+'.stdout',phase+'.stderr']:add('stages/'+phase+'/'+name,folder/name)
    if phase!='programs':
        for name in ['REQUEST.json','private-inputs.json','UPLOAD_IDENTITIES.json']:
            add('stages/'+phase+'/input_metadata/'+name,B/('cloud_bias3_v4_'+phase)/name)
for name in ['V4_STATIC_REVIEW.zh.md','V4_STATIC_REVIEW.json','V4_RESULT_AUDIT.json','audit_existing_v4_results.py']:
    add('independent/'+name,W/'head147_contract_review'/name)
for name in ['v4_final_resource_readiness.private.json','research_publication_v4_preregistration.json']:
    add('evidence/'+name,W/'evidence'/name)
files['README.txt']=('Bias3 v4: five fixed no-fit original-E6 programs. Selected candidate failed mean and was rolled back.\n'
    'Read reports/BIAS3_V4_RESULTS.zh.md and the complete public JSON first.\n'
    'All original scientific stage bundles and receipts are in stages/<phase>/outputs/.\n'
    'Extract the evaluate core.zip and checkpoints.zip together to reconstruct the complete final experiment directory.\n'
    'Earlier bundles preserve pre-rollback snapshots and the exact phase chain.\n'
    'Derived later input archives equal the previous stage output archives; their pins are in input_metadata.\n'
    'Independent audit was read-only, with no new Actor/world/fitting. No production adoption.\n').encode()
manifest={'schema':'hepta-bias3-v4-publication-map','scientific_protocol':pin((B/'bias3_v4_prepared/PROTOCOL.json').read_bytes()),
    'preregistration_commit':'6d5a8bf82d759059b71fd3bceec0faa4602bfeb6',
    'members':{name:pin(raw) for name,raw in sorted(files.items())},
    'contains_complete_checkpoint_and_results':True,'contains_all_four_original_stage_bundles':True,
    'no_new_scientific_execution_during_packaging':True}
raw=(json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode();files['PUBLICATION_MAP.json']=raw
archive=B/'Hepta_WSP_Bias3_V4_Complete_20261225.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for name,data in sorted(files.items()):
        info=zipfile.ZipInfo(name,date_time=(2026,12,25,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
        info.external_attr=0o100600<<16;z.writestr(info,data)
with zipfile.ZipFile(archive) as z:
    assert set(z.namelist())==set(files)
    for name,data in files.items():assert z.read(name)==data
manifest['archive']=pin(archive.read_bytes());manifest['archived_manifest']=pin(raw)
with (B/'BIAS3_V4_PUBLICATION_MANIFEST.json').open('x') as f:json.dump(manifest,f,sort_keys=True,indent=2);f.write('\n')
print(json.dumps({'archive':str(archive),'identity':manifest['archive'],'members':len(files),'complete_member_byte_verification':True}))
