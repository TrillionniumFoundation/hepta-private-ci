"""Once-only independent read of the completed Static15 V2 archives.
No subprocess, network, candidate import, live restore, model or codec execution.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import resource
import signal
import sys
import time
import traceback
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit_io import Audit, Archive, encoded, parse, pin, stable, normal, name_ok, syncdir

ORIGINAL_SOURCE_SHA = '833209d18a4bf208cf06927b6f628b3f45d599d7ec9fae65278ccec1d43d048c'
ORIGINAL_JOB = '1a2b9622f20-49c7-1475'
SCIENCE_PIN = {'bytes':59128195,'sha256':'f02871153bb9b9281ce0a0025ab6abfe39beba90771a5fccb706c264e991dd85'}
OUTER_PIN = {'bytes':159333,'sha256':'c075e2be0de3f119cfc39ecf2b29e3371cff06475c410cbbe12cd9b0080af690'}
SOURCE_ROOT = Path(__file__).resolve().parent
TOP_SCIENCE = {
 'ACTUAL_AUTHORIZATION.original.json','ACTUAL_PUBLICATION.original.json','ADMISSION.json',
 'ENVIRONMENT_AFTER.json','ENVIRONMENT_BEFORE.json','EXPOSED_EXPORT_ADMISSION.json',
 'FINAL_CALLS.json','GENERATION_FULL_READBACK.json','LOADED_FILES_AFTER.json','LOADED_FILES_BEFORE.json',
 'PROCESS.json','REFERENCE_WORDS_AND_OLD_PAYLOADS.json','RESULT.json','SOURCE_AFTER.json',
 'SOURCE_BEFORE.json','TERMINAL_DEFINITION.json','TIMING.json'}
OUTER_NAMES = {'AUTHORIZATION.original.json','PUBLICATION.original.json','CHILD_ADMISSION.json',
 'CHILD_PROCESS.original.json','CHILD_REQUEST.json','OUTER_PROCESS.json','SCIENCE_ARCHIVE_RECEIPT.json',
 'SOURCE_AFTER.json','SOURCE_BEFORE.json','child_stdout.original','child_stderr.original'}


def own_source(expected):
    raw = stable(SOURCE_ROOT/'SOURCE_MANIFEST.json', 1<<20)
    if pin(raw)['sha256'] != expected:
        raise ValueError('independent reader exact source manifest')
    m = parse(raw)
    if m['schema'] != 'repo.audit.direct-text.readonly.source.v1':
        raise ValueError('independent reader source schema')
    actual = {}
    for name, p in m['files'].items():
        if not name_ok(name) or '/' in name:
            raise ValueError('flat independent source namespace')
        actual[name] = stable(SOURCE_ROOT/name, 1<<20, p, keep=False)
    names = {p.name for p in SOURCE_ROOT.iterdir() if p.is_file()}
    if names != set(actual)|{'SOURCE_MANIFEST.json'} or any(p.is_symlink() or not p.is_file() for p in SOURCE_ROOT.iterdir()):
        raise ValueError('no undeclared independent source files')
    return {'manifest':pin(raw),'files':actual}


def environment(audit):
    lock = parse(stable(SOURCE_ROOT/'ORIGINAL_ENVIRONMENT_LOCK.json', 1<<20))
    audit.check('reader.python_scope', sys.version.split()[0] == lock['version']
        and sys.byteorder == lock['byteorder'] and str(Path(sys.executable).resolve()) == str(Path(lock['python']['path']).resolve()))
    observations = {}
    for name, d in [('python',lock['python']), *lock['dependency_files'].items()]:
        # System read-only dependency can have multiple links; preserve identity,
        # rather than changing the task evidence single-link contract.
        p = stable(str(Path(d['path']).resolve()), 32<<20, d, keep=False, single_link=False)
        observations[name] = dict(p,path=d['path'])
    for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
        os.environ[k] = '1'
    import numpy as np
    audit.check('reader.numpy_words', np.__version__ == lock['numpy_version'] and str(Path(np.__file__).resolve()) == lock['numpy_origin'])
    audit.save('READER_ENVIRONMENT.json',{'lock':lock,'observations':observations,
        'numpy_use':'immutable raw word views, no scientific function replay',
        'entire_operating_system_not_prequalified':True})


def original_controls(binding, audit, outer, science, streams):
    audit.check('archives.original_pins', outer.raw_pin == OUTER_PIN and science.raw_pin == SCIENCE_PIN)
    audit.check('outer.namespace', set(outer.members) == OUTER_NAMES)
    original_mf = stable(SOURCE_ROOT/'ORIGINAL_SOURCE_MANIFEST.json', 1<<20)
    audit.check('science.original_MF', pin(original_mf)['sha256'] == ORIGINAL_SOURCE_SHA
                and science.read('frozen_source/SOURCE_MANIFEST.json') == original_mf)
    source_mf = parse(original_mf)
    original_files = source_mf['files']
    for name,p in original_files.items():
        audit.check('science.source:' + name, science.members['frozen_source/'+name] == p)
    source_state = {'manifest':pin(original_mf),'files':original_files}
    audit.check('science.complete149_source', len(original_files)==148
        and {n.removeprefix('frozen_source/') for n in science.members if n.startswith('frozen_source/')} == set(original_files)|{'SOURCE_MANIFEST.json'})
    for which in (outer,science):
        audit.check(which.role + '.source_before_after', which.json('SOURCE_BEFORE.json') == source_state
                    and which.read('SOURCE_BEFORE.json') == which.read('SOURCE_AFTER.json'))
    for label in ('publication','authorization'):
        desc=binding[label]
        raw=stable(desc['path'],1<<20,desc)
        audit.save('ROOT_'+label.upper()+'.original.json',raw,raw=True)
        audit.check('original.'+label,raw==outer.read(label.upper()+'.original.json')
            ==science.read('ACTUAL_'+label.upper()+'.original.json'))
    pub=outer.json('PUBLICATION.original.json');auth=outer.json('AUTHORIZATION.original.json')
    audit.check('publication.scope',pub['publication_verified'] is True
        and pub['source_manifest_sha256']==ORIGINAL_SOURCE_SHA
        and pub['source_commit']==binding['source_commit'] and pub['profile']==binding['original_profile'])
    audit.check('authorization.scope',auth['execution_authorized'] is True
        and auth['source_commit']==pub['source_commit'] and auth['source_manifest_sha256']==ORIGINAL_SOURCE_SHA
        and auth['operation_key']==binding['original_normal_request']['idempotency_key']
        and auth['fixed_rows']==['P18_08','P31_06'] and auth['fixed_mask']==15 and auth['no_automatic_retry'] is True
        and auth['data_bindings_sha256']==science.members['frozen_source/DATA_BINDINGS.json']['sha256'])
    outer_receipt_raw=stable(binding['outer_receipt']['path'],1<<20,binding['outer_receipt'])
    receipt=parse(outer_receipt_raw)
    audit.save('OUTER_RECEIPT.original.json',outer_receipt_raw,raw=True)
    audit.check('outer.normal_stdout_receipt',parse(streams['stdout'].splitlines()[-1])==receipt)
    audit.check('outer.final_success',receipt['passed'] is True and receipt['errors']==[]
        and receipt['automatic_retry'] is False and receipt['normal_job']==ORIGINAL_JOB
        and receipt['science_archive']==SCIENCE_PIN and receipt['controls_archive']==OUTER_PIN
        and receipt['science_archive_members']==1865 and receipt['controls_archive_members']==11
        and receipt['source_manifest_sha256']==ORIGINAL_SOURCE_SHA)
    archive=outer.json('SCIENCE_ARCHIVE_RECEIPT.json')
    audit.check('science.full_original_manifest',archive=={'archive':SCIENCE_PIN,'members':1865,
        'raw_bytes':science.total,'file_manifest':{'files':science.members,'members':1865,'total_bytes':science.total},
        'all_member_SHA_CRC_EOF_verified':True})
    for name,p in binding['known_science_members'].items():
        audit.check('science.root_direct_pin:'+name,science.members[name]==p)
    process=science.json('PROCESS.json');outer_process=outer.json('OUTER_PROCESS.json')
    child=outer.json('CHILD_PROCESS.original.json');admission=outer.json('CHILD_ADMISSION.json')
    audit.check('process.child_complete',process['passed'] is True and process['body_completed'] is True
        and process['error'] is None and process['finalization_errors']==[]
        and process['actual_named_calls']==201 and process['actual_ACKed_captures']==458
        and process['retention_closed'] is True and process['limits']==auth['limits']
        and process['actual_normal_identity_environment']=={'HEPTA_RUNTIME_JOB_ID':ORIGINAL_JOB,'RUNTIME_PARENT_JOB_ID':ORIGINAL_JOB})
    audit.check('process.outer_complete',outer_process['passed_before_controls_archive'] is True
        and outer_process['error_records']==[] and outer_process['normal_job']==ORIGINAL_JOB
        and outer_process['child']==child and outer_process['child_admission']==admission
        and outer_process['science_archive']==SCIENCE_PIN and outer_process['automatic_retry'] is False)
    audit.check('process.one_child',child['Popen_requests']==1 and child['Popen_handle_returned'] is True
        and type(child['exit_code']) is int and child['exit_code']==0 and child['error'] is None
        and all(child[k] is False for k in ('timed_out','killed','automatic_retry')))
    request=outer.json('CHILD_REQUEST.json')
    audit.check('process.child_request',request['argv']==child['argv'] and request['normal_job']==ORIGINAL_JOB
        and request['source_manifest_sha256']==ORIGINAL_SOURCE_SHA
        and request['automatic_retry'] is False and request['new_scientific_invocations_authorized']==1
        and child['argv'][:4]==['/usr/bin/python3.14','-I','-B','-u']
        and child['argv'][4]==binding['original_source_root']+'/run_fixed.py'
        and child['child_CPU_soft_hard']==auth['limits']['child_CPU_soft_hard_seconds']
        and child['parent_hard_before_Popen']>=child['child_CPU_soft_hard'][1])
    child_streams={}
    for k in ('stdout','stderr'):
        b=outer.read('child_'+k+'.original');s=child['streams'][k]
        audit.check('child.stream:'+k,s['complete'] is True and s['overflow'] is False
            and s['full_bytes_verified'] is True and s['seen_bytes']==s['stored_bytes']==len(b)
            and s['original']==pin(b) and s['seen_sha256']==pin(b)['sha256'])
        child_streams[k]=b
    audit.check('child.659_0',len(child_streams['stdout'])==659 and child_streams['stderr']==b'')
    child_stdout=parse(child_streams['stdout'].splitlines()[-1])
    audit.check('child.stdout_success',child_stdout['passed'] is True and child_stdout['error'] is None
                and child_stdout['finalization_errors']==[])
    audit.check('outer.admission',admission['passed'] is True and admission['calls']==201 and admission['capture_count']==458
                and all(science.members[n]==p for n,p in admission['originals'].items()))
    env=science.json('ENVIRONMENT_BEFORE.json')
    audit.check('science.environment_before_after',science.read('ENVIRONMENT_BEFORE.json')==science.read('ENVIRONMENT_AFTER.json')
        and env['lock']==parse(stable(SOURCE_ROOT/'ORIGINAL_ENVIRONMENT_LOCK.json',1<<20)))
    result=science.json('RESULT.json')
    audit.check('result.success_scope',result['execution_passed'] is True
        and result['source_manifest_sha256']==ORIGINAL_SOURCE_SHA and result['profile']==binding['original_profile']
        and result['fixed_mask']==15 and result['fixed_episodes']==['P18_08','P31_06']
        and result['actual_named_calls']==201 and result['actual_logical_captures']==458
        and result['bundles']==2 and result['hard_payloads']==8
        and result['text_logits_compared_by_raw_F64_words']==752 and result['text_slots_correct']==8
        and result['I_A_V_payloads_same_as_old_after']==6
        and result['new_private_original_target_file_reads']==0 and result['exposed_export_file_reads']==3
        and result['native_encoder_training_FD_parameter_reverse_calls']==0
        and result['no_blind_holdout_or_N7_claim'] is True
        and result['execution_pass_does_not_require_or_claim_reward_gain'] is True
        and result['ordinary_F64_not_IEEE_error_enclosure'] is True)
    data=science.json('frozen_source/DATA_BINDINGS.json')
    for name,p in data['files'].items():
        audit.check('data.frozen_input:'+name,science.members['frozen_source/'+p['file']]=={k:p[k] for k in ('bytes','sha256')})
    # Public originals only. The full source/archive/target body remains at its original remote location.
    for name in sorted(OUTER_NAMES):
        audit.save('outer__'+name,outer.read(name),raw=True)
    whitelist={'ADMISSION.json','RESULT.json','PROCESS.json','FINAL_CALLS.json','SOURCE_BEFORE.json','SOURCE_AFTER.json',
        'ENVIRONMENT_BEFORE.json','ENVIRONMENT_AFTER.json','LOADED_FILES_BEFORE.json','LOADED_FILES_AFTER.json',
        'GENERATION_FULL_READBACK.json','REFERENCE_WORDS_AND_OLD_PAYLOADS.json','TIMING.json',
        'evidence/INDEX.json','evidence/FULL_TYPED_READBACK.json','evidence/CLOSE.json'}
    for name in sorted(whitelist):
        audit.save('science__'+name.replace('/','__'),science.read(name),raw=True)
    audit.save('ORIGINAL_SOURCE_MANIFEST.original.json',original_mf,raw=True)
    return result


def compact_archive(output):
    """Archive only this reader's bounded public files, never scientific CAS/body."""
    output=Path(output)
    path=output.with_name(output.name+'.original.zip')
    manifest={}
    total=0
    for p in sorted(output.iterdir()):
        if p.is_symlink() or not p.is_file() or not name_ok(p.name):
            raise ValueError('flat owned artifact namespace')
        identity=stable(p,16<<20,keep=False)
        total+=identity['bytes'];manifest[p.name]=identity
    if len(manifest)>128 or total>96<<20:
        raise ValueError('compact evidence total bound')
    with path.open('xb') as dest:
        with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for name in sorted(manifest):
                z.write(output/name,name)
        dest.flush();os.fsync(dest.fileno())
    syncdir(path.parent)
    archive_pin=stable(path,32<<20,keep=False)
    with zipfile.ZipFile(path) as z:
        if len(z.infolist())!=len(manifest) or set(z.namelist())!=set(manifest):
            raise ValueError('compact complete namespace')
        for name,p in manifest.items():
            h=hashlib.sha256();size=0
            with z.open(name) as f:
                while True:
                    b=f.read(1<<20)
                    if not b:break
                    h.update(b);size+=len(b)
                if f.read(1) or {'bytes':size,'sha256':h.hexdigest()}!=p:
                    raise ValueError('compact member full SHA/CRC/EOF')
            if stable(output/name,16<<20,keep=False)!=p:
                raise ValueError('owned file changed while packaging')
    return {'archive':archive_pin,'archive_path':str(path),'members':len(manifest),
        'member_manifest':manifest,'full_member_SHA_CRC_EOF':True,'total_bytes':total}


def write_sibling(path,value):
    raw=encoded(value)
    if len(raw)>16<<20:raise ValueError('final receipt bound')
    with path.open('xb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    syncdir(path.parent)
    if stable(path,16<<20)!=raw:raise ValueError('receipt whole readback')
    return pin(raw)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--source-manifest-sha256',required=True)
    p.add_argument('--binding',required=True)
    p.add_argument('--binding-sha256',required=True)
    p.add_argument('--output',required=True)
    a=p.parse_args()
    resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30))
    resource.setrlimit(resource.RLIMIT_CPU,(360,390))
    resource.setrlimit(resource.RLIMIT_FSIZE,(96<<20,96<<20))
    output=Path(a.output).absolute()
    audit=Audit(output)
    source_before=None;error=None;finalization=[];archives=[];retained=None;outcome=None
    def stop(signum,frame):raise TimeoutError('readonly fixed360s execution boundary')
    signal.signal(signal.SIGALRM,stop);signal.signal(signal.SIGXCPU,stop)
    signal.setitimer(signal.ITIMER_REAL,360)
    try:
        source_before=own_source(a.source_manifest_sha256)
        audit.save('AUDITOR_SOURCE_BEFORE.json',source_before)
        for name in ['SOURCE_MANIFEST.json',*sorted(source_before['files'])]:
            audit.save('auditor__'+name,stable(SOURCE_ROOT/name,1<<20),raw=True)
        raw=stable(a.binding,2<<20)
        audit.check('binding.exact_pin',pin(raw)['sha256']==a.binding_sha256)
        binding=parse(raw)
        audit.save('BINDING.original.json',raw,raw=True)
        audit.check('binding.fixed_scope',binding['schema']=='repo.audit.direct-text.actual-binding.v1'
            and binding['job_id']==ORIGINAL_JOB and binding['original_source_sha256']==ORIGINAL_SOURCE_SHA
            and binding['scientific_replay_authorized'] is False
            and binding['output_root']==str(output))
        audit.stage='normal'
        originals,streams=normal(binding,audit)
        audit.stage='archives'
        outer=Archive('outer',binding['outer_archive'],audit);archives.append(outer)
        science=Archive('science',binding['science_archive'],audit);archives.append(science)
        result=original_controls(binding,audit,outer,science,streams)
        audit.stage='readonly_environment'
        environment(audit)
        from cas_reader import Retained
        from saved_relations import check_calls,saved_owner_words,generation_and_reference,exports_and_fee_relations,score_relations
        audit.stage='CAS_and_full_typed_graph'
        retained=Retained(science,audit)
        expected=set(TOP_SCIENCE)|{'evidence/INDEX.json','evidence/FULL_TYPED_READBACK.json','evidence/CLOSE.json'}
        expected|={'evidence/entries/%06d.json'%i for i in range(1,459)}
        expected|={'evidence/blobs/'+k+'.zlib' for k in retained.blobs}
        expected|={n for n in science.members if n.startswith('frozen_source/')}
        expected|={'payloads/row%d_mode%d.bin'%(i,m) for i in range(2) for m in range(4)}
        audit.check('science.complete_namespace',set(science.members)==expected)
        retained.full_validate()
        close=dict(retained.closed,close_pin=science.members['evidence/CLOSE.json'],
            raw_unique_bytes=retained.index['raw_unique_bytes'],
            compressed_bytes_before_close_metadata=retained.compressed_before_metadata,
            total_recorded_disk_bytes=retained.total_recorded)
        audit.check('close.complete_result_link',result['complete_retention_close']==close)
        audit.stage='calls_and_ACKs';calls=check_calls(retained,science,audit)
        audit.check('result.phase_counts',result['phase_counts']=={k:len(v['rows']) for k,v in calls.items()})
        audit.stage='saved_owner_words';saved_owner_words(retained,science,result,audit)
        audit.stage='payloads_reference_and_seal'
        visible,seal=generation_and_reference(retained,science,result,audit)
        audit.stage='saved_exports_and_fees';exports_and_fee_relations(retained,science,result,visible,seal,audit)
        audit.stage='saved_result_relations';score_relations(retained,science,result,audit)
        outcome={'schema':'repo.audit.direct-text.static15.readback-result.v1',
            'original_job':ORIGINAL_JOB,'original_normal':'SUCCEEDED','original_source_sha256':ORIGINAL_SOURCE_SHA,
            'original_archives':{'science':SCIENCE_PIN,'outer':OUTER_PIN},'archive_members':{'science':1865,'outer':11},
            'logical_graphs':458,'named_calls':201,'CAS_blobs':1230,'registry_types_allowed':27,
            'new_payloads_checked':8,'saved_logit_word_comparisons':752,'unchanged_IAV_payloads':6,
            'new_scientific_calls':0,'new_target_source_reads':0,'new_model_codec_native_calls':0,
            'live_classes_restored':0,'old_197MB_Direct_archive_not_repeated':True,
            'original_128_payload_gate_not_reinterpreted':True,
            'fee_relations':'saved exact Fraction arithmetic; actual F64 price words kept distinct',
            'numerical_limit':'no CE/codec/reference/derivative reevaluation or IEEE whole-graph claim',
            'dataset_scope':'two historically exposed development rows, no N7 or holdout claim'}
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc(),
               'stage':audit.stage,'last_check':audit.last}
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        if retained is not None:retained.release()
        for archive in reversed(archives):
            try:archive.close()
            except BaseException as exc:
                finalization.append({'stage':'archive_final_identity','type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()})
        if source_before is not None:
            try:
                source_after=own_source(a.source_manifest_sha256)
                audit.save('AUDITOR_SOURCE_AFTER.json',source_after)
                if source_after!=source_before:raise ValueError('independent source changed')
            except BaseException as exc:
                finalization.append({'stage':'source_after','type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()})
    success=error is None and not finalization and outcome is not None
    if error is not None:audit.save('FAILURE.json',error)
    audit.save('READBACK_RESULT.json',dict(outcome or {},passed=success,checks=audit.count,
        error=error,finalization_errors=finalization))
    usage=resource.getrusage(resource.RUSAGE_SELF)
    audit.save('PROCESS.json',{'passed_before_compact_archive':success,'error':error,'finalization_errors':finalization,
        'work_wall_seconds':time.monotonic()-audit.started,'CPU_user_seconds':usage.ru_utime,
        'CPU_system_seconds':usage.ru_stime,'maximum_RSS_KiB':usage.ru_maxrss,
        'actual_readonly_normal_job':os.environ.get('HEPTA_RUNTIME_JOB_ID'),
        'scientific_calls':0,'new_target_source_reads':0,'source_only_preparation_was_not_actual_readback':False,
        'limits':{'CPU':[360,390],'AS':2<<30,'work_wall_seconds':360,'normal_wall_seconds':480}})
    audit.close()
    archive_result=None;archive_error=None
    try:archive_result=compact_archive(output)
    except BaseException as exc:
        archive_error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    receipt={'schema':'repo.audit.direct-text.static15.readback-receipt.v1',
        'passed':success and archive_error is None,'original_science_job':ORIGINAL_JOB,
        'source_manifest_sha256':a.source_manifest_sha256,'binding_sha256':a.binding_sha256,
        'result':stable(output/'READBACK_RESULT.json',16<<20,keep=False),
        'process':stable(output/'PROCESS.json',16<<20,keep=False),
        'checks':audit.count,'archive_result':archive_result,'archive_error':archive_error,
        'external_actual_readonly_normal_and_complete_streams_still_required':True,
        'no_automatic_retry':True,'new_scientific_calls':0}
    write_sibling(output.with_name(output.name+'.RECEIPT.json'),receipt)
    print(json.dumps({'passed':receipt['passed'],'checks':audit.count,'result':receipt['result'],
        'archive':None if archive_result is None else archive_result['archive'],
        'new_scientific_calls':0},sort_keys=True,allow_nan=False),flush=True)
    return 0 if receipt['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
