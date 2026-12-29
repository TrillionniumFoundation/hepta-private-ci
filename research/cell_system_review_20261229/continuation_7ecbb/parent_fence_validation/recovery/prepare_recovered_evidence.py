#!/usr/bin/env python3
"""Retain recovered native bytes and explicitly inventory unavailable local notes."""
from pathlib import Path
import base64
import gzip
import hashlib
import io
import json
import shutil
import tarfile

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'publish-evidence'
PREFIX = 'research/cell_system_review_20261229/continuation_7ecbb/parent_fence_validation/'


def ident(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')


def unpack_tool(value):
    return value.get('structuredContent') or json.loads(next(c['text'] for c in value['content'] if c['type'] == 'text'))


def main():
    OUT.mkdir(exist_ok=False)
    original_plan = json.loads((ROOT / 'parentfence_plan.json').read_text())
    native = ROOT / 'result'
    result = json.loads((native / 'RESULT.json').read_text())
    setup = ROOT / 'setup-recovered'
    setup.mkdir(exist_ok=False)
    inventory = json.loads((ROOT / 'SETUP_RECOVERY_INVENTORY.json').read_text())
    for entry in inventory:
        name = Path(entry['path']).name
        data = b'' if entry['bytes'] == 0 else base64.b64decode(unpack_tool(json.loads((ROOT / 'setup-readback' / (name + '.json')).read_text()))['data_base64'])
        assert ident(data) == {key: entry[key] for key in ('bytes', 'sha256')}
        (setup / name).write_bytes(data)
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode='w') as archive:
        for path in sorted(setup.iterdir()):
            data = path.read_bytes()
            entry = tarfile.TarInfo(path.name)
            entry.size = len(data)
            entry.mode = 0o644
            entry.mtime = 0
            archive.addfile(entry, io.BytesIO(data))
    setup_package = gzip.compress(raw.getvalue(), mtime=0)
    (ROOT / 'recovered-setup-v1.tar.gz').write_bytes(setup_package)
    snapshots = result['source_snapshots']
    originals = {x['path']: x for x in json.loads((native / 'FREEZE.json').read_text())['files']}
    source = []
    for entry in snapshots['final_after_fmt']:
        data = (native / 'final_source' / entry['path']).read_bytes()
        assert ident(data) == {key: entry[key] for key in ('bytes', 'sha256')}
        source.append({**entry, 'baseline': originals[entry['path']]['baseline'],
                       'tested_candidate': {k: originals[entry['path']][k] for k in ('bytes', 'sha256')},
                       'git_blob_sha': hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()})
    assert snapshots['tested_candidate'] == snapshots['restored_after_mutant'] == snapshots['after_tests_before_fix'] == snapshots['after_fix']
    save(ROOT / 'FINAL_SOURCE_MANIFEST_RECOVERED.json', {'schema': 'hepta.parent-fence.recovered-final-source.v1',
        'baseline': result['baseline'], 'source_commit': '4bd95ed9091f4657aa868a58d91cbdee7f5ce5bb',
        'files': source, 'tests_after_fix_or_fmt': 0, 'newly_derived_after_environment_reset': True})
    process = result['full_tests']['process_evidence']
    assert len(process) == 2 and process[0] == process[1] and len(process[0]) == 2
    save(ROOT / 'UNIQUE_PROCESS_EVIDENCE_RECOVERED.json', {'raw_occurrences': 2,
        'distinct_os_processes': 2, 'unique_parent_test_runs': 1,
        'duplicate_reason': 'nextest immediate-final output repetition', 'process_pair': process[0]})
    available = {}
    for path in list(native.rglob('*')) + list(setup.iterdir()) + list(ROOT.iterdir()):
        if path.is_file():
            data = path.read_bytes()
            available.setdefault(hashlib.sha256(data).hexdigest(), []).append(str(path))
    old_entries = [x for stage in original_plan['stages'][7:] for x in stage['files']]
    retained = [{**x, 'recovered_exact_sources': available.get(x['sha256'], []),
                 'exact_bytes_recovered': x['sha256'] in available} for x in old_entries]
    save(ROOT / 'PRE_RESET_ARTIFACT_RECOVERY.json', {'schema': 'hepta.parent-fence.pre-reset-artifacts.v1',
        'purpose': 'Account for the former local publication plan; missing entries are not claimed to be retained.',
        'all_native_command_logs_and_final_sources_recovered_from_original_archive': True,
        'previous_root_final_review_recovered': False,
        'previous_root_final_review_sha256': 'a3d36d9da2f5ab85b1139770a6cfa4953c2b4e76eb5cf694bd88f51b6c0724cd',
        'entries': retained})
    for label in ('setup', 'validation'):
        value = unpack_tool(json.loads((ROOT / f'RECOVERED_{label}_PROCESS_LOG.json').read_text()))
        for stream in ('stdout', 'stderr'):
            part = value[stream]
            data = bytes.fromhex(part['bytes_hex'])
            assert part['offset'] == 0 and part['eof'] and len(data) == part['size']
            (ROOT / f'{label}.provider.{stream}.log').write_bytes(data)
    transfer = []
    for index in range(4):
        item = unpack_tool(json.loads((ROOT / f'archive_chunk_{index}.json').read_text()))
        transfer.append({k: item[k] for k in ('offset', 'next_offset', 'chunk_sha256', 'version', 'eof')})
    save(ROOT / 'RECOVERY_TRANSFER_CHECK.json', {'archive': ident((ROOT / 'validation-v1-results.tar.gz').read_bytes()),
        'chunks': transfer, 'archive_regular_files': 67, 'native_command_log_pairs_verified': 18,
        'final_source_files_verified': 22, 'setup_files_recovered': 22, 'native_jobs_rerun': 0})
    save(ROOT / 'DELIVERY_RECOVERED.json', {'schema': 'hepta.parent-fence.recovered-delivery.v1',
        'baseline': result['baseline'], 'source_commit': '4bd95ed9091f4657aa868a58d91cbdee7f5ce5bb',
        'archive': ident((ROOT / 'validation-v1-results.tar.gz').read_bytes()),
        'native_result': ident((native / 'RESULT.json').read_bytes()),
        'counterexample': result['counterexample'], 'full_tests': {'run': 391, 'passed': 391, 'skipped': 0,
        'new_test_functions_passed': 11, 'unique_parent_process_test': 1, 'distinct_os_processes': 2},
        'fix_changed_source_files': 0, 'fmt_changed_source_files': 13, 'tests_after_fix_or_fmt': 0,
        'remote_source_bytes_verified': ident((ROOT / 'REMOTE_SOURCE_BYTE_CHECK.json').read_bytes()),
        'root_recovery_review': ident((ROOT / 'ROOT_REVIEW_RECOVERY.json').read_bytes()),
        'resource_scope': 'Recorded per-command Linux wait4 wall/CPU/RSS; not isolated model cost.',
        'remaining_warnings': ['Existing unused imbl patch', 'Existing type_complexity and cloned_ref_to_slice_refs in unchanged cell_temporal_split_fault_tests.rs'],
        'recovery_boundary': 'Native evidence was recovered from ROG with exact original hashes. Some unsent local notes and tool envelopes were lost; the previous intended artifact inventory records their identities without claiming presence. The new root recovery review is not the missing original final review.',
        'scope': 'Bare TemporalTraceV2 durable parent freeze; no target-ready, routing CAS, unique physical replica, global budget, external exactly-once effects, or RSI claim.'})
    batches = {'H_native_validation_evidence': [], 'I_recovery_and_publication_evidence': []}

    def copy(batch, path, relative):
        target = OUT / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        data = target.read_bytes()
        assert data == path.read_bytes()
        batches[batch].append({'path': PREFIX + relative, 'local_path': str(target), **ident(data),
            'git_blob_sha': hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()})

    h = 'H_native_validation_evidence'
    copy(h, ROOT / 'validation-v1-results.tar.gz', 'native/validation-v1-results.tar.gz')
    for name in ('RESULT.json', 'FREEZE.json', 'SOURCE_BASE.json', 'ROOT_PRETEST_REVIEW.json',
                 'EXTERNAL_SOURCE_CLOSURE.json', 'VALIDATE_REMOTE.py', 'FIX_DIFF.patch', 'POSTFMT_DIFF.patch',
                 '10_cold_fence_replay_mutant.stderr.log', '11_full_neuron.stderr.log', '12_fix.stderr.log',
                 '13_fmt.stdout.log', '13_fmt.stderr.log', '14_diff_check.stdout.log', '14_diff_check.stderr.log',
                 '17_final_numstat.stdout.log', 'frozen_source.tar.gz'):
        copy(h, native / name, 'native/' + name)
    copy(h, ROOT / 'recovered-setup-v1.tar.gz', 'setup/recovered-setup-v1.tar.gz')
    for name in ('RESULT.json', 'SETUP_REMOTE.py'):
        copy(h, setup / name, 'setup/' + name)
    copy(h, ROOT / 'SETUP_RECOVERY_INVENTORY.json', 'setup/FILE_MANIFEST.json')
    i = 'I_recovery_and_publication_evidence'
    for name in ('ROOT_REVIEW_RECOVERY.json', 'REMOTE_SOURCE_BYTE_CHECK.json', 'PRE_RESET_ARTIFACT_RECOVERY.json',
                 'FINAL_SOURCE_MANIFEST_RECOVERED.json', 'UNIQUE_PROCESS_EVIDENCE_RECOVERED.json',
                 'DELIVERY_RECOVERED.json', 'RECOVERY_TRANSFER_CHECK.json', 'RECOVERY_ARCHIVE_INFO.json',
                 'RECOVERY_SOURCE_PREFLIGHT.json', 'RECOVERED_setup_STATUS.json', 'RECOVERED_validation_STATUS.json',
                 'setup.provider.stdout.log', 'setup.provider.stderr.log', 'validation.provider.stdout.log',
                 'validation.provider.stderr.log', 'prepare_recovered_evidence.py'):
        copy(i, ROOT / name, 'recovery/' + name)
    copy(i, ROOT / 'chain-v1/SOURCE_PUBLICATION_CHAIN.json', 'recovery/SOURCE_PUBLICATION_CHAIN.json')
    copy(i, ROOT / 'parentfence_plan.json', 'recovery/PRE_RESET_PUBLICATION_PLAN.json')
    copy(i, ROOT / 'README_RECOVERED.md', 'README.md')
    entries = [entry for group in batches.values() for entry in group]
    save(OUT / 'EVIDENCE_FILES.json', {'schema': 'hepta.parent-fence.retained-evidence.v1',
         'files': entries, 'inventory_excludes_itself': True})
    path = OUT / 'EVIDENCE_FILES.json'
    data = path.read_bytes()
    batches[i].append({'path': PREFIX + 'EVIDENCE_FILES.json', 'local_path': str(path), **ident(data),
        'git_blob_sha': hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()})
    stages = []
    for name, files in batches.items():
        human = sum(len(Path(x['local_path']).read_bytes().splitlines()) for x in files if Path(x['local_path']).suffix in ('.py', '.md'))
        assert human < 800
        stages.append({'name': name, 'files': files, 'human_authored_lines': human,
                       'generated_logs_json_patches_and_archives_are_mechanical': True})
    save(ROOT / 'RECOVERED_PUBLICATION_PLAN.json', {'source_commit': '4bd95ed9091f4657aa868a58d91cbdee7f5ce5bb', 'stages': stages})
    print(json.dumps({'evidence_files': sum(len(s['files']) for s in stages),
        'stages': [{'name': s['name'], 'files': len(s['files']), 'human_lines': s['human_authored_lines']} for s in stages],
        'unrecovered_previous_planned_artifacts': sum(not x['exact_bytes_recovered'] for x in retained)}, indent=2))


if __name__ == '__main__':
    main()
