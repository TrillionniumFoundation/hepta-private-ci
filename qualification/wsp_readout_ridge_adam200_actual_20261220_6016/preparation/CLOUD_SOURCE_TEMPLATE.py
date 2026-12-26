"""Normal private Colab single child: one exact ridge solve and fixed same-objective Adam200."""
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import resource
import stat
import sys
import time
import traceback
import types
import zipfile

sys.dont_write_bytecode=True
KEY="wsp601614-postcutoff-river-readout-ridge-colab-20261220-v1"
CONFIG={"status":"SOURCE_ONLY_UNBOUND"}
FILE_CAP=4194304
PART_BYTES=3145728

def need(ok, message):
    if not ok:raise ValueError(message)
def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def relative(name):
    p=PurePosixPath(name)
    need(type(name) is str and name and not p.is_absolute() and str(p)==name
         and '..' not in p.parts and '\\' not in name and len(name.encode())<=512,"canonical relative name")
    return p
def read_whole(path,expected=None,cap=FILE_CAP):
    p=Path(path)
    need(p.is_absolute() and not p.is_symlink(),"ordinary absolute input")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        a=os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=cap,"bounded single-link regular file")
        raw=f.read(a.st_size+1);b=os.fstat(f.fileno())
    fields=('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns','st_mode')
    need(len(raw)==a.st_size and all(getattr(a,k)==getattr(b,k) for k in fields),"stable complete raw bytes")
    if expected is not None:need(pin(raw)=={k:expected[k] for k in ('bytes','sha256')},"exact frozen byte identity")
    return raw
def save(path,raw,cap=FILE_CAP):
    need(type(raw) is bytes and len(raw)<=cap,"bounded output")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as f:
        need(f.write(raw)==len(raw),"complete output write")
        f.flush();os.fsync(f.fileno())
    need(read_whole(path,cap=cap)==raw,"complete output readback")
    return pin(raw)
def unpack(raw,destination,expected):
    destination.mkdir(mode=0o700,exist_ok=False)
    need(0<len(expected)<=64,"bounded exact ZIP members")
    total=0
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        need(len(infos)==len(expected)==len({i.filename for i in infos})
             and set(expected)=={i.filename for i in infos} and not z.comment,"exact archive namespace")
        for item in infos:
            name=str(relative(item.filename))
            need(not item.is_dir() and item.compress_type==zipfile.ZIP_STORED and not item.flag_bits&1
                 and stat.S_IFMT(item.external_attr>>16) in (0,stat.S_IFREG),"regular stored source/input member")
            need(item.file_size==expected[name]['bytes']<=1048576,"bounded expanded member")
            body=z.read(item);need(pin(body)=={k:expected[name][k] for k in ('bytes','sha256')},"member whole identity")
            total+=len(body);need(total<=4194304,"bounded expanded archive")
            target=destination/name
            for parent in reversed(target.parents):
                if parent==destination or destination in parent.parents:
                    if not parent.exists():parent.mkdir(mode=0o700,exist_ok=False)
                    need(parent.is_dir() and not parent.is_symlink(),"ordinary extraction parent")
            save(target,body,1048576)
    return {"members":len(expected),"expanded_bytes":total,"whole_readback":True}
def module(name,path,expected):
    raw=read_whole(path,expected,1048576)
    m=types.ModuleType(name);m.__file__=str(path);m.__package__=''
    sys.modules[name]=m
    exec(compile(raw,str(path),'exec',dont_inherit=True),m.__dict__)
    return m
def process_gate(provider,source):
    expected={resource.RLIMIT_CPU:(45,46),resource.RLIMIT_AS:(1073741824,1073741824),
              resource.RLIMIT_FSIZE:(4194304,4194304),resource.RLIMIT_NOFILE:(64,64),resource.RLIMIT_CORE:(0,0)}
    actual={str(k):list(resource.getrlimit(k)) for k in expected}
    need(all(resource.getrlimit(k)==v for k,v in expected.items()),"normal fixed private profile before scientific imports")
    need(len(os.sched_getaffinity(0))==1 and os.getpriority(os.PRIO_PROCESS,0)>=15,"one CPU and normal nice")
    receipt=json.loads(read_whole(provider/'hepta-process-resources.json',cap=131072))
    input_receipt=json.loads(read_whole(provider/'hepta-input-attestation.json',cap=131072))
    official={'name':'private-cpu-process-60-v1','wall_seconds':60,'cpu_soft_seconds':45,'cpu_hard_seconds':46,
              'address_space_bytes':1073741824,'file_bytes':4194304,'nofile':64,'core_bytes':0,'nice':15,
              'affinity_count':1,'scope':'scientific-child-process','cgroup_enforced':False,
              'aggregate_memory_or_CPU_quota_claimed':False}
    need(receipt['schema']=='hepta-colab-private-process-resource-v1' and receipt['pid']==os.getpid()
         and receipt['profile']==official
         and receipt['code_sha256']==pin(read_whole(source,cap=2097152))['sha256']
         and receipt['source_imports_before_limits'] is False and receipt['cgroup_enforced'] is False,
         "official source/process receipt")
    need(input_receipt['all_file_bytes_verified_before_child'] is True
         and input_receipt['router_binding']['task_id']==KEY,
         "official normal private input identity")
    need(all(input_receipt.get(k)==v for k,v in receipt['identity'].items()),
         'same official resource and input job identity')
    return {"rlimits":actual,"affinity":sorted(os.sched_getaffinity(0)),
            "nice":os.getpriority(os.PRIO_PROCESS,0),"provider_resource_receipt":receipt,
            "provider_input_receipt_before":input_receipt,"new_subprocesses":0,
            "cgroup_or_aggregate_limit_claimed":False}

def error(stage,exc):
    return {"stage":stage,"type":type(exc).__name__,"message":str(exc)[:2000],
            "traceback":traceback.format_exc()[-10000:]}

def archive_original_prefix(work):
    entries=[]
    for name in ('CLAIM.json','CLOUD_BEFORE.json','CLOUD_ENTRY.json'):
        p=work/name
        if p.exists():entries.append((name,p))
    science=work/'scientific'
    if science.exists():
        need(science.is_dir() and not science.is_symlink(),"ordinary scientific original prefix")
        for p in sorted(science.iterdir()):
            need(p.is_file() and not p.is_symlink(),"flat original evidence only")
            entries.append(('scientific/'+p.name,p))
    need(len(entries)<=136 and len({n for n,p in entries})==len(entries),"bounded unique prefix namespace")
    contents,manifest,total=[],[],0
    for name,p in entries:
        raw=read_whole(p);total+=len(raw)
        need(total<=8650752,"8MiB scientific plus 256KiB outer originals")
        contents.append((name,raw));manifest.append({'path':name,**pin(raw)})
    manifest_raw=canonical({'key':KEY,'files':manifest,'total_original_bytes':total,
                             'partial_or_failed_prefixes_retained':True,
                             'success_not_inferred_from_files':True})
    need(len(manifest_raw)<=131072,"bounded archive manifest")
    memory=io.BytesIO()
    with zipfile.ZipFile(memory,'w',compression=zipfile.ZIP_STORED,allowZip64=False) as z:
        for name,raw in contents+[('RETAINED_OUTPUTS.json',manifest_raw)]:
            info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.create_system=3
            info.external_attr=(stat.S_IFREG|0o600)<<16;z.writestr(info,raw)
    archive=memory.getvalue();need(len(archive)<=3*PART_BYTES,"three fixed parts without compression assumption")
    parts=[]
    span=(len(archive)+2)//3
    for i in range(3):
        name='OUTPUT_PART_%02d.bin'%i;raw=archive[i*span:(i+1)*span]
        need(0<len(raw)<=PART_BYTES,'three nonempty bounded byte slices')
        parts.append({'name':name,'offset':i*span,**save(work/name,raw,PART_BYTES)})
    restored=b''.join(read_whole(work/p['name'],p,PART_BYTES) for p in parts)
    need(restored==archive,"complete archive original byte readback")
    with zipfile.ZipFile(io.BytesIO(restored)) as z:
        need(len(z.infolist())==len(contents)+1,"complete recovered archive namespace")
        for name,raw in contents:need(z.read(name)==raw,"all retained original members readback")
        need(z.read('RETAINED_OUTPUTS.json')==manifest_raw,"manifest readback")
    index={'schema':'ridge-three-part-stored-zip-v1','key':KEY,'parts':parts,'archive':pin(archive),
           'original_files':len(contents),'original_bytes':total,'manifest':pin(manifest_raw),
           'whole_originals_roundtrip_passed':True}
    save(work/'OUTPUT_PART_INDEX.json',canonical(index),131072)
    return index

def main():
    cpu0,wall0=time.process_time(),time.monotonic()
    work=private=prep=data=e=runtime=None
    process=archive=summary=None
    errors=[];network_denials=[];stage='frozen_configuration'
    attempted=returned=source_ending=runtime_ending=False
    counts={k:0 for k in ('full_forward_intents','full_forward_returns','full_forward_rows_returned',
        'exact_ridge_solve_intents','exact_ridge_solve_returns','exact_objective_intents','exact_objective_returns',
        'adam200_run_intents','adam200_run_returns','adam_update_intents','adam_updates_durably_committed',
        'analytic_gradient_returns','RN32_value_intents','RN32_values_returned','endpoint_serializations',
        'endpoint_whole_readbacks','scalar_storage_Fraction_constructor_calls','scalar_storage_actual_gcd_calls',
        'scalar_storage_actual_divmod_calls','independent_RN32_verifier_intents','independent_RN32_verifier_returns',
        'LP_calls','QP_calls','neural_backward_calls','body_optimizer_updates','Torch_imports','Actor_calls','DAG_DP_calls',
        'automatic_retries','new_child_processes','new_environment_installations')}
    def budget():
        need(time.process_time()-cpu0<=40.0 and time.monotonic()-wall0<=55.0,
             'cooperative whole source CPU40/wall55 cap')
    try:
        need(CONFIG.get('status')=='FROZEN_SOURCE_AND_SAVED_INPUTS' and CONFIG['key']==KEY,
             'source and data configuration must be frozen')
        need(pin(canonical({k:v for k,v in CONFIG.items() if k!='config_sha256'}))['sha256']==CONFIG['config_sha256'],
             'configuration full identity')
        provider=Path.cwd().resolve();source=Path(__file__).resolve()
        need(str(provider).startswith('/content/') and provider.is_dir(),'ordinary provider scientific workdir')
        work=provider/KEY;work.mkdir(mode=0o700,exist_ok=False)
        save(work/'CLAIM.json',canonical({'key':KEY,'pid':os.getpid(),'config_sha256':CONFIG['config_sha256'],
                                         'single_attempt':True,'automatic_retry':False}))
        stage='normal_process_and_private_input_gate'
        process=process_gate(provider,source)
        private=Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT']).resolve(strict=True)
        need(private.is_dir() and str(private)==process['provider_input_receipt_before']['input_root'],
             'same normal verified private root')
        source_raw=read_whole(private/'RIDGE_SOURCE.zip',CONFIG['source_bundle'])
        data_raw=read_whole(private/'RIDGE_DATA.zip',CONFIG['data_bundle'])
        prep,data=work/'preparation',work/'inputs'
        transport={'source':unpack(source_raw,prep,CONFIG['source_members']),
                   'data':unpack(data_raw,data,CONFIG['data_members'])}
        p_raw=read_whole(prep/'PROTOCOL_FROZEN.json',CONFIG['protocol'])
        protocol=json.loads(p_raw)
        need(protocol['objective_key']==KEY and protocol['execution_profile']['name']=='private-cpu-process-60-v1',
             'exact scientific protocol identity')
        source_paths={name:prep/item['name'] for name,item in protocol['sources'].items()}
        data_paths={role:data/item['name'] for role,item in protocol['data'].items()}
        raw={role:read_whole(data_paths[role],item) for role,item in protocol['data'].items()}
        task_paths=set(source_paths.values())|set(data_paths.values())|{
            prep/'PROTOCOL_FROZEN.json',source,private/'RIDGE_SOURCE.zip',private/'RIDGE_DATA.zip',
            provider/'hepta-process-resources.json',provider/'hepta-input-attestation.json'}
        save(work/'CLOUD_BEFORE.json',canonical({'key':KEY,'process':process,'transport':transport,
            'protocol':CONFIG['protocol'],'same_process_no_subchild':True,
            'runtime_image_is_observed_this_run_not_reused_ROG_claim':True}))
        stage='source_only_modules_and_new_runtime_observation'
        evidence=module('ridge_evidence',source_paths['ridge_evidence'],protocol['sources']['ridge_evidence'])
        e=evidence.Evidence(work/'scientific',counts)
        runtime_module=module('cloud_numeric_runtime',source_paths['cloud_numeric_runtime'],protocol['sources']['cloud_numeric_runtime'])
        network_denials=runtime_module.early_deny_network_and_process()
        runtime=runtime_module.Runtime(task_paths,work,counts)
        np=runtime.import_numeric()
        mods={name:module(name,source_paths[name],protocol['sources'][name]) for name in
              ('author_net','ridge_binding','exact_ridge','rational_f32','ridge_storage','ridge_adam','ridge_worker')}
        e.json('RUNTIME_BEFORE.json',runtime.freeze_runtime_origins())
        runtime.install_audit()
        budget();e.event('SCIENTIFIC_BRANCH_ENTER',new_analytic_Adam_budget=200,new_exact_ridge_budget=1)
        stage='unique_scientific_branch';attempted=True
        summary=mods['ridge_worker'].experiment(np,mods['author_net'],mods['ridge_binding'],
                    mods['exact_ridge'],mods['rational_f32'],mods['ridge_storage'],mods['ridge_adam'],
                    evidence,protocol,raw,e,counts,budget,runtime.observe)
        returned=True;e.event('SCIENTIFIC_BRANCH_RETURN',status=summary['status'])
        stage='whole_source_and_private_ending'
        for name,item in protocol['sources'].items():
            read_whole(source_paths[name],item);counts['ending_source_byte_checks']=counts.get('ending_source_byte_checks',0)+1
        for role,item in protocol['data'].items():
            read_whole(data_paths[role],item);counts['ending_input_byte_checks']=counts.get('ending_input_byte_checks',0)+1
        read_whole(prep/'PROTOCOL_FROZEN.json',CONFIG['protocol'])
        read_whole(private/'RIDGE_SOURCE.zip',CONFIG['source_bundle'])
        read_whole(private/'RIDGE_DATA.zip',CONFIG['data_bundle'])
        source_ending=True
        stage='runtime_whole_origins_ending'
        after=runtime.finish();e.json('RUNTIME_AFTER.json',after)
        runtime_ending=bool(after['ending_passed'])
        need(runtime_ending and not network_denials,'complete runtime origins and audit ending')
        budget();e.event('ENDING_GUARDS_PASSED')
    except BaseException as exc:
        errors.append(error(stage,exc))
    finally:
        if e is not None and not e.poison and not e.closed:
            try:
                e.json('RESULT.json',{'schema':'same-objective-fixed8-ridge-adam200-v1','objective_key':KEY,
                    'computational_branch_attempted':attempted,'computational_branch_returned':returned,
                    'source_input_ending_passed':source_ending,'runtime_ending_passed':runtime_ending,
                    'result':summary,'errors':errors,'counts':dict(counts),
                    'network_process_denials':network_denials,
                    'file_denials':runtime.denials if runtime is not None else [],
                    'fenv_snapshots':runtime.snapshots if runtime is not None else [],
                    'CPU_increment_before_evidence_close':time.process_time()-cpu0,
                    'process_CPU_snapshot_before_evidence_close':time.process_time(),
                    'wall_before_evidence_close':time.monotonic()-wall0,
                    'evidence_close_pending_at_this_snapshot':True,'old_ABC_qualification_unchanged':'FAILED_EXIT2',
                    'source_scope':'one exact ridge solve, up to200 analytic Adam updates, unique storage per endpoint; no body training'})
                e.finish()
            except BaseException as exc:
                errors.append(error('complete_original_evidence_close',exc))
        closed=bool(e is not None and e.closed and not e.poison)
        completed=bool(attempted and returned and source_ending and runtime_ending and closed and not errors)
        if work is not None:
            try:
                save(work/'CLOUD_ENTRY.json',canonical({'key':KEY,'scientific_completed':completed,
                    'attempted':attempted,'returned':returned,'source_input_ending_passed':source_ending,
                    'runtime_ending_passed':runtime_ending,'evidence_closed':closed,'errors':errors,
                    'scientific_status':summary.get('status') if summary else None,'counts':dict(counts),
                    'new_subprocesses':0,'source_CPU_before_archive':time.process_time()-cpu0,
                    'process_CPU_snapshot_before_archive':time.process_time(),'wall_before_archive':time.monotonic()-wall0}),262144)
                archive=archive_original_prefix(work)
            except BaseException as exc:
                errors.append(error('original_prefix_archive',exc))
        overall=bool(completed and archive and not errors)
        terminal={'schema':'normal-private-ridge-source-result-v1','key':KEY,'overall_passed':overall,
                  'scientific_completed':completed,'scientific_status':summary.get('status') if summary else None,
                  'archive':archive,'errors':errors,'counts_after_evidence_close':dict(counts),
                  'source_CPU_increment':time.process_time()-cpu0,'process_CPU_snapshot':time.process_time(),
                  'source_wall_seconds':time.monotonic()-wall0,'same_identity_reconciliation_only':True,
                  'hard_kill_can_prevent_finalization':True,'automatic_retry':False,'new_subprocesses':0,
                  'official_provider_terminal_and_attestations_still_required':True,
                  'candidate_quality_not_implied_by_execution_completion':True}
        if work is not None:
            try:save(work/'CLOUD_SOURCE_RESULT.json',canonical(terminal),262144)
            except BaseException as exc:
                errors.append(error('source_terminal_write',exc));overall=False
        print(json.dumps({'key':KEY,'overall_passed':overall,'scientific_completed':completed,
                          'scientific_status':summary.get('status') if summary else None,
                          'errors':errors},sort_keys=True),flush=True)
    return 0 if overall else 2

if __name__=='__main__':
    raise SystemExit(main())
