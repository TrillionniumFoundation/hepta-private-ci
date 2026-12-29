"""Bind the frozen Stage A request to completed preparation and publication."""
from pathlib import Path
import base64
import hashlib
import json

BASE = Path(__file__).resolve().parent
SOURCE = BASE / 'ndu_four_modal_actuator_v2r1_runner'
OUTPUT = BASE / 'root_modal4_A_actual_v2r1'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read(path):
    return json.loads(path.read_text())

def unwrap(value):
    assert not value.get('isError'), value
    return value.get('structuredContent') or json.loads(value['content'][0]['text'])

def write(name, value):
    data = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    with (OUTPUT / name).open('xb') as stream:
        stream.write(data)
    return {'bytes': len(data), 'sha256': sha(data)}

def main():
    ready = read(SOURCE / 'READY_HANDOFF.json')
    checked = []
    def check_pins(value):
        if isinstance(value, dict):
            if all(k in value for k in ('path', 'bytes', 'sha256')) and value['path'].startswith(str(BASE) + '/'):
                data = Path(value['path']).read_bytes()
                assert len(data) == value['bytes'] and sha(data) == value['sha256'], value['path']
                checked.append(value['path'])
            for item in value.values():
                check_pins(item)
        elif isinstance(value, list):
            for item in value:
                check_pins(item)
    check_pins(ready)
    status = unwrap(read(SOURCE / 'preparation/STATUS.original.json'))
    start = unwrap(read(SOURCE / 'preparation/START.original.json'))
    assert status['job_id'] == start['job']['id'] == ready['actual_static']['normal_job']
    assert status['state'] == 'succeeded' and status['exit_code'] == 0
    assert status['output_complete'] and status['output_durable'] and status['terminal_publication_confirmed']
    assert not start['reused'] and not status['automatic_retry']
    assert status['log_bytes'] == {'stdout': {'seen': 259, 'stored': 259}, 'stderr': {'seen': 0, 'stored': 0}}
    assert not any(status['log_truncated'].values()) and not any(status['log_errors'].values())
    before = read(SOURCE / 'normal_static/SOURCE_BEFORE.original.json')
    after = read(SOURCE / 'normal_static/SOURCE_AFTER.original.json')
    assert before == after
    files = 0
    for root in ('source', 'execution'):
        for name, pin in before[root]['files'].items():
            data = (SOURCE / root / name).read_bytes()
            assert len(data) == pin['bytes'] and sha(data) == pin['sha256'], name
            files += 1
    report = read(SOURCE / 'normal_static/STATIC_REPORT.original.json')
    assert files == 84 and report['source_members'] == 76 and report['executor_members'] == 6
    assert report['passed'] and report['source_after_equal'] and report['AST_compile_count'] == 67
    assert report['candidate_imports'] == report['scientific_calls'] == report['input_media_embedding_target_reads'] == 0
    archive = unwrap(read(SOURCE / 'normal_static/zip_info.tool.json'))
    assert archive['size'] == ready['archive']['bytes'] and archive['sha256'] == ready['archive']['sha256']
    assert archive['metadata']['link_count'] == 1
    publication = read(BASE / 'root_stage467/PUBLICATION_STATE.json')
    assert all(publication[k] for k in ('verified', 'tree_verified', 'commit_verified', 'branch_updated'))
    assert publication['commit'] == '50ec1553d53cd2250db6d2b6e07a259aa9dcd371'
    pure = read(BASE / 'root_mm4_pure8_actual_v1/ROOT_ACTUAL_REVIEW.json')
    assert pure['passed'] and pure['independent_reader']['passed'] and pure['normal']['passed']
    prior = read(BASE / 'root_modal4_v2r1_admission_v1/ROOT_SOURCE_REVIEW.json')
    assert prior['passed'] and prior['whole_old_owner_kernel_current_H_file_SHA_matched']
    pub = read(SOURCE / 'templates/ROOT_PUBLICATION_A.template.json')
    pub.update(commit=publication['commit'], tree=publication['tree'], source_full_readback_passed=True,
               fragmentation_qualification_actual_verified=True, old_owner_and_kernel_originals_verified=True)
    pub['fragmentation_qualification_actual_binding'] = {
        'job_id': pure['normal']['job_id'], 'result_sha256': pure['result']['sha256'],
        'source_manifest_sha256': pure['source_manifest_sha256']}
    assert 'PENDING' not in json.dumps(pub)
    OUTPUT.mkdir(exist_ok=False)
    pub_pin = write('ROOT_PUBLICATION_A.json', pub)
    data = (SOURCE / 'templates/ROOT_PUBLIC_INPUT_BINDING.proposed.json').read_bytes()
    assert len(data) == 6220 and sha(data) == '170f1026b7e7536d9c94f4845b9f505fbb830b0cc36dae12658a37cf2b9aae2d'
    with (OUTPUT / 'ROOT_PUBLIC_INPUT_BINDING.json').open('xb') as stream:
        stream.write(data)
    req = read(SOURCE / 'templates/PENDING_NORMAL_REQUEST_A.json')
    req['args'] = [publication['commit'] if a == 'PENDING_ROOT_PUBLICATION' else pub_pin['sha256'] if a == 'PENDING_ACTUAL_PUBLICATION_SHA256' else a for a in req['args']]
    assert 'PENDING' not in json.dumps(req)
    request_pin = write('NORMAL_REQUEST.actual.json', req)
    admission = {
        'schema': 'ndu.modal4.root-static-and-A-admission.v1', 'passed': True,
        'checked_local_pins': checked, 'source_files': 84, 'AST_files': 67,
        'static_job_id': status['job_id'], 'static_request_digest': start['job']['request_digest'],
        'complete_static_logs': [259, 0], 'source_before_after_equal': True,
        'archive_full_SHA_independent_file_info': archive,
        'archive_member_validation': '110 full members by pinned source preparer; archive not downloaded locally',
        'source_commit': publication['commit'], 'source_tree': publication['tree'],
        'pure8_actual': pure, 'publication_file': pub_pin, 'normal_request': request_pin,
        'new_scientific_STARTs_by_this_preparation': 0, 'new_private_body_reads': 0,
        'authorization': 'one Stage A only; target transport requires actual independent R success',
        'automatic_scientific_retry': False}
    write('ROOT_STATIC_AND_A_ADMISSION.json', admission)
    plan = []
    for name in ['ROOT_PUBLICATION_A.json', 'ROOT_PUBLIC_INPUT_BINDING.json']:
        content = (OUTPUT / name).read_bytes()
        plan.append({'name': name, 'path': ready['remote_root'] + '/' + name,
                     'bytes': len(content), 'sha256': sha(content),
                     'data_base64': base64.b64encode(content).decode()})
    print(json.dumps({'request': req, 'upload_plan': plan, 'admission': admission}))

if __name__ == '__main__':
    main()
