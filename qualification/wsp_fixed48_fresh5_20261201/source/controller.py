"""Trusted local controller: one draw, fixed64 possible32-world requests.

This is an authorized local-process trust root, not provider-signed evidence.
Library acknowledgements must be original successful tool replies supplied by
the controlling agent. No network, cloud retry, automatic scientific retry or
unfrozen result-dependent arm/world choice is implemented here.
"""
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time
import zipfile

CAP=2048<<20
LOG_CAP=24<<20


def canonical(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def read(path):return json.loads(Path(path).read_bytes())


def put(path,body):
    path=Path(path)
    with path.open('xb') as f:f.write(body);f.flush();os.fsync(f.fileno())
    if path.read_bytes()!=body:raise IOError('complete controller output readback')
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return pin(body)


def record(path,value):return put(path,canonical(value))


def source_check(source,pins):
    for name,expected in pins.items():
        path=Path(source)/name
        if path.is_symlink() or pin(path.read_bytes())!=expected:raise ValueError('frozen source changed: '+name)


def make_job(root,name,template,method,protocol,config):
    job=root/name;job.mkdir(parents=True,exist_ok=False);src=job/'source';src.mkdir()
    for name in method['source_files']:
        dst=src/name;dst.parent.mkdir(parents=True,exist_ok=True)
        os.link(template/name,dst)
    record(job/'INPUTS.json',config)
    protocol.update(status='FROZEN_FOR_ONE_LOCAL_STUDY',config_pin=pin((job/'INPUTS.json').read_bytes()),
        source_files=method['source_files'],method_protocol_sha256=pin((root/'METHOD_PROTOCOL.json').read_bytes())['sha256'])
    pp=record(src/'PROTOCOL.json',protocol)
    request=dict(schema='hepta-single-python-owned-request-v1',source_root=str(src.resolve()),
        protocol_sha256=pp['sha256'],inputs=str((job/'INPUTS.json').resolve()),output=str((job/'owner').resolve()))
    rp=record(job/'REQUEST.json',request)
    return dict(name=str(job.relative_to(root)),protocol=pp,config=pin((job/'INPUTS.json').read_bytes()),request=rp)


def prepare(source,method_path,config_path,root):
    method_raw=Path(method_path).read_bytes();method=json.loads(method_raw)
    if method['status']!='FROZEN_BEFORE_UNIQUE_ENTROPY':raise ValueError('pre-entropy method is not frozen')
    source_check(source,method['source_files'])
    if shutil.disk_usage(root.parent).free<CAP:raise ValueError('whole-job disk backpressure before entropy')
    root.mkdir(exist_ok=False);template=root/'source_template';template.mkdir()
    for name in method['source_files']:
        dst=template/name;dst.parent.mkdir(parents=True,exist_ok=True);put(dst,(source/name).read_bytes())
    put(root/'METHOD_PROTOCOL.json',method_raw)
    config=read(config_path)
    if set(config)!=set(method['draw_input_pins']):raise ValueError('exact original frozen draw input set')
    for name,expected in method['draw_input_pins'].items():
        if pin(Path(config[name]).read_bytes())!=expected:raise ValueError('original whole input before draw')
    p=dict(method['run_defaults'],mode='DRAW',input_pins=method['draw_input_pins'])
    entry=make_job(root,'draw',template,method,p,config)
    batch_config={n:config[n] for n in ('cohort_archive','original_protocol','numeric_reader')}
    batch_config['draw_archive']=str((root/'draw/owner/RESULTS.zip').resolve())
    planned=[]
    for i in range(64):
        name=f'batches/{i:03}';job=root/name
        planned.append(dict(name=name,batch_index=i,domain='IID' if i%2==0 else 'OOD',
            config=pin(canonical(batch_config)),request_fixed_fields=dict(schema='hepta-single-python-owned-request-v1',
                source_root=str((job/'source').resolve()),inputs=str((job/'INPUTS.json').resolve()),output=str((job/'owner').resolve())),
            protocol_sha256='POST_DRAW_WHOLE_BYTE_COMMITMENT_REQUIRED_BEFORE_ANY_GRAPH'))
    request_plan=record(root/'PRE_ENTROPY_REQUESTS.json',dict(jobs=planned,source_files=method['source_files'],
        rule='Only actual draw and owner receipt commitments may be filled; no source, arm, count, order, path or budget selection.'))
    record(root/'PRE_ENTROPY_SEAL.json',dict(schema='hepta-fit53-fixed48-five-arm-pre-entropy-v1',
        study_identity=method['study_identity'],method_protocol=pin(method_raw),source_files=method['source_files'],
        original_input_pins=method['draw_input_pins'],draw=entry,all64_request_plan=request_plan,entropy_calls=0,
        cloud_authority=False,production_adoption=False))


def observed(argv,job,label,request_sha,*,reader=False):
    started=time.monotonic();observer_cpu=time.process_time()
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',
        MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
    def limits():
        os.sched_setaffinity(0,{5})
        if reader:
            resource.setrlimit(resource.RLIMIT_CPU,(22,25))
            resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30))
            resource.setrlimit(resource.RLIMIT_FSIZE,(32<<20,32<<20))
        else:
            # Establish the existing owner's child(120,125) ceiling first; run.py
            # lowers its scientific child to(27,30), body25, without changing the owner.
            resource.setrlimit(resource.RLIMIT_CPU,(480,485))
    with (job/(label+'_STDOUT.log')).open('xb') as out,(job/(label+'_STDERR.log')).open('xb') as err:
        p=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=out,stderr=err,
            env=env,close_fds=True,preexec_fn=limits)
        pid,status,usage=os.wait4(p.pid,0)
        if pid!=p.pid:raise RuntimeError('external wait4 identity')
        exit_code=os.WEXITSTATUS(status) if os.WIFEXITED(status) else None
        sig=os.WTERMSIG(status) if os.WIFSIGNALED(status) else None
        p.returncode=exit_code if sig is None else -sig
        out.flush();os.fsync(out.fileno());err.flush();os.fsync(err.fileno())
    result=dict(schema='hepta-fit53-fixed48-five-arm-external-wait-v1',request_sha256=request_sha,
        exit_code=exit_code,signal=sig,reaped=True,waited_cpu_seconds=usage.ru_utime+usage.ru_stime,
        wall_seconds=time.monotonic()-started,observer_self_cpu_before_receipt=time.process_time()-observer_cpu,
        complete_child_cost=True,scope='Inclusive waited child CPU through exit; observer is separate.',
        tail='This final observer receipt and interpreter exit are not in observer_self_cpu_before_receipt.')
    record(job/(label+'_EXIT.json'),result)
    return result


def qualified(job):
    ext=read(job/'OUTER_EXIT.json');final=read(job/'owner/OWNED_FINAL.json');q=final['process']
    raw=(job/'REQUEST.json').read_bytes();expected=pin(raw)['sha256']
    if (ext['request_sha256']!=expected or final['request_sha256']!=expected
            or ext['exit_code']!=0 or ext['signal'] is not None or not ext['reaped']
            or not 0<=ext['waited_cpu_seconds']<=30 or not 0<=ext['wall_seconds']<=45
            or final['terminal']!='SUCCEEDED' or not final['scientific_complete']
            or not q['child_reaped'] or not q['cleanup_certain'] or not q['scientific_cost_complete']
            or not q['all_children_absent_echild'] or q['child_exit_code']!=0
            or q['unexpected_descendants'] or q['timed_out']):
        raise ValueError('independent complete owner/exit/cost barrier')
    logs={str(f.relative_to(job)):dict(bytes=f.stat().st_size) for f in (
        job/'OUTER_STDOUT.log',job/'OUTER_STDERR.log',job/'owner/STDOUT.log',job/'owner/STDERR.log')}
    if sum(x['bytes'] for x in logs.values())>LOG_CAP:
        raise ValueError('retained complete scientific logs exceed fixed24MiB admission; keep all failed prefixes')
    return dict(request=pin(raw),final=pin((job/'owner/OWNED_FINAL.json').read_bytes()),
        external=pin((job/'OUTER_EXIT.json').read_bytes()),protocol_sha256=read(job/'REQUEST.json')['protocol_sha256'],
        archive={k:final['archive'][k] for k in ('bytes','sha256')},logs=logs)


def complete(job):
    result=qualified(job)
    check=read(job/'READBACK.json');ext=read(job/'READBACK_EXIT.json')
    if (check['status']!='COMPLETE' or ext['exit_code']!=0 or ext['signal'] is not None
            or ext['request_sha256']!=result['request']['sha256']
            or not 0<=ext['waited_cpu_seconds']<=20 or not 0<=ext['wall_seconds']<=30):
        raise ValueError('independent full original-file/word readback required')
    result['logs'].update({str(f.relative_to(job)):dict(bytes=f.stat().st_size) for f in (
        job/'READBACK_STDOUT.log',job/'READBACK_STDERR.log')})
    if sum(x['bytes'] for x in result['logs'].values())>LOG_CAP:
        raise ValueError('fixed24MiB total log admission; no truncation or deletion')
    result.update(readback=pin((job/'READBACK.json').read_bytes()),readback_exit=pin((job/'READBACK_EXIT.json').read_bytes()))
    return result


def saved(job):
    ack=read(job/'LIBRARY_SAVED.json');package=read(job/'PACKAGE.json')
    if (ack['status']!='SAVED' or ack['package']!=package['package']
            or not ack['library_file_id'].startswith('libfile_')
            or ack['readback']!=pin((job/'READBACK.json').read_bytes())):
        raise ValueError('original durable full-package acknowledgement required')
    complete(job)
    return ack


def invoke(root,name):
    if (root/'STUDY_STOP.json').exists() or (root/'HARM_STOP.json').exists():
        raise ValueError('whole study stopped; no automatic retry or replacement')
    if name!='draw' and name not in {f'batches/{i:03}' for i in range(64)}:
        raise ValueError('one exact predeclared job name')
    phase='PRE_EXECUTION_ADMISSION';claim_written=False;launch_attempted=False
    preexisting_claim=(root/name/'PREEXECUTION.json').exists()
    try:
        if preexisting_claim:
            phase='PREVIOUS_CLAIM_PRESENT'
            raise ValueError('original preexecution claim already exists; no replay of known or unknown execution')
        method=read(root/'METHOD_PROTOCOL.json');job=root/name
        if name!='draw':
            index=int(Path(name).name);plan=read(root/'BATCH_PLAN_SEAL.json')
            if len(plan['jobs'])!=64 or plan['jobs'][index]['name']!=name:raise ValueError('all64 job plan before graph')
            saved(root/('draw' if index==0 else f'batches/{index-1:03}'))
            if index>=8 and index%2==0:
                cycle_path=root/f'CYCLE_{index-1:03}.json'
                cycle=read(cycle_path)
                if (cycle['last_completed_batch']!=index-1 or cycle['complete_batches']!=index
                        or cycle['method_protocol']!=pin((root/'METHOD_PROTOCOL.json').read_bytes())
                        or not cycle['decision']['allow_next_complete_cycle']
                        or cycle['decision']['empirical_qualification_failed']):
                    raise ValueError('predeclared balanced-stage/cycle continuation gate')
                for j,line in enumerate(cycle['lineage']):
                    if (line['index']!=j or line['readback']!=pin((root/f'batches/{j:03}/READBACK.json').read_bytes())):
                        raise ValueError('complete cycle observation identity')
                if len(cycle['lineage'])!=index:raise ValueError('complete cycle lineage')
            entry=plan['jobs'][index]
        else:entry=read(root/'PRE_ENTROPY_SEAL.json')['draw']
        if shutil.disk_usage(root).free<CAP:raise ValueError('disk backpressure; do not start a science process')
        for file,key in (('REQUEST.json','request'),('INPUTS.json','config'),('source/PROTOCOL.json','protocol')):
            if pin((job/file).read_bytes())!=entry[key]:raise ValueError('original presealed job changed')
        source_check(job/'source',method['source_files'])
        record(job/'PREEXECUTION.json',dict(method_protocol=pin((root/'METHOD_PROTOCOL.json').read_bytes()),
            request=entry['request'],free_bytes=shutil.disk_usage(root).free,attempt=1,
            previous_cycle=None if name=='draw' or int(Path(name).name)<8 else
                pin((root/f'CYCLE_{(int(Path(name).name)//2)*2-1:03}.json').read_bytes())))
        claim_written=True;phase='SCIENCE_OWNER';launch_attempted=True
        observed([sys.executable,'-B',str(job/'source/owned_process.py'),str(job/'REQUEST.json'),entry['request']['sha256']],
            job,'OUTER',entry['request']['sha256'])
        qualified(job)
        phase='READBACK'
        observed([sys.executable,'-B',str(job/'source/retained_batch.py'),str(job)],
            job,'READBACK',entry['request']['sha256'],reader=True)
        complete(job)
    except BaseException as error:
        record(root/'STUDY_STOP.json',dict(job=name,phase=phase,
            preexisting_claim=preexisting_claim,preexecution_claim_acknowledged=claim_written,
            science_owner_launch_attempted=launch_attempted,
            scientific_execution_may_have_started=launch_attempted or preexisting_claim,
            error=dict(type=type(error).__name__,message=str(error)[:1024]),
            replacement_worlds=False,automatic_retry=False,
            preexecution_admission_rejection_is_terminal_for_this_study=True))
        raise


def seal_batches(root):
    method=read(root/'METHOD_PROTOCOL.json');draw=root/'draw';admission=complete(draw)
    cfg=read(draw/'INPUTS.json');archive=draw/'owner/RESULTS.zip'
    with zipfile.ZipFile(archive) as z:seal_raw=z.read('DRAW_SEAL.json')
    if pin(archive.read_bytes())!=admission['archive']:raise ValueError('original draw archive changed')
    jobs=[];planned=read(root/'PRE_ENTROPY_REQUESTS.json')['jobs']
    if pin((root/'PRE_ENTROPY_REQUESTS.json').read_bytes())!=read(root/'PRE_ENTROPY_SEAL.json')['all64_request_plan']:
        raise ValueError('all64 original pre-entropy request identities')
    config={n:cfg[n] for n in ('cohort_archive','original_protocol','numeric_reader')}
    config['draw_archive']=str(archive.resolve())
    pins={n:method['draw_input_pins'][n] for n in ('cohort_archive','original_protocol','numeric_reader')}
    pins['draw_archive']=admission['archive']
    for index in range(64):
        p=dict(method['run_defaults'],mode='BATCH',batch_index=index,input_pins=pins,
            draw_seal=pin(seal_raw),draw_protocol_sha256=admission['protocol_sha256'],draw_owner_admission=admission)
        entry=make_job(root,f'batches/{index:03}',root/'source_template',method,p,config)
        req=read(root/entry['name']/'REQUEST.json')
        if (entry['name']!=planned[index]['name'] or entry['config']!=planned[index]['config']
                or {k:req[k] for k in planned[index]['request_fixed_fields']}!=planned[index]['request_fixed_fields']):
            raise ValueError('post-draw fill changed a pre-entropy request identity')
        jobs.append(entry)
    record(root/'BATCH_PLAN_SEAL.json',dict(schema='hepta-fit53-fixed48-five-arm-all-job-seal-v1',
        method_protocol=pin((root/'METHOD_PROTOCOL.json').read_bytes()),source_files=method['source_files'],
        first_stage_batches=8,balanced_cycle_worlds=64,maximum_batches=64,
        draw_owner_admission=admission,draw_seal=pin(seal_raw),jobs=jobs,science_calls=0))


def cycle(root,last_index):
    """Only a complete jointly retained cycle can permit the next pair."""
    import family as F
    last_index=int(last_index);started=time.monotonic();cpu=time.process_time();work={}
    if (root/'STUDY_STOP.json').exists():raise ValueError('operational failure cannot be a completed cycle')
    def budget():
        if time.process_time()-cpu>10 or time.monotonic()-started>15:
            raise TimeoutError('cycle metadata10CPU/15wall')
    try:
        result=F.checkpoint(root,last_index,work,budget)
    except BaseException as error:
        record(root/f'CYCLE_FAILURE_{last_index:03}.json',dict(status='FAILED',last_completed_batch=last_index,
            error=dict(type=type(error).__name__,message=str(error)[:1024]),work=work,
            self_cpu_before_final=time.process_time()-cpu,wall_before_final=time.monotonic()-started,
            automatic_retry=False,positive_confirmation=False))
        record(root/'STUDY_STOP.json',dict(job=f'cycle/{last_index:03}',error=dict(type=type(error).__name__,message=str(error)[:1024]),
            replacement_worlds=False,automatic_retry=False))
        raise
    result.update(work=work,self_cpu_before_final=time.process_time()-cpu,wall_before_final=time.monotonic()-started)
    pin_result=record(root/f'CYCLE_{last_index:03}.json',result)
    if result['decision']['empirical_qualification_failed']:
        record(root/'HARM_STOP.json',dict(last_completed_batch=last_index,cycle=pin_result,
            status='PREDECLARED_EMPIRICAL_TAIL_QUALIFICATION_FAILED',
            threshold=result['decision']['threshold'],automatic_retry=False,
            population_tail_greater_than_one_percent_proved=False))
    return result


def package(root,name):
    job=root/name;admission=complete(job);started=time.monotonic();cpu=time.process_time()
    files=[p for p in job.rglob('*') if p.is_file() and 'science' not in p.relative_to(job).parts]
    if any(p.is_symlink() for p in files):raise ValueError('owned package regular files only')
    archive=root/('ORIGINAL_'+name.replace('/','_')+'.zip')
    manifest={str(p.relative_to(job)):pin(p.read_bytes()) for p in files}
    extras={'METHOD_PROTOCOL.json':(root/'METHOD_PROTOCOL.json').read_bytes()}
    if name=='draw':
        for key,path in read(job/'INPUTS.json').items():
            raw=Path(path).read_bytes()
            if pin(raw)!=read(job/'source/PROTOCOL.json')['input_pins'][key]:raise ValueError('common input changed before persistence')
            extras['shared_inputs/'+key]=raw
    extras['INPUT_CUSTODY.json']=canonical(dict(inputs=read(job/'source/PROTOCOL.json')['input_pins'],
        all_common_inputs_retained_here=name=='draw',draw_durable=None if name=='draw' else saved(root/'draw')))
    manifest.update({n:pin(b) for n,b in extras.items()})
    if sum(v['bytes'] for v in manifest.values())>544<<20:
        raise ValueError('whole persisted package cap including original logs/metadata')
    # The complete original science files are byte-identical members of owner/RESULTS.zip.
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_STORED) as z:
        for p in files:z.write(p,str(p.relative_to(job)))
        for n,b in extras.items():z.writestr(n,b)
        z.writestr('COMPLETE_MEMBERS.json',canonical(manifest))
    with archive.open('rb') as f:os.fsync(f.fileno())
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:raise ValueError('complete persistent package CRC')
        for n,v in manifest.items():
            if pin(z.read(n))!=v:raise ValueError('complete persistent package member')
    record(job/'PACKAGE.json',dict(path=str(archive.resolve()),package=pin(archive.read_bytes()),admission=admission,
        original_science_retained_in='owner/RESULTS.zip',cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-started))


def acknowledge(root,name,reply_path):
    job=root/name;complete(job);package=read(job/'PACKAGE.json')
    reply_raw=Path(reply_path).read_bytes();reply=json.loads(reply_raw)
    if (reply.get('operation')!='create_library_file' or reply.get('status')!='succeeded'
            or reply.get('file_size_bytes')!=package['package']['bytes']
            or not str(reply.get('library_file_id','')).startswith('libfile_')
            or not str(reply.get('file_id','')).startswith('file_')):
        raise ValueError('original successful Library create response for this full-size package')
    if pin(Path(package['path']).read_bytes())!=package['package']:raise ValueError('package changed during durable transfer')
    put(job/'LIBRARY_REPLY.original.json',reply_raw)
    record(job/'LIBRARY_SAVED.json',dict(status='SAVED',library_file_id=reply['library_file_id'],file_id=reply['file_id'],
        version=reply['current_version_number'],package=package['package'],original_reply=pin(reply_raw),
        readback=pin((job/'READBACK.json').read_bytes()),
        trust_scope='Authenticated Library tool reply is supplied by the authorized controlling agent; this parser does not authenticate an arbitrary JSON caller.',
        remote_independent_redownload_performed=False))


def release_duplicates(root,name):
    # Original historical/cohort files, the draw, receipts and scientific summaries are never removed.
    if not name.startswith('batches/') or name!=f'batches/{int(name.split("/")[1]):03}' or not 0<=int(name.split('/')[1])<64:
        raise ValueError('only this study batch temporary duplicate payloads may be released')
    root=root.resolve();job=root/name;ack=saved(job);package=read(job/'PACKAGE.json')
    archive=Path(package['path'])
    if archive.parent.resolve()!=root or archive.is_symlink() or pin(archive.read_bytes())!=package['package']:
        raise ValueError('exact already-durable local package')
    owned=job/'owner/RESULTS.zip';final=read(job/'owner/OWNED_FINAL.json')
    if owned.is_symlink() or pin(owned.read_bytes())!={k:final['archive'][k] for k in ('bytes','sha256')}:
        raise ValueError('original full science archive before local duplicate release')
    with zipfile.ZipFile(owned) as z:
        if read(job/'owner/science/RESULT.json')['status']!='COMPLETE':raise ValueError('original complete science before release')
        manifest=json.loads(z.read('ARTIFACT_MEMBERS.json'))
        paths=[]
        for n,expected in manifest.items():
            p=job/'owner/science'/n
            if (n.startswith('/') or '..' in Path(n).parts or p.is_symlink()
                    or any(x.is_symlink() for x in p.parents if x!=root.parent)
                    or pin(p.read_bytes())!=expected or pin(z.read(n))!=expected):
                raise ValueError('complete original payload before release')
            paths.append(p)
    record(job/'DUPLICATE_RELEASE_INTENT.json',dict(package=package['package'],library_file_id=ack['library_file_id'],
        original_science_archive=pin(owned.read_bytes()),files=manifest,scope='Only complete duplicate bytes already durably acknowledged; no original history or peer files.'))
    released=0
    for p in paths:released+=p.stat().st_size;p.unlink()
    for d in sorted((job/'owner/science').rglob('*'),key=lambda p:len(p.parts),reverse=True):
        if d.is_dir():d.rmdir()
    (job/'owner/science').rmdir()
    for p in (owned,archive):released+=p.stat().st_size;p.unlink()
    record(job/'DUPLICATE_RELEASED.json',dict(status='COMPLETE',released_bytes=released,
        library_file_id=ack['library_file_id'],all_receipts_readback_sources_preserved=True))


if __name__=='__main__':
    command,*args=sys.argv[1:]
    if command=='prepare':prepare(Path(__file__).resolve().parent,Path(args[0]),Path(args[1]),Path(args[2]))
    elif command=='invoke':invoke(Path(args[0]),args[1])
    elif command=='seal-batches':seal_batches(Path(args[0]))
    elif command=='cycle':cycle(Path(args[0]),args[1])
    elif command=='package':package(Path(args[0]),args[1])
    elif command=='acknowledge':acknowledge(Path(args[0]),args[1],Path(args[2]))
    elif command=='release-duplicates':release_duplicates(Path(args[0]),args[1])
    else:raise ValueError('one declared controller operation required')
