"""Parse actual old-context ROCm qualification without trusting success booleans.

No model/native/semantic-holdout calls. A numerical report alone can be
diagnosed but never returns a completed evidence-qualified decision.
"""
import argparse
from decimal import Decimal
import hashlib
import io
import json
from pathlib import Path
import stat
import zipfile

ARMS = ('pure_KL','minnorm_numeric','minnorm_95_pureKL_05','margin_preservation')
SCHEMA = 'hepta-rocm-parent-native-qualification-v2'
LOCK_SHA = 'a5cbde7c07a95871059aba1d08484fcf4160c8375299d658adc4b55d3cc238ae'
BUNDLE_SHA = '46eef4a4d4d69861aa16e7eb4c62f5b9a28734776ee26aae89d764e21bd3eaa4'
MAX_FILE = 32 << 20
WRAPPER_SHA = '8cbafc247dc703e691bcf418a06b9c8682bec24ec2626801ef5792426822ef2f'
WRAPPER_CONTRACT_SHA = 'ea39808b24cdf3aa8faed78db737a134c6983273e699dd7a9816d462629820d0'


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def pairs(items):
    result = {}
    for key,value in items:
        need(key not in result,'DUPLICATE_JSON_FIELD')
        result[key] = value
    return result


def decode(raw):
    def invalid(value):
        raise ValueError('NONFINITE_JSON_NUMBER: '+value)
    return json.loads(raw,object_pairs_hook=pairs,parse_float=Decimal,parse_constant=invalid)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(value):
    need(type(value) in (int,Decimal),'EXACT_REPORTED_FINITE_NUMBER')
    result = Decimal(value)
    need(result.is_finite(),'EXACT_REPORTED_FINITE_NUMBER')
    return result


def read(path, maximum=MAX_FILE):
    path = Path(path)
    need(path.is_file() and not path.is_symlink() and path.stat().st_size <= maximum,
         'BOUNDED_REGULAR_EVIDENCE')
    raw = path.read_bytes()
    need(len(raw) <= maximum,'BOUNDED_REGULAR_EVIDENCE')
    return raw


def relative(name):
    need(type(name) is str and name,'EVIDENCE_PATH')
    path = Path(name)
    need(not path.is_absolute() and '..' not in path.parts and str(path)==name
         and '\\' not in name and '\x00' not in name,'EVIDENCE_PATH')
    return path


def assess_report(report):
    need(report['schema']==SCHEMA,'ROCM_REPORT_SCHEMA')
    for field in ('execution_complete','integrity_passed','failed_minnorm_numeric_arm_still_retained',
                  'parent_tensors_unchanged','frozen_inputs_unchanged','saved_hidden_native_basis_bit_identical'):
        need(report.get(field) is True,'REPORT_PREREQUISITE: '+field)
    need(report.get('failures')==[],'REPORT_FAILURES')
    for field in ('fresh_model_output_calls','optimizer_calls','derivative_calls'):
        need(type(report.get(field)) is int and report[field]==0,'FORBIDDEN_OR_UNKNOWN_WORK: '+field)
    for field in ('parent_forward_attempts','parent_forward_completions'):
        need(type(report.get(field)) is int and report[field]==176,'COMPLETE_176_OLD_CONTEXTS')
    seconds = exact(report['parent_forward_seconds'])
    need(0 <= seconds <= 180,'PARENT_LOOP_COMPLETION_BUDGET')
    need(report['parent_before']==report['parent_after'],'PARENT_TENSOR_STATE')
    need(report['packed_native_qualification']['all_four_candidates_bit_identical'] is True,
         'PACKED_NATIVE_REPLAY')
    replay = report['saved_training_candidate_replay']
    need(set(replay)==set(ARMS) and all(replay[a]['bit_identical'] is True for a in ARMS),
         'COMPLETE_FOUR_ARM_OLD_REPLAY')
    metrics, flags = report['rocm_training_candidate_metrics'],report['rocm_profile_training_gates']
    need(set(metrics)==set(ARMS) and set(flags)==set(ARMS),'COMPLETE_FOUR_ARM_METRICS')
    outcomes = {}
    for arm in ARMS:
        record = metrics[arm]
        odds = record['target_logodds']
        need(type(odds) is list and len(odds)==64,'COMPLETE_64_TARGET_METRICS')
        odds = [exact(value) for value in odds]
        target = exact(record['minimum_target_logodds'])
        guard = exact(record['maximum_guard_shift'])
        calibration = exact(record['calibration_mean_kl'])
        exact(record['calibration_min_kl']); exact(record['calibration_max_kl'])
        need(target==min(odds),'MINIMUM_TARGET_INCONSISTENT_WITH_ALL_64_ROWS')
        need(guard>=0,'NEGATIVE_GUARD_SHIFT')
        gates = {'target_gate':target>=2, 'guard_gate':guard<=Decimal('0.000001'),
                 'calibration_gate':calibration<=Decimal('0.001')}
        for key,value in gates.items():
            need(record.get(key) is value,'REPORTED_GATE_CONTRADICTS_METRIC: '+arm+'/'+key)
        passed = all(gates.values())
        need(flags[arm] is passed,'ARM_FLAG_CONTRADICTS_THREE_METRICS: '+arm)
        outcomes[arm] = {'minimum_target_logodds':str(target),'maximum_guard_shift':str(guard),
                         'calibration_mean_kl':str(calibration),**gates,'all_three':passed}
    eligible = all(outcomes[a]['all_three'] for a in ARMS if a!='minnorm_numeric')
    need(report.get('eligible_profile_for_prospective_four_arm_run') is eligible,
         'GLOBAL_ELIGIBILITY_CONTRADICTS_REQUIRED_ARMS')
    return {'schema':'hepta-independent-rocm-176-threshold-assessment.v1',
            'numeric_gates_recomputed_from_reported_values':outcomes,
            'required_three_arms_pass':eligible,'all_four_arms_retained':True,
            'parent_forward_seconds':str(seconds),'complete_evidence_verified':False,
            'actual_array_values_independently_recomputed':False,
            'ready_for_semantic_binding_review':False,'semantic_execution_authorized':False}


def assess_wrapper_contract(bootstrap, contract_raw, wrapper_raw):
    need(digest(contract_raw)==WRAPPER_CONTRACT_SHA and digest(wrapper_raw)==WRAPPER_SHA,
         'EXACT_REVIEWED_WRAPPER_AND_CONTRACT')
    contract=decode(contract_raw)
    need(contract['wrapper_sha256']==WRAPPER_SHA
         and contract['schema']=='hepta-rocm-private-runtime-paths-contract-v3'
         and contract['bootstrap_schema']=='hepta-rocm-qualification-bootstrap-v3'
         and contract['scientific_schema']==SCHEMA
         and contract['scientific_bundle_sha256']==BUNDLE_SHA
         and contract['scientific_lock_sha256']==LOCK_SHA,'WRAPPER_SCIENTIFIC_BINDING')
    need(bootstrap['schema']==contract['bootstrap_schema'],'EXACT_V3_BOOTSTRAP_SCHEMA')
    need(bootstrap['runtime_contract']=={'contract_sha256':WRAPPER_CONTRACT_SHA,
         'wrapper_sha256':WRAPPER_SHA,'schema':contract['schema']},'ACTUAL_WRAPPER_CONTRACT_RECEIPT')
    observed=bootstrap['private_runtime_paths']
    root=Path(observed['runtime_root'])
    need(root.is_absolute() and '..' not in root.parts and str(root)==observed['runtime_root']
         and root.name==contract['runtime_relative_directory']
         and root.parent.parent==Path(contract['output_parent']), 'PRIVATE_RUNTIME_ORIGIN')
    need(observed['environment_overrides']=={
        name:str(root/relative(path)) for name,path in contract['environment_relative_paths'].items()},
        'EXACT_PROCESS_PRIVATE_PATH_OVERRIDES')
    for name in ('created_before_torch_import','all_directories_create_only','anonymous_probe_closed'):
        need(observed[name] is True,'PRIVATE_RUNTIME_PREREQUISITE: '+name)
    need(observed['directory_mode']=='0o700' and observed['shared_cache_or_quota_modified'] is False,
         'PRIVATE_RUNTIME_SCOPE')
    for name, minimum in (('free_bytes_before_probe',contract['minimum_free_bytes']),
                          ('free_inodes_before_probe',contract['minimum_free_inodes'])):
        need(type(observed[name]) is int and observed[name]>=minimum,'PRIVATE_RUNTIME_CAPACITY: '+name)
    need(type(observed['anonymous_probe_bytes_written_and_fsynced']) is int
         and observed['anonymous_probe_bytes_written_and_fsynced']==contract['anonymous_probe_bytes'],
         'PRIVATE_RUNTIME_ACTUAL_ANONYMOUS_PROBE')
    limits=bootstrap['resource_limits']
    memory=[];cpu=[]
    need(type(limits['hierarchy']) is list and 1<=len(limits['hierarchy'])<=64,'CGROUP_HIERARCHY')
    for row in limits['hierarchy']:
        if row.get('memory.max','max')!='max':memory.append(int(row['memory.max']))
        if 'cpu.max' in row:
            quota,period=row['cpu.max'].split()
            if quota!='max':cpu.append((int(quota),int(period)))
    need(memory and 0<min(memory)<=6442450944
         and type(limits['effective_memory_max_bytes']) is int
         and limits['effective_memory_max_bytes']==min(memory)
         and any(0<q<=p and p>0 for q,p in cpu)
         and limits['one_cpu_or_stricter_limit_present'] is True,'BOUNDED_ACTUAL_CGROUP_RECEIPT')
    need(limits['whole_job_timeout_seconds_imposed_by_h_supervisor']==600
         and bootstrap['whole_job_timeout_seconds_imposed_by_h_supervisor']==600,
         'DECLARED_SUPERVISOR_SCOPE')
    return {'wrapper_sha256':WRAPPER_SHA,'wrapper_contract_sha256':WRAPPER_CONTRACT_SHA,
            'bootstrap_schema':contract['bootstrap_schema'],'private_runtime_paths_match_contract':True,
            'cgroup_receipt_bounds_rechecked':True,
            'external_supervisor_receipt_still_required':True}


def complete_evidence(evidence,package,wrapper_contract,wrapper):
    evidence,package=Path(evidence).resolve(),Path(package).resolve()
    lock_raw=read(package/'EXECUTION_LOCK.json')
    need(digest(lock_raw)==LOCK_SHA,'FROZEN_ROCM_LOCK')
    lock=decode(lock_raw)
    actual_files=set()
    for path in package.rglob('*'):
        need(not path.is_symlink(),'INPUT_PACKAGE_SYMLINK')
        if path.is_file():
            actual_files.add(str(path.relative_to(package)))
        else:
            need(path.is_dir(),'INPUT_PACKAGE_NONREGULAR')
    need(actual_files==set(lock['files'])|{'EXECUTION_LOCK.json'},'COMPLETE_INPUT_PACKAGE_INVENTORY')
    for name,record in lock['files'].items():
        raw=read(package/relative(name))
        need(len(raw)==record['bytes'] and digest(raw)==record['sha256'],'FROZEN_INPUT: '+name)
    need(list(lock['candidates'])==list(ARMS),'FROZEN_ARM_ORDER')
    raw=read(evidence/'PORTABILITY_RESULT.json')
    report=decode(raw)
    result=assess_report(report)
    need(report['protocol']==lock['protocol'],'FROZEN_SCIENTIFIC_PROTOCOL')
    bootstrap=decode(read(evidence/'BOOTSTRAP_RESULT.json'))
    wrapper_assessment=assess_wrapper_contract(bootstrap,read(wrapper_contract),read(wrapper))
    for field in ('execute_requested','execution_complete','source_guard_before_import',
                  'frozen_inputs_unchanged','tokenizer_copy_unchanged'):
        need(bootstrap.get(field) is True,'BOOTSTRAP_PREREQUISITE: '+field)
    need(bootstrap.get('science_exit_code')==0 and type(bootstrap.get('science_exit_code')) is int
         and bootstrap.get('failure') is None and bootstrap.get('cleanup_failures')==[],
         'BOOTSTRAP_NOT_COMPLETELY_SUCCESSFUL')
    need(type(bootstrap.get('fresh_model_output_calls')) is int
         and bootstrap['fresh_model_output_calls']==0,'BOOTSTRAP_FRESH_OUTPUT_SCOPE')
    need(bootstrap['eligible_profile_for_prospective_four_arm_run'] is result['required_three_arms_pass'],
         'BOOTSTRAP_ELIGIBILITY_CONTRADICTS_METRICS')
    need(bootstrap['package_extraction']['input_lock_sha256']==LOCK_SHA,'BOOTSTRAP_LOCK_IDENTITY')
    need(bootstrap['package_extraction']['bundle_sha256']==BUNDLE_SHA,'BOOTSTRAP_BUNDLE_IDENTITY')
    need(bootstrap['source_report_sha256']==digest(raw),'BOOTSTRAP_REPORT_IDENTITY')
    manifest_raw=read(evidence/'PORTABILITY_EVIDENCE_MANIFEST.json')
    need(digest(manifest_raw)==bootstrap['evidence_manifest_sha256'],'EVIDENCE_MANIFEST_IDENTITY')
    manifest=decode(manifest_raw)
    need(manifest['schema']=='hepta-rocm-qualification-complete-evidence-v2'
         and manifest.get('complete_inventory') is True,'COMPLETE_EVIDENCE_MANIFEST')
    need(1<=len(manifest['archives'])<=16 and 1<=len(manifest['files'])<=10000
         and manifest['raw_bytes']<=16*(24<<20),'EVIDENCE_INVENTORY_BOUND')
    expected={}
    for record in manifest['files']:
        name=str(relative(record['path']))
        need(Path(name).name!='model.safetensors','UNEXPECTED_CHECKPOINT_COPY')
        need(name not in expected,'DUPLICATE_EVIDENCE_FILE')
        expected[name]=record
    need('PORTABILITY_RESULT.json' in expected,'ARCHIVED_ORIGINAL_REPORT_REQUIRED')
    seen=set(); archive_names=set(); archived_report=None
    for record in manifest['archives']:
        archive_name=str(relative(record['name']))
        need('/' not in archive_name and archive_name not in archive_names,'EVIDENCE_ARCHIVE_IDENTITY')
        archive_names.add(archive_name)
        packed=read(evidence/archive_name)
        need(len(packed)==record['bytes'] and digest(packed)==record['sha256'],'ARCHIVE_BYTES')
        with zipfile.ZipFile(io.BytesIO(packed)) as archive:
            info=archive.infolist()
            need(len(info)==record['files'],'ARCHIVE_MEMBER_COUNT')
            total=0
            for member in info:
                name=str(relative(member.filename))
                need(name in expected and name not in seen and stat.S_ISREG(member.external_attr>>16)
                     and not member.flag_bits&1,'ARCHIVE_MEMBER_IDENTITY')
                want=expected[name]
                need(member.file_size==want['bytes'] and member.file_size<=24<<20,'ARCHIVE_MEMBER_EXTENT')
                data=archive.read(member)
                need(len(data)==want['bytes'] and digest(data)==want['sha256'],'ARCHIVE_MEMBER_BYTES')
                seen.add(name);total+=len(data)
                if name=='PORTABILITY_RESULT.json':
                    archived_report=data
            need(total==record['raw_bytes'],'ARCHIVE_RAW_BYTE_COUNT')
    need(seen==set(expected) and archived_report==raw,'COMPLETE_ARCHIVES_AND_IDENTICAL_REPORT')
    need(sum(record['bytes'] for record in expected.values())==manifest['raw_bytes'],'EVIDENCE_TOTAL_BYTES')
    parent=decode(read(package/lock['roles']['parent_reference']))
    need(report['parent_before']==parent['parent_before'],'ORIGINAL_PARENT_REFERENCE')
    environment=decode(read(package/lock['roles']['rocm_environment']))['environment']
    actual=report['environment']
    for name in ('python','torch','numpy','tokenizers','device'):
        need(actual[name]==environment[name],'ACTUAL_ROCM_ENVIRONMENT: '+name)
    need(actual['cuda']=='None' and actual['hip']==environment['hip']
         and actual['tf32'] is False and type(actual['batch']) is int and actual['batch']==1
         and actual['no_kv_cache'] is True and actual['memory_loader'] is True,
         'ACTUAL_ROCM_NUMERIC_PROFILE')
    result.update(wrapper_contract_assessment=wrapper_assessment,complete_evidence_verified=True,archive_count=len(archive_names),
                  evidence_files_verified=len(seen),qualification_report_sha256=digest(raw),
                  ready_for_semantic_binding_review=result['required_three_arms_pass'],
                  origin_authentication_scope='Consistency of collected pinned bytes; not proof against a malicious issuer.',
                  supervisor_receipt_must_be_reviewed_separately=True)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    modes=parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--report-only',type=Path)
    modes.add_argument('--evidence',type=Path)
    parser.add_argument('--package',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--wrapper-contract',type=Path)
    parser.add_argument('--wrapper',type=Path)
    args=parser.parse_args()
    if args.report_only:
        result=assess_report(decode(read(args.report_only)))
    else:
        need(args.package is not None,'PACKAGE_REQUIRED_FOR_COMPLETE_EVIDENCE')
        need(args.wrapper_contract is not None and args.wrapper is not None,'REVIEWED_WRAPPER_SOURCE_AND_CONTRACT_REQUIRED')
        result=complete_evidence(args.evidence,args.package,args.wrapper_contract,args.wrapper)
    with args.output.open('x') as handle:
        json.dump(result,handle,indent=2);handle.write('\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
