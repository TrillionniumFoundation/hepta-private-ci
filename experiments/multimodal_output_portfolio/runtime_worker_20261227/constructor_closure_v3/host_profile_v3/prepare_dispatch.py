"""Create exact host registration and invocation from accepted retained bytes.

No candidate/NumPy import or model execution. The caller owns the output and
checks actual publication/authorization before execute=True is allowed.
"""
from pathlib import Path
from identity_inheritance import admit as admit_identity_inheritance
import time
from host_wire import canonical,checked,descriptor,parse,write,request_body,invocation,host_registration


def prepare(source,output,plan,*,execute):
    source=Path(source);output=Path(output)
    prior={}
    for name,row in plan['prior_failure']['controls'].items():
        raw=checked(Path(row['path']),row['artifact'],65536)
        write(output/'prior_failed_operation'/(name+'.original.json'),raw);prior[name]=parse(raw)
    if (prior['outer']['passed'] is not False or prior['outer']['finalization_errors']
        or prior['science_process']['body_returned'] is not False
        or prior['science_process']['cpu_children_seconds']!=0
        or prior['science_result']['passed'] is not False or prior['science_result']['body'] is not None
        or len(prior['science_result']['errors'])!=1
        or prior['science_result']['errors'][0]['message']!='Operation not declared in this pure research profile'
        or prior['failed_counts']['calls'].get('worker:input_owner')!={'requested':1,'attempted':0,'returned':0,'failed':0,'refused_before_call':1}
        or prior['failed_counts']['calls'].get('worker:worker_owner')!={'requested':1,'attempted':1,'returned':0,'failed':1,'refused_before_call':0}
        or any(prior['failed_counts'][k]!=20 for k in ('actual_returned_calls','recorded_return_calls','durable_return_calls'))
        or prior['failed_counts']['pending_return_ids'] or prior['failed_counts']['logging_errors']
        or prior['runtime_receipt']['status']!='Failed'
        or prior['runtime_receipt']['recovery']!='ReconcileSameOperation'
        or prior['runtime_receipt']['retryable'] is not False
        or prior['runtime_receipt']['operation_id']!=plan['stable_ids']['operation_id']
        or prior['runtime_receipt']['generation']+1!=plan['stable_ids']['generation']):
        raise ValueError('Exact retained pre-model failed operation and explicit next generation')
    meta_raw=checked(Path(plan['metadata']['path']),plan['metadata']['artifact'],1<<20)
    write(output/'INPUT_METADATA.original.json',meta_raw);meta=parse(meta_raw)
    recovery=plan['input_recovery'];actual=checked(Path(recovery['result']['path']),recovery['result']['artifact'],65536)
    write(output/'INPUT_RECOVERY_RESULT.original.json',actual);result=parse(actual)
    if (result['passed'] is not True or result['input_metadata']!=plan['metadata']['artifact']
        or result['parameter_words']!=829263 or result['new_encoder_model_native_codec_FD_VJP_calls']!=0
        or result['private_targets_opened']!=0):raise ValueError('Accepted exact original recovery')
    build_raw=checked(Path(plan['dispatcher_build']['result']['path']),plan['dispatcher_build']['result']['artifact'],65536)
    write(output/'DISPATCHER_BUILD_RESULT.original.json',build_raw);build=parse(build_raw)
    if (build['passed'] is not True or build['error'] is not None or build['finalization_errors']
        or build['result']['scientific_calls']!=0 or build['result']['stub_types'] is not False
        or {k:build['result']['compiled_dispatcher']['retained'][k] for k in ('bytes','sha256')}!=plan['dispatcher']['artifact']):
        raise ValueError('Real compiled dispatcher artifact')
    worker=Path(plan['worker_source_root']);mf_raw=checked(worker/'SOURCE_MANIFEST.json',plan['worker_manifest'],1<<20)
    write(output/'WORKER_SOURCE_MANIFEST.original.json',mf_raw);mf=parse(mf_raw)
    if len(mf['members'])!=225:raise ValueError('Complete published V6 worker closure')
    before={r['path']:descriptor(checked(worker/r['path'],r,1<<20)) for r in mf['members']}
    write(output/'WORKER_SOURCE_BEFORE.json',canonical(before))
    admit_identity_inheritance(source,output,plan,mf)
    profile=parse(checked(source/'HOST_PROFILE.template.json',plan['host_profile_template'],65536))
    if profile['execution_authorized'] is not False or profile['scientific_entry_admitted'] is not False:
        raise ValueError('Immutable host template has no execution authority')
    if profile['expected']['owner_identity']!=meta['owner_identity'] or profile['input_bindings']!=meta['input_bindings']:
        raise ValueError('Exact retained owner and inputs')
    # Actual data comparisons are not replaced by an accepted scalar flag.
    for name,row in profile['accepted_evidence'].items():
        raw=checked(Path(row['path']),row['artifact'],16<<20)
        write(output/'accepted_evidence'/(name+'.original.json'),raw)
    storage=parse(checked(Path(profile['accepted_evidence']['group_storage_qualification']['path']),
        profile['accepted_evidence']['group_storage_qualification']['artifact'],16<<20))
    if not (storage['passed'] is True and storage['prior_storage']['passed'] is True
        and storage['prior_storage']['revalidation']['case_reports_verified']==10
        and storage['prior_storage']['normal_log_consistency']['passed'] is True):
        raise ValueError('Original transitive pure10 actual-success chain')
    profile['execution_authorized']=execute;profile['scientific_entry_admitted']=execute
    profile_ref=write(output/'HOST_PROFILE.actual.json',canonical(profile))
    cas=output/'cas';cas.mkdir(mode=0o700)
    for digest,ref in meta['cas_files'].items():
        if digest!=ref['sha256']:raise ValueError('Canonical original CAS key')
        raw=checked(Path(plan['source_cas'])/(digest+'.blob'),ref,64<<20)
        write(cas/(digest+'.blob'),raw)
    ids=dict(plan['stable_ids']);ids['deadline_ms']=time.time_ns()//1_000_000+780000
    if not execute:
        ids['operation_id']+='-admit';ids['idempotency_key']+='-admit'
    body=request_body(meta,profile['expected'],plan['resources'])
    wire=invocation(body,ids);wire_ref=descriptor(wire)
    write(output/'REQUEST_BODY.original.bin',body);write(output/'INVOCATION.actual.bin',wire)
    write(cas/(wire_ref['sha256']+'.blob'),wire)
    runs=output/'runs';runs.mkdir(mode=0o700)
    reg={k:ids[k] for k in ('tool_id','host_scope','payload_kind')}
    reg.update({k:profile['expected'][k] for k in ('source_manifest','environment_manifest','numerical_profile','prior_qualification')})
    reg.update(retained_leaf_origin=meta['retained_leaf_origin'],python=plan['python'],entry=plan['entry'],
        profile={'path':str(output/'HOST_PROFILE.actual.json'),'artifact':profile_ref},cas_root=str(cas),owned_runs=str(runs))
    reg_raw=host_registration(reg);reg_ref=write(output/'HOST_REGISTRATION.actual.bin',reg_raw)
    write(output/'NATIVE_INVOCATION_INPUTS.json',canonical({'ids':ids,'body':descriptor(body),'invocation':wire_ref,
        'registration':reg_ref,'registered_profile':profile_ref,'new_scientific_calls':0,
        'scope':'Host serialization only; numeric run is separate','source_after_required':True}))
    binary=checked(Path(plan['dispatcher']['path']),plan['dispatcher']['artifact'],16<<20)
    write(output/'dispatcher.original',binary);(output/'dispatcher.original').chmod(0o700)
    argv=[str(output/'dispatcher.original'),'--execute' if execute else '--validate-only',
        '--registration',str(output/'HOST_REGISTRATION.actual.bin'),reg_ref['sha256'],
        '--invocation',str(output/'INVOCATION.actual.bin'),wire_ref['sha256'],
        '--output',str(output/'dispatch')]
    return {'argv':argv,'worker_before':before,'worker_manifest':mf,'expected_invocation':wire_ref,
        'expected_body':descriptor(body),'stable_ids':ids,'execution_authorized':execute}
