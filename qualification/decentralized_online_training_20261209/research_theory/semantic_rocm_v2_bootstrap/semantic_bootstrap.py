#!/usr/bin/env python3
"""Guarded original 80-question ROCm execution; default is zero-call preflight.

Reuses exact reviewed v3 resource/cache guards and the original 24-volume
semantic archive algorithm. Source/contract/bundle identity precedes supplied
imports. A report or archive failure overrides composite execution success.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback
import types

HERE = Path(__file__).resolve().parent
SCHEMA = 'hepta-rocm-four-arm-semantic-bootstrap-v3'
CONTRACT_SCHEMA = 'hepta-rocm-semantic-private-runtime-contract-v3'
SCIENCE_SCHEMA = 'hepta-rocm-native-retention-four-candidate-semantic-evaluation-v2'
MANIFEST_SCHEMA = 'hepta-rocm-semantic-complete-evidence-v2'
OUTPUT_PARENT = '/home/qq/hepta-rocm-evaluation-0910-20261209-v1'
FROZEN_DATA_SHA = 'ea5f1b599eda34c071c3cbd2421047b85048d601f36ff43f381a42a664dbbf37'
# This name must never be derived from an attempt, wrapper, lock or contract.
# An unknown launch outcome consumes the same namespace as a known outcome.
ONCE_MARKER_NAME = 'FROZEN_DATA80_' + FROZEN_DATA_SHA + '.once.json'
ARMS = ('pure_KL', 'minnorm_numeric', 'minnorm_95_pureKL_05', 'margin_preservation')
HELPERS = {
    'rocm_qualification_bootstrap_v3.py': '8cbafc247dc703e691bcf418a06b9c8682bec24ec2626801ef5792426822ef2f',
    'semantic_bootstrap_body_v1.py': '3495e01bd7ce4db30758a62646dd54a5b7fc820b1d4f534e485a149502804ab0',
    'SEMANTIC_SOURCE_FREEZE.json': '50b7b492b263d510966e2d8b8e4468908259324aa90461173a95b6955c7d4210',
}
MAX_FILE = 32 << 20
sys.dont_write_bytecode = True
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'


def need(ok, why):
    if not ok:
        raise ValueError(why)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path, limit=MAX_FILE):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path, 'Canonical existing guarded input')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= limit, 'Bounded regular guarded input')
        raw = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
        stamp = lambda s: (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        need(stamp(before) == stamp(after) and len(raw) == before.st_size <= limit, 'Stable complete guarded input')
    return raw


def strict_json(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            need(k not in result, 'Duplicate guarded JSON field')
            result[k] = v
        return result
    def invalid(value):
        raise ValueError('Nonfinite guarded JSON: ' + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)


def error(step, exc):
    return {'step':step,'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}


def save_record(path, value):
    raw = (json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
    need(len(raw) <= MAX_FILE, 'Bounded bootstrap record')
    temporary = path.with_name(path.name+'.tmp')
    with temporary.open('wb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    temporary.replace(path)


def once_contract():
    return {'schema':'hepta-original-frozen80-at-most-once-v1',
        'marker_parent':OUTPUT_PARENT,'marker_name':ONCE_MARKER_NAME,
        'frozen_data_sha256':FROZEN_DATA_SHA,'scope':'all_attempts_of_original_frozen80_on_this_task_host',
        'create':'O_CREAT|O_EXCL|O_NOFOLLOW','file_fsync_before_dispatch':True,
        'parent_directory_fsync_before_dispatch':True,
        'retain_after_success_failure_or_unknown_launch':True,'automatic_retry':False,
        'override_or_marker_reset_supported':False}


def claim_once(output, contract, contract_sha256):
    """Reserve the original 80 once, durably, before any model/native dispatch.

    A partial write or failed fsync never removes an existing marker. A crash
    after either reservation or dispatch requires evidence recovery, not retry.
    This is a cooperative same-host filesystem fence, not global attestation.
    """
    need(contract['once_only_fence']==once_contract(), 'Fixed attempt-independent original80 namespace')
    parent=Path(OUTPUT_PARENT);output=Path(output)
    need(parent.is_absolute() and parent.resolve(strict=True)==parent
         and output.parent==parent and output.resolve(strict=True)==output,
         'Once fence and attempt output share the fixed canonical task parent')
    parent_fd=os.open(parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        info=os.fstat(parent_fd)
        need(stat.S_ISDIR(info.st_mode) and info.st_uid==os.getuid()
             and not stat.S_IMODE(info.st_mode)&0o022, 'Owned task parent cannot be writable by other accounts')
        value={'schema':'hepta-original-frozen80-reservation-v1',
            'namespace':once_contract(),'state':'reserved_before_model_or_native_dispatch',
            'must_treat_as_potentially_consumed':True,'automatic_retry':False,
            'attempt_output':str(output),'pid':os.getpid(),'created_unix_ns':time.time_ns(),
            'runtime_contract_sha256':contract_sha256,'wrapper_sha256':contract['wrapper_sha256'],
            'bundle_sha256':contract['bundle_sha256'],'execution_lock_sha256':contract['execution_lock_sha256']}
        raw=(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
        fd=os.open(ONCE_MARKER_NAME,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,
                   0o600,dir_fd=parent_fd)
        # No unlink/replace path exists, including when writing or fsync fails.
        with os.fdopen(fd,'wb') as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        os.fsync(parent_fd)
        marker=parent/ONCE_MARKER_NAME
        need(read(marker)==raw, 'Durable original80 reservation readback')
        return {'path':str(marker),'bytes':len(raw),'sha256':digest(raw),'content':value,
                'file_fsync_completed':True,'parent_directory_fsync_completed':True,
                'durable_created_before_dispatch':True,'automatic_retry':False}
    finally:
        os.close(parent_fd)


def once_guard(record, contract):
    fence=record.get('once_only_fence',{})
    need(contract['once_only_fence']==once_contract()
         and fence.get('path')==str(Path(OUTPUT_PARENT)/ONCE_MARKER_NAME)
         and fence.get('file_fsync_completed') is True
         and fence.get('parent_directory_fsync_completed') is True
         and fence.get('durable_created_before_dispatch') is True
         and fence.get('automatic_retry') is False, 'Original80 durable reservation required')
    raw=read(Path(fence['path']))
    need(len(raw)==fence['bytes'] and digest(raw)==fence['sha256']
         and strict_json(raw)==fence['content'], 'Original80 reservation must remain unchanged')
    return True


def validate_contract(args):
    raw = read(args.runtime_contract.absolute())
    need(digest(raw) == args.expected_runtime_contract_sha256, 'Externally pinned semantic runtime contract')
    contract = strict_json(raw)
    need(contract['schema'] == CONTRACT_SCHEMA and contract['bootstrap_schema'] == SCHEMA
         and contract['scientific_schema'] == SCIENCE_SCHEMA, 'Explicit semantic ROCm schemas')
    need(contract['wrapper_sha256'] == digest(read(Path(__file__).absolute())), 'Exact semantic wrapper source')
    need(contract['helper_sha256'] == HELPERS, 'Exact reviewed shared helpers and semantic source freeze')
    for name, sha in HELPERS.items():
        need(digest(read(HERE/'helpers'/name)) == sha, 'Reviewed helper identity: '+name)
    need(contract['bundle_sha256'] == args.expected_bundle_sha256
         and contract['execution_lock_sha256'] == args.expected_lock_sha256,
         'Exact separately reviewed semantic package')
    need(contract['source_freeze_sha256'] == HELPERS['SEMANTIC_SOURCE_FREEZE.json'], 'Semantic source freeze identity')
    need(contract['once_only_fence']==once_contract(), 'Fixed attempt-independent original80 namespace')
    freeze = strict_json(read(HERE/'helpers/SEMANTIC_SOURCE_FREEZE.json'))
    expected = {name:rec['sha256'] for name,rec in freeze['files'].items() if name.startswith('source/')}
    need(contract['semantic_source_sha256'] == expected, 'Unchanged reviewed semantic source set')
    need(contract['output_parent'] == OUTPUT_PARENT and contract['runtime_relative_directory'] == 'runtime-private-v3'
         and contract['minimum_free_bytes'] == 1073741824 and contract['minimum_free_inodes'] == 1024
         and contract['anonymous_probe_bytes'] == 1048576 and contract['directory_mode'] == '0o700'
         and contract['environment_scope'] == 'current_process_and_descendants', 'Private runtime contract scope')
    need(contract['science_seconds'] == 450.0 and contract['outer_supervisor_seconds'] == 600
         and contract['maximum_archive_count'] == 24 and contract['per_archive_raw_bytes'] == 24 << 20
         and contract['maximum_artifact_bytes'] == MAX_FILE and contract['maximum_artifact_count'] == 32,
         'Original semantic scientific and artifact budgets')
    need(contract['frozen_data_sha256'] == FROZEN_DATA_SHA
         and contract['candidate_order'] == list(ARMS) and contract['no_fitting_or_candidate_selection'] is True
         and contract['original_cuda_qualification_claimed'] is False
         and contract['global_cache_deletion_or_quota_change'] is False,
         'Original fixed scientific cohort')
    return contract


def load_helpers(contract):
    """Import only pinned stdlib helper code; never executes either old main."""
    source = HERE/'helpers/rocm_qualification_bootstrap_v3.py'
    raw=read(source)
    need(digest(raw)==HELPERS[source.name], 'Path helper identity immediately before import')
    paths=types.ModuleType('frozen_rocm_paths_helper')
    paths.__dict__['__file__']=str(source)
    exec(compile(raw,str(source),'exec'),paths.__dict__)
    need(contract['environment_relative_paths'] == paths.RUNTIME_ENVIRONMENT_PATHS,
         'Exact qualified process-local temporary/cache overrides')
    body = HERE/'helpers/semantic_bootstrap_body_v1.py'
    packing = types.ModuleType('frozen_original_semantic_packaging')
    packing.__dict__.update(__file__=str(body),json=json,os=os,stat=stat,Path=Path,
        _require=paths.require,_read=paths.read,_sha=paths.digest,_json=strict_json,
        MAX_FILE=MAX_FILE,MAX_FILES=32,EXPECTED_BUNDLE_SHA=contract['bundle_sha256'],
        EXPECTED_LOCK_SHA=contract['execution_lock_sha256'])
    raw=read(body)
    need(digest(raw)==HELPERS[body.name], 'Archive helper identity immediately before import')
    exec(compile(raw,str(body),'exec'),packing.__dict__)
    return paths,packing


def package_contract(package, lock, contract):
    need(lock['schema'] == SCIENCE_SCHEMA and lock['protocol']['schema'] == SCIENCE_SCHEMA,
         'Actual semantic lock schema')
    need(list(lock['candidates']) == list(ARMS) and lock['protocol']['arms'] == list(ARMS),
         'Complete fixed ordered four-arm cohort')
    need(lock['protocol']['max_scientific_seconds'] == 450.0
         and lock['protocol']['no_fitting_or_candidate_selection'] is True,
         'Unchanged scientific budget and no-fitting protocol')
    need(lock['files'][lock['roles']['data']]['sha256'] == contract['frozen_data_sha256'],
         'Original frozen 80-question file')
    for name,sha in contract['semantic_source_sha256'].items():
        need(lock['files'][name]['sha256'] == sha, 'Exact reviewed semantic implementation: '+name)
    need(lock['fresh_model_outputs_accessed'] is False and lock['old_panels_already_seen'] is True,
         'Original prospective versus seen scope')
    environment = strict_json(read(package/'data/ROCM_ENVIRONMENT.json'))
    need(environment['remote_root'] == contract['output_parent'], 'Same authorized task environment root')
    return environment


def source_guard(args, contract):
    need(validate_contract(args) == contract, 'Wrapper/contract/helper changed after verification')
    need(digest(read(args.bundle.absolute())) == contract['bundle_sha256'], 'Whole input ZIP unchanged')
    return True


def run_host(package, science, args, paths, contract, record):
    """All paths and dependency bytes checked before importing supplied host."""
    record['resource_limits'] = paths.resource_limits()
    record['private_runtime_paths'] = paths.prepare_private_runtime(args.out.absolute(),contract)
    environment = strict_json(read(package/'data/ROCM_ENVIRONMENT.json'))
    deps = Path(environment['remote_root'])/environment['tokenizer_transport']['task_relative_destination']
    sys.path.insert(0,str(deps));sys.path.insert(0,str(package/'source'))
    import rocm_asset_transport
    need(Path(rocm_asset_transport.__file__).resolve() == package/'source/rocm_asset_transport.py',
         'Frozen transport import origin')
    rocm_asset_transport.verify_tokenizer_copy(package)
    record['dependency_guard_before_host_import'] = True
    import host_runner
    need(Path(host_runner.__file__).resolve() == package/'source/host_runner.py', 'Frozen host import origin')
    save_record(args.out.absolute()/'BOOTSTRAP_RESULT.json',record)
    return host_runner.main(['--root',str(package),'--out',str(science),
        '--expected-lock-sha256',args.expected_lock_sha256,'--execute'])


def finish(output, package, science, args, contract, paths, packing, lock, record, code, started):
    """Keep raw reports unchanged; all cleanup failures override aggregate success."""
    host,evaluation,manifest = {},{},None
    def attempt(step, action):
        try:
            return action()
        except BaseException as exc:
            record['cleanup_failures'].append(error(step,exc))
            record['execution_complete'] = False
            return None
    if args.execute and record.get('dependency_guard_before_host_import') is True:
        def deps_unchanged():
            module=sys.modules['rocm_asset_transport']
            need(Path(module.__file__).resolve()==package/'source/rocm_asset_transport.py','Final transport origin')
            module.verify_tokenizer_copy(package)
            return True
        record['tokenizer_copy_unchanged']=attempt('dependency_after_science',deps_unchanged)
    if lock is not None:
        record['frozen_inputs_unchanged']=attempt('package_integrity',
            lambda:paths.package_unchanged(package,lock,args.expected_lock_sha256))
    if contract is not None:
        record['wrapper_helpers_contract_and_input_zip_unchanged']=attempt('source_integrity',lambda:source_guard(args,contract))
        if args.execute:
            record['once_only_fence_unchanged']=attempt('original80_reservation_integrity',lambda:once_guard(record,contract))
    if packing is not None:
        for name in ('HOST_RESULT.json','EVALUATION_RESULT.json'):
            value=attempt('copy_'+name,lambda name=name:packing._copy_report(science,output,name,record))
            if name=='HOST_RESULT.json':host=value or {}
            else:evaluation=value or {}
        def collect():
            packed=packing._archive_science(science,output)
            old_schema=packed['schema']
            packed=dict(packed,schema=MANIFEST_SCHEMA,inherited_packaging_algorithm_schema=old_schema)
            paths.write(output/'SEMANTIC_EVIDENCE_MANIFEST.json',packed)
            if args.execute:
                for name in ('HOST_RESULT.json','EVALUATION_RESULT.json'):
                    matches=[r for r in packed['files'] if r['path']==name]
                    need(len(matches)==1 and record[name]['source_present'] is True
                         and matches[0]['bytes']==record[name]['bytes']
                         and matches[0]['sha256']==record[name]['sha256']
                         and digest(read(output/name))==record[name]['sha256'],
                         'Exact raw report copies in complete archive: '+name)
            return packed
        archive_started=time.monotonic()
        manifest=attempt('complete_evidence_archive',collect)
        record['evidence_archive_seconds']=time.monotonic()-archive_started
        if manifest is not None:
            record['evidence_manifest_sha256']=digest(read(output/'SEMANTIC_EVIDENCE_MANIFEST.json'))
            record['evidence_files']=len(manifest['files'])
            record['evidence_archives']=manifest['archives']
        else:
            # Preserve completed and partial ZIPs. Do not fabricate missing volumes.
            attempt('failed_manifest_record',lambda:paths.write(output/'FAILED_EVIDENCE_COLLECTION.json',
                {'schema':MANIFEST_SCHEMA,'complete_inventory':False,'failures':record['cleanup_failures']}))
        if lock is not None:
            final=attempt('package_integrity_after_archive',lambda:paths.package_unchanged(package,lock,args.expected_lock_sha256))
            record['frozen_inputs_unchanged']=record.get('frozen_inputs_unchanged') is True and final is True
        if contract is not None:
            final=attempt('source_integrity_after_archive',lambda:source_guard(args,contract))
            record['wrapper_helpers_contract_and_input_zip_unchanged']=(
                record.get('wrapper_helpers_contract_and_input_zip_unchanged') is True and final is True)
            if args.execute:
                final=attempt('original80_reservation_integrity_after_archive',lambda:once_guard(record,contract))
                record['once_only_fence_unchanged']=record.get('once_only_fence_unchanged') is True and final is True
    record['host_execution_complete']=host.get('execution_complete') is True
    record['host_integrity_passed']=host.get('integrity_passed') is True
    record['evaluation_execution_complete']=evaluation.get('execution_complete') is True
    record['first_fresh_model_output_utc']=evaluation.get('first_fresh_model_output_utc')
    record['evaluation_cost']=evaluation.get('cost')
    record['predeclared_gate_outcomes']=evaluation.get('predeclared_gate_outcomes')
    evidence_ok=(manifest is not None and manifest.get('complete_inventory') is True)
    clean=(code==0 and record['failure'] is None and not record['cleanup_failures']
           and record.get('source_guard_before_import') is True
           and record.get('frozen_inputs_unchanged') is True
           and record.get('wrapper_helpers_contract_and_input_zip_unchanged') is True and evidence_ok)
    record['execution_complete']=bool(args.execute and clean
        and record.get('once_only_fence_unchanged') is True
        and record.get('dependency_guard_before_host_import') is True
        and record.get('tokenizer_copy_unchanged') is True
        and record['host_execution_complete'] and record['host_integrity_passed']
        and record['evaluation_execution_complete']
        and set(evaluation.get('predeclared_gate_outcomes',{}))==set(ARMS))
    record['zero_model_call_package_preflight_complete']=bool(not args.execute and clean)
    record['whole_bootstrap_seconds']=time.monotonic()-started
    record['whole_job_timeout_seconds_imposed_by_supervisor']=600
    code=0 if record['execution_complete'] or record['zero_model_call_package_preflight_complete'] else 2
    try:
        save_record(output/'BOOTSTRAP_RESULT.json',record)
    except BaseException as exc:
        record['execution_complete']=False
        record['zero_model_call_package_preflight_complete']=False
        record['cleanup_failures'].append(error('final_bootstrap_result_write',exc))
        code=2
        print(json.dumps({'unsaved_bootstrap_result':record},ensure_ascii=False,allow_nan=False),flush=True)
    print(json.dumps({'schema':SCHEMA,'execution_complete':record['execution_complete'],
        'preflight_complete':record['zero_model_call_package_preflight_complete'],
        'science_exit_code':record.get('science_exit_code'),'wrapper_exit_code':code,
        'primary_failure':record['failure'],'cleanup_failures':record['cleanup_failures'],
        'whole_bootstrap_seconds':record['whole_bootstrap_seconds']},ensure_ascii=False,allow_nan=False),flush=True)
    return code


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle',required=True,type=Path)
    parser.add_argument('--expected-bundle-sha256',required=True)
    parser.add_argument('--expected-lock-sha256',required=True)
    parser.add_argument('--runtime-contract',required=True,type=Path)
    parser.add_argument('--expected-runtime-contract-sha256',required=True)
    parser.add_argument('--out',required=True,type=Path)
    parser.add_argument('--execute',action='store_true')
    args=parser.parse_args(argv)
    output=args.out.absolute();output.mkdir(parents=True,exist_ok=False)
    started=time.monotonic()
    package,science=output/'inputs',output/'science'
    record={'schema':SCHEMA,'execute_requested':args.execute,'execution_complete':False,
        'zero_model_call_package_preflight_complete':False,'source_guard_before_import':False,
        'dependency_guard_before_host_import':False,'science_exit_code':None,'failure':None,
        'once_only_fence':None,'once_only_fence_unchanged':False,
        'cleanup_failures':[],'all_four_candidates_retained':True,
        'parent_or_fresh_model_calls_by_wrapper':0,'original_cuda_qualification_claimed':False}
    paths=packing=contract=lock=None;code=2
    try:
        contract=validate_contract(args)
        record['runtime_contract']={'contract_sha256':args.expected_runtime_contract_sha256,
            'wrapper_sha256':contract['wrapper_sha256'],'schema':contract['schema'],
            'helper_sha256':HELPERS,'semantic_source_freeze_sha256':HELPERS['SEMANTIC_SOURCE_FREEZE.json']}
        paths,packing=load_helpers(contract)
        record['package_extraction']=packing._unpack_bundle(args.bundle.absolute(),package)
        lock=strict_json(read(package/'EXECUTION_LOCK.json'))
        package_contract(package,lock,contract)
        paths.package_unchanged(package,lock,args.expected_lock_sha256)
        source_guard(args,contract)
        record['source_guard_before_import']=True
        save_record(output/'BOOTSTRAP_RESULT.json',record)
        if args.execute:
            record['once_only_fence']=claim_once(output,contract,args.expected_runtime_contract_sha256)
            save_record(output/'BOOTSTRAP_RESULT.json',record)
            code=run_host(package,science,args,paths,contract,record)
            record['science_exit_code']=code
        else:
            code=0
    except BaseException as exc:
        record['failure']=error('primary',exc)
        code=2
    return finish(output,package,science,args,contract,paths,packing,lock,record,code,started)


if __name__=='__main__':
    raise SystemExit(main())
