"""Configured-host owner for one source-bound saved-array analysis."""
from pathlib import Path
import os,sys
sys.path.insert(0,str(Path(__file__).resolve(strict=True).parent))
import json,resource,signal,subprocess,time
import reduction_common as common

ARTIFACTS=tuple('EVIDENCE_PART_%02d.bin'%i for i in range(28))+(
    'EVIDENCE_INDEX.json','RESULT.json','host-input-attestation.json','host-process-resources.json')

def child_limits():
    for name in ('CPU','AS','FSIZE','NOFILE','CORE'):
        resource.setrlimit(getattr(resource,'RLIMIT_'+name),tuple(common.PROFILE[name]))
    allowed=os.sched_getaffinity(0);common.need(bool(allowed),'one allowed CPU')
    os.sched_setaffinity(0,{min(allowed)})
    if os.nice(0)<15:os.nice(15-os.nice(0))
    signal.alarm(60)

def main():
    common.need(len(sys.argv)==3,'manifest path and SHA')
    manifest_path=Path(sys.argv[1]);manifest_sha=sys.argv[2]
    resource.setrlimit(resource.RLIMIT_CPU,(5,46))
    resource.setrlimit(resource.RLIMIT_AS,(268435456,1073741824))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    start_wall=time.monotonic();start_cpu=time.process_time()
    manifest,manifest_raw=common.manifest(manifest_path,manifest_sha)
    common.need(Path(__file__).resolve(strict=True)==Path(manifest['source_root'])/'reduction_owner.py',
                'same owner source')
    common.need(manifest['artifact_names']==list(ARTIFACTS) and
                manifest['artifact_aggregate_bytes']==33554432,'fixed 32 artifact self cap')
    source_before=common.check_sources(manifest);before_inputs=common.check_inputs(manifest)
    work=Path(manifest['execution_root']);common.need(work.parent.resolve(strict=True)==work.parent,'owner directory')
    work.mkdir(mode=0o700,exist_ok=False);output=work/'artifacts';output.mkdir(mode=0o700)
    parent=common.identity()
    common.write_new(work/'INTENT.json',common.canonical({'schema':'after-only-row-owner-intent-v97',
        'execution_id':manifest['execution_id'],'manifest':common.pin(manifest_raw),'parent':parent,
        'input_before':before_inputs,'sources':source_before,'new_solver_calls':0,'new_model_calls':0,
        'new_worlds':0,'previous_scientific_key_replayed':False,'normal_configured_host_entry':True}))
    common.write_new(output/'host-input-attestation.json',common.canonical({
        'schema':'after-only-row-input-attestation-v97','execution_id':manifest['execution_id'],
        'manifest':common.pin(manifest_raw),'files':before_inputs,'all_file_bytes_verified':True,
        'before_child':True,'origin':'configured-host owner; not a cloud provider receipt'}))
    command=[manifest['interpreter']['path'],'-I','-S','-B',
        str(Path(manifest['source_root'])/'reduction_entry.py'),str(manifest_path),manifest_sha]
    out_fd=os.open(work/'child.stdout',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    err_fd=os.open(work/'child.stderr',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    child=None;observed=None;timed_out=False;interrupted=False;error=None;returncode=None
    child_start=None;child_end=None;child_usage=None;usage_before=resource.getrusage(resource.RUSAGE_CHILDREN)
    def stop_group():
        if child is not None and child.poll() is None:
            try:os.killpg(child.pid,signal.SIGKILL)
            except ProcessLookupError:pass
    def interrupt(signum,frame):
        nonlocal interrupted
        interrupted=True;stop_group();raise InterruptedError('parent interrupted')
    for signum in (signal.SIGTERM,signal.SIGINT,signal.SIGXCPU,signal.SIGALRM):signal.signal(signum,interrupt)
    signal.alarm(70)
    try:
        child_start=time.monotonic()
        env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','LC_ALL':'C.UTF-8',
             'HEPTA_AFTER_ONLY_CHILD_START':repr(child_start)}
        child=subprocess.Popen(command,cwd=str(work),env=env,stdin=subprocess.DEVNULL,
            stdout=out_fd,stderr=err_fd,start_new_session=True,preexec_fn=child_limits)
        resource.setrlimit(resource.RLIMIT_CPU,(5,6))
        resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
        try:observed=common.identity(child.pid)
        except (OSError,ValueError,IndexError):observed=None
        common.write_new(work/'CHILD_START.json',common.canonical({'pid':child.pid,
            'observed_proc_identity':observed,'command':command,'actual_environment':env,
            'preexec_limits_before_python_imports':True,'owner_monotonic_start':child_start,
            'wall_limit_seconds':60,'source_pins_verified_before_launch':True}))
        try:returncode=child.wait(timeout=max(0.001,60-(time.monotonic()-child_start)))
        except subprocess.TimeoutExpired:
            timed_out=True;stop_group();returncode=child.wait(timeout=2)
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc)[:800]};stop_group()
        if child is not None:
            try:returncode=child.wait(timeout=2)
            except subprocess.TimeoutExpired:pass
    finally:
        child_end=time.monotonic();os.close(out_fd);os.close(err_fd)
        usage=resource.getrusage(resource.RUSAGE_CHILDREN)
        child_usage={'user_cpu_seconds':usage.ru_utime-usage_before.ru_utime,
            'system_cpu_seconds':usage.ru_stime-usage_before.ru_stime,'peak_rss_kib':usage.ru_maxrss,
            'one_owned_child_only':True}
        child_usage['cpu_seconds']=child_usage['user_cpu_seconds']+child_usage['system_cpu_seconds']
    after_inputs=None;source_after=None;result=None;resources=None;index=None;collection_error=None
    present=[];total=0
    try:
        after_inputs=common.check_inputs(manifest);source_after=common.check_sources(manifest)
        for name in ARTIFACTS:
            file=output/name
            if not file.exists():continue
            raw=common.read(file,4194304);item={'name':name,**common.pin(raw)}
            total+=len(raw);common.need(total<=33554432,'self-imposed artifact aggregate cap')
            present.append(item)
            if name=='RESULT.json':result=json.loads(raw)
            elif name=='host-process-resources.json':resources=json.loads(raw)
            elif name=='EVIDENCE_INDEX.json':index=json.loads(raw)
        if index is not None:
            by_name={x['name']:{k:x[k] for k in ('bytes','sha256')} for x in present}
            common.need(index['all_part_prefix_bytes_read_back'] and not index['poisoned'],'unpoisoned full parts')
            common.need(len(index['parts'])==28 and all(
                {k:part[k] for k in ('bytes','sha256')}==by_name.get(part['name']) for part in index['parts']),
                'independent owner part-byte pins')
            if result is not None:common.need({k:result['index'][k] for k in ('bytes','sha256')}==
                by_name['EVIDENCE_INDEX.json'],'result binds actual index')
    except BaseException as exc:collection_error={'type':type(exc).__name__,'message':str(exc)[:800]}
    child_pid=None if child is None else child.pid
    identity_bound=bool(result and resources and result.get('process')==resources.get('process')
        and result['process']['pid']==child_pid and (observed is None or result['process']==observed))
    whole_wall=None if child_start is None else child_end-child_start
    cost_pass=bool(child_pid is not None and child_usage['cpu_seconds']<=45 and
        whole_wall is not None and whole_wall<=60 and child_usage['peak_rss_kib']<=1048576)
    completed=bool(not timed_out and not interrupted and error is None and returncode==0 and result
        and result.get('completed') and result.get('solver_calls')==0 and result.get('model_calls')==0
        and identity_bound and cost_pass and before_inputs==after_inputs and source_before==source_after
        and collection_error is None and len(present)==32)
    final={'schema':'after-only-row-owner-completion-v97','execution_id':manifest['execution_id'],
        'manifest':common.pin(manifest_raw),'parent':parent,'child_pid':child_pid,
        'observed_child_proc_identity':observed,'child_identity_bound':identity_bound,
        'identity_scope':'Popen PID, child resource receipt and RESULT; start ticks independently bound only when live proc observed',
        'child_exit_code':returncode,'timed_out':timed_out,'interrupted':interrupted,
        'parent_error':error,'collection_error':collection_error,'analysis_completed':completed,
        'input_before':before_inputs,'input_after':after_inputs,'inputs_unchanged':before_inputs==after_inputs,
        'sources_before':source_before,'sources_after':source_after,'sources_unchanged':source_before==source_after,
        'whole_child_cost_gate_passed':cost_pass,'whole_child_usage':child_usage,
        'child_launch_to_return_wall_seconds':whole_wall,'present_artifacts':present,
        'present_artifact_bytes':total,'self_imposed_artifact_cap':33554432,
        'two_child_logs_each_capped_separately':4194304,'expected_artifacts':32,'no_retry':True,
        'cloud_provider_used':False,'colab_or_kaggle_receipt_claimed':False,
        'parent_cpu_seconds':time.process_time()-start_cpu,'parent_wall_seconds':time.monotonic()-start_wall}
    common.write_new(work/'COMPLETION.json',common.canonical(final))
    print(json.dumps({'execution_id':manifest['execution_id'],'analysis_completed':completed,
        'completion':common.pin(common.read(work/'COMPLETION.json',131072))},sort_keys=True))
    return 0 if completed else 2

if __name__=='__main__':raise SystemExit(main())
