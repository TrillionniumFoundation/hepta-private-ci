"""New profile authorization; old source qualification is never this run."""
from pathlib import Path
import json
import gh_contract as R
import gh_bootstrap
import gh_io as io

def admit_gc_actual(bundle, retain):
    from hl_admission import normal
    from hl_io import unwrap_tool
    gc_root = '/home/qian-qi/work/ndu-active-child-ndu-fixed5-29c21622-v1r1'
    output = gc_root + '/first_qualification_v1'
    def get(name):
        pin = bundle[name]
        if type(pin) is not dict or set(pin) != {'path', 'bytes', 'sha256'}:
            raise ValueError('Pinned real upstream original ' + name)
        raw = io.read_file(pin['path'], R.META_CAP, pin)
        retain('UPSTREAM_' + name + '.original.json', raw)
        return raw
    normals = {}
    for prefix in ('producer', 'reader'):
        request = json.loads(get(prefix + '_request'))
        start = json.loads(get(prefix + '_start'))
        rep = bundle[prefix + '_start_representation']
        if rep == 'tool-envelope': start = unwrap_tool(start)
        elif rep != 'flat-json': raise ValueError('Explicit actual START representation')
        proof = normal(get(prefix + '_status'), get(prefix + '_logs'), bundle[prefix + '_job_id'],
                       representation=bundle[prefix + '_representation'])
        job = start.get('job')
        if (type(job) is not dict or job.get('id') != bundle[prefix + '_job_id']
                or job.get('launch_state') != 'launched' or job.get('launch_error') is not None
                or any(job.get(k) != request.get(k) for k in ('host', 'executable', 'args', 'cwd', 'idempotency_key'))
                or request.get('host') != 'rog' or request.get('executable') != '/usr/bin/python3.14'):
            raise ValueError('Complete actual upstream normal identity')
        for stream, data in proof['streams'].items():
            if len(data['raw']) > R.LOG_CAP: raise ValueError('Original complete stream bound')
            retain('UPSTREAM_' + prefix + '_' + stream + '.original', data['raw'])
        normals[prefix] = {'request': request, 'job': job,
                           'stdout': proof['streams']['stdout']['raw']}
    science_binding = json.loads(get('producer_binding'))
    args = ['-I', '-B', '-u', gc_root + '/source_package/source/run_once.py',
        '--root', gc_root + '/source_package', '--source-sha', R.GC_SOURCE,
        '--binding', bundle['producer_binding']['path'], '--binding-sha', bundle['producer_binding']['sha256'],
        '--output', output]
    request = normals['producer']['request']
    if (request.get('args') != args or request.get('cwd') != gc_root
            or request.get('idempotency_key') != 'ndu-active-child-ndu-fixed5-29c21622-v1r1'
            or science_binding.get('source_manifest_sha256') != R.GC_SOURCE):
        raise ValueError('The actual connected GC R1 fixed-five producer')
    reader_binding = json.loads(get('reader_binding'))
    rr = normals['reader']['request']; rargs = rr.get('args', [])
    if (rargs[:4] != ['-I', '-B', '-u', gc_root + '/source_package/source/verify_saved.py']
            or len(rargs) != 14 or rargs[4:10] != ['--root', gc_root + '/source_package',
                '--source-sha', R.GC_SOURCE, '--binding', bundle['reader_binding']['path']]
            or rargs[10:12] != ['--binding-sha', bundle['reader_binding']['sha256']]
            or rargs[12] != '--output'
            or reader_binding.get('normal', {}).get('job_id') != bundle['producer_job_id']
            or reader_binding.get('source_manifest_sha256') != R.GC_SOURCE):
        raise ValueError('Actual complete GC independent reader request, not another profile')
    normal_inputs = reader_binding['normal']
    if (any(normal_inputs.get(k) != bundle['producer_' + k]
            for k in ('request', 'start', 'status', 'logs', 'representation', 'start_representation'))
            or bundle['reader_result']['path'] != str(Path(rargs[13]) / 'RESULT.json')
            or bundle['reader_return']['path'] != str(Path(rargs[13]) / 'FULL_READBACK_RETURN.json')
            or bundle['producer_receipt']['path'] != output + '/RECEIPT.json'):
        raise ValueError('Exact upstream reader input originals and output locations')
    receipt = json.loads(get('producer_receipt'))
    result = json.loads(get('reader_result')); full = json.loads(get('reader_return'))
    if (receipt.get('passed') is not True or receipt.get('error') is not None
            or receipt.get('preservation_errors') != [] or receipt.get('source_manifest_sha256') != R.GC_SOURCE
            or receipt.get('binding_sha256') != bundle['producer_binding']['sha256']
            or result.get('passed') is not True or result.get('error') is not None
            or full.get('passed') is not True or full.get('source_manifest_sha256') != R.GC_SOURCE
            or full.get('normal_job') != bundle['producer_job_id']
            or full.get('model_codec_native_or_gradient_calls') != 0
            or full.get('causal_join', {}).get('native_commands') != 50
            or full.get('causal_join', {}).get('terminal_actual_word_joins') != 90
            or full.get('archive') != reader_binding.get('archive')
            or json.loads(normals['reader']['stdout']) != result
            or json.loads(normals['producer']['stdout']) != {'schema': 'ndu.active-child-C0.receipt.v1',
                'passed': True, 'receipt': output + '/RECEIPT.json'}
            or any(full['archive'].get(k) != receipt['archive'].get(k) for k in ('path', 'bytes', 'sha256'))):
        raise ValueError('Prior actual source generation and complete independent typed readback must pass')
    return {'producer_job': bundle['producer_job_id'], 'reader_job': bundle['reader_job_id'],
        'source_manifest_sha256': R.GC_SOURCE, 'archive': full['archive'],
        'large_upstream_archive_not_reread_here': True, 'admission_source': 'complete pinned upstream reader'}

def admit(root, source_sha, binding_path, binding_sha, retain_original):
    root = Path(root).resolve(strict=True)
    if str(root) != R.SOURCE_ROOT: raise ValueError('New isolated hard comparison namespace')
    sources = gh_bootstrap.configure(root, source_sha)
    raw = io.read_file(binding_path, R.META_CAP)
    if io.sha(raw) != io.digest(binding_sha): raise ValueError('Whole actual root binding')
    retain_original('ROOT_BINDING.original.json', raw); b = io.read_json(binding_path, R.META_CAP)
    required = {'schema', 'profile', 'source_manifest_sha256', 'normal_key', 'output_root', 'resources',
        'publication_commit', 'root_review', 'gc_actual', 'no_retry', 'automatic_adoption', 'study_scope'}
    if (set(b) != required or b['schema'] != 'ndu.gc-hard.root-binding.v1' or b['profile'] != R.PROFILE
            or b['source_manifest_sha256'] != source_sha or b['normal_key'] != R.KEY
            or b['output_root'] != R.OUTPUT_ROOT or b['resources'] != R.resources()
            or b['no_retry'] is not True or b['automatic_adoption'] is not False
            or b['study_scope'] != 'exposed-N2-one-SSE-proposal-hard-acceptance'
            or type(b['publication_commit']) is not str or len(b['publication_commit']) != 40
            or any(x not in '0123456789abcdef' for x in b['publication_commit'])):
        raise ValueError('Exact new finite root authorization; no historical first-run claim')
    review_raw = io.read_file(b['root_review']['path'], R.META_CAP, b['root_review'])
    retain_original('ROOT_REVIEW.original.json', review_raw); review = json.loads(review_raw)
    if (review.get('schema') != 'ndu.gc-hard.root-review.v1'
            or review.get('source_manifest_sha256') != source_sha
            or review.get('publication_commit') != b['publication_commit']
            or review.get('not_actual') is not False
            or any(review.get(k) is not True for k in ('source_review_passed', 'one_candidate_authorized',
                'actual_environment_and_resources_admitted', 'old_exposed_three_exports_authorized_after72',
                'same_key_existing_attempts_reconciled'))
            or review.get('new_private_target_source_authorized') is not False):
        raise ValueError('Real new operator review; old qualification is not target authorization')
    pf = review['preflight']; pfraw = io.read_file(pf['path'], R.META_CAP, pf)
    retain_original('PREFLIGHT.original.json', pfraw); preflight = json.loads(pfraw)
    inputs = io.read_json(root / 'metadata/INPUT_FILES.json', R.META_CAP)['files']
    if (preflight.get('schema') != 'ndu.gc-hard.readonly-preflight.v1' or preflight.get('passed') is not True
            or preflight.get('error') is not None or preflight.get('source_manifest_sha256') != source_sha
            or len(preflight.get('files', ())) != 24 or len(inputs) != 24
            or preflight.get('model_codec_native_calls') != 0
            or preflight.get('old_export_body_reads') != 0
            or preflight.get('selected_NPY_member_bytes', R.SELECTED_NPY_CAP + 1) > R.SELECTED_NPY_CAP):
        raise ValueError('Same twenty-four public/runtime inputs and deferred target body gate')
    for i, (a, d) in enumerate(zip(preflight['files'], inputs)):
        if (a.get('index') != i or a.get('role') != d['role'] or a.get('file') != d['file']
                or a.get('actual') != {k: d['file'][k] for k in ('bytes', 'sha256')}
                or a.get('passed') is not True): raise ValueError('Complete original input/runtime identity')
    exports = io.read_json(root / R.PAIRED_REL / 'metadata/DIRECT_DEPENDENCIES.json', R.META_CAP)
    stats = preflight.get('old_export_metadata', ())
    if (len(stats) != 3 or {x['role'] for x in stats} != set(exports)
            or any(x['pin'] != exports[x['role']] or x['size'] != exports[x['role']]['bytes']
                or x['body_opened'] is not False or x['sha_not_revalidated_until_complete72_seal'] is not True
                for x in stats)):
        raise ValueError('Three legacy export paths exist; body hashes are deliberately deferred')
    upstream = admit_gc_actual(b['gc_actual'], retain_original)
    import hl_admission
    paired = root / R.PAIRED_REL
    historical = hl_admission.prerequisites(paired); environment = hl_admission.environment(paired)
    return {'run_identity': io.sha(raw), 'binding': b, 'sources': sources, 'root_review': review,
        'preflight': preflight, 'historical': historical, 'environment': environment,
        'upstream_gc': upstream, 'root_binding_pin': io.pin(raw),
        'global_first_run_or_natural_holdout_claim': False}

def imported_numpy(report):
    import numpy as np
    lock = report['environment']['lock']
    if np.__version__ != lock['numpy_version'] or Path(np.__file__).resolve() != Path(lock['numpy_origin']).resolve():
        raise ValueError('Actual frozen NumPy origin/version')
    return {'version': np.__version__, 'origin': str(Path(np.__file__).resolve())}
