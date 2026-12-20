"""Package already saved bytes only. Does not import or execute scientific sources."""
from pathlib import Path
import base64, hashlib, io, json, zipfile, zlib
ROOT=Path('/workspace/library-files/.scratch/hepta-private-ci-722d298732ac')
P=ROOT/'continuous_policy_two_stage_torch_v1'
TASK='/home/qian-qi/HeptaRuntimeTasks/ndu-two-stage-index3-torch-saved-nodes-20261218-v1'
PYTHON='/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python'
def ident(b):
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),
            'git_blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}
def enc(o):
    return (json.dumps(o,sort_keys=True,separators=(',',':'),ensure_ascii=False)+'\n').encode()
def put(n,o):
    (P/n).write_bytes(enc(o))
spec=json.loads((P/'INPUT.json').read_text())
run=json.loads((P/'RUN.json').read_text())
zipraw=(ROOT/'shared_policy_ndu_training_v1/original_inputs_v2.zip').read_bytes()
with zipfile.ZipFile(io.BytesIO(zipraw)) as z:
    tree=z.read('neural_media_tree.original.py')
paths={
'codec':ROOT/'p50_tree_controller_adapter_v1/dependencies/neural_media_codecs.py',
'model':ROOT/'p50_tree_controller_adapter_v1/dependencies/neural_media_model.py',
'adjoint':ROOT/'recursive_ndu_adjoint_v1/recursive_ndu_adjoint.py',
'producer_source':ROOT/'continuous_policy_two_stage_head_v1/search_two_stage_head.py',
'producer_candidates':ROOT/'continuous_policy_two_stage_head_v1/actual_one/CANDIDATES.json',
'producer_result':ROOT/'continuous_policy_two_stage_head_v1/actual_one/RESULT.json',
'producer_normal':ROOT/'continuous_policy_two_stage_head_v1/ROOT_NORMAL.json',
'independent_report':ROOT/'continuous_policy_two_stage_audit_v1/actual_one/REPORT.json',
'independent_final':ROOT/'continuous_policy_two_stage_audit_v1/actual_one/FINAL.json',
'runtime_lock':ROOT/'p50_tree_controller_adapter_v1/runtime_lock.original.json',
'constructor_source':ROOT/'continuous_policy_two_stage_f32_v1/construct_policy.py',
'candidate_record':ROOT/'continuous_policy_two_stage_f32_v1/actual_one/CANDIDATE.json',
'candidate_words':ROOT/'continuous_policy_two_stage_f32_v1/actual_one/POLICY_CANDIDATE.f32le'}
payloads=[];origins=[]
def payload(n,b,origin):
    row={'name':n,**ident(b)}
    payloads.append({**row,'encoding':'base64' if n.endswith(('.zip','.f32le')) else 'utf-8',
                     'content':base64.b64encode(b).decode() if n.endswith(('.zip','.f32le')) else b.decode()})
    origins.append({**row,'local_origin':str(origin)})
for role,pin in spec['inputs'].items():
    if role=='checkpoint':
        continue
    if role=='tree':
        body=tree;origin='original_inputs_v2.zip!neural_media_tree.original.py'
    elif role=='training_bundle':
        body=zipraw;origin=ROOT/'shared_policy_ndu_training_v1/original_inputs_v2.zip'
    else:
        origin=paths[role];body=origin.read_bytes()
    assert len(body)==pin['bytes'] and hashlib.sha256(body).hexdigest()==pin['sha256'],role
    payload(Path(pin['path']).relative_to(TASK).as_posix(),body,origin)
for n in ['INPUT.json','RUN.json','launch.py','validate_index3.py']:
    payload(n,(P/n).read_bytes(),P/n)
for n,f in [('provenance/constructor.RECEIPT.json',ROOT/'continuous_policy_two_stage_f32_v1/actual_one/RECEIPT.json'),
            ('provenance/constructor.ROOT_NORMAL.json',ROOT/'continuous_policy_two_stage_f32_v1/ROOT_NORMAL.json')]:
    payload(n,f.read_bytes(),f)
assert len(payloads)==21
config={'schema':'hepta.two-stage-index3.torch-stage-input.v1','task_root':TASK,'payloads':payloads,
        'runner':run['runner'],'science_input':run['science_input'],
        'checkpoint_source':'/home/qian-qi/HeptaRuntimeTasks/ndu-shared-audio-fixed55-f32-desktop-20261218-v1/run_01/checkpoints/incumbent.f32le',
        'checkpoint_pin':{'bytes':3308492,'sha256':'677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8'}}
expanded=enc(config);compressed=zlib.compress(expanded,9)
wire=enc({'schema':'hepta.two-stage-index3.torch-stage-wire.v1','compression':'zlib-single-stream',
          'compressed':ident(compressed),'expanded':ident(expanded),'payload_base64':base64.b64encode(compressed).decode()})
print(json.dumps({'measured_expanded_bytes':len(expanded),'measured_wire_bytes':len(wire)}))
assert len(expanded)<=2<<20 and len(wire)<=1<<20
(P/'STAGE_INPUT.expanded.json').write_bytes(expanded);(P/'STAGE_INPUT.json').write_bytes(wire)
put('TRANSPORT_ORIGINS.json',{'payloads':origins,'copied_checkpoint':config['checkpoint_source'],
    'checkpoint_pin':config['checkpoint_pin'],'expanded':ident(expanded),'compressed':ident(compressed),'wire':ident(wire)})
stage=(P/'stage.py').read_text()
stageproc={'host':'desktop','executable':PYTHON,
    'args':['-I','-S','-B','-u','-c',stage,'--source-sha256',ident(stage.encode())['sha256'],
            '--input-sha256',ident(wire)['sha256']],
    'stdin':wire.decode(),'cwd':'/home/qian-qi/HeptaRuntimeTasks',
    'idempotency_key':'ndu-two-stage-index3-torch-saved-nodes-stage-v1',
    'cpu_quota_percent':100,'memory_max_bytes':128<<20,'nice':15,'timeout_seconds':110}
put('STAGE_PROCESS.json',stageproc)
science={'host':'desktop','executable':PYTHON,
    'args':['-I','-S','-B','-u',TASK+'/launch.py','--source-sha256',run['launcher']['sha256'],
            '--input-sha256',ident((P/'RUN.json').read_bytes())['sha256']],
    'stdin':(P/'RUN.json').read_text(),'cwd':TASK,
    'idempotency_key':'ndu-two-stage-index3-torch-saved-nodes-science-v1',
    'cpu_quota_percent':100,'memory_max_bytes':128<<20,'nice':15,'timeout_seconds':120}
put('SCIENCE_PROCESS.json',science)
print(json.dumps({'payload_count':len(payloads),'expanded_bytes':len(expanded),'compressed_bytes':len(compressed),
    'wire_bytes':len(wire),'wire_sha256':ident(wire)['sha256'],
    'stage_request_bytes':len((P/'STAGE_PROCESS.json').read_bytes()),
    'science_request_bytes':len((P/'SCIENCE_PROCESS.json').read_bytes())},sort_keys=True))
