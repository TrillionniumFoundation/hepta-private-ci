"""Create source metadata/templates; never import producer or candidate modules."""
import ast
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
REMOTE='/home/qian-qi/HeptaRuntimeTasks/ndu-modal4-prospective-windows-29c21622-20261226-v2'
def raw(value):return (json.dumps(value,sort_keys=True,indent=2,ensure_ascii=True)+'\n').encode()
def put(name,value):
    p=ROOT/name;p.parent.mkdir(parents=True,exist_ok=True)
    expected=raw(value)
    if p.exists():
        previous=p.read_bytes()
        if previous==expected:return pin(p)
        if len(previous)>=len(expected) or not expected.startswith(previous):
            raise ValueError('Existing metadata is not the exact failed write prefix: '+name)
        backup=p.with_name(p.name+'.ENOSPC_PARTIAL.original')
        p.rename(backup)
    with p.open('xb') as f:f.write(expected)
    return pin(p)
def pin(p):
    b=p.read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

expected={
'fresh_private_window.py':'08d4b7b3f43e2276a23738009ece9f19503f038277bb6cce775a52d43bed2dc5',
'range_file.py':'7b538183e3d4d5a613fee15b1db92164fb2170ccc782ab908f4055ceadbd0978',
'range_resumable.py':'3197b2766f8e2b35a4d6347a9f944b03ba9500ea98cc304f0861791436829956',
'fresh_io.py':'cea1eaa283138a7c9ab484730b1b1c0b71fdd79a48beb88e1dac6072dd272ca4',
'range_cohort_runtime.py':'3d61b750da8604114504470cbb28ce80e9039ce4cbb947c8538c4691597e65a8',
'codec_probe.py':'974005af72026e5fea5de4f528d1e381d9d0dbd249a3c89382d9222748f22eb8',
'CODEC_INSTALL_PLAN.json':'f2fa1b393393a0aa8d7ba8f90563b7a12a895c1e7c91dcc1486eaa8586edb17b',
'CODEC_INPUT_original.json':'d4adf0398587b561b6cd8d18f4f15bf7d2d574463536cdba2e4e54231eed3a2a',
'NATIVE_EXTENSION.json':'38d903a857382e46a8f542111f4f471fca8a1869b62c3706d88c872860f3a672',
'range_window_once.py':'6276064685082df089d01b5059f503297438152a4229b6e36eef120efa6be1b7',
'epic_media_windows.py':'abab7d58aace1dd9906735620c7b22a5beecb873766bf6f6fbfcc325b359e6e0',
'neural_media_codecs.py':'434853f1eee07fc0e66006516c7370045c3c4de9a62600c099bacefb773e744f'}
inherited={}
for name,sha in expected.items():
    p=ROOT/'source'/'vendor_window'/name;item=pin(p)
    assert item['sha256']==sha
    inherited['source/vendor_window/'+name]=item
put('INHERITANCE.json',{'files':inherited,'original_extraction_commit':'2d8e6e5cf45015a10f863017a2c2326cb463ebae',
    'range_recovery_source_manifest':'c36ab08aa3a11c1f9751ec9f7b220ea3060e5c8ff040fd5bc2cf88257c4b9d22',
    'old_private_selector_old_fixed_P25_entry_and_old_seed_are_not_called':True})
interpreter=json.loads((ROOT/'metadata'/'CODEC_ENVIRONMENT_PROJECTION.json').read_bytes())
phase_limits={'select':(180,360,32<<20),'head':(180,360,8<<20),
              'window':(1500,1680,256<<20),'collect':(600,780,16<<20)}
plan={'schema':'ndu.modal4.prospective-window-plan.v2','host':'desktop','remote_root':REMOTE,
    'executable':interpreter['invoked_python'],'executable_identity':interpreter['python'],
    'phase_limits':{k:{'work_seconds':a,'normal_seconds':b,'raw_and_archive_cap_each':c}
        for k,(a,b,c) in phase_limits.items()},'normal_cpu_quota_percent':100,'AS_and_normal_memory_bytes':2<<30,
    'CPU_soft_hard_seconds':[1200,1260],'preservation_alarm_reserve_seconds':120,
    'normal_additional_margin_seconds':60,'new_window_stages':7,'new_HEAD_requests':7,
    'new_codec_decode_requests':56,'new_observed_payloads':28,'new_private_target_payloads':28,
    'new_encoder_model_score_native_optimizer_calls':0,'automatic_replay':False,
    'all_limits_are_unmeasured_upper_bounds':True,'all_seven_or_preserved_failure':True,
    'checkpoint_export_actual_success_and_desktop_transport_required':True,
    'subsequent_GPU_and_N7_source_and_actual_admission_separate':True}
put('PLAN.json',plan)
members={}
for p in sorted((ROOT/'source').glob('*.py')):members[str(p.relative_to(ROOT))]=pin(p)
members.update(inherited)
for name in ('metadata/SEVEN_VIDEO_METADATA.json','metadata/CODEC_ENVIRONMENT_PROJECTION.json',
             'INHERITANCE.json','PLAN.json','PROTOCOL_ZH.md','PUBLIC_ABI_ZH.md'):
    members[name]=pin(ROOT/name)
manifest=put('SOURCE_MANIFEST.json',{'schema':'ndu.modal4.prospective-window-source.v2','files':members})
export={'root':None,'staged_root':REMOTE+'/checkpoint_export_original','transport_receipt':None,
    'job_id':None,'normal_key':None,'normal_originals':{k:None for k in ('request','start','status','logs')},
    'source_manifest_sha256':'9e46e4fb0b15e9150cf598ce8e18d146ac605640be5c581b4f5fb689ac55f268',
    'published_commit':None,'result':None,'receipt':None,'archive':None,'model_freeze':None}
phase_binding={'root':None,'job_id':None,'normal_key':None,
    'normal_originals':{k:None for k in ('request','start','status','logs')},
    'result':None,'receipt':None,'archive':None}
codec=json.loads((ROOT/'source/vendor_window/CODEC_INPUT_original.json').read_bytes())['window_input']
template_files=[]
for label,phase,ordinal in [('select','select',None),('head','head',None)]+[
        ('window_%02d'%i,'window',i) for i in range(7)]+[('collect','collect',None)]:
    key='ndu-prospective-seven-%s-first-29c21622-20261226-v2'%label
    binding={'schema':'ndu.modal4.prospective-window-binding.v2','phase':phase,'ordinal':ordinal,
        'normal_key':key,'checkpoint_export':export,'model_freeze_identity':None}
    if phase=='select':binding['annotations']=codec['annotations']
    if phase in ('head','window','collect'):binding['selection_job']=phase_binding
    if phase in ('window','collect'):binding['head_job']=phase_binding
    if phase=='window':binding['codec_environment']=codec['environment']
    if phase=='collect':binding['windows']=[dict(phase_binding) for _ in range(7)]
    bp='templates/ROOT_BINDING_%s.template.json'%label;put(bp,binding);template_files.append(bp)
    publication={'schema':'ndu.modal4.prospective-window-publication.v2','commit':None,
        'source_manifest_sha256':manifest['sha256'],'binding_sha256':None,'authorize_once':key,
        'source_full_readback_passed':False,'actual_checkpoint_export_and_mode_freeze_verified':False,
        'scientific_evaluation_or_training_authorized':False}
    pp='templates/ROOT_PUBLICATION_%s.template.json'%label;put(pp,publication);template_files.append(pp)
    args=['-I','-B',REMOTE+'/source/run_prospective_windows.py','--phase',phase]
    if ordinal is not None:args+=['--ordinal',str(ordinal)]
    args+=['--binding',REMOTE+'/ROOT_BINDING_%s.json'%label,'--binding-sha256','PENDING_ACTUAL_BINDING_SHA256',
        '--publication',REMOTE+'/ROOT_PUBLICATION_%s.json'%label,'--publication-sha256','PENDING_ACTUAL_PUBLICATION_SHA256',
        '--source-manifest',manifest['sha256'],'--published-commit','PENDING_ROOT_PUBLICATION',
        '--output',REMOTE+'/first_%s_v2'%label]
    request={'host':'desktop','executable':interpreter['invoked_python'],'args':args,'cwd':REMOTE,
        'idempotency_key':key,'cpu_quota_percent':100,'memory_max_bytes':2<<30,'nice':15,
        'timeout_seconds':phase_limits[phase][1],
        'env':{k:'1' for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS',
                             'NUMEXPR_NUM_THREADS','PYTHONDONTWRITEBYTECODE')}}
    rp='templates/PENDING_NORMAL_%s.json'%label;put(rp,request);template_files.append(rp)
put('templates/CHECKPOINT_TRANSPORT_RECEIPT.template.json',{
    'schema':'ndu.modal4.checkpoint-export-transport.v1','source_host':'rog','destination_host':'desktop',
    'original_root':None,'staged_root':REMOTE+'/checkpoint_export_original',
    'whole_original_archive_identity':None,'accepted_local_receipt':None,
    'accepted_normal_originals':{k:None for k in ('request','start','status','logs')},
    'no_model_replay_or_reserved_input_reads':False,
    'operator_actual_attempts_returns_and_destination_readbacks':None})
template_files.append('templates/CHECKPOINT_TRANSPORT_RECEIPT.template.json')
static=[]
for name,item in members.items():
    p=ROOT/name
    if p.suffix=='.py':
        t=ast.parse(p.read_bytes(),filename=name);compile(t,name,'exec');static.append(name)
report=put('STATIC_REPORT.json',{'schema':'ndu.modal4.prospective-window-static.v2',
    'passed':True,'source_manifest':manifest,'exact_inherited_members':len(inherited),
    'AST_compile_only_files':static,'candidate_imports':0,'producer_function_calls':0,
    'new_CSV_media_target_embedding_model_reads':0,'new_source_metadata_environment_reads_only':True,
    'all_new_python':['source/'+p.name for p in sorted((ROOT/'source').glob('*.py'))],
    'normal_source_preparation_not_performed':True})
delivery={name:pin(ROOT/name) for name in (*members,'SOURCE_MANIFEST.json','STATIC_REPORT.json',*template_files)}
delivery['CODEC_ENVIRONMENT_READ.tool.json']=pin(ROOT/'CODEC_ENVIRONMENT_READ.tool.json')
delivery_pin=put('DELIVERY_MANIFEST.json',{'schema':'ndu.modal4.prospective-window-delivery.v2','files':delivery})
put('HANDOFF.json',{'schema':'ndu.modal4.prospective-window-handoff.v2','status':'SOURCE_ONLY_FROZEN_NO_EXECUTION',
    'root':str(ROOT),'source_manifest':manifest,'source_members':len(members),
    'delivery_manifest':delivery_pin,'static_report':report,'new_python':7,'inherited_originals':12,
    'AST_compile_only':len(static),'new_CSV_media_target_or_model_calls':0,
    'current_real_blockers':['B2 actual success and independent complete admission',
        'actual checkpoint/mode export and desktop original-byte transport',
        'root source review/publication/normal authorization for each stage',
        'future GPU actual28 F32 producer and N7 actual generation/readback/target-consumer admission'],
    'upstream_GPU_contract_file':'PUBLIC_ABI_ZH.md','separate_N7_wrapper_in_progress':True,
    'prior_bridge_V1_and_A_R_B_frozen_sources_not_modified':True,
    'no_remote_START_or_Git_mutation':True})
print(json.dumps({'source':manifest,'members':len(members),'AST':len(static),'delivery':delivery_pin,
    'handoff':pin(ROOT/'HANDOFF.json')},sort_keys=True))
