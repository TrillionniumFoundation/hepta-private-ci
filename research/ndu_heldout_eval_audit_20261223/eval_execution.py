"""New fixed-eval identity/OS-record audit; no producer imports or OS replay."""
from audit_execution import bank_descriptor, environment, BANK_IDENTITY, BANK_MANIFEST, BANK_RESULT
from eval_common import *


def equal(a,b,message):
    need(canonical(a)==canonical(b),message)


def enumerations(details,sources,bank=None):
    expected={'source_names_seen','source_second_names_seen'}
    if bank is not None:expected|={'bank_names_seen','bank_second_names_seen'}
    need(type(details) is dict and set(details)==expected,'Complete recorded enumeration fields')
    for key in ('source_names_seen','source_second_names_seen'):
        names=details[key]
        need(type(names) is list and len(names)==35 and sorted(names)==sorted(sources),
             'Each source name recorded exactly once')
    if bank is not None:
        for key in ('bank_names_seen','bank_second_names_seen'):
            names=details[key]
            need(type(names) is list and len(names)==295 and sorted(names)==sorted(bank),
                 'Each original bank name recorded exactly once')


def resources(value,entry_sha):
    fields={'profile','contract_sha256','actual_rlimits','affinity','nice','cgroup_enforced',
        'aggregate_memory_or_CPU_quota_claimed','source_sha256','observed_free_storage_bytes',
        'storage_reservation_claimed','native_identity','before_input_attestation_verified',
        'after_input_attestation_check_pending'}
    need(type(value) is dict and set(value)==fields and value['profile']==PROFILE
         and value['contract_sha256']==CONTRACT_SHA and value['source_sha256']==entry_sha,
         'Exact recorded native resource contract')
    for key in ('cgroup_enforced','aggregate_memory_or_CPU_quota_claimed','storage_reservation_claimed'):
        need(value[key] is False,'No stronger resource guarantee: '+key)
    need(value['before_input_attestation_verified'] is True
         and value['after_input_attestation_check_pending'] is True,'Separate outer after-attestation still required')
    maxima=dict(CPU=[550,560],AS=[17179869184,17179869184],FSIZE=[4194304,4194304],
                NOFILE=[64,64],CORE=[0,0])
    need(set(value['actual_rlimits'])==set(maxima),'Exactly five resource-limit pairs')
    for key,cap in maxima.items():
        row=value['actual_rlimits'][key]
        need(type(row) is list and len(row)==2 and
             all(type(v) is int and 0<=v<=m for v,m in zip(row,cap)),'Bounded recorded limits')
    need(type(value['affinity']) is list and len(value['affinity'])==1
         and type(value['affinity'][0]) is int and value['affinity'][0]>=0
         and type(value['nice']) is int and 15<=value['nice']<=19
         and type(value['observed_free_storage_bytes']) is int
         and value['observed_free_storage_bytes']>=1073741824,'Recorded one-CPU/nice/free storage')
    ident=value['native_identity']
    need(type(ident) is dict and set(ident)=={'job_id','payload_sha256','endpoint','kernel_id','session_id'}
         and all(type(v) is str and 0<len(v)<=1024 for v in ident.values())
         and digest(ident['payload_sha256']),'Recorded native job identity, not an independent provider observation')


def verify(bundle,config,report,source_binding,bank):
    sources=read_json(bundle,'evidence/source_identities.json',65536)
    proof=read_json(bundle,'identity_checks.json',262144)
    fields={'schema','status','before_complete','after_complete','before','after','before_details',
        'after_details','admission_observations','before_sha256','after_sha256','verified'}
    need(type(proof) is dict and set(proof)==fields
         and proof['schema']=='fixed-pair-eval-private600-identity-proof-v1'
         and proof['status']=='passed' and proof['before_complete'] is True
         and proof['after_complete'] is True,'New complete successful identity-proof schema')
    before,after=proof['before'],proof['after']
    fields={'source_files','bank_files','entry_source','core_manifest_sha256','environment',
        'private_inputs','source_manifest_sha256','protocol_sha256','checkpoint_files'}
    need(set(before)==set(after)==fields,'All nine complete snapshot components')
    equal(before,after,'Every original snapshot word unchanged')
    need(proof['before_sha256']==proof['after_sha256']==sha(canonical(before)),
         'Complete canonical snapshot hashes')
    equal(before['source_files'],sources,'Snapshot sources match externally bound bytes')
    need(before['core_manifest_sha256']==CORE_SHA and before['source_manifest_sha256']==SOURCE_SHA
         and before['protocol_sha256']==PROTOCOL_SHA,'Original core and new execution source pins')
    need(before['entry_source']==identity(bundle.read('evidence/source/ENTRY.py',262144))
         and before['entry_source']['sha256']==source_binding['entry_sha256'],'Exact executed-entry record')
    originals=before['bank_files']
    need(type(originals) is dict and len(originals)==295
         and all(bank_descriptor(name,row) for name,row in originals.items())
         and sum(row['bytes'] for row in originals.values())==2766359
         and sha(canonical(originals))==BANK_IDENTITY
         and originals['BANK_MANIFEST.json']['sha256']==BANK_MANIFEST
         and originals['result.json']['sha256']==BANK_RESULT,'Complete original bank identity')
    equal(originals,bank._bank.expected,'Independently rehashed bank equals every snapshot original')
    expected_inputs={r['name']:{k:r[k] for k in ('bytes','sha256')} for r in config['private_input_files']}
    equal(before['private_inputs'],expected_inputs,'All six native input identities unchanged')
    cps={label+suffix:row for label in LABELS
         for suffix,row in (('.f32le',CHECKPOINTS[label]),('.layout.json',LAYOUTS[label]))}
    equal(before['checkpoint_files'],cps,'Both full checkpoints and layouts unchanged')
    for side in ('before','after'):enumerations(proof[side+'_details'],sources,originals)
    admission=proof['admission_observations']
    need(type(admission) is dict and set(admission)=={'files','details'},'Complete initial source-admission record')
    equal(admission['files'],sources,'Initial source byte map')
    enumerations(admission['details'],sources)
    saved=read_json(bundle,'identity_before.json',262144)
    equal(saved,dict(snapshot=before,details=proof['before_details'],sha256=proof['before_sha256']),
          'Separately retained pre-science snapshot')
    expected=dict(source_files=35,bank_files=295,bank_bytes=2766359,
        bank_identity_sha256=BANK_IDENTITY,before_sha256=proof['before_sha256'],
        after_sha256=proof['after_sha256'],entry_source_sha256=source_binding['entry_sha256'],
        complete_checkpoint_files=4,private_input_files=6)
    equal(proof['verified'],expected,'Original postcheck result recomputed from complete saved identities')
    imported=read_json(bundle,'environment.json',65536)
    need(set(imported)=={'qualified','scientific'},'Both environment records')
    equal(imported['qualified'],before['environment'],'Snapshot and actual import record agree')
    environment(imported['qualified'],config['environment'],True)
    environment(imported['scientific'],config['environment'],False)
    expected_admission=dict(files=295,original_bytes=2766359,bank_manifest_sha256=BANK_MANIFEST,
        original_result_sha256=BANK_RESULT,transport=BANK_INPUT,
        all_original_file_bytes_verified=True,semantic_target_or_vector_decodes=0)
    equal(read_json(bundle,'evidence/full_bank_hash_admission.json',65536),expected_admission,
          'Original hash-only full-bank extraction report')
    resources(report['resources'],source_binding['entry_sha256'])
    return dict(passed=True,schema='fixed-eval-independent-execution-record-audit-v1',
        source_files=35,bank_files=295,bank_bytes=2766359,private_input_files=6,complete_checkpoint_files=4,
        snapshot_sha256=proof['before_sha256'],bank_identity_sha256=BANK_IDENTITY,
        identity_proof_sha256=bundle.files['identity_checks.json']['sha256'],
        entire_saved_before_after_records_checked=True,
        actual_environment_or_resource_state_independently_replayed=False,
        neural_or_encoder_execution_replayed=False,
        complete_native_30_originals_after_attestation_and_real_exit_still_required=True)
