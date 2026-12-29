"""Local-only preparation for the published prospective checkpoint exporter.

Default: verify retained originals and create the input/review, without creating
an executable authorization. --finalize is for root after stage470 publication;
it creates local upload arguments and the exact request, but never uploads or
starts anything. No candidate import, scientific calculation, or target read.
"""
import argparse
import ast
import base64
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import zipfile
import zlib

BASE = Path('/workspace/scratch/29c21622cfa1')
OUT = BASE / 'root_modal4_checkpoint_export_actual_v2'
BRIDGE = BASE / 'ndu_modal4_prospective_bridge_v2'
PREP = Path('/tmp/repo_audit_29c21622cfa1_modal4_prospective_bridge_sourceprep_v2')
BLOCAL = BASE / 'root_modal4_B_actual_v2r2'
ALOCAL = BASE / 'root_modal4_R_actual_v2r1'
REMOTE = '/home/qian-qi/work/ndu-modal4-prospective-bridge-source-29c21622-20261226-v2'
BROOT = '/home/qian-qi/work/ndu-four-modal-generation-training-29c21622-20261226-v2r2'
BOUT = BROOT + '/first_training_recovery_q1'
BM = '128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0'
BE = 'fa9ac57a842b0edb9f2dc4c826aca580a6772da2d23effe48da2432312f1739b'
SM = '9e46e4fb0b15e9150cf598ce8e18d146ac605640be5c581b4f5fb689ac55f268'
BJOB = '1a2b7257444-d253-3d0eb'
BKEY = 'ndu-modal4-stage-b-recovery-first-29c21622-20261226-v2r2'
KEY = 'ndu-modal4-checkpoint-export-first-29c21622-20261226-v2'
TRAIN = '306ebefc96f925e51eb9f2348a123392e631e38b77d5a527d09a83e1f4bba1d2'
BRANCH = 'refs/heads/research/ndu-output-control-20261225-29c216'
SCI = {'bytes': 924765296, 'sha256': '5ef6a8be1944ef847571f9ee467cca296044ddc4b624e58ee5bb29d52a0a8c64'}
CTL = {'bytes': 1659497, 'sha256': '0740ec75371da6e51625c51d4fa51e299f7bed22d67a4c59ca52ce6ab6796e01'}
checks = []
read_pins = {}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def ident(raw):
    return {'bytes': len(raw), 'sha256': sha(raw)}


def need(ok, label):
    checks.append({'check': label, 'passed': bool(ok)})
    if not ok:
        raise ValueError(label)


def read(path, expected=None):
    path = Path(path)
    data = path.read_bytes()
    actual = ident(data)
    if expected is not None:
        need(actual == {k: expected[k] for k in ('bytes', 'sha256')}, 'complete bytes/SHA: ' + str(path))
    old = read_pins.setdefault(str(path), actual)
    need(old == actual, 'unchanged local original: ' + str(path))
    return data


def js(path, expected=None):
    return json.loads(read(path, expected))


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode('utf-8')


def put(path, data):
    """Create-only; an identical already-created local artifact is read back."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != data:
            raise FileExistsError('Existing original differs: ' + str(path))
    else:
        with path.open('xb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
    if path.read_bytes() != data:
        raise OSError('Complete local write/readback differs: ' + str(path))
    return {'path': str(path), **ident(data)}


def tool(raw):
    """Parse for checks only. Transport always uses the original outer bytes."""
    obj = json.loads(raw)
    need(obj.get('isError') is not True, 'tool is not an error')
    sc = obj.get('structuredContent')
    if isinstance(sc, dict):
        if isinstance(sc.get('content'), str):
            return json.loads(sc['content'])
        return sc
    text = [x['text'] for x in obj.get('content', []) if x.get('type') == 'text']
    need(len(text) == 1, 'one exact tool text original')
    return json.loads(text[0])


def normal(request_raw, start_raw, status_raw, logs_raw, job_id, key):
    request = json.loads(request_raw)
    start, status, logs = map(tool, (start_raw, status_raw, logs_raw))
    job = start['job']
    need(job['id'] == status['job_id'] == logs['job_id'] == job_id, 'normal job identity')
    need(request['idempotency_key'] == job['idempotency_key'] == key, 'normal unique key')
    need(request['host'] == job['host'] == 'rog', 'normal host')
    for field in ('args', 'cwd', 'executable'):
        need(request[field] == job[field], 'normal request/start ' + field)
    need(sorted(request.get('env', {})) == sorted(job['env_keys']), 'normal environment key identity')
    need(start.get('launch', {}).get('ok') is True and job.get('launch_error') is None, 'normal actual launch')
    need(status['state'] == 'succeeded' and status['exit_code'] == 0, 'normal succeeded exit0')
    for field in ('output_complete', 'output_durable', 'terminal_publication_confirmed'):
        need(status.get(field) is True, 'normal ' + field)
    for field in ('automatic_retry', 'cancelled', 'timed_out'):
        need(status.get(field) is False, 'normal no ' + field)
    streams = {}
    for field in ('stdout', 'stderr'):
        item = logs[field]
        raw = bytes.fromhex(item['bytes_hex'])
        need(item['offset'] == 0 and item['eof'] is True, 'normal whole stream ' + field)
        need(item['size'] == item['next_offset'] == len(raw), 'normal stream length ' + field)
        need(item['text'].encode('utf-8') == raw, 'normal raw hex/text ' + field)
        need(status['log_bytes'][field] == {'seen': len(raw), 'stored': len(raw)}, 'normal stored/seen ' + field)
        need(status['log_synced'][field] is True and status['log_truncated'][field] is False and status['log_errors'][field] is None, 'normal durability ' + field)
        streams[field] = raw
    return request, start, status, streams


def archive_return(value, expected, members, label):
    need(value['archive_record'] == expected, label + ' whole original identity')
    for field in ('preservation_passed', 'full_member_sha_and_eof_crc_checked', 'within_fixed_cap'):
        need(value.get(field) is True, label + ' source-run ' + field)
    need(value.get('errors') == [], label + ' source-run no errors')
    verification = value['verification']
    need(verification['archive_record'] == expected and verification['members'] == members, label + ' source-run full verification identity')
    need(verification['full_member_sha_and_eof_crc_checked'] is True, label + ' source-run full member SHA CRC EOF')


def prepare():
    os.umask(0o077)
    # The installed source preparation is independently read completely here.
    smraw = read(BRIDGE / 'SOURCE_MANIFEST.json', {'bytes': 1867, 'sha256': SM})
    source_files = json.loads(smraw)['files']
    need(len(source_files) == 12, 'bridge exactly12 source members')
    for name, pin in source_files.items():
        read(BRIDGE / name, pin)
    prep_handoff = js(PREP / 'HANDOFF.json', {'bytes': 9278, 'sha256': 'd0c5f1f798f3603389d81c1f0b59f7e32d389e335e791fd09fa727debd9db033'})
    archive = read(PREP / 'STATIC.original.zip', prep_handoff['archive'])
    import io
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        mfraw = z.read('source_preparation_v1/FILE_MANIFEST.json')
        need(mfraw == read(PREP / 'readback/FILE_MANIFEST.json'), 'static archive manifest matches original readback')
        files = json.loads(mfraw)['files']
        need(len(z.infolist()) == 26 and len(set(z.namelist())) == 26, 'static archive exactly26 unique members')
        need(set(z.namelist()) == set(files) | {'source_preparation_v1/FILE_MANIFEST.json'}, 'static archive complete member set')
        for info in z.infolist():
            raw = z.read(info.filename)
            need(len(raw) == info.file_size and zlib.crc32(raw) & 0xffffffff == info.CRC, 'static full EOF CRC ' + info.filename)
            if info.filename in files:
                need(ident(raw) == files[info.filename], 'static member full SHA ' + info.filename)
            if info.filename in source_files:
                need(raw == read(BRIDGE / info.filename, source_files[info.filename]), 'static/current source equality ' + info.filename)
        need(z.read('SOURCE_MANIFEST.json') == smraw, 'static/current bridge MF equality')
    before = js(PREP / 'readback/SOURCE_BEFORE.json')
    after = js(PREP / 'readback/SOURCE_AFTER.json')
    need(after.get('unchanged') is True and {k: v for k, v in after.items() if k != 'unchanged'} == before, 'installed source/dependency before-after identical')
    need(before['source'] == source_files, 'installed bridge exactly current12')
    deps = before['dependencies']
    need(deps['source_manifest_sha256'] == BM and deps['executor_manifest_sha256'] == BE and deps['read_only'] is True, 'installed original dependency manifests')
    need(len(deps['source_files']) == 80 and len(deps['executor_files']) == 6, 'installed dependency80+6 exact identity sets')
    prepared = js(PREP / 'readback/RESULT.json')
    need(prepared['passed'] is True and prepared['python_AST_compile_only'] == 7 and prepared['candidate_imports'] == 0 and prepared['checkpoint_export'] == 0, 'actual bridge preparation success without export')
    prep_receipt = js(PREP / 'RECEIPT.original.json')
    need(prep_receipt['passed'] is True and prep_receipt['error'] is None and prep_receipt['finalization_errors'] == [], 'bridge preparation complete receipt')
    normal(read(PREP/'OPERATOR_REQUEST.original.json'), read(PREP/'OPERATOR_START.tool.json'), read(PREP/'OPERATOR_STATUS.tool.json'), read(PREP/'OPERATOR_LOGS.tool.json'), '1a2b72bfd99-d253-3d1d9', 'ndu-modal4-prospective-bridge-sourceprep-first-29c21622-20261226-v2')

    # Original MCP file contents are extracted, never reserialized as originals.
    products = {}
    extracted = {}
    for name in ('TERMINAL_CONTROLS.tool.json', 'SUCCESS_GATE.tool.json', 'RECOVERY_SOURCE_BRIDGE.tool.json'):
        batch = tool(read(BLOCAL / name))
        need(batch['encoding'] == 'utf-8' and batch['truncated'] is False, 'complete original batch ' + name)
        for item in batch['files']:
            raw = item['text'].encode('utf-8')
            need(item['eof'] is True and ident(raw) == {'bytes': item['size'], 'sha256': item['sha256']}, 'exact extracted original ' + item['path'])
            need(item['path'].startswith(BOUT + '/'), 'fixed B2 original path')
            rel = item['path'][len(BOUT)+1:]
            need(rel not in products, 'unique extracted B2 original ' + rel)
            products[rel] = {'path': item['path'], **ident(raw)}
            extracted[rel] = raw
    outer = json.loads(extracted['OUTER_RECEIPT.json'])
    science = json.loads(extracted['control/science.RECEIPT.json'])
    process = json.loads(extracted['science/PROCESS.json'])
    child = json.loads(extracted['control/CHILD_PROCESS.original.json'])
    gate = json.loads(extracted['control/SUCCESS_GATE_RETURN.json'])
    for name, obj in (('outer', outer), ('science', science)):
        need(obj['passed'] is True and obj['stage'] == 'B' and obj['error'] is None and obj['finalization_errors'] == [], name + ' actual complete PASS receipt')
    archive_return(outer['archive'], CTL, 106, 'B control')
    archive_return(outer['science_archive'], SCI, 101, 'B outer science')
    archive_return(science['archive'], SCI, 101, 'B science receipt')
    need(outer['science_archive'] == science['archive'], 'outer/science full archive return equality')
    need(outer['archive']['archive'] == BOUT+'/control.original.zip' and science['archive']['archive'] == BOUT+'/science.original.zip', 'B archive paths')
    need(process['status'] == 'PASSED' and process['error'] is None and process['finalization_errors'] == [], 'B process success')
    need(all(process['setup'].values()), 'B process all setup/study/close phases true')
    need(child['exit_code'] == 0 and child['full_streams'] is True and child['timed_out'] is False and child['supervision_errors'] == [] and child['stream_limit_exceeded'] is False, 'B child original success')
    for channel in ('stdout', 'stderr'):
        need(child['seen'][channel] == child['stored'][channel] == len(extracted['control/'+channel+'.original']), 'B child complete raw stream ' + channel)
    need(gate['passed'] is True, 'B original complete success gate')
    recoveryraw = read(BLOCAL/'RECOVERY_SOURCE_BRIDGE.original.json')
    need(recoveryraw == extracted['science/RECOVERY_SOURCE_BRIDGE.json'], 'recovery bridge full tool/local original equality')

    normal_inputs = {'request': 'NORMAL_REQUEST.actual.json', 'start': 'START.original.tool.json', 'status': 'STATUS.latest.tool.json', 'logs': 'LOGS.latest.tool.json'}
    normal_raw = {k: read(BLOCAL/v) for k, v in normal_inputs.items()}
    req, _, status, streams = normal(*(normal_raw[k] for k in ('request', 'start', 'status', 'logs')), BJOB, BKEY)
    need(req['executable'] == '/usr/bin/python3.14' and req['args'][:2] == ['-I', '-B'], 'B actual interpreter flags')
    need(req['args'][req['args'].index('--output')+1] == BOUT, 'B output exact')
    need(req['args'][req['args'].index('--source-manifest')+1] == BM and req['args'][req['args'].index('--executor-manifest')+1] == BE, 'B request exact manifests')
    need([len(streams[x]) for x in ('stdout','stderr')] == [267,0], 'B normal actual267/0')
    normal_summary = json.loads(streams['stdout'])
    need(normal_summary == {'control_archive': CTL, 'science_archive': SCI, 'passed': True, 'stage': 'B'}, 'B raw normal summary matches both receipts')

    transport = js(BLOCAL/'RESULT_TRANSPORT_REVIEW.json')
    result_raw = read(BLOCAL/'RESULT.original.json', transport['source'])
    gzraw = read(BLOCAL/'RESULT.original.json.gz', transport['transport'])
    need(transport['passed'] is True and gzip.decompress(gzraw) == result_raw, 'full public RESULT exact gzip transport')
    need(transport['source']['path'] == BOUT+'/science/RESULT.json', 'full public result original path')
    need(ident(result_raw) == {'bytes': 1311551, 'sha256': '1087489704c9458949bfd828160d1c575c705ce95582bd3bec87ab4aa653604a'}, 'fixed full public RESULT identity')
    result = json.loads(result_raw)
    need(result['passed'] is True and result['stage'] == 'B' and result['schema'] == 'ndu.modal4.actual-stage-result.v2', 'full public B actual success schema')
    need(result['source_manifest_sha256'] == BM and result['executor_manifest_sha256'] == BE, 'full public B exact current sources')
    need(result['published_commit'] == req['args'][req['args'].index('--published-commit')+1], 'public result same original B publication')
    need(result['input_binding_sha256'] == req['args'][req['args'].index('--input-binding-sha256')+1], 'public result same original B input')
    study = result['study']
    need(study['actual_named_calls_by_phase'] == {'targets':22,'baseline_score':463,'training':59,'shared':1491,'direct':749,'summary':1}, 'B six actual phase counts')
    need(study['actual_stage_B_named_calls'] == 2785 and study['actual_named_calls_total'] == 3887 and study['cumulative_named_attempts_including_failed_B'] == 3895, 'B actual/current/cumulative counts')
    need(study['original_failed_B_remains_FAILED'] is True and study['original23_and_kernel_frozen'] is True, 'old failure and frozen base preserved')
    need(study['native_LINEARIZE'] == 16 and study['native_VJP'] == 0 and study['hard_payloads_A_plus_B'] == 512, 'public actual native and hard payload totals')
    analysis = js(BLOCAL/'ROOT_PUBLIC_RESULT_ANALYSIS.json')
    need(analysis['passed'] is True and analysis['source'] == ident(result_raw), 'root full-public analysis same original')
    need(analysis['new_model_codec_native_target_reads'] == 0 and analysis['selected_index'] == 26, 'root public analysis read-only and selected26')

    training = js(BLOCAL/'TRAINING_CAPTURE_PIN.json')
    index_raw = read(BLOCAL/'TRAINING_LOGICAL_INDEX.original.json', training['full_index'])
    index = json.loads(index_raw)
    entries = [e for e in index['entries'] if e.get('label') == 'mm4.training.complete_fixed_two_candidates' and e.get('role') == 'core_snapshot']
    need(len(entries) == 1 and entries[0] == training['entry'], 'unique actual training logical capture original')
    e = entries[0]
    need(e['recorded'] is True and e['data_durable'] is True and e['ack_returned'] is True and e['capture']['manifest_sha256'] == TRAIN, 'training capture durable exact manifest')
    need(training['passed'] is True and study['phase_references']['training']['journal'] == training['journal'] and study['phase_references']['training']['logical_index'] == training['full_index'], 'public training index/journal original pins')
    a = js(ALOCAL/'ROOT_STAGE_A_READBACK_BINDING.json')
    stage_a = a['stage_A']
    need(a['source_manifest_sha256'] == study['original_A_source_manifest_sha256'] and a['executor_manifest_sha256'] == study['original_A_executor_manifest_sha256'], 'original A provenance kept')
    recovery = json.loads(recoveryraw)
    need(recovery['handoff_manifest_sha256'] == stage_a['handoff_manifest_sha256'] and recovery['current_source_manifest_sha256'] == BM and recovery['current_executor_manifest_sha256'] == BE, 'B consumer bridge same original A and current B')
    for key, pin in stage_a['normal_originals'].items():
        read(ALOCAL/'normal_A'/(key.upper()+'.original.json'), pin)

    binding = json.loads(read(BRIDGE/'templates/ROOT_CHECKPOINT_INPUT.template.json'))
    binding['stage_A'] = stage_a
    b = binding['stage_B']
    b.update({'root':BOUT, 'job_id':BJOB, 'training_capture_manifest_sha256':TRAIN})
    b['normal_originals'] = {k:{'path':REMOTE+'/normal_B/'+k.upper()+'.original.json', **ident(raw)} for k,raw in normal_raw.items()}
    b['result'] = {'path':BOUT+'/science/RESULT.json', **ident(result_raw)}
    b['outer_receipt'] = products['OUTER_RECEIPT.json']
    b['science_receipt'] = products['control/science.RECEIPT.json']
    b['recovery_source_bridge'] = products['science/RECOVERY_SOURCE_BRIDGE.json']
    b['science_archive'] = {'path':science['archive']['archive'], **SCI}
    b['control_archive'] = {'path':outer['archive']['archive'], **CTL}
    need(all(v is not None for v in b.values()) and set(b) == {'root','job_id','normal_originals','result','outer_receipt','science_receipt','science_archive','control_archive','recovery_source_bridge','training_capture_manifest_sha256'}, 'complete exact checkpoint stageB ABI')

    # Only after all checks succeed create the local review/control artifacts.
    OUT.mkdir(parents=False, exist_ok=True)
    for rel, raw in extracted.items():
        put(OUT/'originals'/rel, raw)
    for key, raw in normal_raw.items():
        put(OUT/'normal_B'/(key.upper()+'.original.json'), raw)
    for key, raw in streams.items():
        put(OUT/('B_normal_'+key+'.original'), raw)
    input_pin = put(OUT/'ROOT_CHECKPOINT_INPUT.json', encode(binding))
    plan = {
        'schema':'root.modal4.checkpoint-export-local-preparation.v2',
        'only_local_preparation':True, 'execution_authorized':False,
        'remote_workspace':REMOTE, 'remote_output':REMOTE+'/first_checkpoint_export_v2',
        'executable':'/usr/bin/python3.14', 'entry':REMOTE+'/source/export_checkpoint_once.py',
        'flags':['-I','-B'], 'idempotency_key':KEY, 'timeout_seconds':960,
        'memory_max_bytes':2147483648, 'cpu_quota_percent':100, 'nice':15, 'env':req['env'],
        'entry_internal_bounds':{'wall_seconds':900,'cpu_soft_hard_seconds':[600,660],'address_space_bytes':2147483648,'output_file_bytes':268435456},
        'source_manifest_sha256':SM, 'original_source_manifest_sha256':BM, 'original_executor_manifest_sha256':BE,
        'binding':input_pin, 'future_publication_stage':str(BASE/'root_stage470'),
        'finalize_requires':['actual commit40','commit_verified','tree_verified and matching tree readback','branch_updated','actual ref readback matches commit','all12 bridge sources and MF in verified publication'],
        'finalize_creates_local_only':['ROOT_CHECKPOINT_PUBLICATION.json','NORMAL_REQUEST.actual.json','UPLOADS.private.json','UPLOAD_MANIFEST.json','FINALIZATION_REVIEW.json'],
        'uploads_create_only':True, 'upload_readback_required_before_root_START':True,
        'independent_exporter_must_read_full_B_archives_and_typed_before_export':True,
        'local_B_science_archive_full_read':False, 'new_target_or_scientific_calls':0
    }
    put(OUT/'PREPARATION_PLAN.json', encode(plan))
    review = {
        'schema':'root.modal4.checkpoint-export-preparation-review.v2', 'passed':True,
        'checks':checks, 'checks_passed':len(checks), 'originals':read_pins,
        'source_only_preparation_archive_independently_read':{'members':26, **ident(archive)},
        'bridge12_current_and_installed_source_equal':True, 'original80_plus6_installed_dependencies_equal':True,
        'original_B_job':BJOB, 'normal_complete_durable_exit0':True, 'normal_bytes':[267,0],
        'B_public_RESULT_full_read':ident(result_raw), 'original_B_archives_source_run_verification_checked':True,
        'local_B_full_archive_or_full_typed_read':False,
        'archive_gate_semantics':'The existing source-run full SHA/CRC/EOF verification returns and normal are verified here. The exporter independently re-reads every original archive and the six complete typed phases before exporting any checkpoint.',
        'old_failed_B_remains_FAILED':True, 'stage_A_object_reused_without_relabelling':True,
        'new_target_model_native_solver_calls':0, 'START_upload_Git_calls':0,
        'publication_request_uploads_created':False, 'execution_authorized':False
    }
    put(OUT/'ROOT_PREPARATION_REVIEW.json', encode(review))
    return binding, plan, review


def finalize(binding, plan):
    stage = BASE/'root_stage470'
    state = js(stage/'PUBLICATION_STATE.json')
    commit, tree = state['commit'], state['tree']
    need(isinstance(commit,str) and re.fullmatch(r'[0-9a-f]{40}',commit) is not None, 'stage470 real commit')
    need(isinstance(tree,str) and re.fullmatch(r'[0-9a-f]{40}',tree) is not None, 'stage470 real tree')
    for field in ('commit_verified','tree_verified','ref_verified','branch_updated','verified'):
        need(state.get(field) is True, 'stage470 '+field)
    treeread = js(stage/'TREE_READBACK_SUMMARY.json')
    need(treeread['passed'] is True and treeread['tree'] == tree, 'stage470 full actual tree readback')
    need(treeread['subtrees'] == state['expected_subtrees'], 'stage470 all expected subtrees verified')
    ref = tool(read(stage/'REF_READBACK.tool.json'))
    need(ref['ref'] == BRANCH and ref['object']['type'] == 'commit' and ref['object']['sha'] == commit, 'stage470 actual ref verified')
    created = tool(read(stage/'COMMIT_CREATE.tool.json'))
    need(created['sha'] == commit, 'stage470 actual commit creation')
    files = state['files']
    need(isinstance(files,dict), 'stage470 complete file manifest')
    members = js(BRIDGE/'SOURCE_MANIFEST.json')['files']
    mfpin = ident(read(BRIDGE/'SOURCE_MANIFEST.json'))
    roots = []
    for path,pin in files.items():
        if path.endswith('/SOURCE_MANIFEST.json') and {k:pin[k] for k in ('bytes','sha256')} == mfpin:
            prefix = path[:-len('SOURCE_MANIFEST.json')]
            if all(prefix+name in files and {k:files[prefix+name][k] for k in ('bytes','sha256')} == p for name,p in members.items()):
                roots.append(prefix)
    need(bool(roots), 'stage470 actual published complete bridge12 plus manifest')
    # All publication checks precede any local executable authorization creation.
    publication = js(BRIDGE/'templates/ROOT_CHECKPOINT_PUBLICATION.template.json')
    publication.update({'commit':commit, 'source_manifest_sha256':SM,
        'binding_sha256':sha(encode(binding)), 'source_full_readback_passed':True,
        'original_B_normal_and_archives_verified':True,
        'original_B_normal_and_archives_verified_scope':
            'Original B normal complete/durable exit0 and full original source-run archive SHA/CRC/EOF validation returns have been read. This is not a claim of a local 924MB archive read. Export admit_B must independently read complete original B archives and typed phases before checkpoint export.',
        'tree_verified':True, 'ref_verified':True, 'actual_published_tree':tree,
        'no_future_seven_video_media_embedding_target_or_scientific_run_authorization':True})
    pubraw = encode(publication)
    request = {'host':'rog','idempotency_key':KEY,'executable':'/usr/bin/python3.14',
        'args':['-I','-B',REMOTE+'/source/export_checkpoint_once.py',
            '--original-source',BROOT+'/source','--original-execution',BROOT+'/execution',
            '--output',REMOTE+'/first_checkpoint_export_v2',
            '--binding',REMOTE+'/ROOT_CHECKPOINT_INPUT.json',
            '--publication',REMOTE+'/ROOT_CHECKPOINT_PUBLICATION.json',
            '--source-manifest',SM,'--binding-sha256',sha(encode(binding)),
            '--publication-sha256',sha(pubraw),'--published-commit',commit],
        'cwd':REMOTE,'env':plan['env'],'timeout_seconds':960,'memory_max_bytes':2147483648,
        'cpu_quota_percent':100,'nice':15}
    put(OUT/'ROOT_CHECKPOINT_PUBLICATION.json', pubraw)
    put(OUT/'NORMAL_REQUEST.actual.json', encode(request))
    mappings = [('normal_B/'+x+'.original.json','normal_B/'+x+'.original.json') for x in ('REQUEST','START','STATUS','LOGS')]
    mappings += [('ROOT_CHECKPOINT_INPUT.json','ROOT_CHECKPOINT_INPUT.json'),('ROOT_CHECKPOINT_PUBLICATION.json','ROOT_CHECKPOINT_PUBLICATION.json'),('NORMAL_REQUEST.actual.json','NORMAL_REQUEST.actual.json')]
    uploads = []
    for local,remote in mappings:
        raw = (OUT/local).read_bytes()
        uploads.append({'name':local, 'path':REMOTE+'/'+remote, **ident(raw), 'data_base64':base64.b64encode(raw).decode('ascii')})
    put(OUT/'UPLOADS.private.json', encode(uploads))
    put(OUT/'UPLOAD_MANIFEST.json', encode({'host':'rog','create_only':True,'full_readback_before_START_required':True,'files':[{k:v for k,v in x.items() if k != 'data_base64'} for x in uploads]}))
    final = {'schema':'root.modal4.checkpoint-export-local-finalization.v2', 'passed':True,
        'commit':commit,'tree':tree,'tree_verified':True,'ref_verified':True,
        'verified_bridge_publication_prefixes':roots,'upload_files':len(uploads),
        'actual_upload_calls':0,'actual_START_calls':0,'new_scientific_calls':0,
        'publication':ident(pubraw),'request':ident(encode(request)),
        'publication_evidence':{p:pin for p,pin in read_pins.items() if p.startswith(str(stage)+'/')}}
    put(OUT/'FINALIZATION_REVIEW.json', encode(final))
    return final


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--finalize', action='store_true', help='Root only, after actual stage470 commit/tree/ref readback; still never uploads or STARTs.')
    args = parser.parse_args()
    binding, plan, review = prepare()
    result = finalize(binding, plan) if args.finalize else {'passed':True,'checks_passed':review['checks_passed'],'binding':plan['binding'],'execution_authorized':False,'finalize_not_called':True}
    print(json.dumps(result,sort_keys=True))


if __name__ == '__main__':
    main()
