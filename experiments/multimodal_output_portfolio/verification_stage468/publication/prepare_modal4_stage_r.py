"""Prepare the independent reader using exact A tool originals, never summaries."""
from pathlib import Path
import base64
import hashlib
import json

BASE = Path(__file__).resolve().parent
A = BASE / 'root_modal4_A_actual_v2r1'
OUT = BASE / 'root_modal4_R_actual_v2r1'
T = BASE / 'ndu_four_modal_actuator_v2r1_runner/templates'

def pin(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}

def read(path):
    return json.loads(path.read_bytes())

def tool(value):
    assert value['isError'] is False and len(value['content']) == 1
    return json.loads(value['content'][0]['text'])

def data(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()

def main():
    req_a = read(A / 'NORMAL_REQUEST.actual.json')
    start = tool(read(A / 'START.original.tool.json'))
    status = tool(read(A / 'STATUS.latest.tool.json'))
    logs = tool(read(A / 'LOGS.latest.tool.json'))
    job = start['job']['id']
    assert status['job_id'] == logs['job_id'] == job
    assert start['launch']['ok'] and status['state'] == 'succeeded' and status['exit_code'] == 0
    assert all(status[k] for k in ('output_complete', 'output_durable', 'terminal_publication_confirmed'))
    assert not any(status[k] for k in ('automatic_retry', 'cancelled', 'timed_out'))
    for name in ('args', 'cwd', 'executable', 'host', 'idempotency_key'):
        assert start['job'][name] == req_a[name]
    stream_pins = {}
    for name in ('stdout', 'stderr'):
        item = logs[name]; raw = bytes.fromhex(item['bytes_hex'])
        assert item['offset'] == 0 and item['next_offset'] == item['size'] == len(raw)
        assert item['eof'] and raw == item['text'].encode()
        assert status['log_bytes'][name] == {'seen': len(raw), 'stored': len(raw)}
        assert status['log_synced'][name] and status['log_errors'][name] is None and not status['log_truncated'][name]
        stream_pins[name] = pin(raw)
    result = read(A / 'RESULT.original.json')
    outer = read(A / 'OUTER_RECEIPT.original.json')
    science = read(A / 'SCIENCE_RECEIPT.original.json')
    work = read(A / 'WORK_TIME.original.json')
    assert result['passed'] and result['stage'] == 'A'
    study = result['study']
    assert study['actual_named_calls'] == 1102 and study['actual_calls_by_phase'] == {'inputs':74,'baseline_generation':1028}
    assert study['hard_payloads'] == 192 and study['hard_bundles'] == 48
    assert all(study[k] == 0 for k in ('new_target_descriptor_payload_reads','native_calls','encoder_calls','training_updates'))
    assert work['work_seconds'] < 600 and work['prior_A_work_seconds'] == 0
    for receipt in (outer, science):
        assert receipt['passed'] and receipt['error'] is None and not receipt['finalization_errors']
        assert receipt['archive']['full_member_sha_and_eof_crc_checked']
    binding = read(T / 'ROOT_STAGE_A_READBACK_BINDING.template.json')
    ba = binding['stage_A']; ba['job_id'] = job
    ba['handoff_manifest_sha256'] = study['handoff_receipt']['sha256']
    for key, label in [('result','RESULT'),('science_receipt','SCIENCE_RECEIPT'),('outer_receipt','OUTER_RECEIPT'),('science_archive','SCIENCE_ARCHIVE'),('control_archive','CONTROL_ARCHIVE')]:
        info = tool(read(A / ('INFO_' + label + '.tool.json')))
        assert info['path'] == ba[key]['path'] and info['metadata']['link_count'] == 1
        ba[key] = {'path': info['path'], 'bytes': info['size'], 'sha256': info['sha256']}
        if 'archive' not in key:
            assert pin((A / (label + '.original.json')).read_bytes()) == {k: ba[key][k] for k in ('bytes','sha256')}
    for key, receipt in [('science_archive',science),('control_archive',outer)]:
        assert receipt['archive']['archive_record'] == {k: ba[key][k] for k in ('bytes','sha256')}
    pub_state = read(BASE / 'root_stage467/PUBLICATION_STATE.json')
    assert pub_state['verified'] and pub_state['commit'] == result['published_commit']
    admission = read(A / 'ROOT_STATIC_AND_A_ADMISSION.json')
    assert admission['passed'] and admission['pure8_actual']['passed']
    OUT.mkdir(exist_ok=False)
    files = []
    def add(local, remote, payload):
        p = OUT / local; p.parent.mkdir(parents=True, exist_ok=True)
        with p.open('xb') as f: f.write(payload)
        row = {'path': remote, **pin(payload), 'data_base64':base64.b64encode(payload).decode()}
        files.append(row)
        return {k:row[k] for k in ('path','bytes','sha256')}
    mapping = {'request':'NORMAL_REQUEST.actual.json','start':'START.original.tool.json','status':'STATUS.latest.tool.json','logs':'LOGS.latest.tool.json'}
    for key, name in mapping.items():
        remote = ba['normal_originals'][key]['path']
        ba['normal_originals'][key] = add('normal_A/' + key.upper() + '.original.json', remote, (A/name).read_bytes())
    pub = read(T / 'ROOT_PUBLICATION_R.template.json')
    pub.update(commit=pub_state['commit'], tree=pub_state['tree'], source_full_readback_passed=True,
               fragmentation_qualification_actual_verified=True, stage_A_job_id=job,
               stage_A_result_sha256=ba['result']['sha256'])
    remote_root = req_a['cwd']
    pub_pin = add('ROOT_PUBLICATION_R.json',remote_root+'/ROOT_PUBLICATION_R.json',data(pub))
    binding_pin = add('ROOT_STAGE_A_READBACK_BINDING.json',remote_root+'/ROOT_STAGE_A_READBACK_BINDING.json',data(binding))
    req = read(T/'PENDING_NORMAL_REQUEST_R.json')
    replacements = {'PENDING_ROOT_PUBLICATION':pub_state['commit'],'PENDING_ACTUAL_PUBLICATION_SHA256':pub_pin['sha256'],'PENDING_ACTUAL_INPUT_BINDING_SHA256':binding_pin['sha256']}
    req['args'] = [replacements.get(a,a) for a in req['args']]
    assert 'PENDING' not in json.dumps([pub,binding,req])
    add('NORMAL_REQUEST.actual.json',remote_root+'/normal_R/REQUEST.original.json',data(req))
    report = {'schema':'ndu.modal4.stage-A-pre-R-root-review.v1','passed':True,
              'job_id':job,'request_digest':start['job']['request_digest'],'normal_streams':stream_pins,
              'normal_control_encoding':'request is plain JSON; START/STATUS/LOGS are exact complete CallToolResult JSON originals',
              'actual_named_calls_reported':1102,'logical_returns_reported':2368,'physical_frames_reported':4587,
              'hard_payloads_reported':192,'training_updates':0,'private_body_reads':0,
              'generation_identity':study['generation_identity'],'A_work_seconds':work['work_seconds'],
              'whole_archive_pins_independently_checked':{k:ba[k] for k in ('science_archive','control_archive')},
              'independent_typed_and_full_member_readback':'pending Stage R; no private release yet',
              'source_commit':pub_state['commit'],'source_manifest_sha256':result['source_manifest_sha256'],
              'reader_publication':pub_pin,'reader_binding':binding_pin}
    (OUT/'ROOT_A_PRE_R_REVIEW.json').write_bytes(data(report))
    installer = '''from pathlib import Path
import base64,hashlib,json,os,resource
resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
resource.setrlimit(resource.RLIMIT_CPU,(20,25))
ROOT=Path(ROOT_VALUE)
FILES=FILES_VALUE
assert ROOT.is_dir() and not ROOT.is_symlink()
for d in ('normal_A','normal_R'):
    (ROOT/d).mkdir(exist_ok=False)
checks=[]
for row in FILES:
    p=Path(row['path'])
    assert p.parent in (ROOT,ROOT/'normal_A',ROOT/'normal_R') and not p.exists()
    b=base64.b64decode(row['data_base64'],validate=True)
    assert len(b)==row['bytes'] and hashlib.sha256(b).hexdigest()==row['sha256']
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    actual=p.read_bytes();assert actual==b
    checks.append({k:row[k] for k in ('path','bytes','sha256')})
result={'passed':True,'files':checks,'scientific_calls':0,'private_body_reads':0}
p=ROOT/'ROOT_R_INSTALL.original.json'
with p.open('xb') as f:f.write((json.dumps(result,sort_keys=True)+'\\n').encode());f.flush();os.fsync(f.fileno())
print(json.dumps(result,sort_keys=True))
'''.replace('ROOT_VALUE',repr(remote_root)).replace('FILES_VALUE',repr(files))
    (OUT/'INSTALL_R_CONTROLS.py').write_text(installer)
    install_request={'host':'rog','executable':'/usr/bin/python3.14','args':['-I','-B','-'],
                     'cwd':remote_root,'stdin':installer,'env':{'PYTHONDONTWRITEBYTECODE':'1'},
                     'idempotency_key':'ndu-modal4-install-r-controls-29c21622-20261226-v2r1',
                     'memory_max_bytes':134217728,'cpu_quota_percent':100,'nice':15,'timeout_seconds':45}
    (OUT/'INSTALL_REQUEST.actual.json').write_bytes(data(install_request))
    (OUT/'UPLOAD_MANIFEST.json').write_bytes(data([{k:v for k,v in f.items() if k!='data_base64'} for f in files]))
    print(json.dumps({'request':req,'install_request':install_request,'files':[{k:v for k,v in f.items() if k!='data_base64'} for f in files],'review':report}))

if __name__ == '__main__':
    main()
