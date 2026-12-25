"""Stage unchanged auditor and fixed checkpoints; 0 Actor, optimizer or DP."""
from pathlib import Path
import ast,copy,difflib,hashlib,io,json,zipfile
ROOT=Path('/tmp/wsp601614-original-actor-audit-pair-20261218-v1')
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,msg):
    if not ok:raise ValueError(msg)
def raw(x):return json.dumps(x,sort_keys=True,indent=2,allow_nan=False).encode()+b'\n'
def put(p,b):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b)
def pin(path,n,h):
    b=Path(path).read_bytes();need((len(b),sha(b))==(n,h),'input pin '+path);return b
source=pin('/tmp/wsp601614-serialization-rescue-source-20261218-v1.private.zip',62818,'3a1ccf269efea3c335cb0a333d41f533c7c449f084703fbdac57c6307521f60c')
direct=pin('/tmp/wsp601614-serialization-direct-checkpoint-20261218-v1.private.zip',32938,'bd5d7222432fba4527016a8ea4ce224645986af0c48e68e1b52bde46bffb0b40')
trained=pin('/tmp/wsp601614-autograd-serialization-20261218-v1/SERIALIZATION_COMPLETE.private.zip',81074,'a38d1c984cd1df7b36f561dbe0b52cb97bc9e1cdabd6f6ce176edd75a82fe064')
observed_raw=pin('/tmp/wsp601614-original-observed-results-20261218-v1.json',5581,'51b9e3ca3b1c1343fd3b8d964411d3654a75b964d3443478e101d54afda7d5b2')
launcher=pin('/tmp/wsp601614-original_actor_audit_pair_20261218_v1.py',6848,'cd0b8fcd803d9583f5ea03d733551c06218fdb37e172a72b830ae09039e629a9')
manifest_path='/tmp/wsp2a7-matched161-complete-snapshot-v1/SCIENTIFIC_OUTPUT_MANIFEST.json'
pin(manifest_path,452520,'08dfa55d7572556e87145fb3a93a826c857a2729eb6174f171f9b43a6f88c585')
protected_path='/tmp/wsp601614-bp4-center-preflight-20261218-v1/output/PROTECTED_INPUTS.private.npz'
pin(protected_path,576308,'e175023ff8c0e68077f7dc2409a9430cd4af0951c67bedaf09b516aeab7362c8')
pin(str(Path(protected_path).parent/'RESULT.json'),2470,'ca6608780c6a7df8494e126652f581f0f311014d6b9351a5f82cb0c573a46e8d')
ast.parse(launcher.decode())
ROOT.mkdir(mode=0o700,exist_ok=False)
put(ROOT/'OBSERVED_RESULTS_RECOVERY.json',observed_raw)
put(ROOT/'AUDIT_LAUNCHER_FROZEN.py',launcher)
put(ROOT/'PREPARATION_SOURCE_FROZEN.py',Path(__file__).read_bytes())
observed=json.loads(observed_raw);bindings={};diffs={}
expected={'direct':'6c97919fcac25af82e61691c05e66ad2fa4dd101cedfcb6c63c0066a51ae9d95','autograd2048':'6641175e1ba2f967709db2db7ca8f0c0ea79f994bbafc133ba20f93d4fc9fefe'}
original_protocols={'direct':'9bd0c0262d114fe991e64f93a21ae750209269a57f42a22550932e8b99eca8e6','autograd2048':'fd3521ee4672185f28e936fe5730de69ac5fd0ecb09e81f502fda36803644430'}
for mode,archive in [('direct',direct),('autograd2048',trained)]:
    arm=ROOT/mode
    with zipfile.ZipFile(io.BytesIO(source)) as z:
        original=z.read('protocols/'+mode+'.json');need(sha(original)==original_protocols[mode],'original protocol pin')
        p=json.loads(original)
        need(len(p['source_pins'])==17,'complete source closure')
        for name,pn in p['source_pins'].items():
            b=z.read(name);need((len(b),sha(b))==(pn['bytes'],pn['sha256']),'source pin '+name)
            ast.parse(b.decode());put(arm/name,b)
        put(arm/'imported_planning/ORIGINAL_PROTOCOL_FROZEN.json',original)
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        checkpoint=z.read('output/CANDIDATE_FROZEN.safetensors');freeze=z.read('output/CANDIDATE_FREEZE.json')
        need((len(checkpoint),sha(checkpoint))==(17592,expected[mode]),'exact recovered original candidate')
        need(json.loads(freeze)['sha256']==expected[mode] and json.loads(freeze)['bytes']==17592,'freeze pin')
        if mode=='direct':
            repl=json.loads(z.read('output/PLAN_RESULT.json'));need(repl['planning_gate'] is False,'failed replay gate remains false')
            put(arm/'imported_planning/REPLAY_PLAN_RESULT.json',z.read('output/PLAN_RESULT.json'))
        else:
            ser=json.loads(z.read('output/SERIALIZATION_RESULT.json'))
            need(ser['status']=='ORIGINAL_CHECKPOINT_EXACT_SHA_RECOVERED','pure codec recovery')
            put(arm/'imported_planning/SERIALIZATION_RESULT.json',z.read('output/SERIALIZATION_RESULT.json'))
        put(arm/'imported_planning/CANDIDATE_FROZEN.safetensors',checkpoint);put(arm/'imported_planning/CANDIDATE_FREEZE.json',freeze)
    plan=observed[mode]['PLAN_RESULT']
    need(plan['candidate_sha256']==expected[mode] and plan['planning_gate'] is (mode=='autograd2048'),'permanent original observed gates')
    need(plan['protocol_sha256']==original_protocols[mode],'observed planning protocol')
    put(arm/'imported_planning/OBSERVED_PLAN_RESULT_RESERIALIZED.json',raw(plan))
    new=copy.deepcopy(p)
    new.update(execution_root=str(arm),data_root='/tmp/wsp2a7-matched161-recovery-v2',science_manifest_path=manifest_path,
        python_executable='/tmp/wsp2a7-matched161-environment-v1/venv/bin/python',
        execution_stage='original_platform_fixed_endpoint_audit_only',status='FROZEN_FIXED_EXISTING_ENDPOINT_BEFORE_ANY_ACTOR_AUDIT')
    new['protected_input']['path']=protected_path
    new['audit_binding']={'original_planning_protocol_sha256':original_protocols[mode],
        'permanent_original_planning_gate':plan['planning_gate'],'exact_original_checkpoint_sha256':expected[mode],
        'observed_original_result_source_sha256':sha(observed_raw),
        'plan_result_source_provenance':'Full parsed original result observed in tools before first ephemeral loss; reserialized for unchanged auditor interface. Original raw PLAN_RESULT bytes are not claimed recovered.',
        'same_checkpoint_restoration':'Exact SHA only. Original and disaster-replay costs are separately retained. No planning occurs in this stage.',
        'original_local_numeric_profile':'Retained unchanged in planning_numeric_profile; original desktop Actor profile still loaded from the original manifest and compared exactly by unchanged verifier.',
        'original_desktop_planning':'PAUSED_DO_NOT_RUN','fresh128':'Exposed, not read or used for selection.'}
    changed=[k for k in set(p)|set(new) if p.get(k)!=new.get(k)]
    need(set(changed)=={'execution_root','data_root','science_manifest_path','python_executable','execution_stage','status','protected_input','audit_binding'},'only declared audit-stage changes')
    for key in ('problem','direct','training','gates','scope','limits','target_expected_root_gain','source_pins'):
        need(new[key]==p[key],'unchanged science '+key)
    nr=raw(new);put(arm/'AUDIT_PROTOCOL_FROZEN.json',nr)
    diff=''.join(difflib.unified_diff(original.decode().splitlines(True),nr.decode().splitlines(True),fromfile=mode+'/original_local_protocol',tofile=mode+'/original_platform_audit_protocol'))
    put(arm/'AUDIT_STAGE_ONLY_DIFF.patch',diff.encode())
    bindings[mode]={'candidate_sha256':expected[mode],'original_planning_protocol_sha256':original_protocols[mode],
                    'audit_protocol_sha256':sha(nr),'original_planning_gate':plan['planning_gate']}
    diffs[mode]=changed
put(ROOT/'PREPARATION_RESULT.json',raw({'status':'READY_FOR_ROOT_REVIEW_NOT_LAUNCHED','source_files_per_arm':17,
    'actual_source_changes':0,'changed_protocol_fields':diffs,'counts':{'Actor':0,'solver':0,'backward':0,'value_DP':0,'new_worlds':0},
    'budgets_per_arm':{'Actor':71433,'exact_DP':322,'CPU_soft_hard':[180,180],'AS':4294967296,'supervisor_wall':200},
    'source_archive_sha256':sha(source),'direct_archive_sha256':sha(direct),'training_serialization_archive_sha256':sha(trained)}))
files={str(p.relative_to(ROOT)):{'bytes':p.stat().st_size,'sha256':sha(p.read_bytes())} for p in sorted(ROOT.rglob('*')) if p.is_file()}
review={'schema':'hepta.original-platform-fixed-endpoint-pair-audit.v1','status':'FROZEN_NOT_LAUNCHED',
    'execution_root':str(ROOT),'arms':['direct','autograd2048'],'bindings':bindings,'files':files,
    'launcher':{'bytes':len(launcher),'sha256':sha(launcher)},'counts_before_launch':{'Actor':0,'solver':0,'backward':0,'DP':0},
    'policy':'No fresh worlds, no optimizer, no checkpoint selection, no silent profile or original gate relaxation. Both finite endpoints are audited once independently of direct planning failure.'}
review_raw=raw(review);put(ROOT/'AUDIT_REVIEW_MANIFEST.json',review_raw)
print(json.dumps({'root':str(ROOT),'review_manifest':{'bytes':len(review_raw),'sha256':sha(review_raw)},'bindings':bindings,'files':len(files),'status':'READY_NOT_LAUNCHED'},sort_keys=True),flush=True)
