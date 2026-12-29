"""Independently inspect the saved source-only normal and every archive byte."""
from pathlib import Path
import base64
import hashlib
import json
import os
import zipfile

ROOT = Path(__file__).resolve().parent
FROZEN = ROOT.parent / 'ndu_four_modal_actuator_v2r2_recovery'
OLD = ROOT.parent / 'repo_audit_modal4_B_failure_readonly_v1/private'
REMOTE = '/home/qian-qi/work/ndu-four-modal-generation-training-29c21622-20261226-v2r2'
checks = []


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def check(name, condition):
    checks.append({'name': name, 'passed': bool(condition)})
    if not condition:
        raise ValueError(name)


def load(name):
    return json.loads((ROOT / name).read_bytes())


def tool(name):
    row = load(name)
    check('complete-tool:' + name, row['isError'] is False and len(row['content']) == 1)
    return json.loads(row['content'][0]['text'])


def put(name, raw):
    path = ROOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    check('saved-original-readback:' + name, path.read_bytes() == raw)
    return {'path': str(path), **identity(raw)}


def main():
    request = load('OPERATOR_REQUEST.original.json')
    start = tool('OPERATOR_START.tool.json')
    status = tool('OPERATOR_STATUS.tool.json')
    logs = tool('OPERATOR_LOGS.tool.json')
    job = '1a2b71bf714-d253-3cfaf'
    check('original-once-only-job', start['job']['id'] == status['job_id'] == logs['job_id'] == job
        and start['reused'] is False and start['launch']['ok'] is True)
    for key in ('args', 'cwd', 'executable', 'host', 'idempotency_key'):
        check('exact-normal-request:' + key, start['job'][key] == request[key])
    check('normal-complete-success', status['state'] == 'succeeded' and status['exit_code'] == 0
        and all(status[k] is True for k in ('output_complete', 'output_durable', 'terminal_publication_confirmed'))
        and all(status[k] is False for k in ('automatic_retry', 'cancelled', 'timed_out')))
    for name, wanted in [('stdout', 738), ('stderr', 0)]:
        v = logs[name]
        raw = bytes.fromhex(v['bytes_hex'])
        check('complete-stream:' + name, len(raw) == wanted and raw == v['text'].encode()
            and v['offset'] == 0 and v['size'] == v['next_offset'] == wanted and v['eof'] is True
            and status['log_bytes'][name] == {'seen': wanted, 'stored': wanted}
            and status['log_synced'][name] is True and status['log_truncated'][name] is False
            and status['log_errors'][name] is None)
        put('normal_' + name + '.original', raw)
    receipt_tool = tool('RECEIPT.tool.json')
    receipt_bytes = base64.b64decode(receipt_tool['data_base64'], validate=True)
    check('exact-receipt-direct-read', identity(receipt_bytes)['sha256'] == receipt_tool['chunk_sha256']
        and receipt_tool['offset'] == 0 and receipt_tool['next_offset'] == receipt_tool['size'] == len(receipt_bytes)
        and receipt_tool['eof'] is True)
    receipt = json.loads(receipt_bytes)
    put('RECEIPT.original.json', receipt_bytes)
    check('receipt-equals-normal-return', receipt == json.loads(logs['stdout']['text']))
    check('receipt-passed', receipt['passed'] is True and receipt['error'] is None
        and receipt['finalization_errors'] == [] and receipt['scientific_calls'] == 0)
    archive = (ROOT / 'STATIC.original.zip').read_bytes()
    check('whole-archive-SHA', identity(archive) == {k: receipt['archive'][k] for k in ('bytes', 'sha256')})
    check('archive-117', receipt['archive']['members'] == 117
        and receipt['archive']['full_member_sha_crc_eof_and_expanded_readback'] is True)
    cursor = 0
    version = None
    for path in sorted((ROOT / 'transport').glob('ARCHIVE_*.tool.json')):
        v = json.loads(json.loads(path.read_bytes())['content'][0]['text'])
        raw = base64.b64decode(v['data_base64'], validate=True)
        if version is None:
            version = v['version']
        check('version-pinned-chunk:' + path.name,
            v['version'] == version and v['offset'] == cursor and v['next_offset'] == cursor + len(raw)
            and hashlib.sha256(raw).hexdigest() == v['chunk_sha256']
            and archive[cursor:cursor + len(raw)] == raw and v['size'] == len(archive))
        cursor += len(raw)
    check('complete-transport-eof', cursor == len(archive) and v['eof'] is True)
    installed = load('INSTALL_MANIFEST.json')
    all_members = {}
    with zipfile.ZipFile(ROOT / 'STATIC.original.zip') as z:
        check('unique-complete-members', len(z.namelist()) == len(set(z.namelist())) == 117
            and z.namelist() == sorted(z.namelist()))
        original_mf = json.loads(z.read('source_preparation_v1/FILE_MANIFEST.json'))['files']
        check('full-index-member-set', set(z.namelist()) == set(original_mf) | {'source_preparation_v1/FILE_MANIFEST.json'})
        for name in z.namelist():
            with z.open(name) as f:
                digest = hashlib.sha256()
                count = 0
                while True:
                    raw = f.read(65536)
                    if not raw:
                        break
                    digest.update(raw)
                    count += len(raw)
            actual = {'bytes': count, 'sha256': digest.hexdigest()}
            all_members[name] = actual
            if name in original_mf:
                check('full-member-SHA-CRC-EOF:' + name, actual == original_mf[name])
            if name in installed:
                check('installed-original:' + name, actual == installed[name])
                if not name.startswith('prior_failed_B_normal/'):
                    check('frozen-local-byte-equality:' + name, z.read(name) == (FROZEN / name).read_bytes())
        check('all-107-installation-originals', len(installed) == 107 and set(installed) <= set(all_members))
        normal_names = {'REQUEST.original.json': 'NORMAL_REQUEST.actual.json',
            'START.original.json': 'START.original.tool.json', 'STATUS.original.json': 'STATUS.latest.tool.json',
            'LOGS.original.json': 'LOGS.latest.tool.json'}
        for destination, original in normal_names.items():
            raw = z.read('prior_failed_B_normal/' + destination)
            check('old-normal-original-bytes:' + destination, raw == (OLD / original).read_bytes())
        before = json.loads(z.read('source_preparation_v1/SOURCE_BEFORE.json'))
        after = json.loads(z.read('source_preparation_v1/SOURCE_AFTER.json'))
        check('sourcebefore-sourceafter', after['unchanged'] is True
            and all(before[k] == after[k] for k in ('source', 'executor', 'all_installed_originals'))
            and before['all_installed_originals'] == installed)
        for folder, name, expected_count in [('source', 'SOURCE_MANIFEST.json', 80),
                                            ('execution', 'EXECUTOR_MANIFEST.json', 6)]:
            v = json.loads(z.read(folder + '/' + name))['files']
            check('manifest-count:' + folder, len(v) == expected_count)
            for member, expected in v.items():
                check('independent-manifest:' + folder + '/' + member,
                    all_members[folder + '/' + member] == expected)
        ast_report = json.loads(z.read('source_preparation_v1/AST_COMPILE_ONLY.json'))
        expected_py = {folder + '/' + name for folder, key in [('source', 'source'), ('execution', 'executor')]
            for name in before[key] if name.endswith('.py')}
        check('exact-68-AST-not-import', ast_report['count'] == len(ast_report['files']) == len(expected_py) == 68
            and {v['name'] for v in ast_report['files']} == expected_py
            and ast_report['candidate_imports'] == ast_report['candidate_functions_called'] == 0
            and all(v['AST'] is True and v['compile_only'] is True and v['import_or_execute'] is False
                    and {k: v[k] for k in ('bytes', 'sha256')} == all_members[v['name']]
                    for v in ast_report['files']))
        result = json.loads(z.read('source_preparation_v1/RESULT.json'))
        process = json.loads(z.read('source_preparation_v1/PROCESS.json'))
        environment = json.loads(z.read('source_preparation_v1/ENVIRONMENT_BEFORE.json'))
        check('actual-source-only-result', result['passed'] is True and result['python_AST_compile_only'] == 68
            and result['installed_originals'] == 107 and result['no_candidate_imports_or_execution'] is True
            and result['science_START'] == result['native_ELF_or_rustc'] == result['new_target_source_reads'] == 0
            and result['old_A_R_B_sources_or_outputs_modified'] is False and result['science_authorization'] is False)
        check('actual-process-complete', process['passed_before_archive'] is True and process['error'] is None
            and process['errors'] == [] and process['candidate_imports'] == process['scientific_calls'] == 0)
        check('actual-job-and-preparation-code', environment['normal_job_id'] == job
            and z.read('source_preparation_v1/PREPARE_SOURCE_ONLY.py') == (ROOT / 'PREPARE_SOURCE_ONLY.py').read_bytes()
            and z.read('source_preparation_v1/INPUT.transport.original.json') == (ROOT / 'INPUT.transport.original.json').read_bytes())
        for name in z.namelist():
            if name.startswith('source_preparation_v1/') and not name.endswith(('INPUT.transport.original.json', 'PREPARE_SOURCE_ONLY.py')):
                put('readback/' + name.split('/', 1)[1], z.read(name))
    result = {'schema': 'repo-audit.modal4.B-recovery-source-preparation-independent-readback.v2r2',
        'passed': True, 'checks': checks, 'check_count': len(checks), 'normal_job_id': job,
        'normal_request_digest': start['job']['request_digest'], 'normal_stdout_stderr_bytes': [738, 0],
        'whole_archive': receipt['archive'], 'archive_read_version': version,
        'all_member_identities': all_members, 'all_107_originals_compared': True,
        'old_four_normal_texts_copied_byte_for_byte': True,
        'new_candidate_imports_or_execution': 0, 'target_body_reads': 0, 'remote_scientific_calls': 0,
        'source_preparation_work_seconds': process['work_seconds'],
        'source_preparation_total_seconds': receipt['total_seconds'],
        'source_preparation_max_rss_kib': process['max_rss_kib']}
    raw = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    print(json.dumps(put('INDEPENDENT_READBACK.json', raw), sort_keys=True))


if __name__ == '__main__':
    main()
