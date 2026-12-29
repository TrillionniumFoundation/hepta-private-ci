"""Author-side source assembly only; no target files, candidate imports or probes."""
from pathlib import Path
import hashlib
import json
import os

HERE = Path(__file__).resolve().parent
WORKSPACE = Path('/workspace/scratch/29c21622cfa1')
PAIRED = WORKSPACE / 'ndu_hard_lower_paired_runner_v2'
PAIRED_SOURCE = 'aed075ee31475f603c4fad3d3669e054fc97183d0a8dca43ef5ba4021ab2dbbe'
ROG = '/home/qian-qi/work/ndu-hard-lower-paired-29c21622-20261227-v2'
PREFLIGHT = '/home/qian-qi/work/ndu-hard-lower-readonly-preflight-29c21622-20261227-v2'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def save(name, raw):
    p = HERE / name
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    if p.read_bytes() != raw:
        raise OSError('Assembly full readback')
    return pin(raw)


def js(name, value):
    return save(name, (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False,
                                 allow_nan=False) + '\n').encode())


def unwrap(value):
    for _ in range(8):
        if isinstance(value, dict) and value.get('status') == 'fulfilled' and 'value' in value:
            value = value['value']; continue
        if isinstance(value, dict) and value.get('structuredContent') is not None:
            value = value['structuredContent']; continue
        if isinstance(value, dict) and 'content' in value:
            texts = [v['text'] for v in value['content'] if v.get('type') == 'text']
            if len(texts) == 1:
                value = json.loads(texts[0]); continue
        return value
    raise ValueError('Bounded stored tool unwrapping')


def main():
    mraw = (PAIRED / 'SOURCE_MANIFEST.json').read_bytes()
    if pin(mraw)['sha256'] != PAIRED_SOURCE:
        raise ValueError('Paired source changed')
    mf = json.loads(mraw)
    if len(mf['files']) != 186:
        raise ValueError('Exact paired membership')
    identities = []
    paired_names = [
        'SOURCE_MANIFEST.json', 'executor/prepare_install.py', 'source/hl_io.py',
        'source/hl_admission.py', 'source/hl_contract.py', 'source/run_pair.py',
        'source/run_arm.py', 'source/hl_arm.py', 'source/hl_cache.py',
        'dependencies/shared/saved_checkpoint.py',
        'dependencies/base/research/mm4_inputs.py',
        'metadata/PUBLIC_INPUT_BINDING.original.json',
        'metadata/JOINT_CHECKPOINT_METADATA.json', 'metadata/DIRECT_DEPENDENCIES.json',
        'dependencies/base/bindings/ENVIRONMENT_LOCK.json',
        'dependencies/base/bindings/NATIVE_ORIGIN.json',
        'templates/SOURCE_INSTALL_REQUEST.template.json',
        'templates/ROOT_RUN_BINDING.template.json',
        'templates/ROOT_SOURCE_REVIEW.template.json',
        'templates/NORMAL_REQUEST.template.json',
        'RESOURCE_BOUNDS_ZH.md', 'ADMISSION_ZH.md']
    for name in paired_names:
        raw = (PAIRED / name).read_bytes()
        if name != 'SOURCE_MANIFEST.json' and pin(raw) != mf['files'][name]:
            raise ValueError('Paired original identity: ' + name)
        dest = 'evidence/paired/' + name
        save(dest, raw)
        identities.append({'source': str(PAIRED / name), 'copy': dest, **pin(raw),
                           'kind': 'unchanged_paired_source_or_metadata'})

    public = json.loads((PAIRED / 'metadata/PUBLIC_INPUT_BINDING.original.json').read_bytes())
    checkpoint = json.loads((PAIRED / 'metadata/JOINT_CHECKPOINT_METADATA.json').read_bytes())
    exports = json.loads((PAIRED / 'metadata/DIRECT_DEPENDENCIES.json').read_bytes())
    env = json.loads((PAIRED / 'dependencies/base/bindings/ENVIRONMENT_LOCK.json').read_bytes())
    native = json.loads((PAIRED / 'dependencies/base/bindings/NATIVE_ORIGIN.json').read_bytes())
    files = []

    def add(label, role, item, provenance):
        descriptor = {k: item[k] for k in ('path', 'bytes', 'sha256')}
        if type(descriptor['bytes']) is not int or descriptor['bytes'] <= 0:
            raise ValueError('Exact nonempty file descriptor')
        if not Path(descriptor['path']).is_absolute():
            raise ValueError('Absolute original ROG path')
        files.append({'label': label, 'role': role, **descriptor,
                      'source_field': provenance,
                      'read_semantics': 'stream_full_bytes_SHA_only_no_decode',
                      'required': True, 'require_single_link': True,
                      'require_final_non_symlink': True})

    add('python_executable', 'environment', env['python'],
        'dependencies/base/bindings/ENVIRONMENT_LOCK.json:python')
    for label, item in env['dependency_files'].items():
        add(label, 'environment', item,
            'dependencies/base/bindings/ENVIRONMENT_LOCK.json:dependency_files.' + label)
    add('original_native_binary', 'native_binary_not_executed',
        {'path': native['binding']['binary_path'], 'bytes': native['binary_bytes'],
         'sha256': native['binding']['binary_sha256']},
        'dependencies/base/bindings/NATIVE_ORIGIN.json:binding/binary_bytes')
    add('original_base23_owner', 'npz_hash_only', public['owner_npz'],
        'metadata/PUBLIC_INPUT_BINDING.original.json:owner_npz')
    add('original_kernel_archive', 'npz_hash_only', public['kernel_npz'],
        'metadata/PUBLIC_INPUT_BINDING.original.json:kernel_npz')
    add('original_shared_BEFORE_58_array_checkpoint', 'npz_hash_only', checkpoint,
        'metadata/JOINT_CHECKPOINT_METADATA.json:top_level_descriptor')
    for key, role in [('observed_files', 'old_public_observed_hash_only'),
                      ('embedding_files', 'old_public_F32_hash_only')]:
        for row, items in enumerate(public[key]):
            for mode, item in enumerate(items):
                add(key + '_ordinal' + str(row + 2) + '_mode' + str(mode), role, item,
                    'metadata/PUBLIC_INPUT_BINDING.original.json:' + key + '[' + str(row) + '][' + str(mode) + ']')
    add('historical_public_preparation_record', 'public_preparation_receipt_hash_only',
        public['public_preparation']['record'],
        'metadata/PUBLIC_INPUT_BINDING.original.json:public_preparation.record')
    for label, item in exports.items():
        add(label, 'old_exposed_export_operator_preparation_IO', item,
            'metadata/DIRECT_DEPENDENCIES.json:' + label)
    if len(files) != 27 or len({x['path'] for x in files}) != 27:
        raise ValueError('Exactly27 required original external files')
    if sum(x['bytes'] for x in files if x['role'].startswith('old_public_')) != 144846:
        raise ValueError('Exactly16 original public files and original byte total')

    archive = pin((PAIRED / 'SOURCE_ONLY.zip').read_bytes())
    if archive != {'bytes': 753936, 'sha256': 'b5aeaf43530d50b18df00fdbf00ca4d8cd210ee5c7eacb1ce57eef661875c4c4'}:
        raise ValueError('Frozen uploaded paired archive')
    installer = mf['files']['executor/prepare_install.py']
    plan = {
        'schema': 'ndu.mm4.hard-lower.readonly-host-plan.v2',
        'state': 'source_only_not_executed_not_an_authorization',
        'host': 'rog', 'paired_source_manifest_sha256': PAIRED_SOURCE,
        'paired_source_manifest': pin(mraw),
        'paired_source_members_including_manifest': 187,
        'paired_AST_compile_only_files': 93,
        'required_original_files': files,
        'required_original_count': len(files),
        'required_original_bytes': sum(x['bytes'] for x in files),
        'operator_exposure': {
            'old_exposed_export_distinct_files': 3,
            'old_exposed_export_bytes': sum(x['bytes'] for x in files if x['role'] == 'old_exposed_export_operator_preparation_IO'),
            'full_hash_reads_are_IO_even_without_JSON_decode': True,
            'new_private_descriptor_payload_sources': 0,
            'prospective_N7_target_access': 0,
            'not_a_claim_that_development_labels_were_never_exposed': True},
        'incoming': [
            {'label': 'paired_source_archive', 'role': 'source_archive',
             'path': ROG + '/incoming/SOURCE_ONLY.zip', **archive},
            {'label': 'paired_source_installer', 'role': 'source_installer_not_executed_by_probe',
             'path': ROG + '/incoming/prepare_install.py', **installer}],
        'locations': {'paired_root': ROG, 'source_package': ROG + '/source_package',
            'installation_report': ROG + '/source_install_once_v1',
            'science_output': ROG + '/first_paired_v1',
            'root_review': ROG + '/controls/ROOT_SOURCE_REVIEW.json',
            'root_run_binding': ROG + '/controls/ROOT_RUN_BINDING.json',
            'preflight_root': PREFLIGHT, 'known_existing_ancestor': '/home/qian-qi/work'},
        'environment_runtime_metadata': {k: env[k] for k in
            ('version', 'implementation', 'system', 'machine', 'byteorder', 'numpy_version')},
        'optional_provenance_not_opened_by_probe': [
            {'label': 'historical_checkpoint_admission_report',
             **checkpoint['admission_report'],
             'reason': 'saved_checkpoint.load consumes the NPZ descriptor; this report path is not opened by that function'}],
        'paired_resources': json.loads((PAIRED / 'templates/ROOT_RUN_BINDING.template.json').read_bytes())['resource_limits'],
        'probe_resources': {'wall_work_seconds': 50, 'wall_cleanup_seconds': 10,
            'CPU_soft_hard_seconds': [40, 45], 'AS_bytes': 256 << 20,
            'max_file_bytes': 16 << 20, 'max_streamed_bytes': 128 << 20,
            'chunk_bytes': 1 << 20, 'output_total_bytes': 8 << 20,
            'normal_timeout_seconds': 90, 'normal_memory_bytes': 256 << 20},
        'author_executed_probe': False, 'candidate_imports': 0,
        'no_remote_discovery_or_execution_in_probe': True,
        'exact_old_host_paths_no_backend_substitution': True}
    js('metadata/ROG_DEPENDENCY_PLAN.json', plan)

    cli_sources = [
        ('root_ndu_cloud_route_v1', n) for n in (
            'HELP_REQUEST.json', 'HELP_LOGS.original.json',
            'EVALUATE_HELP_REQUEST.json', 'EVALUATE_LOGS.original.json',
            'COLAB_ELIGIBILITY_REQUEST.json', 'KAGGLE_ELIGIBILITY_REQUEST.json',
            'INSTALLED_CLI_WRAPPER.original.json', 'RESOURCE_PROFILE_SOURCE.original.json')]
    cli_sources += [('root_saturated_clock_cloud_selection_v1', n) for n in (
        'COLAB_REQUEST.original.json', 'COLAB_STATUS_002.original.json', 'COLAB_LOGS_002.original.json',
        'KAGGLE_REQUEST.original.json', 'KAGGLE_STATUS_002.original.json', 'KAGGLE_LOGS_002.original.json',
        'EXECUTE_START.original.json', 'EXECUTE_STATUS_001.original.json', 'EXECUTE_LOGS_001.original.json')]
    decoded = {}
    for folder, name in cli_sources:
        original = WORKSPACE / folder / name
        raw = original.read_bytes(); copy = 'evidence/cli/' + folder + '/' + name
        save(copy, raw)
        identities.append({'source': str(original), 'copy': copy, **pin(raw),
                           'kind': 'historical_CLI_original_not_new_provider_observation'})
        value = unwrap(json.loads(raw))
        if isinstance(value, dict) and 'stdout' in value:
            stream = value['stdout']; output = bytes.fromhex(stream['bytes_hex'])
            if not (stream['offset'] == 0 and stream['next_offset'] == len(output)
                    and stream['size'] == len(output) and stream['eof'] is True):
                raise ValueError('Complete historical CLI stream')
            save('evidence/cli/decoded/' + folder + '/' + name + '.stdout', output)
            decoded[folder + '/' + name] = {'job_id': value['job_id'],
                                           'stdout': pin(output), 'body': output.decode()}
    cli = {
        'schema': 'ndu.mm4.hard-lower.CLI-discovery-evidence.v2',
        'executable': '/home/qian-qi/.local/bin/hepta-compute',
        'commands_source': 'evidence/cli/root_ndu_cloud_route_v1/*REQUEST.json',
        'commands': [
            {'label': 'top_help', 'args': ['--help']},
            {'label': 'evaluate_help', 'args': ['evaluate', '--help']},
            {'label': 'colab_qiqian_cpu_eligibility', 'args': ['evaluate', '--provider', 'colab', '--account', 'qiqian', '--accelerator', 'cpu', '--timeout', '60', '--json']},
            {'label': 'kaggle_cpu_eligibility', 'args': ['evaluate', '--provider', 'kaggle', '--accelerator', 'cpu', '--timeout', '60', '--json']}],
        'historical_observations': {},
        'future_discovery_status': 'NOT_EXECUTED',
        'eligibility_is_not_allocation_ownership_or_profile_admission': True,
        'no_authorize_adoption_or_permission_change_in_this_package': True,
        'fixed_paired_backend_is_ROG_not_a_cloud_package': True}
    for label, key in [
        ('colab_eligibility', 'root_saturated_clock_cloud_selection_v1/COLAB_LOGS_002.original.json'),
        ('kaggle_eligibility', 'root_saturated_clock_cloud_selection_v1/KAGGLE_LOGS_002.original.json'),
        ('colab_execution_refusal', 'root_saturated_clock_cloud_selection_v1/EXECUTE_LOGS_001.original.json')]:
        row = decoded[key]
        cli['historical_observations'][label] = {'job_id': row['job_id'], 'stdout': row['stdout'],
            'value': json.loads(row['body']), 'raw_original': 'evidence/cli/' + key}
    js('metadata/CLI_DISCOVERY_AND_HISTORY.json', cli)

    request = json.loads((PAIRED / 'templates/SOURCE_INSTALL_REQUEST.template.json').read_bytes())
    replacements = {'<SOURCE_ONLY_ZIP_SHA256>': archive['sha256'],
                    '<SOURCE_ONLY_ZIP_BYTES>': str(archive['bytes']),
                    '<SOURCE_MANIFEST_SHA256>': PAIRED_SOURCE}
    request['args'] = [replacements.get(v, v) for v in request['args']]
    js('templates/PAIRED_SOURCE_INSTALL.proposed.json', request)
    for mode in ('external', 'before-install', 'installed'):
        req = {'host': 'rog', 'executable': '/usr/bin/python3.14',
            'args': ['-I', '-B', '-u', PREFLIGHT + '/source/probe_readonly.py',
                     '--package-root', PREFLIGHT, '--source-sha', '<PREFLIGHT_SOURCE_MANIFEST_SHA256>',
                     '--mode', mode, '--output', PREFLIGHT + '/actual_' + mode.replace('-', '_') + '_v1'],
            'cwd': '/home/qian-qi/work',
            'idempotency_key': 'ndu-hard-lower-readonly-' + mode + '-29c21622-v2',
            'timeout_seconds': 90, 'cpu_quota_percent': 100, 'memory_max_bytes': 256 << 20, 'nice': 15}
        js('templates/NORMAL_PREFLIGHT_' + mode.replace('-', '_') + '.template.json', req)
    for provider in ('colab', 'kaggle'):
        old_name = 'COLAB_ELIGIBILITY_REQUEST.json' if provider == 'colab' else 'KAGGLE_ELIGIBILITY_REQUEST.json'
        req = json.loads((WORKSPACE / 'root_ndu_cloud_route_v1' / old_name).read_bytes())
        req['cwd'] = '/home/qian-qi/work'
        req['idempotency_key'] = 'ndu-hard-lower-provider-' + provider + '-29c21622-preflight-v2'
        js('templates/NORMAL_DISCOVERY_' + provider + '.proposed.json', req)
    js('metadata/SOURCE_EVIDENCE_IDENTITIES.json', {
        'files': identities, 'count': len(identities),
        'only_source_and_saved_public_control_metadata_read': True,
        'new_original_ROG_export_body_reads': 0, 'remote_calls': 0,
        'science_candidate_or_probe_executions': 0})
    print(json.dumps({'required_original_files': len(files),
        'required_original_bytes': sum(x['bytes'] for x in files),
        'evidence_originals': len(identities), 'probe_executed': False}, sort_keys=True))


if __name__ == '__main__':
    main()
