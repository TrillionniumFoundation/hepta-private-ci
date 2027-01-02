"""Fixed-session continuation of actual034's original release command.

--check-host makes no Phone call. Only root invokes --run-once. All original
main/release/Phone/lock objects remain; only the typed history If is added.
The original business failure remains unchanged.
"""
import argparse, ast, hashlib, json, os, stat, sys, types
from pathlib import Path

ROOT = Path('/home/qq/hepta-razr-7981e29f-controller035-r1/fixed-n1-release034-r1')
SESSION = Path('/home/qq/hepta-razr-7981e29f-unified034-r1/controller-business034-r1/notes-r1/controller/sessions/acceptance034-notes-business-r1')
DRIVER = {'path': '/home/qq/hepta-razr-7981e29f-unified034-r1/controller-business034-r1/notes-r1/controller/ordinary_task_driver034_notes_wireless.py', 'bytes': 433313, 'sha256': '2fab1ed197ecdaec174f2a2216d4f31c34c28ffe3fb21f13675e03134aca4cc2'}
OVERLAY = {'path': str(ROOT/'source-r2/fixed_n1_history_overlay.py'), 'bytes': 5724, 'sha256': '93b67c17fc9e51977d85d7ca35e4fd2de4d6d5187264f8bfef1b0b31ad035bb7'}
VERIFIER = {'path': '/home/qq/hepta-razr-7981e29f-production035-r1/recovery-r1/current034-r3/verification-r1/verify_n1_recovery.py', 'bytes': 11255, 'sha256': 'a0f2d309e978b4e6b75caaca227bdc63ef99897f02401b884a8b47d1660380d4'}
TASK = '172b8cd90b3f45079a4ee307a19b426f'
GENERATION = '07ad343b-5470-4d4c-93b7-46497d3f92bf'
REQUEST = 'c349f035-5ad0-411b-8cf1-7981e29f0012'

def need(ok, why):
    if not ok: raise RuntimeError('FIXED_N1_RELEASE034_' + why)

def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()

def fingerprint(raw):
    return {'bytes':len(raw), 'sha256':hashlib.sha256(raw).hexdigest()}

def stable(path):
    path=Path(path); before=path.lstat()
    need(path.is_absolute() and path.resolve(strict=True)==path and stat.S_ISREG(before.st_mode)
         and before.st_nlink==1 and before.st_size<=2*1024*1024,'canonical bounded file')
    raw=path.read_bytes(); after=path.lstat()
    need(len(raw)==before.st_size and all(getattr(before,k)==getattr(after,k) for k in
         ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'input changed during read')
    return raw

def checked(ref):
    need(type(ref) is dict and set(ref)=={'path','bytes','sha256'},'closed frozen reference')
    raw=stable(ref['path']); need(fingerprint(raw)=={k:ref[k] for k in ('bytes','sha256')},'frozen input changed')
    return raw

def load(raw,path,name):
    value=types.ModuleType(name); value.__file__=str(path); sys.modules[name]=value
    exec(compile(raw,str(path),'exec'),value.__dict__)
    return value

def exclusive(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as f: f.write(raw); f.flush(); os.fsync(f.fileno())
    need(stable(path)==raw,'exclusive publication changed')

def check_host():
    need(not sys.flags.optimize,'assertions enabled')
    driver_raw,overlay_raw,verifier_raw=(checked(x) for x in (DRIVER,OVERLAY,VERIFIER))
    overlay=load(overlay_raw,OVERLAY['path'],'hepta_n1_exact_history_overlay')
    verifier=load(verifier_raw,VERIFIER['path'],'hepta_n1_strict_history_verifier')
    proof=verifier.verify()
    need(proof['schema']=='hepta.fixed-n1-final-host-verification.v1' and proof['passed'] is True
         and proof['phone_calls']==0 and proof['task_id']==TASK and proof['generation']==GENERATION
         and proof['request_id']==REQUEST and proof['original_business_failure_preserved'] is True
         and proof['previous_recovery_failure_preserved'] is True and proof['original_cleanup_known'] is False
         and proof['business_goal_satisfied'] is False,'exact completed historical recovery')
    revised,audit=overlay.apply(driver_raw.decode()); fn=overlay.one_function(ast.parse(revised))
    driver=load(driver_raw,DRIVER['path'],'hepta_n1_immutable_actual034_driver'); before=dict(driver.__dict__)
    need(overlay.CONSUMER_GLOBAL not in before and callable(driver.main) and callable(driver.release),
         'original entries and unused consumer binding')
    driver.__dict__[overlay.CONSUMER_GLOBAL]=verifier.consume
    exec(compile(ast.Module(body=[fn],type_ignores=[]),DRIVER['path'],'exec'),driver.__dict__)
    need(set(driver.__dict__)==set(before)|{overlay.CONSUMER_GLOBAL}
         and all(driver.__dict__[k] is v for k,v in before.items() if k!='general_reconcile'),
         'only reconciliation function and consumer binding may change')
    need(driver.__file__==DRIVER['path'],'original file identity')
    for ref in (DRIVER,OVERLAY,VERIFIER): checked(ref)
    result={'schema':'hepta.fixed-n1-release034-host-preflight.v1','passed':True,
        'original_driver':DRIVER,'overlay_source':OVERLAY,'strict_verifier':VERIFIER,
        'structural_overlay':audit,'history_verification':proof,
        'original_main_release_phone_and_lock_objects_preserved':True,
        'original_file_identity_preserved':True,'original_main_executed':False,'phone_calls':0}
    return driver,result

def entries():
    need(SESSION.resolve(strict=True)==SESSION and SESSION.is_dir(),'original session directory')
    return {x.name for x in SESSION.iterdir() if x.name.startswith('entry-') and x.name.endswith('-release')}

def run_once():
    driver,preflight=check_host()
    need(ROOT.resolve(strict=True)==ROOT and ROOT.is_dir() and not (ROOT/'RESULT.json').exists(),
         'prepared fixed once directory without a prior result')
    before=entries(); argv=[DRIVER['path'],'release','--session',str(SESSION)]
    selfref={'path':str(Path(__file__).resolve()),**fingerprint(stable(Path(__file__).resolve()))}
    exclusive(ROOT/'RELEASE-ONCE.claim',encoded({'schema':'hepta.fixed-n1-release034-once-claim.v1',
        'task_id':TASK,'generation':GENERATION,'request_id':REQUEST,'wrapper':selfref,
        'driver':DRIVER,'overlay':OVERLAY,'verifier':VERIFIER,'argv':argv,'automatic_retry':False}))
    result={'schema':'hepta.fixed-n1-release034-once.v1','scope':'ORIGINAL_RELEASE_INVOCATION_EXIT_STATUS',
        'passed':False,'claim_created':True,'automatic_retry':False,'wrapper':selfref,'argv':argv,
        'host_preflight':preflight,'original_main_attempted':False,'original_exit_code':None,
        'error':None,'new_release_entries':[],'additional_phone_commands':0,
        'original_driver_source_rewritten':False,'original_business_result_rewritten':False,
        'business_success_claimed':False,'outer_owner_release_must_be_checked_in_original_entry':True}
    saved_argv=sys.argv; code=1
    try:
        for ref in (DRIVER,OVERLAY,VERIFIER): checked(ref)
        sys.argv=argv; result['original_main_attempted']=True
        value=driver.main(); need(type(value) is int,'original main return type'); code=value
    except SystemExit as error:
        code=error.code if type(error.code) is int else 0 if error.code is None else 1
        if code: result['error']='original SystemExit: '+str(error.code)
    except BaseException as error:
        result['error']=type(error).__name__+': '+str(error); code=1
    finally:
        sys.argv=saved_argv; result['original_exit_code']=code
        try:
            result['new_release_entries']=sorted(entries()-before)
            for ref in (DRIVER,OVERLAY,VERIFIER): checked(ref)
            result['sources_unchanged_after_original_main']=True
        except BaseException as error:
            result['postcondition_error']=type(error).__name__+': '+str(error); code=1
        result['passed']=code==0 and result['error'] is None
        exclusive(ROOT/'RESULT.json',encoded(result))
    print(json.dumps({'schema':result['schema'],'passed':result['passed'],
        'original_exit_code':result['original_exit_code'],'new_release_entries':result['new_release_entries'],
        'result':{'path':str(ROOT/'RESULT.json'),**fingerprint(stable(ROOT/'RESULT.json'))}},sort_keys=True))
    return code

def main():
    parser=argparse.ArgumentParser(); modes=parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--check-host',action='store_true'); modes.add_argument('--run-once',action='store_true')
    args=parser.parse_args()
    if args.check_host:
        _,result=check_host(); print(json.dumps(result,ensure_ascii=False,sort_keys=True)); return 0
    return run_once()

if __name__=='__main__': raise SystemExit(main())
