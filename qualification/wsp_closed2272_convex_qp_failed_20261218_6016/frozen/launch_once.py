"""Create-only one QP and the frozen conditional diagnostic branch; no Actor."""
from pathlib import Path
import hashlib,json,os,resource,signal,subprocess,sys,time,traceback
START=time.monotonic();CPU=time.process_time();CHILD=None
def need(ok,why):
    if not ok:raise ValueError(why)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(value):return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def write(path,value):
    with path.open('xb') as f:f.write(canonical(value));f.flush();os.fsync(f.fileno())
def pin(path):
    raw=path.read_bytes();return {'path':str(path),'bytes':len(raw),'sha256':sha(raw)}
def expire(*_):raise TimeoutError('bounded two-stage supervisor wall175/CPU10')
def stop_child():
    if CHILD is not None and CHILD.poll() is None:os.killpg(CHILD.pid,signal.SIGKILL);CHILD.wait(timeout=5)
def check_pin(item):
    p=Path(item['path']);need(p.is_file() and not p.is_symlink(),'regular exact input/source')
    b=p.read_bytes();need((len(b),sha(b))==(item['bytes'],item['sha256']),'all frozen pins')
need(len(sys.argv)==3,'protocol path and SHA')
path=Path(sys.argv[1]);raw=path.read_bytes();need(sha(raw)==sys.argv[2],'frozen protocol identity')
P=json.loads(raw);need(P['schema']=='hepta.closed2272-convex-QP-and-conditional-outer.v1','new version only')
ROOT=Path(P['execution_root']);need(not ROOT.exists(),'unique create-only scientific identity')
need(P['limits']=={'each_worker_CPU_seconds_hard':60,'each_worker_wall_seconds':75,
 'each_worker_AS_bytes':536870912,'each_worker_file_size_bytes':16777216,
 'supervisor_CPU_timer_seconds':10,'supervisor_CPU_seconds_hard':130,'supervisor_wall_seconds':175,
 'minimum_free_bytes':33554432,'affinity':[0]},'frozen exact budgets')
space=os.statvfs(ROOT.parent);need(space.f_bavail*space.f_frsize>=33554432,'32MiB free-space gate before claim')
for item in list(P['source_pins'].values())+list(P['inputs'].values())+[P['numeric_profile']]:check_pin(item)
need(P['source_pins']['launcher']['sha256']==sha(Path(__file__).read_bytes()),'actual launcher hash')
resource.setrlimit(resource.RLIMIT_CPU,(130,130));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
signal.signal(signal.SIGPROF,expire);signal.setitimer(signal.ITIMER_PROF,10)
signal.signal(signal.SIGALRM,expire);signal.alarm(175)
ROOT.mkdir(mode=0o700);(ROOT/'qp_output').mkdir()
write(ROOT/'LAUNCH_CLAIM.json',{'protocol_sha256':sha(raw),'explicit_QP_run_calls_maximum':1,
 'conditional_LP_calls_maximum':1,'new_finite_F32_candidates_maximum':1,
 'new_Actor_DP_native_backward_worlds':0,'automatic_scientific_retry':False,
 'original_2241_failure_and_theorem_unchanged':True,'newly_exposed_design_not_generalization':True,
 'worker_hard_limits_survive_parent_disconnect':'CPU/AS/wall independently installed; no PDEATHSIG claim'})

def child_stage(name,source_key):
    global CHILD
    CHILD=None
    argv=[P['python_executable'],'-I','-B',P['source_pins'][source_key]['path'],str(path),sha(raw)]
    before=resource.getrusage(resource.RUSAGE_CHILDREN);start=time.monotonic();error=None
    write(ROOT/(name+'_REQUEST_FROZEN.json'),{'argv':argv,'protocol_sha256':sha(raw),'one_child_only':True})
    try:
        with (ROOT/(name+'.stdout')).open('xb') as out,(ROOT/(name+'.stderr')).open('xb') as err:
            CHILD=subprocess.Popen(argv,cwd=str(ROOT),env={**os.environ,**P['thread_environment']},
                stdout=out,stderr=err,start_new_session=True)
            code=CHILD.wait(timeout=80)
    except BaseException as e:
        error={'error':repr(e),'traceback':traceback.format_exc()};stop_child()
        code=CHILD.returncode if CHILD is not None else None
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt={'protocol_sha256':sha(raw),'argv':argv,'pid':CHILD.pid if CHILD is not None else None,
        'exit_code':code,'error':error,'wall_seconds':time.monotonic()-start,
        'child_CPU_seconds':after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
        'rusage_children_cumulative_maxrss_KiB':after.ru_maxrss,'automatic_retry':False,
        'stdout':pin(ROOT/(name+'.stdout')),'stderr':pin(ROOT/(name+'.stderr'))}
    output=ROOT/('qp_output' if name=='QP' else 'outer_output')
    for file in ('RESULT.json','OUTPUT_MANIFEST.json'):
        if (output/file).is_file():receipt[file]=pin(output/file)
    write(ROOT/(name+'_EXECUTION_RECEIPT.json'),receipt)
    return receipt

def checked_result(folder):
    out=ROOT/folder;manifest=json.loads((out/'OUTPUT_MANIFEST.json').read_bytes())
    need(manifest['protocol_sha256']==sha(raw),'same stage protocol')
    for entry in manifest['files']:
        target=out/entry['path'];need(target.parent==out and target.is_file() and not target.is_symlink(),'bounded flat stage output')
        value=target.read_bytes();need((len(value),sha(value))==(entry['bytes'],entry['sha256']),'stage output content identity')
    return json.loads((out/'RESULT.json').read_bytes())

answer={'protocol_sha256':sha(raw),'QP_started':False,'outer_LP_started':False,'stored_gate':False,
 'original_Actor_gate':'PENDING','candidate_adopted':False,'infeasibility_proved':False,
 'selected_checkpoint_sha256':P['inputs']['BP4']['sha256'],'automatic_retry':False}
exit_code=0
try:
    answer['QP_started']=True;qrec=child_stage('QP','qp_worker')
    answer['QP_execution_receipt']=pin(ROOT/'QP_EXECUTION_RECEIPT.json')
    if qrec['exit_code']!=0:
        answer['status']='QP_TECHNICAL_OR_RESOURCE_FAILURE_NO_AUTOMATIC_OUTER';exit_code=1
    else:
        q=checked_result('qp_output')
        need(q['status']=='COMPLETE_QUALIFIED_QP_ATTEMPT' and not q['technical_failure'],'normal qualified single-QP return')
        need(q['counts']['explicit_QP_run_calls']==q['counts']['completed_QP_returns']==1,'one QP run and return')
        answer['stored_gate']=q['stored_gate'];answer['candidate']=q['candidate']
        answer['infeasibility_proved']=q['infeasibility_proved'];answer['QP_counts']=q['counts']
        if q['stored_gate']:
            need(q['audit_eligible'] and not q['conditional_outer_LP_eligible'] and not q['infeasibility_proved'],'stored success branch')
            answer['status']='STORED_Q147_FEASIBLE_PENDING_ORIGINAL_ACTOR2272_AUDIT'
        elif q['infeasibility_proved']:
            need(not q['conditional_outer_LP_eligible'],'same-dual separation branch')
            answer['status']='FIXED2272_F32_ORIGINAL_R4_INFEASIBLE_BY_QP_DUAL_REUSE'
        else:
            need(q['conditional_outer_LP_eligible'],'frozen necessary-only conditional branch')
            space=os.statvfs(ROOT);need(space.f_bavail*space.f_frsize>=33554432,'same32MiB pre-outer storage gate')
            (ROOT/'outer_output').mkdir();answer['outer_LP_started']=True
            orec=child_stage('OUTER','outer_worker');answer['outer_execution_receipt']=pin(ROOT/'OUTER_EXECUTION_RECEIPT.json')
            if orec['exit_code']!=0:
                answer['status']='OUTER_DIAGNOSTIC_TECHNICAL_OR_RESOURCE_FAILURE';exit_code=1
            else:
                o=checked_result('outer_output');answer['outer_counts']=o['counts']
                answer['infeasibility_proved']=o['infeasibility_proved']
                answer['status']=o['status']
except BaseException as e:
    stop_child();exit_code=1;answer['status']='SUPERVISOR_FAILED_CLOSED'
    answer['error']={'error':repr(e),'traceback':traceback.format_exc()}
finally:signal.alarm(0);signal.setitimer(signal.ITIMER_PROF,0)
answer.update({'supervisor_CPU_seconds':time.process_time()-CPU,'wall_seconds':time.monotonic()-START,
    'maximum_explicit_numerical_solver_calls':2,'original_Actor_value_DP_backward_native_worlds':0,
    'no_claim_of_global_F32_optimum':True,'scope':'Fixed2272 exposed-state realization only; no actor audit or adoption in this envelope.'})
write(ROOT/'EXECUTION_RECEIPT.json',answer)
print(json.dumps(answer,sort_keys=True),flush=True)
raise SystemExit(exit_code)
