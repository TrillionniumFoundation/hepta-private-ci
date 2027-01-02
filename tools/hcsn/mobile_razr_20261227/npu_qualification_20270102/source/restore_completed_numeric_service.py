#!/usr/bin/env python3
"""Exact once service recovery after native completion; original failure is immutable."""
from pathlib import Path
import argparse, hashlib, json, os, re, stat, sys, time
OWN=Path('/home/qq/hepta-razr-7981e29f-npu-grouped-r1')
ROOT=Path('/home/qq/hepta-razr-d1b5e200-npu-groups-r1')
WAIT=OWN/'run_qualification_wait8.py'
WAIT_SHA='86c9ba53e37456e7943efbc3758eda365ff57b320ea10743f7a117baf48e76c3'
PKG='org.trillionnium.hepta.local'
HEPTA=PKG+'/'+PKG+'.HeptaAccessibilityService'
LABEL='Hepta 手机助手'
SCHEMA='hepta.numeric-instrumentation.completed-leg.v1'

def need(ok,why):
    if not ok: raise RuntimeError(why)

def read_source(path,digest):
    a=path.lstat(); raw=path.read_bytes(); b=path.lstat()
    need(path.is_absolute() and path.resolve()==path and stat.S_ISREG(a.st_mode) and a.st_nlink==1
         and all(getattr(a,k)==getattr(b,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns'))
         and hashlib.sha256(raw).hexdigest()==digest,'exact canonical source')
    return raw

def load_original():
    ns={'__name__':'checked_wait8','__file__':str(WAIT)}
    exec(compile(read_source(WAIT,WAIT_SHA),str(WAIT),'exec'),ns)
    d,sources=ns['load_driver'](ns['checked_parent']())
    import accessibility_contract as access
    return d,access,ns,sources

def drop_exact_token(raw):
    need(type(raw)is str and raw.endswith('\n') and raw.count('\n')==1 and '\r'not in raw
         and raw[:-1]==raw[:-1].strip(),'one exact complete setting line')
    tokens=raw[:-1].split(':')
    need(tokens.count(HEPTA)==1 and len(tokens)>1,'one exact Hepta token and another service retained')
    return ':'.join(x for x in tokens if x!=HEPTA)+'\n'

def sections_ok(before,after,allow_hepta=True):
    need(sorted(x for x in before['binding']['bound_labels'] if x!=LABEL)
         ==sorted(x for x in after['binding']['bound_labels'] if x!=LABEL),'other actual bound service changed')
    for k in ('binding_section','crashed_section'):
        need(before['binding'][k]=='','no original transitional service')
        need(after['binding'][k] in (('','{'+HEPTA+'}') if allow_hepta else ('',)),
             'other transition or crash changed')

def plan(before,after,completion,access):
    access.before_required(before)
    need(all(completion.get(k)is True for k in ('original_instrumentation_finished',
         'original_instrumentation_process_absent','native_cleanup_known'))
         and completion.get('probe_entry_excluded')is False,'positive native cleanup and original exit')
    need(before['settings']==after['settings'],'both users original settings must match byte for byte')
    sections_ok(before,after)
    if after['binding']['hepta_bound']:
        access.final_required(before,after); sections_ok(before,after,False); return None
    need(after['binding']['binding_section']=='' and after['binding']['crashed_section']=='{'+HEPTA+'}'
         and after['binding']['hepta_service_records']==[]
         and after['binding']['enabled_components']==before['binding']['enabled_components'],
         'only the exact original Hepta crash without Binder is recoverable')
    return drop_exact_token(before['settings']['0:enabled_accessibility_services'])

def removed_settings(before,s,dropped):
    old=before['settings']
    need(s['0:enabled_accessibility_services']==dropped,'exact single-token removal')
    allowed={old['10:enabled_accessibility_services']}
    if old['10:enabled_accessibility_services']==old['0:enabled_accessibility_services']: allowed.add(dropped)
    need(s['10:enabled_accessibility_services'] in allowed,'only profile alias may mirror same removal')
    for user in (0,10):
        k=str(user)+':accessibility_enabled'; need(s[k]==old[k],'global flag changed')

def intermediate(before,observed,dropped):
    removed_settings(before,observed['settings'],dropped)
    sections_ok(before,observed)
    b=set(before['binding']['enabled_components'])
    need(set(observed['binding']['enabled_components']) in (b,b-{HEPTA}),'other manager enabled component changed')

def compensate_once(phone,before,dropped,report,access,error):
    """On a failed observation, restore only a positively recognized removed value."""
    report['primary_error']=type(error).__name__+': '+str(error)
    report['compensation_attempted']=False
    if not report['remove_attempted'] or report['add_attempted']:
        report['compensation_outcome']='NO_SECOND_ADD_OR_NO_REMOVAL'; return
    import subprocess
    if isinstance(error,subprocess.TimeoutExpired):
        report['compensation_outcome']='TRANSPORT_COMPLETION_UNKNOWN_NO_OVERLAPPING_WRITE'; return
    try:
        observed=access.settings(phone,'service-reset-compensation-fresh')
        if observed==before['settings']:
            report['compensation_outcome']='ORIGINAL_BYTES_ALREADY_OBSERVED'; return
        removed_settings(before,observed,dropped)
        report['compensation_attempted']=True; report['add_attempted']=True
        phone.call('service-reset-compensating-add-once',['settings','--user','0','put','secure',
                   'enabled_accessibility_services',before['settings']['0:enabled_accessibility_services'][:-1]])
        current=access.settings(phone,'service-reset-compensation-after')
        need(current==before['settings'],'compensating original bytes not observed')
        report['compensation_outcome']='ORIGINAL_SETTING_BYTES_RESTORED_ONCE_NO_SUCCESS_CERTIFICATION'
    except BaseException as failed:
        report['compensation_error']=type(failed).__name__+': '+str(failed)
        report['compensation_outcome']='NOT_PROVEN_NO_FURTHER_WRITE'

def process_absent(raw,pid):
    need(len(raw)<=1048576,'bounded complete ps'); rows=raw.decode('utf-8','strict').splitlines()
    need(rows and rows[0].split()==['UID','PID','ARGS'],'actual ps header, never error output')
    parsed=[x.split(None,2) for x in rows[1:]]
    need(parsed and all(len(x)==3 and x[1].isdigit() for x in parsed),'complete actual ps rows')
    ids=[int(x[1]) for x in parsed]; need(len(ids)==len(set(ids)),'unique process IDs')
    return pid not in ids

def fresh_exit(phone,pid):
    # Caller verifies the original positive AM completion receipt separately.
    # Android16 rejects "dumpsys activity instrumentation" with rc0; never use it.
    for i in range(6):
        raw,_=phone.call('completed-original-process-'+str(i),['ps','-A','-o','UID,PID,ARGS'])
        if process_absent(raw,pid):
            return {'original_instrumentation_finished':True,'original_instrumentation_process_absent':True,
                    'native_cleanup_known':True,'probe_entry_excluded':False,
                    'finished_proof':'positive original AM completion receipt plus original PID absent',
                    'unsupported_activity_instrumentation_dump_used':False}
        if i<5: time.sleep(0.25)
    raise RuntimeError('original instrumented process still present')

def restore_once(phone,before,completion,access=None):
    if access is None: import accessibility_contract as access
    from operator_common import checked
    after,ref=access.snapshot(phone,'service-reset-initial'); dropped=plan(before,after,completion,access)
    r={'schema':'hepta.qualification-accessibility-recovery.v1','passed':False,
       'method':'completed-instrumentation-original-token-reset.v1','initial_observation':ref,
       'completion':completion,'maximum_setting_writes':2,'remove_attempted':False,'add_attempted':False,
       'user10_written':False,'global_accessibility_flag_written':False,
       'other_tokens_reordered_or_deduplicated':False,'new_instrumentation_started':False,'observations':[]}
    phone.result['service_reset_progress']=r
    if dropped is not None:
        inv_ref=phone.result['invocation']; inv=json.loads(checked(inv_ref)); nonce=inv['args']['nonce']
        need(re.fullmatch('[0-9a-f]{32}',nonce)is not None,'original exact invocation nonce')
        claim=OWN/('service-reset-'+nonce+'.claim.json')
        intent={'schema':'hepta.completed-numeric-service-reset-claim.v1','invocation':inv_ref,
                'phone_boot':phone.cfg['phone_boot'],'component':HEPTA,'user':0,'before':before['settings'],
                'dropped_user0':dropped,'restored_user0':before['settings']['0:enabled_accessibility_services'],
                'maximum_setting_writes':2,'automatic_retry':False,'operation_output':str(phone.out)}
        access.put(claim,access.encoded(intent))  # O_EXCL, fixed across output names.
        r['exclusive_claim']=access.pin(claim); access.put(phone.out/'SERVICE-RESET-INTENT.json',access.encoded(intent))
        need(access.settings(phone,'service-reset-before-remove')==after['settings'],'settings changed before removal')
        try:
            r['remove_attempted']=True
            phone.call('service-reset-remove-once',['settings','--user','0','put','secure','enabled_accessibility_services',dropped[:-1]])
            cleared=False
            for i in range(8):
                middle,ref=access.snapshot(phone,'service-reset-disabled-'+str(i)); r['observations'].append(ref)
                intermediate(before,middle,dropped)
                cleared=(HEPTA not in middle['binding']['enabled_components']
                         and middle['binding']['crashed_section']=='' and middle['binding']['binding_section']==''
                         and LABEL not in middle['binding']['bound_labels'] and middle['binding']['hepta_service_records']==[])
                if cleared: break
                if i<7: time.sleep(0.25)
            r['crash_clear_observed_before_add']=cleared
            need(access.settings(phone,'service-reset-before-add')==middle['settings'],'settings changed before exact restoration')
            r['add_attempted']=True
            phone.call('service-reset-add-once',['settings','--user','0','put','secure','enabled_accessibility_services',
                       before['settings']['0:enabled_accessibility_services'][:-1]])
            # If clear was never observed, still restore the original setting once,
            # but refuse to certify a completed reset or dispatch a second removal.
            need(cleared,'original setting restored but disabled/clear transition was not observed')
        except BaseException as error:
            compensate_once(phone,before,dropped,r,access,error)
            raise
    for i in range(8):
        observed,ref=access.snapshot(phone,'service-reset-rebound-'+str(i)); r['observations'].append(ref)
        need(observed['settings']==before['settings'],'both users final original bytes not restored')
        sections_ok(before,observed)
        if observed['binding']['hepta_bound']:
            sections_ok(before,observed,False); access.final_required(before,observed)
            r.update(passed=True,actual_bound_service_verified=True,original_components_restored=True,
                     original_settings_byte_identical=True,final_observation=ref)
            path=phone.out/'ACCESSIBILITY-RECOVERY.json'; access.put(path,access.encoded(r)); return access.pin(path)
        if i<7: time.sleep(0.25)
    raise RuntimeError('no actual Binder rebind after one remove/add sequence')

def load_failure(d,access,ref):
    checked,decode,pin=d['checked'],d['decode'],d['pin']; old=decode(checked(ref)); folder=Path(ref['path']).parent
    need(folder.parent==ROOT and Path(ref['path']).name=='RESULT.json','original numeric directory')
    need(old['schema']=='hepta.numeric-instrumentation.phone-leg.v2' and old['passed']is False
         and old['numeric_qualification_passed']is False and old['preflight_only']is False
         and old.get('error')is None and old.get('unknown_cleanup_latch')is None
         and old['native_cleanup_known']is True and 'accessibility_recovery'not in old
         and old.get('postcondition_error')=='RuntimeError: service crashed or transition changed',
         'only exact completed-native service postcondition failure')
    cfg=decode(checked(old['operator_input'])); contract=d['host_contract'](cfg)
    inv=decode(checked(old['invocation']))
    need(old['invocation']==pin(folder/'INVOCATION.json') and inv['phone_boot']==cfg['phone_boot']
         and old['canonical_candidate']==cfg['canonical_candidate'] and old['app_candidate']==cfg['dual_root']['app_candidate'],
         'original invocation and staged roots')
    raw=checked(pin(folder/'NATIVE-RESULT.json')); wrapper=old['instrumentation_wrapper']
    native=d['native_binding'](raw,wrapper,inv); need(native==old['native_result'],'original native receipt')
    d['numeric_qualified'](native,wrapper,inv,old['mode'],old['events_per_case'])
    for k in ('bank_cleanup_known','runtime_cleanup_known','cleanup_known'): need(native[k]is True,'positive '+k)
    for k in ('bank_close_code','bank_destroy_code','control_close_code'): need(native[k]==0,'successful '+k)
    need(set(native['releases'])=={'context','device','backend','log'},'complete QNN release identities')
    for k,v in native['releases'].items():
        need(v['calls']==1 and v['qnn_rc']==0 and v['monotonic_entered_ns']<=v['monotonic_returned_ns'],'actual free '+k)
    commands={x['label']:x for x in old['commands']}; need(len(commands)==len(old['commands']),'unique original commands')
    am=commands['am-instrument-once']; need(d['am_receipt'](checked(am['stdout']),am['returncode'])==wrapper,'positive original AM completion')
    exits=[x for k,x in commands.items() if k.startswith('finish-processes-')]
    need(exits and any(x['returncode']==0 and process_absent(checked(x['stdout']),wrapper['pid']) for x in exits),
         'actual original complete ps proves original PID absence')
    completion={'original_instrumentation_finished':True,'original_instrumentation_process_absent':True,
                'native_cleanup_known':True,'probe_entry_excluded':False}
    before=decode(checked(old['accessibility_before'])); after=decode(checked(pin(folder/'accessibility-post-finish.json')))
    need(plan(before,after,completion,access)is not None,'actual original crash')
    for record in (before,after):
        need(access.binding(checked(record['accessibility_dump']),checked(record['services_dump']))==record['binding'],'actual original Binder dumps')
    for evidence in old['evidence_files']: checked(evidence)
    need(old['before']['preferences']==old['post-finish']['preferences'],'original preferences preserved')
    return old,cfg,contract,before

def run_once(d,access,waiting,ref,out):
    r={'schema':SCHEMA,'passed':False,'commands':[],'original_failed_result':ref,'original_result_rewritten':False,
       'original_numeric_deadline_extended':False,'new_instrumentation_started':False,'inference_rerun':False,
       'physical_display_inputs':0,'app_or_ui_input':False,'automatic_retry':False,'unknown_cleanup_latch_created_or_cleared':False}
    fd=None
    try:
        old,cfg,contract,before=load_failure(d,access,ref)
        need(d['absent'](ROOT/'INSTRUMENTATION-UNKNOWN-CLEANUP.json'),'cleanup latch unresolved')
        r.update(invocation=old['invocation'],operator_input=old['operator_input'],mode=old['mode'],
                 events_per_case=old['events_per_case'],canonical_candidate=old['canonical_candidate'],
                 app_candidate=old['app_candidate'],native_cleanup_known=True,native_result=old['native_result'],
                 original_native_deadline_verified=True,native_qualified_under_original_deadline=True,
                 service_restoration_is_separate_operation=True)
        fd=os.open(cfg['lock']['path'],os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC)
        class BoundedPhone(d['Phone']):
            def call(self,label,args,timeout=30,allowed=(0,)):
                remaining=self.host_deadline-time.monotonic(); need(remaining>0,'bounded service recovery deadline')
                return super().call(label,args,timeout=min(timeout,remaining),allowed=allowed)
        phone=BoundedPhone(cfg,out,fd,r); phone.host_deadline=time.monotonic()+180.0; phone.lock_check()
        fc=__import__('fcntl'); waiter=waiting['WaitForOriginalFlock'](fc,cfg['lock']['path']); waiter.flock(fd,fc.LOCK_EX|fc.LOCK_NB)
        phone.lock_check(); r['host_lock_acquisition']=waiter.report
        boot,_=phone.call('restore-boot-before',['cat','/proc/sys/kernel/random/boot_id']); need(boot.decode().strip()==cfg['phone_boot'],'original boot')
        phone.package(d['PKG'],'restore-main-before',d['MAIN']); phone.package(d['TEST'],'restore-test-before',d['TEST_SHA'])
        phone.load_observers(); physical,prefs=phone.census('restore-before')
        need(prefs==old['post-finish']['preferences'],'original preferences before reset')
        choice=d['selections'](phone,'restore-choice-before'); need(choice==old['selection_before'],'original app choices')
        completion=fresh_exit(phone,old['instrumentation_wrapper']['pid']); r['fresh_original_exit']=completion
        r['accessibility_recovery']=restore_once(phone,before,completion,access)
        _,after_prefs=phone.census('restore-after',physical); need(after_prefs==prefs,'preferences during reset')
        need(d['selections'](phone,'restore-choice-after')==choice,'app choices during reset')
        d['verify_inputs'](phone,cfg['canonical_candidate'],contract,'restore-inputs-after')
        r['dual_root_after']=d['verify_aliases'](phone,cfg,contract,'restore-alias-after')
        phone.package(d['PKG'],'restore-main-after',d['MAIN']); phone.package(d['TEST'],'restore-test-after',d['TEST_SHA'])
        boot,_=phone.call('restore-boot-after',['cat','/proc/sys/kernel/random/boot_id']); need(boot.decode().strip()==cfg['phone_boot'],'same boot after reset')
        need(d['pin'](ref['path'])==ref,'original false report immutable')
        r.update(passed=True,service_restoration_completed=True,original_instrumentation_process_absent_after_native_cleanup=True,
                 physical_census_qualified=True,fresh_physical_baseline_used=True,production_configuration_unchanged=True,
                 original_selection_preserved=True,actual_accessibility_binding_restored=True,
                 numeric_qualification_completed_by_separate_service_recovery=True)
    except BaseException as e: r['error']=type(e).__name__+': '+str(e)
    finally:
        if fd is not None: os.close(fd)
    return r

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--source-sha256',required=True)
    p.add_argument('--original-result',type=Path,required=True); p.add_argument('--original-sha256',required=True)
    p.add_argument('--name',required=True); m=p.add_mutually_exclusive_group(required=True)
    m.add_argument('--check-host',action='store_true'); m.add_argument('--restore-once',action='store_true'); a=p.parse_args()
    need(not sys.flags.optimize and Path(__file__).resolve().parent==OWN,'fixed source directory and assertions')
    os.umask(0o077); sys.dont_write_bytecode=True; read_source(Path(__file__).resolve(),a.source_sha256)
    d,access,waiting,sources=load_original(); ref=d['pin'](a.original_result)
    need(ref['sha256']==a.original_sha256,'reviewed exact original failure')
    need(re.fullmatch('[a-z][a-z0-9-]{1,79}',a.name),'fresh bounded name'); out=OWN/a.name; out.mkdir(mode=0o700,exist_ok=False)
    if a.check_host:
        def deny(event,unused):
            if event in ('subprocess.Popen','os.system','os.posix_spawn','os.exec'): raise RuntimeError('HOST check forbids process execution')
        sys.addaudithook(deny); load_failure(d,access,ref)
        r={'schema':'hepta.completed-numeric-service-host-check.v1','passed':True,'phone_operations':0,
           'verified_source_count':len(sources),'original_failed_result':ref,'positive_AM_and_ps_exit_proof':True,
           'unsupported_activity_instrumentation_dump_used':False,'original_native_deadline_verified':True,'maximum_setting_writes':2}
    else: r=run_once(d,access,waiting,ref,out)
    r['adapter_source']=d['pin'](Path(__file__).resolve()); d['put'](out/'RESULT.json',d['encoded'](r))
    print(json.dumps({'passed':r['passed'],'result':d['pin'](out/'RESULT.json'),'error':r.get('error'),
                      'phone_operations':len(r.get('commands',[]))}),flush=True)
    return 0 if r['passed'] else 1

if __name__=='__main__': raise SystemExit(main())
