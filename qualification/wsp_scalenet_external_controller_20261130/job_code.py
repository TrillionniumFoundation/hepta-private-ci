"""Whole-object input and inline-config assembly for the frozen study only.

Weights remain complete private input files. Phase B admission is inline in
the code/config commitment, so it consumes no ninth input. No model is loaded.
"""
import io
import json
from pathlib import Path
import zipfile

import controller_io as C
import phase_receipts as P

BOOTSTRAP = '''import time
started = time.monotonic()
import hashlib,io,json,os,stat,sys,zipfile
from pathlib import Path
H = json.loads(HEADER_LITERAL)
def pin(b): return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def sync(p):
 f=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
 try: os.fsync(f)
 finally: os.close(f)
def write(p,b):
 f=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(f,'wb') as s: s.write(b);s.flush();os.fsync(s.fileno())
 sync(p.parent)
 if p.read_bytes()!=b: raise ValueError('bootstrap complete readback')
source=Path('inputs/SCIENCE_SOURCE.zip')
raw=source.read_bytes()
if pin(raw)!=H['bundle_pin']: raise ValueError('whole source input')
root=Path('source');root.mkdir(mode=0o700);sync(root.parent)
with zipfile.ZipFile(io.BytesIO(raw)) as z:
 if len(z.namelist())!=len(set(z.namelist())) or set(z.namelist())!=set(H['members']): raise ValueError('source members')
 for n,expected in H['members'].items():
  q=Path(n);info=z.getinfo(n)
  if q.is_absolute() or '..' in q.parts or str(q)!=n or info.is_dir() or stat.S_ISLNK(info.external_attr>>16) or info.flag_bits&1 or info.file_size>1048576: raise ValueError('source member shape')
  b=z.read(n)
  if pin(b)!=expected: raise ValueError('source member complete bytes')
  parent=root
  for part in q.parts[:-1]:
   parent=parent/part
   if not parent.exists(): parent.mkdir(mode=0o700);sync(parent.parent)
  write(root/q,b)
for n,b in H['inline_files'].items(): write(Path(n),b.encode('utf-8'))
write(Path('CONFIG.json'),H['config_raw'].encode('utf-8'))
write(Path('OWNER_REQUEST.json'),H['owner_request_raw'].encode('utf-8'))
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'): os.environ[k]='1'
os.environ['CUBLAS_WORKSPACE_CONFIG']=':4096:8'
os.environ['PYTHONDONTWRITEBYTECODE']='1'
print(json.dumps(dict(schema='hepta-scalenet-source-bootstrap-cost-v1',
 source_bundle_pin=H['bundle_pin'],source_members=len(H['members']),
 cumulative_self_cpu_seconds=time.process_time(),wall_after_first_time_import=time.monotonic()-started,
 cost_scope='Same-PID source setup before supervisor exec; CPU is included in subsequent supervisor self prefix',
 raw_setup_receipt_retained_in_original_stdout=True,model_calls=0)),flush=True)
os.execv(sys.executable,[sys.executable,'-B','-u','source/gpu_supervisor.py',
 'OWNER_REQUEST.json',str(H['owner_request_pin']['bytes']),H['owner_request_pin']['sha256'],'owner'])
'''


def source_bundle(root, protocol_raw, destination):
    protocol = C.strict_json(protocol_raw)
    members, content = {}, {}
    for name, expected in protocol['source_files'].items():
        q = Path(name)
        if q.is_absolute() or '..' in q.parts or str(q) != name:
            raise ValueError('exact bounded source member')
        content[name] = C.read(Path(root)/q, expected)
        members[name] = expected
    if 'PROTOCOL.json' in members or not {'entry.py','gpu_supervisor.py','parent_admission.py'} <= set(members):
        raise ValueError('complete integrated scientific source closure')
    content['PROTOCOL.json'] = protocol_raw
    members['PROTOCOL.json'] = C.pin(protocol_raw)
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_STORED) as z:
        for name in sorted(content):
            info = zipfile.ZipInfo(name, (1980,1,1,0,0,0))
            info.external_attr = 0o100600 << 16
            z.writestr(info, content[name])
    raw = output.getvalue()
    if len(raw) > 32 << 20:
        raise ValueError('complete scientific source bundle cap')
    return dict(path=str(destination), pin=C.save_bytes(destination, raw), members=members)


def input_item(name, item):
    p = item['pin']
    if not Path(item['path']).is_absolute() or type(p['bytes']) is not int or not 0 <= p['bytes'] <= 32 << 20:
        raise ValueError('official complete-object input path and extent')
    return dict(name=name, path=item['path'], **p)


def assemble(phase, arm, plan, protocol, bundle, folder, parents=None, admission=None):
    folder = C.new_dir(folder)
    inputs = [input_item('SCIENCE_SOURCE.zip', bundle),
        input_item('MODEL_SOURCE.py', plan['original_model_source']),
        input_item('PARENT.pt', plan['checkpoints'][arm])]
    config = dict(schema='hepta-scalenet-owned-execution-v1', phase=phase, arm=arm,
        protocol_path='source/PROTOCOL.json', protocol_sha256=plan['science']['protocol_sha256'],
        source_path='inputs/MODEL_SOURCE.py', checkpoint_path='inputs/PARENT.pt', output_path='science')
    inline = {}
    if phase == 'B':
        if parents is None or admission is None:
            raise ValueError('no B assembly before both original A admission')
        config.update(parent_admission_canonical=admission['raw'].decode(),
                      parent_admission_sha256=admission['pin']['sha256'], parents={})
        for key in ('full','noprice'):
            old = parents[key]
            obs_name, completion_name = 'A_'+key+'_OBSERVATIONS.zip', 'PARENT_'+key+'_PACKS.json'
            inputs.append(input_item(obs_name, dict(path=old['collected']['paths']['science/OBSERVATIONS.zip'],
                pin=old['collected']['file_pins']['science/OBSERVATIONS.zip'])))
            inline[completion_name] = old['science']['completion_raw'].decode()
            config['parents'][key] = dict(observations_path='inputs/'+obs_name,
                observations_pin=old['collected']['file_pins']['science/OBSERVATIONS.zip'],
                completion_path=completion_name, completion_pin=C.pin(old['science']['completion_raw']))
        old = parents[arm]['collected']
        inputs.append(input_item('A_selected_WEIGHTS.zip',
            dict(path=old['paths']['science/WEIGHTS.zip'], pin=old['file_pins']['science/WEIGHTS.zip'])))
        config['parents'][arm].update(weights_path='inputs/A_selected_WEIGHTS.zip',
                                     weights_pin=old['file_pins']['science/WEIGHTS.zip'])
    config_raw = C.canonical(config) + b'\n'
    request = dict(schema='hepta-scalenet-worker-request-v1', phase=phase, arm=arm,
        limits=dict(soft_cpu_seconds=3000,hard_cpu_seconds=3300,hard_wall_seconds=3300,provider_wall_seconds=3600),
        protocol_sha256=plan['science']['protocol_sha256'],
        source_closure_sha256=plan['science']['source_closure_sha256'], runtime=plan['runtime'],
        python_executable_pin=protocol['science_profile']['python_executable'],
        entry=dict(path='source/entry.py', pin=protocol['source_files']['entry.py']),
        config=dict(path='CONFIG.json', pin=C.pin(config_raw)))
    request_raw = C.canonical(request) + b'\n'
    header = dict(bundle_pin=bundle['pin'], members=bundle['members'], inline_files=inline,
        config_raw=config_raw.decode(), owner_request_raw=request_raw.decode(), owner_request_pin=C.pin(request_raw))
    code = BOOTSTRAP.replace('HEADER_LITERAL', repr(C.canonical(header).decode()), 1).encode()
    if len(code) > 262144 or len(inputs) > 8 or sum(x['bytes'] for x in inputs) > 128 << 20:
        raise ValueError('original complete code/input caps; no splitting or omission')
    inputs.sort(key=lambda x:x['name'])
    code_path, manifest_path = folder/'CODE.py', folder/'INPUT_MANIFEST.json'
    C.save_bytes(code_path, code); C.save(manifest_path, inputs)
    C.save_bytes(folder/'CONFIG.json', config_raw)
    C.save_bytes(folder/'OWNER_REQUEST.json', request_raw)
    expected = dict(phase=phase,arm=arm,science=plan['science'],runtime=plan['runtime'],
        owner_request_sha256=C.pin(request_raw)['sha256'],checkpoint_sha256=plan['checkpoints'][arm]['pin']['sha256'],
        entry_pin=request['entry']['pin'],config_pin=request['config']['pin'],
        python_executable_pin=request['python_executable_pin'])
    if phase == 'B':
        expected.update(admission_raw=admission['raw'],global_dev_barrier_sha256=admission['binding']['global_dev_barrier_sha256'],
                        selected_labels=list(admission['barrier']['selected'][arm]))
    return dict(code_path=str(code_path), code=code.decode(), code_pin=C.pin(code),
        input_manifest_path=str(manifest_path), inputs=[{k:x[k] for k in ('name','bytes','sha256')} for x in inputs],
        expected=expected, submission_key=plan['job_keys'][phase+'/'+arm], artifacts=list(P.DECLARED))
