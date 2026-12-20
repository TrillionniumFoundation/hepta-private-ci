"""Static source/metadata packaging only; no scientific module load or execution."""
from pathlib import Path
import base64
import hashlib
import json
import zlib

ROOT = Path('/workspace/library-files/.scratch/hepta-private-ci-722d298732ac')
OUT = ROOT/'recursive_event_promise_real_tree_v1'
OLD = ROOT/'p50_tree_controller_adapter_v1'
TASK = '/home/qian-qi/HeptaRuntimeTasks/ndu-fixed677d-promise-real-tree-v1'
PRIOR = '/home/qian-qi/HeptaRuntimeTasks/ndu-p50-dyadic64-real-tree-677d-v1'
PYTHON = '/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python'


def identity(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
            'git_blob':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()}


def dump(path, value):
    raw=(json.dumps(value,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n').encode()
    path.write_bytes(raw)
    return identity(raw)


def transform(before, replacements):
    stages=[];text=before
    for old,new in replacements:
        assert old in text,old[:120]
        offset=text.index(old);old_id=identity(text.encode())
        text=text[:offset]+new+text[offset+len(old):]
        stages.append({'before':old,'after':new,'offset_char':offset,
                       'before_identity':old_id,'after_identity':identity(text.encode())})
    reversed_text=text
    for r in reversed(stages):
        pos=r['offset_char'];assert reversed_text[pos:pos+len(r['after'])]==r['after']
        reversed_text=reversed_text[:pos]+r['before']+reversed_text[pos+len(r['after']):]
    assert reversed_text==before
    return text,{'schema':'hepta.literal-delta.v1','preimage':identity(before.encode()),
                 'postimage':identity(text.encode()),'forward_reverse_exact':True,'stages':stages}


# Freeze exact records for the two already-authored pending drivers, without imports.
for name,delta_name in [('runner.py','RUNNER_EXACT_DELTA'),('launch.py','LAUNCH_EXACT_DELTA')]:
    draft=json.loads((OUT/(delta_name+'.draft.json')).read_text())
    original=(OLD/name).read_text();current=original;stages=[]
    for r in draft['stages']:
        pos=r['offset_char'];assert current[pos:pos+len(r['before'])]==r['before']
        old_id=identity(current.encode());current=current[:pos]+r['after']+current[pos+len(r['before']):]
        stages.append({**r,'before_identity':old_id,'after_identity':identity(current.encode())})
    actual=(OUT/name).read_text()
    intermediate=actual;home_delta=None
    if name=='launch.py':
        home_delta=json.loads((OUT/'LAUNCH_HOME_INHERITANCE_EXACT_DELTA.json').read_text())
        assert identity(actual.encode())==home_delta['postimage']
        for r in reversed(home_delta['stages']):
            pos=r['offset_char'];assert intermediate[pos:pos+len(r['after'])]==r['after']
            intermediate=intermediate[:pos]+r['before']+intermediate[pos+len(r['after']):]
        assert identity(intermediate.encode())==home_delta['preimage']
    if current+'\n'==intermediate:
        stages.append({'before':'','after':'\n','offset_char':len(current),
                       'before_identity':identity(current.encode()),'after_identity':identity(intermediate.encode())})
        current=intermediate
    assert current==intermediate
    if home_delta:
        for r in home_delta['stages']:
            pos=r['offset_char'];assert current[pos:pos+len(r['before'])]==r['before']
            current=current[:pos]+r['after']+current[pos+len(r['before']):]
            stages.append(r)
    assert current==actual
    reverse=current
    for r in reversed(stages):
        pos=r['offset_char'];assert reverse[pos:pos+len(r['after'])]==r['after']
        reverse=reverse[:pos]+r['before']+reverse[pos+len(r['after']):]
    assert reverse==original
    dump(OUT/(delta_name+'.json'),{'schema':'hepta.literal-delta.v1','preimage':identity(original.encode()),
        'postimage':identity(current.encode()),'forward_reverse_exact':True,'stages':stages})

# Pure-data staging keeps the former bounded stdin and file/resource limits.
old=(OLD/'stage.py').read_text()
replacements=[
    ('ndu-p50-dyadic64-real-tree-677d-v1','ndu-fixed677d-promise-real-tree-v1'),
    ("START = time.monotonic()", "PRIOR = '/home/qian-qi/HeptaRuntimeTasks/ndu-p50-dyadic64-real-tree-677d-v1'\nBULKS = {'p64':'catalog_hidden_J_p64.json.gz',\n         'all_A':'catalog_hidden_J_all_A.json.gz',\n         'replay':'replay_hidden_J_unknown_preaction_error_rate.json.gz'}\nBULK_INBOX = {role:str(TASK)+'-input-'+name for role,name in BULKS.items()}\nSTART = time.monotonic()"),
    ('hepta.fixed677d.episode-tree-desktop-staging.v1','hepta.fixed677d.promise-tree-desktop-staging.v1'),
    ('hepta.fixed677d.episode-tree-stage-wire.v1','hepta.fixed677d.promise-tree-stage-wire.v1'),
    ('hepta.fixed677d.episode-tree-desktop-stage-input.v1','hepta.fixed677d.promise-tree-desktop-stage-input.v1'),
    ("== 14, 'fourteen frozen payloads'", "== 23, 'twenty-three frozen payloads'"),
    ("cap = (1 << 20) if item['name'] == 'archives/controller_data.zip' else 131072", "cap = (1 << 20) if item['name'] == 'archives/controller_data.zip' else (262144 if item['name'] == 'data/audit.json' else 131072)"),
    ("'evidence/runtime_lock.original.json', 'archives/controller_data.zip'}", "'evidence/runtime_lock.original.json', 'archives/controller_data.zip', 'data/audit.json'}\n    expected |= {'evidence/assembly_'+role+'.json' for role in ('report','receipt','manifest','normal')}"),
    ("len(spec['sources']) == 7,\n         'only authorized seven-module staging namespace'", "len(spec['sources']) == 11,\n         'only authorized eleven-module staging namespace'"),
    ("{'controller','public_mapping','feature_mapping','exp_cache','archive'}", "{'controller','public_mapping','feature_mapping','exp_cache','archive','audit','real_tree_manifest'}"),
    ("    item = spec['data']['archive']", "    need(config['bulk_inbox'] == BULK_INBOX and set(spec['saved_bulk']) == set(BULKS),\n         'three fixed prior saved bulk inputs')\n    for role,name in BULKS.items():\n        pin=spec['saved_bulk'][role]\n        need(pin['path'] == str(TASK/'data/saved_menu'/name) and pin['bytes'] <= 1 << 20,\n             'one bounded original gzip file per normal upload')\n        body=read(BULK_INBOX[role],pin,1 << 20)\n        need(hashlib.sha1(b'blob '+str(len(body)).encode()+b'\\0'+body).hexdigest() == pin['git_blob'],\n             'uploaded original gzip full identity')\n        write('data/saved_menu/'+name,body,1 << 20)\n    manifest_pin=spec['data']['real_tree_manifest']\n    need(manifest_pin['path'] == PRIOR+'/run_01/ARTIFACT_MANIFEST.json', 'original successful tree manifest')\n    manifest=parse(read(manifest_pin['path'],manifest_pin))\n    rows={row['name']:row for row in manifest['files']}\n    need(manifest['complete'] is True and manifest['expected_success_file_count_including_manifest'] == 38\n         and len(spec['graphs']) == 22 and sum(row['bytes'] for row in spec['graphs']) == 45538452,\n         'prior complete physical graphs')\n    for index,row in enumerate(spec['graphs']):\n        member=f'graphs/column_{index:02d}.json'\n        need(row['member'] == member and row['path'] == PRIOR+'/run_01/'+member\n             and {key:row[key] for key in ('bytes','sha256','git_blob')} ==\n                 {key:rows[member][key] for key in ('bytes','sha256','git_blob')},\n             'closed original physical graph role')\n        read(row['path'],row)\n    item = spec['data']['archive']"),
    ('hepta.fixed677d.episode-tree-existing-desktop-runtime.v1','hepta.fixed677d.promise-tree-existing-desktop-runtime.v1'),
    ("len(WRITES) == 95", "len(WRITES) == 107"),
    ("'95 observed files before final staging report, no extracted59 or dev inputs'", "'107 observed files before final staging report, no extracted59 or dev inputs'"),
]
stager,delta=transform(old,replacements)
(OUT/'stage.py').write_text(stager)
dump(OUT/'STAGE_EXACT_DELTA.json',delta)

source_paths={
 'dyadic64_controller':OLD/'dependencies/dyadic64_controller.py',
 'neural_media_codecs':OLD/'dependencies/neural_media_codecs.py',
 'neural_media_model':OLD/'dependencies/neural_media_model.py',
 'episode_policy_adapter':OLD/'episode_policy_adapter.py',
 'worker_helpers':OLD/'dependencies/worker_helpers.py',
 'recursive_event_ndu':ROOT/'recursive_event_promise_bridge_v3/recursive_event_ndu.py',
 'promise_event_compiler':ROOT/'recursive_event_promise_completion_budget_v1/actual_saved_one/source_originals/promise_event_compiler.py',
 'promise_event_adapter':ROOT/'recursive_event_promise_bridge_v3/promise_event_adapter.py',
 'neural_media_tree_promise':ROOT/'recursive_event_promise_bridge_v3/neural_media_tree_promise.py',
 'promise_tree_caller':ROOT/'recursive_event_promise_bridge_v3/promise_tree_caller.py',
 'promise_cohort_caller':OUT/'promise_cohort_caller.py',
}
runner=(OUT/'runner.py').read_text()
sources={}
for name,path in source_paths.items():
    pin=identity(path.read_bytes());assert '"'+name+'": "'+pin['git_blob']+'"' in runner
    sources[name]={'path':TASK+'/sources/'+name+'.py',**pin}
old_spec=json.loads((OLD/'INPUT.json').read_text())
spec=json.loads(json.dumps(old_spec).replace(PRIOR,TASK))
spec.update(schema='hepta.fixed677d.promise-tree-desktop-input.v1',sources=sources)
spec['limits'].update(dependency_work_wall_seconds_from_source_start=100,dependency_need_functions_unchanged=True)
spec['schedule'].pop('recursive_evaluator_calls')
spec['schedule'].update(recursive_evaluator_calls_during_physical_generation=0,
    pre_forward_catalogue_evaluations=2,pre_forward_R_aggregate_cap=864,actual_event_records=2794,
    actual_visibility='hidden_J',actual_probability_mode='unknown_preaction_error_rate')
data_root=ROOT/'recursive_event_promise_bridge_v3/data-originals'
spec['data']['audit']={'path':TASK+'/data/audit.json',**identity((data_root/'audit.json').read_bytes())}
spec['data']['real_tree_manifest']={'path':PRIOR+'/run_01/ARTIFACT_MANIFEST.json',
                                  **identity((data_root/'real_tree_manifest.json').read_bytes())}
for name,pin in spec['data'].items():assert '"'+name+'": "'+pin['git_blob']+'"' in runner
manifest=json.loads((data_root/'real_tree_manifest.json').read_text());rows={r['name']:r for r in manifest['files']}
spec['graphs']=[]
for i in range(22):
    member=f'graphs/column_{i:02d}.json';p=data_root/member;pin=identity(p.read_bytes())
    assert pin=={k:rows[member][k] for k in pin}
    spec['graphs'].append({'path':PRIOR+'/run_01/'+member,'member':member,**pin})
asm=ROOT/'recursive_event_promise_staged_menu_assembly_v3'
assembly_paths={r:asm/('ROOT_NORMAL.json' if r=='normal' else 'actual_saved_one/'+n) for r,n in
 [('report','REPORT.json'),('receipt','RECEIPT.json'),('manifest','ARTIFACT_MANIFEST.json'),('normal','ROOT_NORMAL.json')]}
spec['assembly']={}
for role,path in assembly_paths.items():
    pin=identity(path.read_bytes());assert '"'+role+'": "'+pin['git_blob']+'"' in runner
    spec['assembly'][role]={'path':TASK+'/evidence/assembly_'+role+'.json',**pin}
old_bulk_manifest=json.loads((ROOT/'recursive_event_promise_completion_budget_v1/actual_saved_one/ARTIFACT_MANIFEST.json').read_text())
old_bulk_rows={r['name']:r for r in old_bulk_manifest['files']}
bulk_names={'p64':'catalog_hidden_J_p64.json.gz','all_A':'catalog_hidden_J_all_A.json.gz',
            'replay':'replay_hidden_J_unknown_preaction_error_rate.json.gz'}
spec['saved_bulk']={}
uploads=[]
for role,name in bulk_names.items():
    local=asm/'actual_saved_one'/name;pin=identity(local.read_bytes());r=old_bulk_rows[name]
    assert pin=={k:r[k] for k in pin};assert len(local.read_bytes()) <= 1 << 20
    spec['saved_bulk'][role]={'path':TASK+'/data/saved_menu/'+name,**pin,'decoded':r['decoded']}
    request={'host':'desktop','path':TASK+'-input-'+name,'expected_version':'absent',
             'data_base64':base64.b64encode(local.read_bytes()).decode()}
    request_path=OUT/('CREATE_BULK_'+role+'.json');request_pin=dump(request_path,request)
    uploads.append({'role':role,'source_local':str(local),'source':pin,'target':request['path'],
        'tool':'mcp__codex_apps__h_binary_write','expected_version':'absent',
        'request_path':str(request_path),'request':request_pin})
caps={f'graphs/column_{i:02d}.json.gz':4 << 20 for i in range(22)}
caps.update({'evidence/catalog_hidden_J_'+name+'.json.gz':1 << 20 for name in ('p64','all_A')})
caps.update({'RESULT.json':1 << 20,'source.original.py':65536,'input.original.json':65536,
 'source_manifest.json':65536,'input_admission.json':262144,'verification.json':262144,
 'runtime_resources.json':131072,'process_receipt.json':131072,'ARTIFACT_MANIFEST.json':131072})
caps.update({'source_originals/'+name+'.py':65536 for name in sources})
assert len(caps)==44 and sum(caps.values())==97255424
spec['output_caps']=caps
input_pin=dump(OUT/'INPUT.json',spec);assert input_pin['bytes']<=65536
runner_pin=identity((OUT/'runner.py').read_bytes());launch_pin=identity((OUT/'launch.py').read_bytes())
run=json.loads((OLD/'RUN.json').read_text())
run=json.loads(json.dumps(run).replace(PRIOR,TASK).replace('hepta-p50-dyadic64-real-tree-677d-v1.service','hepta-fixed677d-promise-real-tree-v1.service'))
run.update(schema='hepta.fixed677d.promise-tree-desktop-carrier-run.v1',runner=runner_pin,
           launcher=launch_pin,science_input=input_pin,science_resources=spec['limits'],science_evaluation_schedule=spec['schedule'])
run_pin=dump(OUT/'RUN.json',run);assert run_pin['bytes']<=32768
science=json.loads((OLD/'SCIENCE_PROCESS.json').read_text())
science.update(args=['-I','-S','-B','-u',TASK+'/launch.py','--source-sha256',launch_pin['sha256'],
                     '--input-sha256',run_pin['sha256']],cwd=TASK,
               idempotency_key='ndu-fixed677d-promise-real-tree-science-v1',stdin=(OUT/'RUN.json').read_text())
dump(OUT/'SCIENCE_PROCESS.json',science)
dump(OUT/'STAGE_UPLOADS.json',{'schema':'hepta.fixed677d.promise.original-bulk-uploads.v1',
    'executed':False,'ROOT_only':True,'uploads':uploads,'all_three_originals_required':True,
    'unknown_write_then_file_info_same_path_no_blind_retry':True})
payload_paths={'runner.py':OUT/'runner.py','INPUT.json':OUT/'INPUT.json','launch.py':OUT/'launch.py',
 'RUN.json':OUT/'RUN.json','BANK_FILES.json':OLD/'BANK_FILES.json',
 'evidence/runtime_lock.original.json':OLD/'runtime_lock.original.json',
 'archives/controller_data.zip':OLD/'metadata_bundle.zip','data/audit.json':data_root/'audit.json'}
payload_paths.update({'sources/'+name+'.py':path for name,path in source_paths.items()})
payload_paths.update({'evidence/assembly_'+name+'.json':path for name,path in assembly_paths.items()})
assert len(payload_paths)==23
payloads=[{'name':name,**identity(path.read_bytes()),'base64':base64.b64encode(path.read_bytes()).decode()}
          for name,path in sorted(payload_paths.items())]
old_stage=json.loads((OLD/'STAGE_INPUT.expanded.json').read_text())
expanded={k:v for k,v in old_stage.items() if k!='payloads'}
expanded.update(schema='hepta.fixed677d.promise-tree-desktop-stage-input.v1',task_root=TASK,
    runner=runner_pin,science_input=input_pin,payloads=payloads,
    bulk_inbox={r: TASK+'-input-'+n for r,n in bulk_names.items()})
expanded_pin=dump(OUT/'STAGE_INPUT.expanded.json',expanded);expanded_raw=(OUT/'STAGE_INPUT.expanded.json').read_bytes()
assert len(expanded_raw)<=2 << 20
compressed=zlib.compress(expanded_raw,6);assert zlib.decompress(compressed)==expanded_raw
wire={'schema':'hepta.fixed677d.promise-tree-stage-wire.v1','compression':'zlib-single-stream',
      'compressed':identity(compressed),'expanded':expanded_pin,'payload_base64':base64.b64encode(compressed).decode()}
wire_pin=dump(OUT/'STAGE_INPUT.json',wire);assert wire_pin['bytes']<=1 << 20
stage_pin=identity((OUT/'stage.py').read_bytes())
create={'host':'desktop','path':TASK+'-stage.py','expected_version':'absent',
        'data_base64':base64.b64encode((OUT/'stage.py').read_bytes()).decode()}
dump(OUT/'CREATE_STAGE.json',create)
stage_process=json.loads((OLD/'STAGE_PROCESS.json').read_text())
stage_process.update(args=['-I','-S','-B','-u',TASK+'-stage.py','--source-sha256',stage_pin['sha256'],
                          '--input-sha256',wire_pin['sha256']],
    idempotency_key='ndu-fixed677d-promise-real-tree-stage-v1',stdin=(OUT/'STAGE_INPUT.json').read_text())
dump(OUT/'STAGE_PROCESS.json',stage_process)
dump(OUT/'LOCAL_BINDINGS.json',{'schema':'hepta.fixed677d.promise.static-bindings.v1',
    'science_sources':{name:{'local':str(path),**identity(path.read_bytes())} for name,path in source_paths.items()},
    'stage_payloads':{name:{'local':str(path),**identity(path.read_bytes())} for name,path in payload_paths.items()},
    'stage_source':stage_pin,'runner_source':runner_pin,'launcher_source':launch_pin,
    'science_input':input_pin,'run_input':run_pin,'stage_wire':wire_pin,'stage_expanded':expanded_pin,
    'stage_compressed':identity(compressed),'uploads_total_bytes':sum(x['source']['bytes'] for x in uploads),
    'stage_inline_payload_bytes':sum(r['bytes'] for r in payloads),
    'stage_pre_report_file_count':107,'source_AST_import_compile_or_scientific_execution':False,
    'normal_H_or_cloud_or_browser_calls':0,'Git_ref_mutations':0})
print(json.dumps({'source':stage_pin,'runner':runner_pin,'launcher':launch_pin,
                 'INPUT':input_pin,'RUN':run_pin,'stage_wire':wire_pin,'stage_expanded':expanded_pin,
                 'uploads':len(uploads),'payloads':len(payloads),'scientific_calls':0},sort_keys=True))
