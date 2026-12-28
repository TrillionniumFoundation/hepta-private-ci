"""Separate bounded planning and Actor stages. No retry or extra candidate."""
from pathlib import Path
import argparse,hashlib,json,os,resource,signal,sys,time,traceback
def sha(raw):return hashlib.sha256(raw).hexdigest()
def need(ok,text):
    if not ok:raise ValueError(text)

def main():
    signal.setitimer(signal.ITIMER_PROF,0)
    ap=argparse.ArgumentParser();ap.add_argument('--protocol',required=True);ap.add_argument('--protocol-sha256',required=True)
    ap.add_argument('--stage',choices=('planning','audit'),required=True);ap.add_argument('--imports-sha256')
    a=ap.parse_args();raw=Path(a.protocol).read_bytes();need(sha(raw)==a.protocol_sha256,'frozen protocol')
    p=json.loads(raw);p['_protocol_sha256']=a.protocol_sha256;payload=Path(a.protocol).resolve().parent
    need(p['schema']=='hepta.closed2241-joint-Q147-once.v1','schema')
    limits=p['limits'][a.stage]
    resource.setrlimit(resource.RLIMIT_CPU,(limits['CPU_seconds_hard'],limits['CPU_seconds_hard']))
    resource.setrlimit(resource.RLIMIT_AS,(limits['AS_bytes'],limits['AS_bytes']))
    signal.signal(signal.SIGALRM,lambda *_: (_ for _ in ()).throw(TimeoutError('frozen stage wall budget')))
    signal.alarm(limits['wall_seconds']);os.sched_setaffinity(0,set(p['original_affinity']))
    need(sorted(os.sched_getaffinity(0))==list(range(48)),'original affinity0..47')
    need(sys.flags.isolated and sys.dont_write_bytecode,'isolated no-bytecode execution')
    need(all(os.environ.get(k)==v for k,v in p['thread_environment'].items()),'fixed thread environment')
    for pin in p['source_pins'].values():
        src=payload/pin['path'];b=src.read_bytes()
        need(src.is_file() and not src.is_symlink() and (len(b),sha(b))==(pin['bytes'],pin['sha256']),'source '+pin['path'])
    root=Path(p['execution_root']);space=os.statvfs(root)
    need(space.f_bavail*space.f_frsize>=p['minimum_free_bytes'],'disk gate')
    out=root/a.stage;out.mkdir(exist_ok=False);sys.path.insert(0,str(payload/'source'))
    from io2241 import save,stable_read,LEDGER,finish_manifest
    counts={'new_optimizer':0,'new_backward':0,'new_Actor_calls_started':0,'new_Actor_calls_completed':0,
        'new_head_forward_completed':0,'new_value_DP':0,'new_Boolean_DP':0,'new_entropy':0,'new_worlds':0,
        'new_checkpoints':0,'new_policy_selection':0,'numerical_endpoints_returned':0,'new_native_calls':0}
    start=time.monotonic();cpu=time.process_time();code=1
    save(out,'CLAIM.json',{'stage':a.stage,'protocol_sha256':a.protocol_sha256,'automatic_retry':False,'counts':counts.copy()})
    def origins():
        for module in p['qualified_local_module_origins']:
            if module in sys.modules:
                need(Path(sys.modules[module].__file__).resolve()==(payload/'source'/(module+'.py')).resolve(),'import origin '+module)
    try:
        for role,pin in p['declarations'].items():stable_read(payload/pin['path'],pin,'declaration '+role)
        if a.stage=='planning':
            need(a.imports_sha256 is None,'no planning import')
            import plan_once as worker
            origins();result=worker.run(p,payload,out,counts)
        else:
            need(a.imports_sha256 is not None,'audit snapshot required')
            imports_raw=(root/'AUDIT_IMPORTS_FROZEN.json').read_bytes()
            need(sha(imports_raw)==a.imports_sha256,'sequential candidate import')
            import verify_closed2241 as worker
            origins();result=worker.run(p,payload,out,counts,json.loads(imports_raw))
        origins();code=0
    except BaseException as e:
        result={'status':'FAILED_STAGE_PRESERVED_NO_RETRY','stage':a.stage,'error':repr(e),'traceback':traceback.format_exc(),
            'stored_gate':False,'audit_eligible':False,'offline_policy_realization_qualified':False,
            'selected_sha256':p['BP4_sha256'],'live_model_mutated':False}
    result.update(protocol_sha256=a.protocol_sha256,counts=counts.copy(),CPU_seconds=time.process_time()-cpu,
                  wall_seconds=time.monotonic()-start,maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    name='PLAN_RESULT.json' if a.stage=='planning' else 'AUDIT_RESULT.json'
    pin=save(out,name,result);save(out,'READ_LEDGER.json',{'files':LEDGER});finish_manifest(out)
    print(json.dumps({'stage':a.stage,'status':result['status'],'result':pin,'counts':counts,
        'stored_gate':result.get('stored_gate'),'offline_policy_realization_qualified':result.get('offline_policy_realization_qualified')},sort_keys=True),flush=True)
    return code

if __name__=='__main__':raise SystemExit(main())
