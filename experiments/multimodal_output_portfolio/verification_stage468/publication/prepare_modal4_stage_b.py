"""Bind completed A/R and exact operator transport to the frozen B request.

Only retained originals are read here. Private return bodies remain outside the
publication directory. This script does not import or execute model code.
"""
from pathlib import Path
import base64
import copy
import hashlib
import json

BASE = Path(__file__).resolve().parent
A = BASE / 'root_modal4_A_actual_v2r1'
R = BASE / 'root_modal4_R_actual_v2r1'
P = BASE / 'root_modal4_target_transport_v2r1'
PRIVATE = BASE / 'root_modal4_target_transport_private_v2r1'
OUT = BASE / 'root_modal4_B_actual_v2r1'
T = BASE / 'ndu_four_modal_actuator_v2r1_runner/templates'


def read(p):
    return json.loads(p.read_bytes())


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def original(p):
    value = read(p)
    assert value['isError'] is False and len(value['content']) == 1
    assert value['content'][0]['type'] == 'text'
    return json.loads(value['content'][0]['text'])


def put(p, raw):
    with p.open('xb') as f:
        f.write(raw)


def complete_read(path, expected):
    raw = path.read_bytes()
    item = original(path)
    assert item['offset'] == 0 and item['eof'] is True
    assert item['next_offset'] == item['size'] == expected['bytes']
    assert item['path'] == expected['path']
    body = base64.b64decode(item['data_base64'], validate=True)
    assert pin(body) == {k: expected[k] for k in ('bytes', 'sha256')}
    assert item['chunk_sha256'] == expected['sha256']
    return raw, body


def main():
    closed = read(R / 'ROOT_A_R_CLOSED_REVIEW.json')
    gate = read(P / 'BEFORE_PRIVATE_ACCESS.json')
    progress = read(P / 'TRANSPORT_PROGRESS.json')
    assert closed['passed'] is True and gate['passed'] is True
    assert gate['root_actual_review'] == pin((R / 'ROOT_A_R_CLOSED_REVIEW.json').read_bytes())
    assert gate['first_profile_private_read_started'] is False
    assert gate['A_34_and_99_members_and192_payloads_independently_verified']
    assert gate['R_27_members_locally_full_SHA_CRC_EOF_verified']
    assert [r['index'] for r in progress] == list(range(10))
    assert all(r['source_full_return'] and r['destination_full_equal'] for r in progress)
    pub_state = read(BASE / 'root_stage467/PUBLICATION_STATE.json')
    pub_a = read(A / 'ROOT_PUBLICATION_A.json')
    assert pub_state['verified'] and pub_state['commit'] == pub_a['commit']
    assert pub_state['tree'] == pub_a['tree']
    remote = read(A / 'NORMAL_REQUEST.actual.json')['cwd']
    plan = read(P / 'FIXED_TRANSPORT_PLAN.json')
    ledger = read(T / 'OPERATOR_AFTER_A_R_TARGET_RELEASE.template.json')
    assert ledger['files'] == plan
    files = []
    for i, item in enumerate(ledger['files']):
        key = str(item['local_row']) + '_' + str(item['mode'])
        source_raw, source_body = complete_read(PRIVATE / ('source_' + key + '.tool.json'), item['source_file'])
        dest_raw, dest_body = complete_read(PRIVATE / ('destination_' + key + '.tool.json'), item['destination_file'])
        assert source_body == dest_body
        assert progress[i]['key'] == key and progress[i]['sha256'] == pin(dest_body)['sha256']
        item['full_destination_readback_equal'] = True
        for label, raw in [('source', source_raw), ('destination', dest_raw)]:
            target = remote + '/normal_target_release/' + label + '_' + key + '.tool.json'
            item[label + '_return_original'] = {'path': target, **pin(raw)}
            files.append({'path': target, **pin(raw), 'data_base64': base64.b64encode(raw).decode()})
    history = read(P / 'TRANSPORT_HISTORY_CORRECTION.json')
    assert history['prior_diagnosis_superseded'] and history['uninspected_source_Promise_result_unknown_count'] == 0
    assert original(P / 'RECOVERY_INFO_0_3.tool.json')['sha256'] == plan[4]['destination_file']['sha256']
    assert read(P / 'write_0_3.tool.json')['isError'] is True
    assert read(P / 'DESTINATION_READ_0_3_ATTEMPT1_ERROR.tool.json')['isError'] is True
    ledger.update(
        passed=True, this_template_is_not_evidence_of_actual_target_transfer=False,
        stage_A_job_id=closed['A_normal']['job_id'], stage_A_result_sha256=closed['A_result']['sha256'],
        stage_A_generation_identity=closed['generation_identity'],
        stage_A_normal_and_two_archives_verified_before_source_access=True,
        stage_A_typed_192_payload_readback_verified_before_source_access=True,
        independent_readback_job_id=closed['R_normal']['job_id'],
        independent_readback_result_sha256=closed['R_result']['sha256'],
        independent_readback_normal_archive_verified_before_source_access=True,
        source_descriptor_full_returns=2, source_target_full_returns=8,
        installer_local_validation_reads=10, scientific_target_calls_before_stage_B=0,
        target_values_used_for_selection=False, counts_scope='accepted_complete_originals_only',
        actual_attempt_history={
            'source_read_attempts': 11, 'source_complete_descriptor_returns': 2,
            'source_complete_payload_returns': 9, 'accepted_unique_source_returns': 10,
            'destination_write_attempts': 11, 'destination_create_only_successes': 10,
            'destination_create_only_rejections': 1, 'destination_overwrites': 0,
            'destination_full_read_attempts': 11, 'destination_complete_full_returns': 10,
            'destination_full_read_MCP_timeouts': 1, 'unresolved_source_returns': 0,
            'scientific_generation_training_retries': 0,
            'original_successful_write_0_3_tool_receipt_available': False,
            'source_and_current_destination_0_3_complete_bytes_equal': True,
            'history_correction': history,
        },
        before_first_private_access_gate=gate,
        complete_unique_payload_bytes=sum(x['source_file']['bytes'] for x in plan),
    )
    assert ledger['complete_unique_payload_bytes'] == 155221
    binding = read(T / 'ROOT_STAGE_B_INPUT_BINDING.template.json')
    binding['stage_A'] = copy.deepcopy(read(R / 'ROOT_STAGE_A_READBACK_BINDING.json')['stage_A'])
    assert binding['stage_A']['job_id'] == closed['A_normal']['job_id']
    rb = binding['independent_A_readback']
    rb['job_id'] = closed['R_normal']['job_id']
    names = {'request': 'NORMAL_REQUEST.actual.json', 'start': 'START.original.tool.json',
             'status': 'STATUS.latest.tool.json', 'logs': 'LOGS.latest.tool.json'}
    for name, local in names.items():
        rb['normal_originals'][name] = {'path': rb['normal_originals'][name]['path'], **pin((R / local).read_bytes())}
    layout = {x['path']: x for x in read(P / 'LAYOUT_FILES.json')}
    for name in ('start', 'status', 'logs'):
        assert rb['normal_originals'][name] == layout[rb['normal_originals'][name]['path']]
    for label, filename in [('result', 'RESULT'), ('receipt', 'RECEIPT'), ('archive', 'ARCHIVE')]:
        info = original(R / ('INFO_' + filename + '.tool.json'))
        assert rb[label]['path'] == info['path'] and info['metadata']['link_count'] == 1
        rb[label] = {'path': info['path'], 'bytes': info['size'], 'sha256': info['sha256']}
        if label != 'archive':
            assert pin((R / (filename + '.original.json')).read_bytes()) == {k: rb[label][k] for k in ('bytes', 'sha256')}
    assert rb['archive']['sha256'] == closed['R_archive']['sha256']
    binding['target_release']['stage_A_job_id'] = closed['A_normal']['job_id']
    binding['target_release']['stage_A_result_sha256'] = closed['A_result']['sha256']
    ledger_raw = encode(ledger)
    ledger_pin = {'path': remote + '/OPERATOR_TARGET_RELEASE.json', **pin(ledger_raw)}
    binding['target_release']['operator_ledger'] = ledger_pin
    pub = read(T / 'ROOT_PUBLICATION_B.template.json')
    pub.update(commit=pub_state['commit'], tree=pub_state['tree'], source_full_readback_passed=True,
               fragmentation_qualification_actual_verified=True,
               fragmentation_qualification_actual_binding=pub_a['fragmentation_qualification_actual_binding'],
               old_owner_and_kernel_originals_verified=True, private_transfer_after_A_verified=True,
               stage_A_job_id=closed['A_normal']['job_id'], stage_A_result_sha256=closed['A_result']['sha256'],
               stage_A_normal_and_archives_verified=True, A_readback_job_id=closed['R_normal']['job_id'],
               A_readback_result_sha256=closed['R_result']['sha256'])
    pub_raw, binding_raw = encode(pub), encode(binding)
    req = read(T / 'PENDING_NORMAL_REQUEST_B.json')
    replacements = {'PENDING_ROOT_PUBLICATION': pub_state['commit'],
                    'PENDING_ACTUAL_PUBLICATION_SHA256': pin(pub_raw)['sha256'],
                    'PENDING_ACTUAL_INPUT_BINDING_SHA256': pin(binding_raw)['sha256']}
    req['args'] = [replacements.get(x, x) for x in req['args']]
    assert 'PENDING' not in json.dumps([ledger, pub, binding, req])
    assert set(binding) == {'schema', 'source_manifest_sha256', 'executor_manifest_sha256', 'stage_A', 'independent_A_readback', 'target_release'}
    OUT.mkdir(exist_ok=False)
    for name, target, raw in [
        ('OPERATOR_TARGET_RELEASE.json', ledger_pin['path'], ledger_raw),
        ('ROOT_PUBLICATION_B.json', remote + '/ROOT_PUBLICATION_B.json', pub_raw),
        ('ROOT_STAGE_B_INPUT_BINDING.json', remote + '/ROOT_STAGE_B_INPUT_BINDING.json', binding_raw),
        ('NORMAL_REQUEST.actual.json', remote + '/normal_B/REQUEST.original.json', encode(req)),
    ]:
        put(OUT / name, raw)
        files.append({'path': target, **pin(raw), 'data_base64': base64.b64encode(raw).decode()})
    packet = encode({'schema': 'ndu.modal4.private-operator-original-install-packet.v1', 'files': files})
    assert len(packet) <= 1 << 20 and len(files) == 24
    packet_path = PRIVATE / 'B_CONTROL_INSTALL_PACKET.json'
    put(packet_path, packet)
    packet_remote = remote + '/normal_target_release/B_CONTROL_INSTALL_PACKET.json'
    metadata = [{k: v for k, v in row.items() if k != 'data_base64'} for row in files]
    put(OUT / 'INSTALL_FILE_MANIFEST.json', encode(metadata))
    installer = '''from pathlib import Path
import base64, hashlib, json, os, resource
resource.setrlimit(resource.RLIMIT_AS, (134217728,134217728))
resource.setrlimit(resource.RLIMIT_CPU, (20,25))
ROOT = Path(ROOT_VALUE)
PACKET = ROOT/'normal_target_release/B_CONTROL_INSTALL_PACKET.json'
raw = PACKET.read_bytes()
assert len(raw) == PACKET_BYTES and hashlib.sha256(raw).hexdigest() == PACKET_SHA
obj = json.loads(raw)
assert obj['schema'] == 'ndu.modal4.private-operator-original-install-packet.v1'
assert len(obj['files']) == 24
assert ROOT.is_dir() and not ROOT.is_symlink()
(ROOT/'normal_B').mkdir(exist_ok=False)
rows=[]
for row in obj['files']:
    p=Path(row['path'])
    assert p.parent in (ROOT,ROOT/'normal_target_release',ROOT/'normal_B')
    assert not any(x.is_symlink() for x in (p,*p.parents)) and not p.exists()
    b=base64.b64decode(row['data_base64'],validate=True)
    assert len(b)==row['bytes'] and hashlib.sha256(b).hexdigest()==row['sha256']
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    assert p.read_bytes()==b
    rows.append({k:row[k] for k in ('path','bytes','sha256')})
result={'schema':'ndu.modal4.B-controls-installed.v1','passed':True,'files':rows,
 'scientific_calls':0,'source_target_file_reads':0,'private_raw_tool_originals_installed':20,
 'raw_tool_originals_byte_copies_only':True}
p=ROOT/'ROOT_B_CONTROLS_INSTALL.original.json'
with p.open('xb') as f:f.write((json.dumps(result,sort_keys=True)+'\\n').encode());f.flush();os.fsync(f.fileno())
print(json.dumps(result,sort_keys=True))
'''.replace('ROOT_VALUE', repr(remote)).replace('PACKET_BYTES', str(len(packet))).replace('PACKET_SHA', repr(pin(packet)['sha256']))
    put(OUT / 'INSTALL_B_CONTROLS.py', installer.encode())
    install_request = {'host': 'rog', 'executable': '/usr/bin/python3.14', 'args': ['-I', '-B', '-'],
                       'cwd': remote, 'stdin': installer, 'env': {'PYTHONDONTWRITEBYTECODE': '1'},
                       'idempotency_key': 'ndu-modal4-install-b-controls-29c21622-20261226-v2r1',
                       'memory_max_bytes': 134217728, 'cpu_quota_percent': 100, 'nice': 15, 'timeout_seconds': 45}
    put(OUT / 'INSTALL_REQUEST.actual.json', encode(install_request))
    report = {'schema': 'ndu.modal4.root-B-preparation.v1', 'passed': True,
              'actual_A_and_R_review': pin((R / 'ROOT_A_R_CLOSED_REVIEW.json').read_bytes()),
              'source_commit': pub_state['commit'], 'source_tree': pub_state['tree'],
              'accepted_unique_target_returns': 10, 'raw_return_files_verified': 20,
              'scientific_calls': 0, 'model_or_target_semantic_decoding': 0,
              'operator_ledger': ledger_pin,
              'actual_attempt_history_disclosed': True,
              'write_0_3_original_preservation_gap_retained': True,
              'private_install_packet': {'path': str(packet_path), 'remote_path': packet_remote, **pin(packet)},
              'private_packet_and_raw_target_tool_originals_excluded_from_Git': True,
              'B_execution_started': False}
    put(OUT / 'ROOT_B_PREPARATION_REVIEW.json', encode(report))
    print(json.dumps({'request': req, 'install_request': install_request, 'review': report,
                      'packet_local': str(packet_path), 'packet_remote': packet_remote, 'packet': pin(packet)}))


if __name__ == '__main__':
    main()
