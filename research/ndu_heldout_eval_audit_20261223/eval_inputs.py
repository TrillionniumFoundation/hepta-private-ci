"""Explicit original-byte inputs and output admission for the new eval audit."""
from pathlib import Path
import eval_source as src
from eval_common import *

GATE_SHA='56dec2f0722f5a006d4f163aa71187aa40ee0536e5e8b28c8a4de7e43fc90f00'
INPUT_CAPS=dict(archive=98041856,configuration=65536,build_receipt=65536,native_precollect_gate=65536)


def new_output(path,bank_root,input_paths,source_root):
    need(type(path) is str and Path(path).is_absolute(),'Explicit absolute new audit output')
    output=Path(path)
    need(output.resolve()==output and not output.exists() and not output.is_symlink(),
         'Fresh canonical output without symlink parents')
    protected=[Path(bank_root),Path(source_root)]
    need(all(not output.is_relative_to(p) and not p.is_relative_to(output) for p in protected),
         'Output cannot enter or contain original bank/source trees')
    need(all(not output.is_relative_to(p) and not p.is_relative_to(output)
             for p in input_paths),'Output cannot overlap any original file')
    return output


def bind(path,wanted,reader_sha):
    raw,identity_record=src.read(path,65536)
    need(digest(wanted) and identity_record['sha256']==wanted,'Externally frozen whole request')
    request=parse(raw)
    fields={'schema','reader_source_manifest_sha256','archive','configuration','build_receipt',
        'native_precollect_gate','bank_root','output'}
    need(type(request) is dict and set(request)==fields
         and request['schema']=='fixed-checkpoint-eval-independent-audit-request-v1'
         and request['reader_source_manifest_sha256']==reader_sha,'New explicit audit request schema/source')
    paths={'request':Path(path).absolute()}
    records={'request':identity_record};originals={'request':raw}
    for key,cap in INPUT_CAPS.items():
        item=request[key]
        need(type(item) is dict and set(item)=={'path','bytes','sha256'}
             and type(item['path']) is str and Path(item['path']).is_absolute()
             and type(item['bytes']) is int and 0<item['bytes']<=cap and digest(item['sha256']),
             'Explicit bounded original identity: '+key)
        body,observed=src.read(item['path'],cap)
        need({k:observed[k] for k in ('bytes','sha256')}==
             {k:item[k] for k in ('bytes','sha256')},'Exact whole original bytes: '+key)
        paths[key]=Path(item['path']);records[key]=observed;originals[key]=body
    need(len(set(paths.values()))==5,'Distinct immutable input originals')
    bank=request['bank_root']
    need(type(bank) is str and Path(bank).is_absolute() and Path(bank).resolve()==Path(bank)
         and Path(bank).is_dir(),'Canonical existing original bank directory')
    output=new_output(request['output'],Path(bank),list(paths.values()),src.ROOT)
    return dict(request=request,paths=paths,records=records,originals=originals,output=output)


def postcheck(bound,observed=None):
    observed={} if observed is None else observed
    for key,path in bound['paths'].items():
        _raw,observed[key]=src.read(path,65536 if key=='request' else INPUT_CAPS[key])
    need(observed==bound['records'],'Every original request/input byte and stat unchanged')
    return observed


def gate_reference(raw,bundle,source_binding):
    gate=parse(raw)
    fields={'schema','passed','declared_artifacts','provider_logs','total_artifacts_and_logs_bytes',
        'aggregate_cap_bytes','archive_bytes','archive_sha256','original_members','original_member_bytes',
        'used_volumes','empty_placeholders','all_volume_sha256_and_member_CRC_checked',
        'after_input_attestation_checked','native_terminal_state',
        'complete_source_bank_entry_environment_identity_proof','hold_runtime',
        'full_original_exception_capture_reported','new_fixed_eval_worker_claimed_completed',
        'original_scientific_worker_unchanged','mode','scientific_outcome_independently_recomputed',
        'full_dependency_package_identity_claimed','permits_ordinary_collect_of_this_complete_original_bundle',
        'permits_training_or_public_media_release','original_provider_manifest_sha256','source_sha256',
        'checker_source_sha256'}
    need(type(gate) is dict and set(gate)==fields
         and gate['schema']=='fixed-pair-eval-private600-precollect-integrity-v1'
         and gate['checker_source_sha256']==GATE_SHA,'Externally sealed original precollect gate receipt')
    for key in ('passed','all_volume_sha256_and_member_CRC_checked','after_input_attestation_checked',
        'full_original_exception_capture_reported','new_fixed_eval_worker_claimed_completed',
        'permits_ordinary_collect_of_this_complete_original_bundle'):
        need(gate[key] is True,'Successful original outer gate flag: '+key)
    for key in ('hold_runtime','original_scientific_worker_unchanged',
        'scientific_outcome_independently_recomputed','full_dependency_package_identity_claimed',
        'permits_training_or_public_media_release'):
        need(gate[key] is False,'Original gate scope: '+key)
    for key,value in (('declared_artifacts',28),('provider_logs',2),('aggregate_cap_bytes',100663296),
        ('archive_bytes',bundle.before[4]),('original_members',len(bundle.files)),
        ('original_member_bytes',bundle.original_bytes)):
        exact_int(gate[key],value,'Original gate file/count binding: '+key)
    need(gate['archive_sha256']==bundle.expected
         and gate['source_sha256']==source_binding['entry_sha256']
         and gate['native_terminal_state']=='succeeded' and gate['mode']==MODE
         and digest(gate['original_provider_manifest_sha256']),'Same whole scientific ZIP/entry/native outcome')
    need(type(gate['used_volumes']) is int and 1<=gate['used_volumes']<=24
         and type(gate['empty_placeholders']) is int
         and gate['empty_placeholders']==24-gate['used_volumes']
         and type(gate['total_artifacts_and_logs_bytes']) is int
         and bundle.before[4]<=gate['total_artifacts_and_logs_bytes']<=100663296,'Outer volume/accounting record')
    proof=read_json(bundle,'identity_checks.json',262144)
    need(canonical(gate['complete_source_bank_entry_environment_identity_proof'])==
         canonical(proof['verified']),'Same complete source/bank/environment record as original outer gate')
    return dict(passed=True,original_gate_bytes=len(raw),original_gate_sha256=sha(raw),
        original_gate_source_sha256=GATE_SHA,archive_sha256=bundle.expected,
        original_provider_manifest_sha256=gate['original_provider_manifest_sha256'],
        schema_and_linked_original_records_checked=True,native30_originals_read_by_this_reader=False,
        original_gate_or_provider_process_reexecuted=False,
        real_exit_logs_after_attestation_and_two_durable_copies_require_separate_outer_review=True)
