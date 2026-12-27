"""Read saved C controls and complete archives; never invoke its entry point."""
import json
from pathlib import Path
from actor72_io import read, write, save, record, identity, manifest, verify_archive
from a72_composed_original import normal_originals
from ca_contract import *


def admit(inputs, out, check, gate):
    def keep(path, name=None):
        raw = read(path, LIMITS['file_cap'])
        if name is None:
            name = Path(path).relative_to(C_OUTPUT).as_posix()
        write(out / 'originals' / name, raw)
        return json.loads(raw)
    normal = normal_originals(inputs['normal'], out / 'normal', 'ORIGINAL_C',
                              C_JOB, 'succeeded', 0, under=ROOT / 'inputs')
    req = normal['request']
    check('actual normal command resources', req['host'] == 'rog' and req['executable'] == '/usr/bin/python3.14'
          and req['cwd'] == str(PROFILE) and req['timeout_seconds'] == 150
          and req['memory_max_bytes'] == 2 << 30 and req['cpu_quota_percent'] == 100
          and req['nice'] == 15 and req['idempotency_key'] == 'ndu-actor72-composed-cache-consumer-first-q1-29c216-20261226')
    check('normal complete streams', len(normal['streams']['stdout']) == 996 and normal['streams']['stderr'] == b'')
    for label, filename in (('publication', 'PUBLICATION.original.json'), ('binding', 'GENERATION_BINDING.original.json')):
        pin = inputs[label]
        raw = read(ROOT / 'inputs' / pin['name'], 1 << 20, {k: pin[k] for k in ('bytes','sha256')})
        check(label + ' actual output original', raw == read(C_OUTPUT / filename, 1 << 20))
        write(out / 'originals' / filename, raw)
    pub = json.loads(read(C_OUTPUT / 'PUBLICATION.original.json', 1 << 20))
    check('published original C source', pub['commit'] == C_COMMIT and pub['source_manifest_sha256'] == C_SOURCE
          and pub['executor_manifest_sha256'] == C_EXECUTOR and pub['authorize_once'] == C_OUTPUT.name)
    argv = req['args']
    check('actual interpreter isolation and role', argv[:2] == ['-I','-B']
          and argv[2] == str(PROFILE / 'execution/execute_composed_consumer.py')
          and argv[argv.index('--role')+1] == 'consume'
          and argv[argv.index('--published-commit')+1] == C_COMMIT
          and argv[argv.index('--source-manifest')+1] == C_SOURCE
          and argv[argv.index('--executor-manifest')+1] == C_EXECUTOR)
    gate()
    sf = manifest(C_OUTPUT / 'source', 'SOURCE_MANIFEST.json', C_SOURCE)
    ef = manifest(C_OUTPUT / 'execution', 'EXECUTOR_MANIFEST.json', C_EXECUTOR)
    check('full science source membership including manifest', len(sf) + 1 == 67)
    check('full executor membership', len(ef) == 4)
    check('published source remains same', manifest(PROFILE / 'source', 'SOURCE_MANIFEST.json', C_SOURCE) == sf)
    check('published executor remains same', manifest(PROFILE / 'execution', 'EXECUTOR_MANIFEST.json', C_EXECUTOR) == ef)
    for rel, pin in sf.items(): check('science member:' + rel, record(C_OUTPUT/'source'/rel, 1<<20) == pin)
    for rel, pin in ef.items(): check('executor member:' + rel, record(C_OUTPUT/'execution'/rel, 1<<20) == pin)
    outer = keep(C_OUTPUT.with_name(C_OUTPUT.name + '.OUTER_RECEIPT.json'), 'OUTER_RECEIPT.json')
    receipt = keep(C_OUTPUT / 'science.RECEIPT.json')
    check('normal stdout equals successful outer receipt', json.loads(normal['streams']['stdout']) == outer)
    archives = {}
    for label, directory, path, wanted, members, r in (
            ('outer', C_OUTPUT, C_OUTPUT.with_name(C_OUTPUT.name+'.original.zip'), OUTER_ARCHIVE, 145, outer),
            ('science', C_OUTPUT/'science', C_OUTPUT/'science.original.zip', SCIENCE_ARCHIVE, 59, receipt)):
        gate()
        checked = verify_archive(directory, path, wanted, LIMITS['archive_cap'])
        check(label+' complete archived members', checked['members'] == members)
        check(label+' successful receipt', r['passed'] is True and r['role'] == 'consume'
              and r['error'] is None and r['finalization_errors'] == [])
        a = r['archive']
        check(label+' whole archive receipt identity', a['archive_record'] == wanted
              and a['preservation_passed'] is True and a['full_member_sha_and_eof_crc_checked'] is True
              and a['within_fixed_cap'] is True and a['errors'] == [] and a['verification'] == checked)
        archives[label] = checked
    # One complete immutable outer archive retains all source, raw typed words,
    # full G ancestry controls and original C scientific outputs without replay.
    write(out/'ORIGINAL_C_OUTER.original.zip', read(C_OUTPUT.with_name(C_OUTPUT.name+'.original.zip'), LIMITS['archive_cap'], OUTER_ARCHIVE))
    mf = json.loads(read(C_OUTPUT/'FILE_MANIFEST.json', 16<<20))
    for name, pin in mf['files'].items():
        check('full archived live member:' + name, record(C_OUTPUT/name, LIMITS['file_cap']) == pin)
    science = C_OUTPUT / 'science'
    fields = ['ACTUAL_COUNTS.json','PROCESS.json','RESULT.json','KERNEL_RESULT.original.json',
              'CLOSE_RETURN.original.json','CONSUMER_COMPLETE_READBACK.json','CAPTURE_LOCATORS.json',
              'SOURCE_AFTER.json','ENVIRONMENT_BEFORE.json','ENVIRONMENT_AFTER.json',
              'IMPORTED_SOURCES.json','IMPORTED_SOURCES_AFTER.json','RETENTION_TIMING.json',
              'LIMITS_RETURN_BEFORE_ASSERT.json','FILE_MANIFEST.json']
    rows = {n: keep(science/n, 'science/'+n) for n in fields}
    child = keep(C_OUTPUT/'CHILD_PROCESS.original.json')
    child_request = keep(C_OUTPUT/'CHILD_REQUEST.original.json')
    child_start = keep(C_OUTPUT/'CHILD_START.original.json')
    check('child command and fixed wait', child_request['command'] == child_start['command']
          and child_request['command'][:2] == ['/usr/bin/python3.14','-I']
          and child_request['timeout_seconds'] == 68 and child_request['one_child_only'] is True
          and child_request['automatic_retry'] is False)
    check('child successful actual completion', child['exit_code'] == 0 and child['timed_out'] is False)
    for n in ('stdout','stderr'):
        raw = read(C_OUTPUT/(n+'.original'), 1<<20)
        write(out/'originals'/(n+'.original'),raw)
        check('child full stream:'+n, identity(raw) == child[n])
    check('child receipt words', json.loads(read(C_OUTPUT/'stdout.original',1<<20)) == receipt)
    result, process, kernel = (rows[n] for n in ('RESULT.json','PROCESS.json','KERNEL_RESULT.original.json'))
    check('result true C outcome', result['passed'] is True and result['role'] == 'consume'
          and result['schema'] == 'ndu.actor72.composed-consumer-result.v1'
          and result['source_manifest_sha256'] == C_SOURCE and result['published_commit'] == C_COMMIT
          and result['original_G_status'] == 'FAILED' and result['evidence_is_composed'] is True)
    check('complete process failure-free', process['status'] == 'PASSED' and process['error'] is None
          and process['finalization_errors'] == [] and process['scientific_return_received'] is True
          and all(v is True for v in process['setup'].values()))
    check('actual work remained bounded', 0 <= process['work_wall_seconds'] < 60)
    check('actual kernel unchanged', result['kernel_file'] == record(science/'KERNEL_RESULT.original.json',1<<20))
    check('source after entire closure', rows['SOURCE_AFTER.json'] == {'files':sf,'unchanged':True})
    outer_after = keep(C_OUTPUT/'SOURCE_AFTER.json')
    check('outer source/executor after', outer_after == {'science':sf,'executor':ef,'unchanged':True})
    check('environment actual job', rows['ENVIRONMENT_BEFORE.json']['runtime_job_id'] == C_JOB)
    check('original environment unchanged', rows['ENVIRONMENT_AFTER.json']['all_before_files_unchanged'] is True)
    for key in ('IMPORTED_SOURCES.json','IMPORTED_SOURCES_AFTER.json'):
        for name, row in rows[key].items():
            check(key+':'+name, row['relative'] in sf and {k:row[k] for k in ('bytes','sha256')} == sf[row['relative']])
    check('C outcome is only cached CE', kernel['passed'] is True and kernel['new_named_calls'] == 35
          and kernel['new_encoder_physics_head_codec_target_C0_model_VJP_FD'] == 0
          and kernel['parameter_updates'] == 0 and kernel['recursive_NDU_computed'] is False
          and kernel['derivative_FD_qualification_performed'] is False)
    prior = science/'prior_generation'
    admission = keep(prior/'ACTUAL_HARD_ADMISSION.json','science/prior_generation/ACTUAL_HARD_ADMISSION.json')
    composed = keep(prior/'GENERATION_ADMISSION_READBACK.json','science/prior_generation/GENERATION_ADMISSION_READBACK.json')
    report_raw = read(prior/'READONLY_RESULT.original.json',1<<20,READONLY_RESULT)
    report = json.loads(report_raw)
    write(out/'originals/READONLY_RESULT.original.json',report_raw)
    check('independent G audit is the original successful result', report['passed'] is True
          and report['checks_passed'] == 19343 and report['original_G_status'] == 'FAILED'
          and report['original_G_normal_exit_code'] == 1 and report['C_named_calls_actual'] == 0)
    for name,pin in report['reports'].items():
        check('G read-only retained report:'+name, record(prior/('READONLY_'+name),16<<20) == pin)
    check('composed admission retains original G failure', admission['original_G_status'] == 'FAILED'
          and admission['original_G_exit_code'] == 1 and admission['normal_job_id'] == report['original_G_job_id']
          and admission['readonly_job_id'] == report['audit_normal_job_id']
          and admission['readonly_complete_exit0'] is True and 'normal_complete_exit0' not in admission)
    check('composed identities match admitted report', admission['readonly_result_sha256'] == READONLY_RESULT['sha256']
          and admission['readonly_source_manifest_sha256'] == report['source_manifest_sha256']
          and composed['readonly_result'] == READONLY_RESULT and composed['passed'] is True
          and composed['original_C_actual_calls'] == 0
          and composed['admission'] == identity(read(prior/'ACTUAL_HARD_ADMISSION.json',1<<20))
          and kernel['admission_sha256'] == composed['admission']['sha256'])
    from a72_success import validate
    extra = validate(science,'consume',C_SOURCE,C_COMMIT,sf)
    check('original saved success predicate agrees', extra['passed'] is True and extra['parameter_bar_words'] == 72)
    save(out/'ADMISSION_RESULT.json',{'passed':True,'normal_job':C_JOB,'source_files':sf,'executor_files':ef,
        'archives':archives,'original_G_status':'FAILED','original_G_readonly_passed':True,
        'actual_C_status':'PASSED','new_scientific_calls':0,'saved_success_predicate':extra})
    return {'rows':rows,'archives':archives,'source_files':sf,'executor_files':ef,
            'admission':admission,'composed':composed,'kernel':kernel,'normal':normal}
