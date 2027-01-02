"""Finite child exits under the actual GitHub bash flags; no probe is rerun."""
from pathlib import Path
import hashlib,json,os,resource,signal,subprocess,sys,time
START=time.monotonic();CPU=time.process_time();root=Path(__file__).parent
resource.setrlimit(resource.RLIMIT_CPU,(10,15));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20));resource.setrlimit(resource.RLIMIT_FSIZE,(2<<20,2<<20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.signal(signal.SIGXCPU,signal.SIG_DFL);signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU});signal.alarm(30)
assert sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def save(path,value):
    raw=(json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return pin(raw)
freeze_raw=(root/'SOURCE_FREEZE_R0.json').read_bytes();freeze=json.loads(freeze_raw);before={}
for item in freeze['files']:
    raw=(root/item['path']).read_bytes();assert pin(raw)=={k:item[k] for k in ('bytes','sha256')};before[item['path']]=raw
out=root/'attempt_r0';out.mkdir(mode=0o700)
save(out/'INTENT.json',{'freeze':pin(freeze_raw),'source_files':freeze['files'],'cases':10,'actual_probe_calls':0,'no_retries':True,'CPU_seconds':[10,15],'AS_bytes':256<<20,'alarm_seconds':30,'per_child_timeout_seconds':3})
results=[]
for label in ('original','repaired'):
    for code in (0,1,2,124,137):
        case=out/(label+'-'+str(code));case.mkdir();work=case/'probe-1-1';work.mkdir()
        env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','LC_ALL':'C.UTF-8','RUNNER_TEMP':str(case),'OBSERVATION_PREFIX':'probe','GITHUB_RUN_ID':'1','MOCK_CHILD':str(root/'finite_child.sh'),'MOCK_CODE':str(code)}
        argv=['/usr/bin/bash','--noprofile','--norc','-e','-o','pipefail',str(root/(label+'_finite_child_body.sh'))]
        save(case/'REQUEST.json',{'argv':argv,'env':env,'timeout_seconds':3,'prescribed_child_exit':code});start=time.monotonic()
        with (case/'shell.stdout').open('xb') as stdout,(case/'shell.stderr').open('xb') as stderr:
            child=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,env=env,close_fds=True)
            try:rc=child.wait(timeout=3)
            except BaseException:child.kill();child.wait(timeout=2);raise
        assert rc==code
        observed=(work/'probe.stdout').read_bytes();err=(work/'probe.stderr').read_bytes()
        assert observed==('stdout:'+str(code)+'\n').encode() and err==('stderr:'+str(code)+'\n').encode()
        assert (case/'shell.stdout').read_bytes()==b'' and (case/'shell.stderr').read_bytes()==b''
        saved=work/'PROBE_EXIT_CODE.txt';assert saved.exists()==(label=='repaired' or code==0)
        raw=saved.read_bytes() if saved.exists() else None;assert raw is None or raw==(str(code)+'\n').encode()
        row={'label':label,'prescribed_child_exit':code,'actual_shell_exit':rc,'shell_pid':child.pid,'child_reaped':True,'exit_file_present':saved.exists(),'exit_file':pin(raw) if raw is not None else None,'probe_stdout':pin(observed),'probe_stderr':pin(err),'elapsed_seconds':time.monotonic()-start,'actual_probe_calls':0}
        save(case/'RESULT.json',row);results.append(row)
assert all((root/name).read_bytes()==raw for name,raw in before.items())
assert (root/'SOURCE_FREEZE_R0.json').read_bytes()==freeze_raw
report={'schema':'hepta.act.probe-shell-capture.actual.r0','status':'passed','cases':results,'original_success_exit_recorded':1,'original_nonzero_exit_records_missing':4,'repaired_all_exit_records_exact':5,'actual_original_probe_or_collector_reexecutions':0,'child_codes_are_prescribed_not_real_timeout_or_signal':True,'elapsed_seconds':time.monotonic()-START,'CPU_seconds':time.process_time()-CPU,'RSS_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
result=save(out/'RESULT.json',report);save(out/'CLOSED.json',{'result':result,'freeze':pin(freeze_raw),'original_probe_reruns':0})
print(json.dumps({'status':'passed','original_missing':4,'repaired_exact':5,'runs':10,'result':result,'elapsed_seconds':report['elapsed_seconds']},sort_keys=True))
