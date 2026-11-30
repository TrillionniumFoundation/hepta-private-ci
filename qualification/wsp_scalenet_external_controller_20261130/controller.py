"""DRAFT until actual Runtime244 whole-input and fixed GPU smokes are frozen.

One authorized private controller, one already owned/bound GPU lease, four
distinct fixed job keys. No allocation, account switching, job rerun, optimizer
or model call occurs in this program itself. Official jobs execute the study.
"""
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time
import types

RUNNER = '5a82428f819785b007b83216b56f4f65ff24cd75d28d66a1fdf94e05122a3a9c'
ADAPTER = '00a3d16a82e45a1045714d1a595a22f7b6ce78027d9022e810e0028d2f2d10c7'
ORDER = ('A/full','A/noprice','B/full','B/noprice')


def parse(raw):
    def unique(items):
        result={}
        for key,value in items:
            if key in result: raise ValueError('duplicate original plan/protocol key')
            result[key]=value
        return result
    value=json.loads(raw,object_pairs_hook=unique)
    json.dumps(value,allow_nan=False)
    return value


def checked(path, expected):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as f:
        before = os.fstat(f.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size > 2 << 20:
            raise ValueError('bounded original controller source/plan')
        raw = f.read((2 << 20) + 1)
        after = os.fstat(f.fileno())
    if ((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)
            != (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)
            or dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()) != expected):
        raise ValueError('exact whole controller source/plan commitment')
    return raw


def load_verified(name, path, raw):
    if name in sys.modules:
        raise ValueError('no foreign or preloaded controller helper: '+name)
    module = types.ModuleType(name)
    module.__file__, module.__package__ = str(path), ''
    sys.modules[name] = module
    exec(compile(raw, str(path), 'exec'), module.__dict__)
    return module


def admit_sources(plan, protocol_raw):
    protocol = parse(protocol_raw)
    if (plan.get('schema') != 'hepta-scalenet-private-controller-plan-v1' or plan.get('status') != 'FROZEN'
            or protocol.get('status') != 'FROZEN'
            or protocol.get('all_source_and_control_readback_complete') is not True
            or not isinstance(protocol.get('science_profile'), dict)
            or not isinstance(protocol.get('external_runtime_qualification'), dict)):
        raise ValueError('DRAFT: no actual provider/controller/GPU authority')
    q = protocol['external_runtime_qualification']
    if (q.get('actual_smokes_completed') is not True or q.get('owner_runtime_contract') != plan['runtime']
            or plan['runtime']['runner_source_sha256'] != RUNNER
            or plan['runtime']['adapter_source_sha256'] != ADAPTER
            or plan['runtime']['supervisor_source_sha256'] != q['owned_supervisor_source_sha256']):
        raise ValueError('exact actually qualified Runtime244 and worker source required')
    for name in ('whole_input_smoke_sha256','gpu_environment_smoke_sha256','runtime_source_manifest_sha256'):
        s=q.get(name)
        if type(s) is not str or len(s)!=64 or any(c not in '0123456789abcdef' for c in s):
            raise ValueError('original smoke/source commitments required')
    base = Path(__file__).resolve().parent
    if set(plan['controller_sources']) != {'controller.py','controller_io.py','job_code.py','phase_receipts.py'}:
        raise ValueError('complete controller source closure')
    own = {n:checked(base/n,p) for n,p in plan['controller_sources'].items()}
    science_root = Path(plan['science_root'])
    for n in protocol['source_files']:
        relative_source=Path(n)
        if relative_source.is_absolute() or '..' in relative_source.parts or str(relative_source)!=n:
            raise ValueError('bounded original scientific source name')
    scientific = {n:checked(science_root/n,p) for n,p in protocol['source_files'].items()}
    C = load_verified('controller_io', base/'controller_io.py', own['controller_io.py'])
    installed = plan['account']['installed_sources']
    required = {'hepta_colab.py': ADAPTER, 'remote_runner.py': RUNNER,
        'whole_inputs.py': '4b816eb52cabe2d8492ec4f474b20192f011c61f8c35b5cbee81228c431d3d63',
        'account_launcher.py': '55a3cc7a5dced8da73b6047b360d0aafe45b3eb4add5784b2191eb54fc6478ce'}
    if (C.pin(C.canonical(installed))['sha256'] != q['runtime_source_manifest_sha256']
            or any(sum(Path(x['path']).name == name and x['pin']['sha256'] == digest
                       for x in installed) != 1 for name,digest in required.items())):
        raise ValueError('original complete installed Runtime244 source-manifest commitment')
    if (C.pin(protocol_raw)['sha256'] != plan['science']['protocol_sha256']
            or C.pin(C.canonical(protocol['source_files']))['sha256'] != plan['science']['source_closure_sha256']
            or C.pin(C.canonical(protocol['science_profile']))['sha256'] != plan['science']['science_profile_sha256']
            or protocol['source_files']['gpu_supervisor.py']['sha256'] != plan['runtime']['supervisor_source_sha256']):
        raise ValueError('same complete current scientific/source/numeric contract')
    keys = plan['job_keys']
    if set(keys) != set(ORDER) or len(set(keys.values())) != 4 or any(not isinstance(k,str) or not k or len(k.encode())>128 for k in keys.values()):
        raise ValueError('four distinct prespecified original job keys')
    H = {n:load_verified(n,science_root/(n+'.py'),scientific[n+'.py'])
         for n in ('parent_admission','gpu_supervisor','owned_io','selection')}
    P = load_verified('phase_receipts',base/'phase_receipts.py',own['phase_receipts.py'])
    J = load_verified('job_code',base/'job_code.py',own['job_code.py'])
    return protocol,C,H,P,J


def lease(account, plan, C, output):
    originals = {k:C.read(v['path'],v['pin'],65536) for k,v in plan['lease_originals'].items()}
    documents = {k:C.strict_json(raw) for k,raw in originals.items()}
    if set(documents) != {'create','bind'}:
        raise ValueError('both original task-owned allocation/bind observations')
    for name,raw in originals.items(): C.save_bytes(output/('LEASE_'+name+'.original.json'),raw)
    observed = account.call('LEASE_RECONCILE',['manage','reconcile','--key',account.config['provision_key']],
                            scoped=False,timeout=180)['value']
    expected = plan['lease_identity']
    for name,value in [*documents.items(),('current',observed)]:
        if (value.get('key') != account.config['provision_key'] or value.get('owned_runtime') is not True
                or value.get('runtime_submit_attempts') != 1
                or value.get('endpoint') != expected['endpoint']
                or value.get('actual_spec') != expected['actual_spec']
                or value.get('error_code')
                or hashlib.sha256(value['account_email'].casefold().encode()).hexdigest() != expected['account_email_sha256']):
            raise ValueError('original same-account owned GPU lease: '+name)
        if name != 'create' and (value.get('phase') != 'bound' or value.get('owned_kernel') is not True
                or value.get('kernel_submit_attempts') != 1 or value.get('kernel_id') != expected['kernel_id']
                or value.get('client_session_id') != expected['session_id']
                or value.get('profile_hash') != plan['runtime']['profile_sha256']
                or value.get('bound_resource_contract_sha256') != expected['resource_contract_sha256']):
            raise ValueError('same original bound kernel/profile/resource contract')
    return observed


def execute_job(account, job, phase_root, plan, C, H, P, lifecycle):
    label = job['expected']['phase']+'_'+job['expected']['arm']
    original = account.call(label+'_INSPECT_KEY',['run','inspect-key','--key',job['submission_key']],
                            scoped=True,timeout=180)
    if original['value'].get('found') is not False or original['value'].get('absence_verified') is not True:
        raise ValueError('original submission key must be independently absent; never rerun an existing job')
    artifacts = sorted(job['artifacts']+['INPUT_RECEIPT.json'])
    payload = dict(profile_hash=plan['runtime']['profile_sha256'], code=job['code'],artifacts=artifacts,
        wall_seconds=3600,runner_sha256=RUNNER,adapter_schema=2,inputs=job['inputs'])
    expected_payload = C.pin(P.official_canonical(payload))['sha256']
    args = ['run','submit','--key',job['submission_key'],'--code-file',job['code_path'],
            '--input-manifest',job['input_manifest_path'],'--wall-seconds','3600']
    for name in job['artifacts']:
        args += ['--artifact',name]
    lifecycle['release_safe']=False  # A queued or unacknowledged submission is unresolved.
    submitted = account.call(label+'_SUBMIT',args,scoped=True,timeout=180)
    value = submitted['value']
    if (value.get('state')!='queued' or type(value.get('submit_attempts')) is not int or value['submit_attempts']!=0
            or value.get('payload_sha256')!=expected_payload or value.get('code_sha256')!=job['code_pin']['sha256']
            or value.get('inputs')!=job['inputs']
            or any(value.get(k)!=plan['lease_identity'][k] for k in ('endpoint','kernel_id','session_id'))):
        raise ValueError('original queued job/code/input/profile identity differs')
    identity = P.identity(value)
    # One dispatch. A transport exception stops this controller and forbids B;
    # subsequent recovery may only reconcile this same original identity.
    ran = account.call(label+'_RUN',['run','run','--job-id',identity['job_id']],scoped=True,timeout=3780)
    current = account.call(label+'_STATUS',['run','status','--job-id',identity['job_id']],scoped=True,timeout=180)
    status, cloud = current['value'], current['value'].get('cloud_receipt') or {}
    if (any(status.get(k)!=v or cloud.get(k)!=v for k,v in identity.items())
            or status.get('cloud_observation')!='fresh' or status.get('refresh_error')
            or status.get('state') not in ('succeeded','failed','cancelled','timed_out')
            or cloud.get('cloud_execution_stopped') is not True or cloud.get('cloud_process_group_alive') is not False):
        raise ValueError('unresolved original formal job; no next phase or release')
    C.save(phase_root/'TERMINAL_OBSERVATION.json',dict(identity=identity,cloud_stopped=True,
        original_status_pin=C.pin(current['raw']),original_run_pin=C.pin(ran['raw'])))
    files_root = C.new_dir(phase_root/'fetched')
    C.new_dir(files_root/'science'); C.new_dir(files_root/'owner')
    entries, paths, pins, fetches = status['artifacts'], {}, {}, {}
    if not set(entries)<=set(P.ALL) or sum(x['size'] for x in entries.values())>128<<20:
        raise ValueError('bounded original declared artifacts and two logs only')
    for i,name in enumerate(P.ALL):
        if name not in entries:
            continue  # Preserve every available failure artifact, never fabricate missing output.
        expected = dict(bytes=entries[name]['size'],sha256=entries[name]['sha256'])
        destination = files_root/name
        response = account.call(label+'_FETCH_'+str(i),['run','fetch','--job-id',identity['job_id'],
            '--artifact',name,'--destination',str(destination)],scoped=True,timeout=300)
        raw = C.read(destination,expected,128<<20)
        f=response['value']
        if (f.get('job_id')!=identity['job_id'] or f.get('artifact')!=name or f.get('verified') is not True
                or f.get('path')!=str(destination) or f.get('size')!=len(raw)
                or f.get('sha256')!=expected['sha256']):
            raise ValueError('actual complete official fetch and independently reread file differ')
        paths[name],pins[name],fetches[name]=str(destination),C.pin(raw),C.document(response['raw'])
    C.save(phase_root/'FETCH_COMPLETE.json',dict(claimed_entries=list(entries),file_pins=pins,
        all_claimed_files_fetched=set(paths)==set(entries),all_nine_required_files_fetched=set(paths)==set(P.ALL)))
    lifecycle['release_safe']=set(paths)==set(entries)  # Known stopped; every published failure byte retained.
    P.successful_status(status,dict(identity,code_sha256=job['code_pin']['sha256']))
    if set(paths)!=set(P.ALL):
        raise ValueError('complete nine-file admission required')
    manifest_raw=P.manifest_bytes(status)
    C.save_bytes(phase_root/'ARTIFACT_MANIFEST.reconstructed.json',manifest_raw)
    launch_raw=C.read(paths['owner/OWNED_LAUNCH.json'],pins['owner/OWNED_LAUNCH.json'],65536)
    owner_raw=C.read(paths['owner/OWNED_FINAL.json'],pins['owner/OWNED_FINAL.json'],65536)
    input_raw=C.read(paths['INPUT_RECEIPT.json'],pins['INPUT_RECEIPT.json'],65536)
    inp=C.strict_json(input_raw)
    if (inp.get('schema')!='hepta-whole-inputs-v1' or inp.get('complete') is not True
            or inp.get('phase')!='before_user_child' or inp.get('user_code_started') is not False
            or inp.get('files')!=job['inputs'] or inp.get('inputs_sha256')!=C.pin(P.official_canonical(job['inputs']))['sha256']
            or any(inp.get(k)!=v for k,v in identity.items())):
        raise ValueError('original whole inputs were not qualified before the scientific child')
    owner=P.verify_owner(launch_raw,owner_raw,job['expected'],H)
    collected=dict(paths=paths,file_pins=pins)
    scientific=P.phase_content(collected,job['expected'],H)
    row=dict(job_identity=identity,code_sha256=job['code_pin']['sha256'],
        owner_request_sha256=job['expected']['owner_request_sha256'],status=C.document(current['raw']),
        artifact_manifest=C.document(manifest_raw),owner_launch=C.document(launch_raw),
        owner_final=C.document(owner_raw),input_receipt=C.document(input_raw),
        fetched_file_pins=pins,fetches=fetches,
        manifest_provenance='Exact Runtime244 canonical reconstruction; original cloud size/SHA equality required, no additional provider read claimed')
    if job['expected']['phase']=='A':
        row['content']=scientific['content']
    C.save(phase_root/'QUALIFIED_PHASE.json',dict(identity=identity,phase=job['expected']['phase'],
        arm=job['expected']['arm'],source_code_pin=job['code_pin'],file_pins=pins,
        scientific_cpu_seconds=owner['scientific_cpu_seconds'],scientific_wall_seconds=owner['scientific_wall_seconds'],
        official_command_costs_retained_separately=True,provider_signature_claimed=False))
    return dict(science=scientific,collected=collected,admission_row=row,owner=owner,identity=identity)


def execute(plan_path,plan_pin,output):
    started=time.monotonic()
    raw=checked(plan_path,plan_pin)
    plan=parse(raw)
    protocol_raw=checked(plan['protocol']['path'],plan['protocol']['pin'])
    protocol,C,H,P,J=admit_sources(plan,protocol_raw)
    output=C.new_dir(Path(output).absolute())
    C.save_bytes(output/'PLAN.original.json',raw)
    account=C.Account(plan['account'],output/'commands')
    phases,parents,error,release,release_error={}, {}, None, None, None
    lifecycle=dict(lease_confirmed=False,release_safe=False)
    try:
        lease(account,plan,C,output)
        lifecycle.update(lease_confirmed=True,release_safe=True)
        bundle=J.source_bundle(plan['science_root'],protocol_raw,output/'SCIENCE_SOURCE.zip')
        admission=None
        for label in ORDER:
            phase,arm=label.split('/')
            if phase=='B' and admission is None:
                admission=P.make_admission(parents,plan['science'],plan['runtime'],H)
                C.save_bytes(output/'PARENT_ADMISSION.json',admission['raw'])
                C.save(output/'PARENT_ADMISSION_BINDING.json',admission['binding'])
                C.save(output/'ALL_DEV_GLOBAL_SEAL.json',admission['barrier'])
            folder=C.new_dir(output/label.replace('/','_'))
            job=J.assemble(phase,arm,plan,protocol,bundle,folder/'submitted',parents,admission)
            result=execute_job(account,job,folder,plan,C,H,P,lifecycle)
            phases[label]=dict(status='QUALIFIED',identity=result['identity'],
                file_pins=result['collected']['file_pins'],owner_cpu_seconds=result['owner']['scientific_cpu_seconds'],
                owner_wall_seconds=result['owner']['scientific_wall_seconds'])
            if phase=='A': parents[arm]=result
    except BaseException as exc:
        error=dict(type=type(exc).__name__,message=str(exc)[:320])
        # Never infer cleanup/release from an exception or an inner PACKS file.
        # The sole owner reconciles original keys; this program does not restart.
    if lifecycle['lease_confirmed'] and lifecycle['release_safe']:
        try:
            release=account.call('LEASE_RELEASE',['manage','release','--key',plan['account']['provision_key']],
                                 scoped=False,timeout=180)
            v=release['value']
            if (v.get('phase')!='released' or v.get('key')!=plan['account']['provision_key']
                    or v.get('endpoint')!=plan['lease_identity']['endpoint']
                    or v.get('owned_runtime') is not True or v.get('release_submit_attempts')!=1):
                raise ValueError('original owned allocation release remains unconfirmed')
        except BaseException as exc:
            release_error=dict(type=type(exc).__name__,message=str(exc)[:320])
    result=dict(schema='hepta-scalenet-private-controller-result-v1',
        status='COMPLETE' if error is None and release_error is None and release is not None else 'STOPPED',
        error=error,release_error=release_error,phases=phases,
        unqualified_or_not_run_phases=[x for x in ORDER if x not in phases],
        all_dev_before_any_held_enforced=True,release_verified=release_error is None and release is not None,
        lifecycle=lifecycle,release_refused_while_unresolved=not lifecycle['release_safe'],
        controller_self_cpu_prefix=time.process_time(),controller_wall_prefix=time.monotonic()-started,
        official_cli_costs=account.calls,remote_scientific_costs_are_separate=True,
        authority_scope='Original calls by the already authorized host controller; no standalone JSON/provider signature',
        automatic_retry=False,fresh_confirmation=False,production_adoption=False)
    record=C.save(output/'CONTROLLER_RESULT.json',result)
    print(json.dumps(dict(status=result['status'],result_pin=record),sort_keys=True))
    return 0 if result['status']=='COMPLETE' else 1


def main(argv):
    """Even pre-source/setup rejection has an original local cost/exit prefix."""
    started=time.monotonic()
    try:
        if len(argv)!=4:
            raise ValueError('controller.py PLAN BYTES SHA256 OWNED_OUTPUT')
        return execute(argv[0],dict(bytes=int(argv[1]),sha256=argv[2]),argv[3])
    except BaseException as exc:
        usage=resource.getrusage(resource.RUSAGE_CHILDREN)
        print(json.dumps(dict(schema='hepta-scalenet-controller-failure-prefix-v1',
            status='STOPPED',error_type=type(exc).__name__,
            controller_self_cpu_prefix=time.process_time(),controller_wall_prefix=time.monotonic()-started,
            waited_cli_cpu_prefix=usage.ru_utime+usage.ru_stime,
            remote_state='Consult original operation records; local failure never proves zero remote work or cleanup',
            remote_cost_complete=False,automatic_retry=False),sort_keys=True),file=sys.stderr)
        return 1


if __name__=='__main__':
    os.umask(0o077)
    raise SystemExit(main(sys.argv[1:]))
