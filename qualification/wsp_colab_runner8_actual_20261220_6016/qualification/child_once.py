"""One bounded new-path fixture suite; no real SDK, account or cloud access."""
import os,sys,time
sys.dont_write_bytecode=True
sys.stderr.write('CHUNK_RUNNER_CONTRACT_CHILD_EARLIEST_ENTRY\n');sys.stderr.flush()
import hashlib,json,resource,traceback,unittest
from pathlib import Path

def save(path,value):
    raw=(json.dumps(value,sort_keys=True,indent=2)+'\n').encode()
    with path.open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())

def main():
    protocol_path=Path(sys.argv[1]).resolve();raw=protocol_path.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==sys.argv[2]
    p=json.loads(raw);source=protocol_path.parent;out=Path.cwd().resolve()
    assert out==Path(p['execution_directory']) and p['case_count']==8
    save(out/'CHILD_ENTERED.json',{'pid':os.getpid(),'monotonic_ns':time.monotonic_ns()})
    limits={resource.RLIMIT_CPU:(5,6),resource.RLIMIT_AS:(268435456,268435456),
            resource.RLIMIT_FSIZE:(4194304,4194304),resource.RLIMIT_NOFILE:(64,64),resource.RLIMIT_CORE:(0,0)}
    assert all(resource.getrlimit(k)==v for k,v in limits.items())
    assert len(os.sched_getaffinity(0))==1 and os.getpriority(os.PRIO_PROCESS,0)==15
    for name,pin in p['files'].items():
        body=(source/name).read_bytes()
        assert len(body)==pin['bytes'] and hashlib.sha256(body).hexdigest()==pin['sha256'],name
    save(out/'CHILD_PINS_AND_PROFILE.json',{'files':p['files'],'cpu':[5,6],'AS_bytes':268435456,
         'wall_seconds_parent_limit':15,'affinity':sorted(os.sched_getaffinity(0)),'nice':15})
    denied=[]
    def audit(event,args):
        if event.startswith('socket.') or event in {'subprocess.Popen','os.system','os.fork','os.posix_spawn','os.exec'}:
            denied.append(event);raise PermissionError('functional fixture forbids network/process')
        if event=='import' and args and str(args[0]).split('.',1)[0] in {
            'colab_cli','requests','google','googleapiclient','httpx','boto3','numpy','scipy','torch'}:
            denied.append('SDK/numeric import');raise PermissionError('SDK/numeric import forbidden')
        if event=='open' and args and isinstance(args[0],(str,bytes)):
            path=os.fsdecode(args[0])
            if path.startswith('/home/qian-qi/') or '/.hepta-colab-' in path or '/.config/' in path:
                denied.append('account path');raise PermissionError('account files forbidden')
    sys.addaudithook(audit)
    sys.path[:0]=[str(source/'source'),str(source)]
    import test_runner_chunk_contract as tests
    assert tests.CASE_NAMES==tuple(p['case_names'])
    cases=out/'cases';cases.mkdir(mode=0o700);tests.CASE_ROOT=cases
    class Result(unittest.TextTestResult):
        def startTest(self,test):
            self.current={'case':test._testMethodName,'started':True,'completed':False,
                          'start_cpu':time.process_time(),'start_monotonic':time.monotonic()}
            save(out/(test._testMethodName+'.started.json'),self.current)
            super().startTest(test)
        def addSuccess(self,test):self.current['outcome']='passed';super().addSuccess(test)
        def addFailure(self,test,err):self.current['outcome']='failed';super().addFailure(test,err)
        def addError(self,test,err):self.current['outcome']='error';super().addError(test,err)
        def addSkip(self,test,reason):self.current['outcome']='skipped';super().addSkip(test,reason)
        def stopTest(self,test):
            self.current.update(completed=True,cpu_seconds=time.process_time()-self.current['start_cpu'],
                                wall_seconds=time.monotonic()-self.current['start_monotonic'])
            save(out/(test._testMethodName+'.completed.json'),self.current)
            super().stopTest(test)
    suite=unittest.TestSuite(tests.NewRunnerContract(name) for name in p['case_names'])
    started=time.monotonic();cpu=time.process_time()
    result=unittest.TextTestRunner(verbosity=2,resultclass=Result,failfast=True).run(suite)
    after={}
    for name,pin in p['files'].items():
        body=(source/name).read_bytes();after[name]={'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
        assert after[name]==pin
    ok=result.wasSuccessful() and result.testsRun==8 and not denied
    save(out/'RESULT.json',{'schema':'hepta.private-chunk-runner-contract-functional-result.v1','passed':ok,
         'tests_started':result.testsRun,'failure_count':len(result.failures),'error_count':len(result.errors),
         'skipped_count':len(result.skipped),'CPU_seconds':time.process_time()-cpu,
         'wall_seconds':time.monotonic()-started,'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
         'denied_attempts':denied,'input_pins_unchanged':True,'files_after':after,
         'real_SDK_calls':0,'network_calls':0,'cloud_allocations':0,'science_calls':0,
         'production_installs':0,'old_qualifications_repeated':0})
    return 0 if ok else 2

if __name__=='__main__':
    try:sys.exit(main())
    except BaseException as exc:
        if isinstance(exc,SystemExit):raise
        traceback.print_exc();sys.exit(2)
