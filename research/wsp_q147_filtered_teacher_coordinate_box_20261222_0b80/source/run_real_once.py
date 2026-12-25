"""Single continuation parent with two stdin-gated children and a combined hard resource envelope."""
from pathlib import Path
import hashlib
import os
import resource
import selectors
import signal
import stat
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from bounded_io import need,unique,json_bytes,ClosedScope,Writer,pin
from event_common import load_contract,numerical_environment,raw_file,loaded_python_paths
from predecessor_checks import verify as verify_predecessors, durable_receipt
from reuse_preparation import verify as verify_reused_prepare

PHASES=('solve','qualify')
PHASE_MIB=dict(solve=16,qualify=32)
PHASE_WALL=dict(solve=90,qualify=110)


def main():
    wall0=time.monotonic()
    # Soft caps already apply while children are created; the high hard caps are
    # inherited only so each child can set its own lower independent hard limit.
    resource.setrlimit(resource.RLIMIT_CPU,(6,154))
    resource.setrlimit(resource.RLIMIT_AS,(64<<20,832<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(128<<20,128<<20))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    numerical_environment()
    need(len(sys.argv)==2,'one real protocol SHA')
    digest=sys.argv[1]
    protocol,source_reads=load_contract(ROOT,'REAL_PROTOCOL_FROZEN.json',digest,'FROZEN_REVIEWED_ONCE')
    event_root=ROOT/'real_once';event_root.mkdir(mode=0o700)
    parent_root=event_root/'parent';parent_root.mkdir(mode=0o700)
    for phase in PHASES:(event_root/phase).mkdir(mode=0o700)
    fd=os.open(parent_root/'ONCE.lock',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:os.fsync(fd)
    finally:os.close(fd)
    reads=loaded_python_paths()|{str(ROOT/name) for name in protocol['source_files']}
    reads.add(str(ROOT/'REAL_PROTOCOL_FROZEN.json'))
    scope=ClosedScope(reads)
    commands=[[sys.executable,'-I','-B',str(ROOT/'phase_entry.py'),p,digest] for p in PHASES]
    admissions=[];descriptor_opens=[];launching_phase=None
    def audit(event,args):
        if event=='subprocess.Popen':
            need(len(admissions)<2 and list(args[1])==commands[len(admissions)] and
                args[2]==str(ROOT) and args[3] is None,'only two fixed inherited-environment continuation commands')
            admissions.append(list(args[1]));return
        if event=='open' and type(args[0]) is int:
            fd=args[0]
            need(launching_phase in PHASES and 3<=fd<64 and len(descriptor_opens)<6 and
                stat.S_ISFIFO(os.fstat(fd).st_mode),'only fixed Popen standard pipe descriptor wrappers')
            descriptor_opens.append(dict(phase=launching_phase,fd=fd,mode=args[1],flags=args[2]))
            return
        need(not(event.startswith('socket.') or event in
            ('os.system','os.fork','os.forkpty','os.posix_spawn','os.exec')),'no other parent dispatch or network')
        if event=='open':scope.audit(event,args)
    sys.addaudithook(audit)
    def tick():
        need(time.monotonic()-wall0<=350 and time.process_time()<=6,'parent whole elapsed/CPU soft acceptance')
    writer=Writer(parent_root,scope,tick,total_cap=8<<20,reserve=2<<20)
    read_log=[];read_bytes=0
    def read(ref,cap=2<<20):
        nonlocal read_bytes
        tick();need(ref['bytes']<=cap and read_bytes+ref['bytes']<=16<<20,'bounded parent metadata reads')
        scope.reads.add(ref['path'])
        raw=raw_file(ref['path'],cap=cap,expected={k:ref[k] for k in ('bytes','sha256')})
        read_bytes+=len(raw);read_log.append(ref);return raw
    children={};channels={};selector=selectors.DefaultSelector();results={};released=[];logs={}
    failure=None;predecessors=None;reuse=None;scientific_status='not_started';phase_bytes={}
    log_used=0
    def pump(deadline):
        nonlocal log_used
        tick();need(time.monotonic()<=deadline,'fixed released-child wall deadline')
        for key,_events in selector.select(min(.2,max(0.,deadline-time.monotonic()))):
            record=channels[key.fd]
            raw=os.read(key.fd,65536)
            if not raw:
                selector.unregister(key.fd);record['eof']=True;continue
            need(record['bytes']+len(raw)<=4<<20 and log_used+len(raw)<=16<<20,
                'pre-write child-log and whole-log caps')
            record['bytes']+=len(raw);log_used+=len(raw)
            view=memoryview(raw)
            while view:
                count=os.write(record['fd'],view);need(count>0,'complete bounded child log');view=view[count:]
            record['sha'].update(raw)
    def wait_phase(phase):
        p=children[phase];deadline=min(wall0+350,time.monotonic()+PHASE_WALL[phase])
        while p.poll() is None or not all(channels[fd]['eof'] for fd in logs[phase]):pump(deadline)
        for fd in logs[phase]:os.fsync(channels[fd]['fd'])
        need(p.returncode==0,'released scientific child returned nonzero; no later release')
    def identity(path,expected):
        tick();scope.reads.add(str(path))
        need(path.is_absolute() and not path.is_symlink(),'regular child artifact path')
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
        try:
            before=os.fstat(fd)
            need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and
                before.st_size==expected['bytes']<=128<<20,'bounded exact child extent')
            sha=hashlib.sha256();left=before.st_size
            while left:
                tick();raw=os.read(fd,min(left,65536));need(raw,'complete child artifact readback')
                sha.update(raw);left-=len(raw)
            after=os.fstat(fd)
            need(all(getattr(before,k)==getattr(after,k) for k in
                ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'stable child artifact descriptor')
        finally:os.close(fd)
        need(sha.hexdigest()==expected['sha256'],'entire child artifact SHA')
    def child_result(phase):
        directory=event_root/phase
        def derived(name):
            path=directory/name;scope.reads.add(str(path));raw=raw_file(path,cap=2<<20)
            return unique(raw),dict(path=str(path),**pin(raw))
        end,end_ref=derived('END.json');manifest,manifest_ref=derived('OUTPUT_MANIFEST.json')
        need(end['event']==protocol['event'] and end['phase']==phase and end['protocol_sha256']==digest and
            end['complete'] is True and end['manifest']==manifest_ref,'same child completed protocol and manifest')
        need(type(manifest) is list and len(manifest)<=1024,'bounded complete child output set')
        expected={'END.json','OUTPUT_MANIFEST.json'};total=end_ref['bytes']+manifest_ref['bytes']
        for row in manifest:
            name=row['name'];need(Path(name).name==name and name not in expected and
                row['path']==str(directory/name),'unique direct child output identity')
            expected.add(name);total+=row['bytes'];need(total<=PHASE_MIB[phase]<<20,'whole child output cap')
            identity(directory/name,row)
        need({p.name for p in directory.iterdir()}==expected,'no unaccounted child output files')
        identity(directory/'END.json',end_ref);identity(directory/'OUTPUT_MANIFEST.json',manifest_ref)
        need(end['result']['path']==str(directory/'RESULT.json') and
            end['result'] in [{k:r[k] for k in ('path','bytes','sha256')} for r in manifest],
            'child result is an already-verified manifest member')
        result=unique(read(end['result'],cap=2<<20));need(result['complete'] is True,'full child result')
        phase_bytes[phase]=total
        results[phase]=dict(end=end_ref,result=end['result'],output_bytes=total)
        return result
    def release(phase,**prerequisites):
        need(phase not in released and list(PHASES).index(phase)==len(released),'fixed unique sequential phase release')
        message=json_bytes(dict(phase=phase,protocol_sha256=digest,release=True,**prerequisites))
        need(len(message)<=32768,'bounded exact gate message')
        writer.save(phase.upper()+'_RELEASE.json',message)
        need(children[phase].stdin.write(message)==len(message),'complete sole child release write')
        children[phase].stdin.flush();children[phase].stdin.close()
        released.append(phase)
    try:
        writer.json('START.json',dict(event=protocol['event'],protocol_sha256=digest,source_reads=source_reads,
            hard_CPU_sum=154,max_simultaneous_AS_bytes=960<<20,
            parent_AS_bytes=64<<20,waiting_child_AS_bytes=64<<20,active_child_AS_bytes=832<<20,
            output_cap_bytes=72<<20,two_children_precreated_before_parent_hard_CPU7=True))
        predecessors=verify_predecessors(protocol['predecessor_controls'],read)
        qualification=protocol['synthetic_qualification']
        durable_receipt(unique(read(qualification['status'])),unique(read(qualification['logs'])),qualification['job_id'])
        qresult=unique(read(qualification['result']))
        need(qresult['complete'] is True and qresult['original_worlds']==0 and
            qresult['original_payload_reads']==0 and qresult['comparison_equalities']==3300 and
            qresult['teacher_labels']==1065 and qresult['rejections']==12 and
            qresult['source_only_synthetic_head_calls']==1 and qresult['affine_points']==81 and
            qresult['one_synthetic_LP']['solver_calls']==1,'frozen completed independent synthetic qualification')
        need(qualification['profile']==qresult['qualified_solver_profile'] and
            {k:qualification['profile'][k] for k in ('bytes','sha256')}==protocol['qualified_solver_profile'],
            'same entire qualified solver profile')
        read(qualification['profile']);writer.json('PREDECESSORS.json',predecessors)
        prepared,reuse=verify_reused_prepare(protocol,read,identity)
        writer.json('REUSED_PREPARATION.json',reuse)
        for phase,command in zip(PHASES,commands):
            log_fds=[];logs[phase]=log_fds
            launching_phase=phase
            try:
                p=subprocess.Popen(command,cwd=str(ROOT),stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,start_new_session=True,bufsize=0)
            finally:launching_phase=None
            children[phase]=p
            for label,pipe in (('stdout',p.stdout),('stderr',p.stderr)):
                path=parent_root/(phase+'_'+label+'.bin');scope.writes.add(str(path))
                fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
                channels[pipe.fileno()]=dict(fd=fd,path=str(path),bytes=0,sha=hashlib.sha256(),eof=False,registered=False)
                log_fds.append(pipe.fileno())
                os.set_blocking(pipe.fileno(),False);selector.register(pipe,selectors.EVENT_READ)
                channels[pipe.fileno()]['registered']=True
            writer.json(phase.upper()+'_PROCESS_CREATED.json',dict(pid=p.pid,command=command,released=False))
        resource.setrlimit(resource.RLIMIT_CPU,(6,7))
        resource.setrlimit(resource.RLIMIT_AS,(64<<20,64<<20))
        release('solve',matrix=prepared['matrix_seal']);wait_phase('solve');solved=child_result('solve')
        if not solved['eligible_for_exact_check']:
            scientific_status='one_solver_proposal_not_eligible_no_feasibility_claim'
        else:
            release('qualify',matrix=prepared['matrix_seal'],proposal=solved['proposal'])
            wait_phase('qualify');qualified=child_result('qualify')
            scientific_status='teacher_inherited' if qualified['inherited_filtered_teacher_distribution_allowed'] else 'candidate_rejected_by_independent_exact_or_actual_producer_gate'
    except Exception as exc:
        failure=dict(type=type(exc).__name__,message=str(exc)[:4096]);scientific_status='execution_failed_preserved_no_retry'
    finally:
        for phase,p in children.items():
            if not p.stdin.closed:p.stdin.close()
            if failure is not None and p.poll() is None:os.killpg(p.pid,signal.SIGKILL)
        try:
            deadline=min(wall0+350,time.monotonic()+5)
            while any(p.poll() is None for p in children.values()) or any(not c['eof'] for c in channels.values()):
                pump(deadline)
        except Exception as exc:
            failure=failure or dict(type=type(exc).__name__,message=str(exc)[:4096])
            for p in children.values():
                if p.poll() is None:os.killpg(p.pid,signal.SIGKILL)
        for p in children.values():
            try:p.wait(timeout=1)
            except subprocess.TimeoutExpired:failure=failure or dict(type='UnconfirmedChildTerminal',message='owned child did not finish')
        for c in channels.values():os.fsync(c['fd']);os.close(c['fd'])
        for p in children.values():
            p.stdout.close();p.stderr.close()
        selector.close()
    terminal={}
    for phase,p in children.items():
        terminal[phase]=dict(pid=p.pid,released=phase in released,returncode=p.returncode,
            log_setup_complete=len(logs.get(phase,[]))==2 and all(channels[fd]['registered'] for fd in logs.get(phase,[])),
            logs={label:dict(path=channels[fd]['path'],bytes=channels[fd]['bytes'],
                sha256=channels[fd]['sha'].hexdigest(),complete=channels[fd]['eof'])
                for label,fd in zip(('stdout','stderr'),logs.get(phase,[]))})
        if phase not in released and failure is None:
            need(p.returncode==78,'unreleased child exits without scientific stage')
    # Include every partial artifact from a failed child; successful-manifest
    # accounting alone would omit real consumption on an interrupted phase.
    for phase in PHASES:
        total=0
        for path in (event_root/phase).iterdir():
            info=path.lstat()
            need(stat.S_ISREG(info.st_mode) and info.st_nlink==1,'only regular direct phase artifacts')
            total+=info.st_size
        need(total<=PHASE_MIB[phase]<<20,'complete and partial phase output cap')
        phase_bytes[phase]=total
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    total_cpu=time.process_time()+usage.ru_utime+usage.ru_stime
    need(total_cpu<=154 and time.monotonic()-wall0<=350,'final combined measured CPU and wall acceptance')
    writer.json('CHILD_TERMINALS.json',terminal,terminal=True)
    writer.json('OWNED_PIPE_DESCRIPTOR_OPENS.json',descriptor_opens,terminal=True)
    writer.json('READ_METADATA_LOG.json',read_log,terminal=True)
    writer.json('OPEN_AUDIT.json',scope.opens,terminal=True)
    result=dict(complete=failure is None,event=protocol['event'],protocol_sha256=digest,
        scientific_status=scientific_status,failure=failure,phases=results,children=terminal,
        released_phases=released,all_children_terminal=all(p.returncode is not None for p in children.values()),
        combined_CPU_before_result=total_cpu,wall_before_result=time.monotonic()-wall0,
        parent_metadata_bytes=read_bytes,child_output_bytes=phase_bytes,log_bytes=log_used,
        fixed_teacher='filtered_direct_q147',worlds=177,new_worlds=0,independent_law_reads=0,
        reused_preparation=reuse,prior_solver_attempts_started=1,prior_native_iterations_unknown=True,
        new_prepare_or_BFS_calls=0,
        production_admitted=False,automatic_retry=False,original_unknown147_replayed=False)
    result_ref=writer.json('RESULT.json',result,terminal=True)
    writer.json('OUTPUT_MANIFEST.json',writer.files.copy(),terminal=True);writer.sync_directory()
    scope.directory_sync.update((str(event_root),str(ROOT)))
    for directory in (event_root,ROOT):
        fd=os.open(directory,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:os.fsync(fd)
        finally:os.close(fd)
    need(writer.used+log_used+sum(phase_bytes.values())<=72<<20,'whole successful output cap')
    print(json_bytes(dict(event=protocol['event'],complete=result['complete'],result=result_ref,
        scientific_status=scientific_status,combined_CPU_after_fsync=time.process_time()+usage.ru_utime+usage.ru_stime,
        wall_after_fsync=time.monotonic()-wall0)).decode(),end='',flush=True)
    return 0 if result['complete'] else 1


if __name__=='__main__':raise SystemExit(main())
