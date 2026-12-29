"""Read-only CPU-28 consumer: normal, two archives and every saved typed return."""
import copy
from pathlib import Path
from cpu_artifacts import verify_archive
from cpu_environment import source_gate
from cpu_lock import validate_lock
from cpu_normal import external, normal, verify_environment_words
from cpu_readback import complete_readback
from gpu_io import canonical, checked, descriptor, need, parse, stable, write


def admit_encoder(binding, output_root):
    """No model/processor/native invocation. Output is a new owned readback directory."""
    source = Path(__file__).resolve().parent
    need(binding['schema'] == 'ndu.modal4.cpu-encoder-consumer-binding.v1'
         and binding['backend'] == 'desktop-cpu-f32'
         and Path(binding['reader_source_root']).resolve() == source,
         'Explicit independent CPU consumer source location')
    source_sha = binding['source_manifest_sha256']
    source_before = source_gate(source, source_sha)
    plan = parse(stable(source/'CPU_PLAN.json', 65536))
    real = normal(binding['normal'], expected_job=binding['job_id'], expected_key=plan['idempotency_key'])
    receipt_raw = external(binding['profile_receipt'], 1 << 20)
    receipt = parse(receipt_raw)
    need(parse(real['streams']['stdout']) == receipt and real['streams']['stderr'] == b''
         and receipt['schema'] == 'ndu.cpu28.normal-receipt.v1' and receipt['passed'] is True
         and receipt['normal_job'] == real['job_id'] and receipt['automatic_retry'] is False
         and receipt['backend'] == 'desktop-cpu-f32' and receipt['source_manifest_sha256'] == source_sha,
         'Actual complete normal stdout is the exact successful CPU receipt')
    need(receipt['archive_finalization_errors'] == [], 'Outer archive finalization succeeded')
    process = receipt['process']
    need(process['passed'] is True and process['error'] is None and process['finalization_errors'] == []
         and process['child_exit_code'] == 0 and process['normal_job'] == real['job_id'],
         'Actual outer process completed without finalization failure')
    output = Path(output_root)
    need(output.is_absolute() and output.resolve() == output
         and all(not p.is_symlink() for p in (output, *output.parents)), 'Canonical new independent readback output')
    output.mkdir(mode=0o700, exist_ok=False)
    write(output/'PROFILE_RECEIPT.original.json', receipt_raw)
    for name, record in binding['normal'].items():
        write(output/('NORMAL_'+name.upper()+'.original.json'), external(record, 20 << 20))
    controls = output/'controls'; science = output/'science'
    proofs = {}
    for role, destination in (('controls', controls), ('scientific', science)):
        key = role+'_archive'; expected = receipt[key]; declared = binding[key]
        need({k:declared[k] for k in ('bytes','sha256')} == expected, 'Complete CPU '+role+' archive identity')
        proofs[role] = verify_archive(declared['path'], expected, destination)
    def read(root, name, cap=2 << 20): return parse(stable(root/name, cap))
    cpu_binding_raw = stable(controls/'CPU_BINDING.original.json', 1 << 20)
    cpu_binding = parse(cpu_binding_raw)
    need(descriptor(cpu_binding_raw)['sha256'] == receipt['binding_sha256']
         and cpu_binding['backend'] == 'desktop-cpu-f32' and cpu_binding['execution_authorized'] is True
         and cpu_binding['encoder_source_manifest_sha256'] == source_sha
         and cpu_binding['expected_fresh_forwards'] == 28 and cpu_binding['automatic_retry'] is False,
         'Whole actual independent CPU input binding')
    publication_raw = stable(controls/'PUBLICATION.original.json', 1 << 20)
    publication = parse(publication_raw)
    need(publication['publication_verified'] is True and publication['source_manifest_sha256'] == source_sha,
         'Saved actual CPU source publication')
    expected_request = parse(stable(source/'ENCODER_REQUEST.template.json', 1 << 20))
    substitutions = {'$SOURCE_MANIFEST_SHA256': source_sha,
                     '$PUBLICATION_SHA256': descriptor(publication_raw)['sha256'],
                     '$BINDING_SHA256': descriptor(cpu_binding_raw)['sha256']}
    expected_request['args'] = [substitutions.get(x,x) for x in expected_request['args']]
    need(real['request'] == expected_request, 'One original exact CPU-28 request and fixed resource budget')
    need(read(controls,'PROCESS.json') == receipt['process'], 'Archived outer process and normal receipt agree')
    child = read(controls,'CHILD_PROCESS.json')
    need(child['exit_code'] == 0 and child['stop_reason'] is None and child['process_group_quiet'] is True
         and child['normal_job'] == real['job_id'], 'Single completed child with no surviving owned group')
    for stream in ('stdout','stderr'):
        body = checked(controls/('CHILD_'+stream.upper()+'.original'), child[stream], 9 << 20)
        need(len(body) <= plan['log_bytes_per_stream'], 'Complete bounded child stream, including any library diagnostics')
    inner = read(controls,'CPU_ENCODER_RECEIPT.original.json')
    need(inner['schema'] == 'ndu.cpu28.archive-receipt.v1'
         and inner['passed'] is True and inner['archive_finalization_errors'] == []
         and inner['source_manifest_sha256'] == source_sha and inner['archive'] == receipt['scientific_archive']
         and inner['process'] == read(science,'PROCESS.json') and inner['process']['passed'] is True
         and inner['process']['error'] is None and inner['process']['finalization_errors'] == []
         and inner['process']['normal_job'] == real['job_id'], 'Complete original numerical and archive success')
    for root in (controls, science):
        need(read(root,'SOURCE_BEFORE.json') == read(root,'SOURCE_AFTER.json') == source_before,
             'Every declared source byte unchanged in both processes')
    lock_raw = checked(controls/'ENCODER_LOCK.original.json', cpu_binding['encoder_lock'], 2 << 20)
    original_lock = parse(lock_raw); relocated = copy.deepcopy(original_lock)
    index = read(controls,'ENVIRONMENT_ORIGINAL_INDEX.json')
    need(len(index) == 9 and len({(r['group'],r['key']) for r in index}) == 9,
         'All four normal and five actual environment originals retained')
    relocations = []
    for row in index:
        group, key = row['group'], row['key']
        original = original_lock['environment_actual'][group][key]
        need(row['original'] == original, 'Original environment descriptor identity')
        local = controls/row['name']; checked(local, original, 20 << 20)
        relocated['environment_actual'][group][key] = {**original, 'path': str(local)}
        relocations.append({'group':group,'key':key,'original':original,'local_path':str(local)})
    write(output/'ENVIRONMENT_RELOCATION.json', canonical(relocations))
    environment_proof = validate_lock(relocated, source, source_sha)
    need(read(controls,'ENVIRONMENT_ADMISSION.json') == environment_proof,
         'Actual CPU environment proof survives explicit path-only relocation')
    environment = read(science,'ENVIRONMENT_BEFORE.json')
    need(environment == read(science,'ENVIRONMENT_AFTER.json'), 'Full declared runtime environment unchanged')
    verify_environment_words(environment, parse(stable(source/'ENVIRONMENT_REQUIREMENT.json', 65536)))
    before = read(controls,'PUBLIC_INPUT_BEFORE.json')
    need(before == read(controls,'PUBLIC_INPUT_AFTER.json') and len(before) == 31,
         'All actual staged public bytes remained unchanged')
    public_raw = stable(controls/'PUBLIC_INPUT_MANIFEST.original.json', 256 << 10)
    source_public_raw = stable(controls/'SOURCE_PUBLIC_MANIFEST.original.json', 256 << 10)
    public, source_public = parse(public_raw), parse(source_public_raw)
    need(before['GPU_INPUT_MANIFEST.json'] == descriptor(public_raw)
         and before['SOURCE_PUBLIC_MANIFEST.json'] == descriptor(source_public_raw)
         and before['CPU_BINDING.json'] == descriptor(cpu_binding_raw)
         and descriptor(public_raw) == {k:cpu_binding['public_manifest'][k] for k in ('bytes','sha256')}
         and descriptor(source_public_raw) == {k:public['source_public_manifest'][k] for k in ('bytes','sha256')},
         'Both complete public manifests and actual input binding')
    result = read(science,'RESULT.json')
    need(result['schema'] == 'ndu.modal4.prospective-cpu-encoder-seven.v1' and result['passed'] is True
         and result['backend'] == 'desktop-cpu-f32' and result['actual_normal_job'] == real['job_id']
         and result['model_revision'] == original_lock['model_revision'] == cpu_binding['model_revision']
         and result['binding'] == descriptor(cpu_binding_raw)
         and result['preparation_plan_identity'] == cpu_binding['preparation_plan_identity']
         and result['model_freeze_identity'] == public['model_freeze_identity']
             == source_public['model_freeze_identity'] == original_lock['model_freeze_identity'],
         'Saved complete CPU result and checkpoint fixed before selection')
    ledger = read(science,'ACTUAL_CALLS.json')
    readback = complete_readback(science, result, ledger)
    need(readback == read(science,'COMPLETE_TYPED_READBACK.json', 32 << 20),
         'Independent complete typed, tensor-word, F32 and durable-frontier readback')
    need(read(science,'CLOSE_RETURN.original.json', 8 << 20) == read(science/'returns','GROUP_CLOSE.json', 8 << 20),
         'Original actual close matches the durable group marker')
    write(output/'INDEPENDENT_COMPLETE_TYPED_READBACK.json', canonical(readback))
    rows = []
    need(len(result['rows']) == len(public['rows']) == len(source_public['rows']) == 7, 'Seven original ordered rows')
    for got, original, source_row in zip(result['rows'], public['rows'], source_public['rows']):
        fields = ('episode_id','participant_id','source_asset_identity','window_identity',
                  'public_producer_identity','observation_source_identity')
        need(all(got[k] == original[k] for k in fields), 'Saved row identities match public source')
        need(all(original[k] == source_row[k] for k in ('episode_id','participant_id','source_asset_identity',
                   'window_identity','public_producer_identity','observed')), 'Original window/observed producer mapping')
        embeddings = {}
        for mode, name in enumerate(('text','image','audio','video')):
            pair = got['embeddings'][name]
            need(pair['mode'] == mode and pair['input_sha256'] == original['observed'][mode]['sha256'], 'Exact modal order')
            embeddings[name] = {**pair, 'file': {**pair['file'], 'path': str(science/pair['file']['path'])}}
        rows.append({**original, 'embeddings': embeddings})
    need(source_gate(source, source_sha) == source_before, 'Reader source remained unchanged')
    from cpu_recovery import saved_admission
    runtime_recovery = saved_admission(source, controls)
    admission = {'runtime_recovery':runtime_recovery,'schema':'ndu.modal4.cpu-encoder-admission.v1','passed':True,'backend':'desktop-cpu-f32',
        'source_manifest_sha256':source_sha,'model_freeze_identity':result['model_freeze_identity'],
        'preparation_plan_identity':result['preparation_plan_identity'],
        'input_manifest':{'path':str(controls/'PUBLIC_INPUT_MANIFEST.original.json'),**descriptor(public_raw)},
        'source_public_manifest':{'path':str(controls/'SOURCE_PUBLIC_MANIFEST.original.json'),**descriptor(source_public_raw)},
        'rows':rows,'normal':{'job_id':real['job_id'],'originals':real['originals']},
        'archives':proofs,'readback':{'path':str(output/'INDEPENDENT_COMPLETE_TYPED_READBACK.json'),
            **descriptor(stable(output/'INDEPENDENT_COMPLETE_TYPED_READBACK.json',32<<20))},
        'encoder_lock':{'path':str(controls/'ENCODER_LOCK.original.json'),**descriptor(lock_raw)},
        'new_scientific_calls':0,'target_release_authorized':False,
        'scope':'Complete actual CPU-28; this is not a Colab, CUDA, or general semantic-quality claim'}
    write(output/'ADMISSION.json', canonical(admission))
    return admission
