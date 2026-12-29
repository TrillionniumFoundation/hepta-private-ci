"""Provenance admission for a separately versioned CPU28 runtime recovery."""
from pathlib import Path
import base64
import gzip
import hashlib
import json
import zipfile
from gpu_io import canonical, checked, descriptor, need, parse, stable, write, hash_file
from cpu_normal import tool


def original_source(source):
    profile = parse(stable(source / 'RECOVERY_PROFILE.json', 1 << 20))
    packed = checked(source / 'ORIGINAL_CPU_SOURCE.json.gz', profile['original_source_packet'], 1 << 20)
    raw = gzip.decompress(packed)
    need(len(raw) <= 2 << 20, 'Bounded original source packet')
    packet = parse(raw)
    originals = {name: base64.b64decode(value, validate=True) for name, value in packet['files'].items()}
    mfraw = originals['SOURCE_MANIFEST.json']
    need(descriptor(mfraw)['sha256'] == profile['original_source_manifest_sha256'], 'Exact original frozen CPU source')
    members = parse(mfraw)['files']
    need(set(originals) == set(members) | {'SOURCE_MANIFEST.json'}, 'Whole original CPU source closure')
    for name, expected in members.items():
        need(descriptor(originals[name]) == expected, 'Original source member identity')
    changed = set(profile['runtime_interface_members'])
    need(changed == {'CPU_PLAN.json', 'ENVIRONMENT_REQUIREMENT.json', 'ENCODER_REQUEST.template.json',
                     'ENVIRONMENT_REQUEST.template.json', 'cpu_lock.py', 'execute_cpu_encoder.py',
                     'admit_encoder.py', 'environment_probe.py'}, 'Only separately declared runtime interfaces')
    for name in set(members) - changed:
        need(stable(source / name, 2 << 20) == originals[name], 'Numerical and retention implementation unchanged: ' + name)
    oldplan, newplan = parse(originals['CPU_PLAN.json']), parse(stable(source / 'CPU_PLAN.json', 65536))
    allow = {'root', 'output', 'python', 'idempotency_key', 'CPU_current_metadata_normal'}
    need({k: v for k, v in oldplan.items() if k not in allow} ==
         {k: v for k, v in newplan.items() if k not in allow}, 'Exact old resource, model and output cardinality contract')
    oldenv, newenv = parse(originals['ENVIRONMENT_REQUIREMENT.json']), parse(stable(source / 'ENVIRONMENT_REQUIREMENT.json', 65536))
    oldpy, newpy = oldenv.pop('python'), newenv.pop('python')
    need(oldenv == newenv and {k:oldpy[k] for k in ('bytes','sha256')} ==
         {k:newpy[k] for k in ('bytes','sha256')}, 'Only the exact-byte interpreter location changes')
    return profile, originals


def failure_proof(root, profile):
    records = profile['original_failed_normal']
    raw = {k: checked(root / ('PRIOR_NORMAL_' + k.upper() + '.json'), v, 1 << 20)
           for k, v in records.items()}
    request = parse(raw['request'])
    start, status, logs = (tool(raw[k]) for k in ('start', 'status', 'logs'))
    job = profile['original_failed_job']
    need(job == start['job']['id'] == status['job_id'] == logs['job_id'] and
         request['idempotency_key'] == 'ndu-prospective-cpu28-first-29c21622-v1' and
         status['state'] == 'failed' and status['exit_code'] == 1 and start['launch']['ok'] is True and
         all(status[k] is True for k in ('output_complete','output_durable','terminal_publication_confirmed')) and
         all(status[k] is False for k in ('automatic_retry','timed_out','cancelled')), 'Retain the complete original failed job')
    for k in ('args','cwd','executable','host','idempotency_key'):
        need(start['job'][k] == request[k], 'Original failed request/start agreement')
    streams = {}
    for name in ('stdout','stderr'):
        item = logs[name]; body = bytes.fromhex(item['bytes_hex'])
        need(item['offset'] == 0 and item['next_offset'] == item['size'] == len(body) and
             item['eof'] is True and body == item['text'].encode() and
             status['log_bytes'][name] == {'seen':len(body),'stored':len(body)} and
             status['log_synced'][name] is True and status['log_truncated'][name] is False and
             status['log_errors'][name] is None, 'Every original failed log byte retained')
        streams[name] = body
    receipt = parse(streams['stdout'])
    need(streams['stderr'] == b'' and receipt['passed'] is False and receipt['scientific_archive'] is None
         and receipt['process']['child_exit_code'] is None and
         receipt['process']['error']['type'] == 'FileNotFoundError' and
         receipt['process']['error']['message'] == profile['original_failure_message'] and
         receipt['controls_archive'] == profile['original_failed_controls_archive'], 'Failure occurred before any encoder child')
    archive = root / 'PRIOR_CPU_CONTROLS.original.zip'
    need(hash_file(archive, 8 << 20, lambda: None) == receipt['controls_archive'], 'Whole original failure archive retained')
    members = []
    with zipfile.ZipFile(archive) as z:
        need(len(z.infolist()) <= 256 and len({i.filename for i in z.infolist()}) == len(z.infolist()), 'Finite failed control archive')
        need(parse(z.read('PROCESS.json')) == receipt['process'] and
             parse(z.read('SOURCE_BEFORE.json')) == parse(z.read('SOURCE_AFTER.json')) and
             'CHILD_PROCESS.json' not in z.namelist() and 'CPU_ENCODER_RECEIPT.original.json' not in z.namelist(),
             'Archived original source and no-started-child evidence agree with the failed normal')
        for i in z.infolist():
            need(not i.is_dir() and not i.filename.startswith('/') and '..' not in Path(i.filename).parts, 'Safe original control member')
            b = z.read(i)
            need(len(b) == i.file_size, 'Full failure member SHA/CRC/EOF')
            members.append({'name': i.filename, **descriptor(b)})
    return {'job_id':job,'original_once_key_replayed':False,'encoder_children_started':0,
            'controls_archive':receipt['controls_archive'],'fully_read_members':members}


def environment_tree(profile):
    env = profile['environment_recovery_result']
    result = parse(checked(Path(env['path']), env, 1 << 20))
    need(result['passed'] is True and result['all_package_code_and_native_bytes_identical'] is True
         and result['all_metadata_differences_exactly_explained_by_explicit_path_relocation'] is True,
         'Complete independently restored environment identity')
    manifest = result['complete_environment_manifest']
    raw = checked(Path(manifest['path']), manifest, 8 << 20)
    values = parse(raw)['members']
    root = Path(profile['recovery_python']).parent.parent
    namespace = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_symlink() or p.is_file()}
    need(namespace == set(values), 'Every restored runtime member remains accounted for')
    for name, record in values.items():
        p = root / name
        if 'symlink' in record:
            need(p.is_symlink() and __import__('os').readlink(p) == record['symlink'], 'Exact declared venv directory link')
        else:
            need(hash_file(p, 1 << 30, lambda: None) == record, 'Whole restored runtime file unchanged')
    return {'manifest': manifest, 'files':len(values), 'all_complete_runtime_files_unchanged':True,
            'no_model_calls':True}


def admit_before(source, controls):
    source, controls = Path(source), Path(controls)
    profile, originals = original_source(source)
    evidence = source.parent / 'recovery_evidence'
    copied = controls / 'recovery_evidence'
    copied.mkdir(mode=0o700)
    for name, record in profile['evidence_members'].items():
        raw = checked(evidence / name, record, 8 << 20)
        write(copied / name, raw)
    prior = failure_proof(copied, profile)
    recovery = saved_environment_recovery(copied, profile)
    environment = environment_tree(profile)
    oldlock = checked(copied / 'ORIGINAL_PRESELECTION_LOCK.json', profile['original_preselection_lock'], 2 << 20)
    lock = parse(oldlock)
    need(lock['source_manifest_sha256'] == profile['original_source_manifest_sha256'] and
         lock['preparation_plan_identity'] is None and lock['locked'] is True,
         'Exact original preselection lock retained')
    proof = {'schema':'ndu.cpu28.runtime-recovery-admission.v1','passed':True,
             'profile':descriptor(stable(source / 'RECOVERY_PROFILE.json',1<<20)),
             'original_source_manifest_sha256':profile['original_source_manifest_sha256'],
             'original_preselection_lock':profile['original_preselection_lock'],
             'preparation_plan_identity':profile['preparation_plan_identity'],
             'original_failure':prior,'environment_before':environment,'environment_recovery':recovery,
             'fixed_scientific_method_and_cardinality_unchanged':True,
             'runtime_path_and_once_key_are_new':True,'same_selected_public_inputs_required':True}
    write(controls / 'RECOVERY_ADMISSION.json', canonical(proof))
    return proof


def admit_after(source, controls):
    profile, _ = original_source(Path(source))
    now = environment_tree(profile)
    before = parse(stable(Path(controls) / 'RECOVERY_ADMISSION.json', 2 << 20))
    need(before['environment_before'] == now, 'Whole recovered runtime before and after')
    write(Path(controls) / 'RECOVERY_ENVIRONMENT_AFTER.json', canonical(now))
    return now


def saved_admission(source, controls):
    source, controls = Path(source), Path(controls)
    profile, _ = original_source(source)
    proof = parse(stable(controls / 'RECOVERY_ADMISSION.json', 2 << 20))
    need(proof['schema'] == 'ndu.cpu28.runtime-recovery-admission.v1' and proof['passed'] is True
         and proof['profile'] == descriptor(stable(source / 'RECOVERY_PROFILE.json',1<<20))
         and proof['original_failure'] == failure_proof(controls / 'recovery_evidence',profile)
         and proof['environment_recovery'] == saved_environment_recovery(controls / 'recovery_evidence',profile)
         and proof['environment_before'] == parse(stable(controls / 'RECOVERY_ENVIRONMENT_AFTER.json',1<<20)),
         'Independent full saved runtime-recovery provenance')
    for name, record in profile['evidence_members'].items():
        checked(controls / 'recovery_evidence' / name, record, 8 << 20)
    return proof


def saved_environment_recovery(evidence, profile):
    from cpu_normal import normal
    records = {k:{'path':str(evidence / ('ENVIRONMENT_NORMAL_' + k.upper() + '.json')), **v}
               for k,v in profile['environment_normal_originals'].items()}
    actual = normal(records, expected_job=profile['environment_recovery_job'],
                    expected_key=profile['environment_recovery_key'])
    raw = checked(evidence / 'ENVIRONMENT_RECOVERY_RESULT.json',
                  profile['environment_recovery_result'], 1 << 20)
    result = parse(raw)
    returned = parse(actual['streams']['stdout'])
    need(actual['streams']['stderr'] == b'' and returned['passed'] is True
         and returned['result'] == descriptor(raw) and result['passed'] is True
         and result['normal_job'] == actual['job_id']
         and result['all_package_code_and_native_bytes_identical'] is True
         and result['all_metadata_differences_exactly_explained_by_explicit_path_relocation'] is True,
         'Full successful environment recovery normal and exact result')
    original = parse(checked(evidence / 'ORIGINAL_VENV_MANIFEST.json',
                             result['original_environment_manifest'], 8 << 20))['members']
    recovered = parse(checked(evidence / 'RECOVERED_VENV_MANIFEST.json',
                              result['complete_environment_manifest'], 8 << 20))['members']
    need(set(original) == set(recovered), 'Whole restored environment namespace')
    changed = {k:{'original':original[k],'recovery':recovered[k]}
               for k in original if original[k] != recovered[k]}
    need(changed == result['relocatable_metadata_differences']
         and len(original) - len(changed) == result['identical_file_records'],
         'Every claimed unchanged package/native byte is independently compared')
    return {'normal_job':actual['job_id'], 'normal_originals':actual['originals'],
            'result':descriptor(raw), 'original_manifest':result['original_environment_manifest'],
            'recovered_manifest':result['complete_environment_manifest'],
            'members':len(original), 'identical_file_records':len(original)-len(changed),
            'relocatable_metadata_files':sorted(changed), 'new_scientific_calls':0}
