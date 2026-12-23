"""Create-only one-child stdlib qualification controller; no model dispatch."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import time
import traceback
import zipfile

CANDIDATE_SHA='7de56ac97dd367861ee1477b0433e10d7abd2e954b25c17333423be1d7655aab'
RUNTIME_SHA='8560d4259860911970862e7c71d3d2feb3fcafa49b1e290ad9d9f45e81a55bf7'
ENVIRONMENT_SHA='363983cdb8f71767404cfc86a5d59cfaf5dbe9c68dd19ee2c5e0dd01df7b7821'
RAW_CAP=48*1024**2
FILE_CAP=16*1024**2
FILES_CAP=1024
CHILD_SECONDS=120
CLEANUP_SECONDS=10


def need(ok,why):
    if not ok:raise ValueError(why)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def ident(raw):
    return dict(bytes=len(raw),sha256=digest(raw))


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def stamp(info):
    return tuple(getattr(info,k) for k in
        ('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns'))


def read(path,cap=FILE_CAP):
    path=Path(path)
    need(path.is_absolute() and path.resolve()==path,'Canonical input path')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        before=os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=cap,
             'Bounded single-link regular input')
        raw=f.read(cap+1)
        need(stamp(before)==stamp(os.fstat(f.fileno())),'Opened input changed')
    need(len(raw)==before.st_size and stamp(path.lstat())==stamp(before),'Input byte/path changed')
    return raw


def put(path,raw):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    need(read(path,max(FILE_CAP,len(raw)))==raw,'Create-only output readback')
    return ident(raw)


def original_sources(candidate,runtime,environment,observed):
    specifications=(
        ('candidate',candidate,'CANDIDATE_SOURCE_MANIFEST.json',CANDIDATE_SHA,'fixed-pair-eval-candidate-source-manifest-v1'),
        ('runtime',runtime,'heldout/HELDOUT_SOURCE_MANIFEST.json',RUNTIME_SHA,'fixed-pair-eval-source-closure-v1'))
    bodies={}
    for prefix,root,name,pin,schema in specifications:
        raw=read(root/name,65536)
        observed[prefix+'/'+name]=dict(path=str(root/name),**ident(raw))
        need(digest(raw)==pin,'Externally fixed source manifest')
        manifest=json.loads(raw)
        need(manifest.get('schema')==schema and type(manifest.get('files')) is dict,'Source manifest schema')
        entries=manifest['files']
        need(len(entries)==(19 if prefix=='candidate' else 34),'Exact source count')
        for rel,item in sorted(entries.items()):
            need(type(rel) is str and rel.isascii() and not rel.startswith('/')
                 and all(x not in ('','.','..') for x in rel.split('/')),'Relative source name')
            data=read(root/rel,262144)
            observed[prefix+'/'+rel]=dict(path=str(root/rel),**ident(data))
            need(ident(data)==item,'Source byte identity differs: '+prefix+'/'+rel)
            bodies[prefix+'/'+rel]=data
        bodies[prefix+'/'+name]=raw
    raw=read(environment,16384)
    observed['environment']=dict(path=str(environment),**ident(raw))
    need(digest(raw)==ENVIRONMENT_SHA,'Prior qualified source-only environment metadata')
    bodies['environment']=raw
    need(len(bodies)==56 and sum(map(len,bodies.values()))<=524288,'Bounded complete source/metadata stage')
    return bodies


def group_state(pid):
    try:os.killpg(pid,0)
    except ProcessLookupError:return 'absent'
    except PermissionError:return 'unknown_permission'
    except OSError:return 'unknown_oserror'
    return 'present'


def cleanup_once(process,record):
    if record.get('attempted'):
        return record
    record.update(attempted=True,started_monotonic=time.monotonic(),kill_attempted=False,wait_attempted=False)
    deadline=record['started_monotonic']+CLEANUP_SECONDS
    try:
        record['kill_attempted']=True
        os.killpg(process.pid,signal.SIGKILL)
    except ProcessLookupError:record['group_already_absent']=True
    except BaseException as exc:record['kill_error']=dict(type=type(exc).__name__,message=str(exc))
    try:
        record['wait_attempted']=True
        process.wait(timeout=max(0.001,deadline-time.monotonic()))
    except BaseException as exc:record['wait_error']=dict(type=type(exc).__name__,message=str(exc))
    while time.monotonic()<deadline and group_state(process.pid)=='present':
        time.sleep(min(0.025,max(0,deadline-time.monotonic())))
    record.update(leader_exit=process.poll(),group_state=group_state(process.pid),
                  elapsed_seconds=time.monotonic()-record['started_monotonic'])
    record['confirmed_stopped']=record['leader_exit'] is not None and record['group_state']=='absent'
    return record


def inventory(root):
    result={}
    dirs=0
    for parent,children,names in os.walk(root,followlinks=False,onerror=lambda e:(_ for _ in ()).throw(e)):
        dirs+=1
        need(dirs<=FILES_CAP,'Directory count bound')
        need(all(stat.S_ISDIR((Path(parent)/n).lstat().st_mode) for n in children),'No special directory')
        for name in names:
            path=Path(parent)/name
            rel=path.relative_to(root).as_posix()
            data=read(path)
            result[rel]=ident(data)
            need(len(result)<=FILES_CAP and sum(r['bytes'] for r in result.values())<=RAW_CAP,
                 'Complete actual namespace budget')
    return dict(sorted(result.items()))


def archive(root,path):
    before=inventory(root)
    need('CONTROL_MANIFEST.json' not in before,'Fresh complete control manifest')
    manifest=dict(schema='fixed-eval-qualification-control-files-v1',files=before,
        exact_namespace_excludes_only_this_manifest=True)
    put(root/'CONTROL_MANIFEST.json',canonical(manifest))
    expected=inventory(root)
    need(set(expected)==set(before)|{'CONTROL_MANIFEST.json'},'Only final manifest added')
    fd=os.open(path,os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w+b') as out:
        with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for name,item in expected.items():
                body=read(root/name)
                need(ident(body)==item,'Raw original changed during packing')
                info=zipfile.ZipInfo(name,(1980,1,1,0,0,0))
                info.create_system=3;info.external_attr=(stat.S_IFREG|0o600)<<16
                info.compress_type=zipfile.ZIP_DEFLATED
                z.writestr(info,body)
        out.flush();os.fsync(out.fileno())
    need(inventory(root)==expected,'Originals changed during archive pass')
    with zipfile.ZipFile(path) as z:
        need(z.namelist()==list(expected) and z.testzip() is None,'Full ZIP namespace/CRC')
        for name,item in expected.items():
            need(ident(z.read(name))==item,'Every ZIP member byte identity')
    result=ident(read(path,RAW_CAP+2*1024**2))
    return dict(**result,members=len(expected),raw_bytes=sum(r['bytes'] for r in expected.values()),
                every_member_SHA_CRC_namespace_checked=True)


def main():
    ap=argparse.ArgumentParser()
    for flag in ('candidate-root','runtime-root','environment','output','archive'):
        ap.add_argument('--'+flag,required=True)
    args=ap.parse_args()
    candidate,runtime,environment,root,zpath=map(Path,
        (args.candidate_root,args.runtime_root,args.environment,args.output,args.archive))
    os.umask(0o077)
    for path in (candidate,runtime,environment,root,zpath):
        need(path.is_absolute() and path.parent.resolve()==path.parent,'Canonical path')
    need(not root.exists() and not root.is_symlink() and not zpath.exists() and not zpath.is_symlink(),
         'No rerun or overwrite')
    need(root.parent==zpath.parent and root!=zpath,'Archive must be a separate sibling')
    for protected in (candidate,runtime):
        need(root!=protected and protected not in root.parents and root not in protected.parents
             and zpath!=protected and protected not in zpath.parents,'Source/output isolation')
    need(root!=environment and root not in environment.parents and zpath!=environment,'Metadata/output isolation')
    root.mkdir(mode=0o700)
    started=time.monotonic()
    state=dict(schema='fixed-eval-qualification-once-control-v1',passed=False,
        source_before={},source_after={},launch_intent=False,launch_confirmed=False,
        child_exit=None,child_writers_confirmed_stopped=False,cleanup={},failures=[],
        automatic_retry=False,ML_or_eval_executed=False,actual_eval_CLI_qualified=False,
        requested_child_seconds=120,cleanup_seconds=10,python=sys.version)
    process=None
    handles=[]
    def fail(exc,stage):
        rendered=traceback.TracebackException.from_exception(exc,capture_locals=False,
            max_group_width=sys.maxsize,max_group_depth=sys.maxsize)
        text=''.join(rendered.format(chain=True))
        sys.stderr.write(text);sys.stderr.flush()
        state['failures'].append(dict(stage=stage,type=type(exc).__name__,message=str(exc),traceback=text))
    try:
        put(root/'CONTROLLER.original.py',read(Path(__file__).resolve(),262144))
        bodies=original_sources(candidate,runtime,environment,state['source_before'])
        for name,body in bodies.items():
            destination=root/('environment.original.json' if name=='environment' else 'stage/'+name)
            put(destination,body)
        put(root/'INPUT_BEFORE.json',canonical(state['source_before']))
        argv=[sys.executable,'-I','-B',str(root/'stage/candidate/qualify_stdlib.py'),
            '--candidate-manifest',str(root/'stage/candidate/CANDIDATE_SOURCE_MANIFEST.json'),
            '--candidate-manifest-sha256',CANDIDATE_SHA,
            '--runtime-root',str(root/'stage/runtime'),
            '--environment',str(root/'environment.original.json'),'--output',str(root/'child')]
        state['argv']=argv
        put(root/'LAUNCH_INTENT.json',canonical(dict(argv=argv,single_execution=True,
            timeout_seconds=CHILD_SECONDS,automatic_retry=False,created_unix=time.time())))
        state['launch_intent']=True
        for name in ('stdout','stderr'):
            path=root/('child.'+name+'.original.txt')
            fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            handles.append(os.fdopen(fd,'wb'))
        launch_started=time.monotonic()
        process=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=handles[0],stderr=handles[1],
            start_new_session=True,close_fds=True)
        state.update(launch_confirmed=True,child_pid=process.pid,child_started_monotonic=launch_started)
        put(root/'LAUNCH_RETURNED.json',canonical(dict(pid=process.pid,created_session=True)))
        try:
            state['child_exit']=process.wait(timeout=max(0.001,CHILD_SECONDS-(time.monotonic()-launch_started)))
        except BaseException as exc:
            fail(exc,'child-wait')
            cleanup_once(process,state['cleanup'])
            state['child_exit']=process.poll()
        if process.poll() is None or group_state(process.pid)!='absent':
            cleanup_once(process,state['cleanup'])
        state['child_writers_confirmed_stopped']=process.poll() is not None and group_state(process.pid)=='absent'
        state['child_seconds']=time.monotonic()-launch_started
        need(state['child_writers_confirmed_stopped'],'Child leader/group not confirmed absent; HOLD')
        summary=json.loads(read(root/'child/QUALIFICATION.json',FILE_CAP))
        state['child_qualification']=dict(completed=summary.get('completed'),passed=summary.get('passed'),
            case_count=summary.get('completed_case_count'),expected_rejections=summary.get('expected_rejections'))
        need(state['child_exit']==0 and summary.get('completed') is True and summary.get('passed') is True
             and summary.get('completed_case_count')==20 and summary.get('expected_rejections')==14
             and summary.get('actual_eval_CLI_qualified') is False,'Real child result/completion gate')
        state['passed']=True
    except BaseException as exc:
        fail(exc,'control')
    finally:
        if process is not None and (process.poll() is None or group_state(process.pid)!='absent'):
            cleanup_once(process,state['cleanup'])
        if process is not None:
            state['child_exit']=process.poll()
            state['child_writers_confirmed_stopped']=process.poll() is not None and group_state(process.pid)=='absent'
        elif not state['launch_intent']:
            state['child_writers_confirmed_stopped']=True
        for f in handles:
            try:f.flush();os.fsync(f.fileno());f.close()
            except BaseException as exc:fail(exc,'original-child-log-finalization')
        try:
            original_sources(candidate,runtime,environment,state['source_after'])
            need(state['source_after']==state['source_before'],'All input/source originals unchanged')
        except BaseException as exc:fail(exc,'source-input-postcheck')
        state['passed']=state['passed'] and not state['failures'] and state['child_writers_confirmed_stopped']
        state['control_before_pack_seconds']=time.monotonic()-started
        put(root/'CONTROL_EXECUTION.json',canonical(state))
    sealed=None
    archive_receipt_completed=False
    if state['child_writers_confirmed_stopped']:
        try:
            packing=time.monotonic()
            sealed=archive(root,zpath)
            sealed.update(packing_seconds=time.monotonic()-packing,control_passed=state['passed'],
                original_directory_retained=True,child_exit=state['child_exit'])
            put(zpath.with_name(zpath.name+'.receipt.json'),canonical(sealed))
            archive_receipt_completed=True
        except BaseException as exc:
            state['passed']=False
            fail(exc,'full-original-archive')
            put(root/'ARCHIVE_FAILURE.json',canonical(dict(failure=state['failures'][-1],
                partial_archive_retained=zpath.exists(),archive_receipt_completed=False,
                post_archive_failure_not_claimed_inside_prior_archive=True)))
    output=dict(passed=state['passed'] and not state['failures']
                    and sealed is not None and archive_receipt_completed,child_exit=state['child_exit'],
        child_writers_confirmed_stopped=state['child_writers_confirmed_stopped'],
        archive=sealed,archive_receipt_completed=archive_receipt_completed,
        failure_count=len(state['failures']),actual_eval_CLI_qualified=False,automatic_retry=False)
    print(json.dumps(output,sort_keys=True))
    raise SystemExit(0 if output['passed'] else 1)


if __name__=='__main__':
    main()
