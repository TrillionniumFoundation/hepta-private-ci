#!/usr/bin/env python3
"""One add-only continuation from the observed missing/clear service state."""
from pathlib import Path
import argparse,hashlib,json,os,re,stat,sys,time,types
OWN=Path('/home/qq/hepta-razr-7981e29f-npu-grouped-r1')
SOURCE=OWN/'restore_completed_numeric_service.py'
SOURCE_SHA='bd4eea310637e4b212046cdfe251c78cca147f394f8411642d3d1849904a034a'
PRIOR={'path':str(OWN/'completed-old11-smoke-service-r1/RESULT.json'),'bytes':65884,
       'sha256':'a8083afec42cf7fa535d697bfcc9b2ed4c33afc80fe2f26e661f362e9f2c1f49'}
OBSERVED={'path':str(OWN/'completed-old11-smoke-service-r1/service-reset-initial.json'),'bytes':1244,
          'sha256':'0d4f3a2b1806bd1efcd8b72274de53547c3527513340e6a5eba4719c19293bb1'}
MOTO='com.motorola.actioncore/.screenhelper.TalkBackService'

def need(ok,why):
    if not ok:raise RuntimeError(why)

def load():
    a=SOURCE.lstat();raw=SOURCE.read_bytes();b=SOURCE.lstat()
    need(SOURCE.resolve()==SOURCE and stat.S_ISREG(a.st_mode) and a.st_nlink==1
         and all(getattr(a,k)==getattr(b,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns'))
         and hashlib.sha256(raw).hexdigest()==SOURCE_SHA,'exact reviewed original recovery')
    m=types.ModuleType('original_completed_recovery');m.__file__=str(SOURCE)
    exec(compile(raw,str(SOURCE),'exec'),m.__dict__)
    d,access,wait,sources=m.load_original();return m,d,access,wait,sources

def missing_plan(m,access,before,after,completion):
    access.before_required(before)
    need(all(completion.get(k)is True for k in ('original_instrumentation_finished',
         'original_instrumentation_process_absent','native_cleanup_known'))
         and completion.get('probe_entry_excluded')is False,'actual native cleanup and original completion')
    for user in (0,10):
        key=str(user)+':enabled_accessibility_services'
        need(after['settings'][key]==MOTO+'\n','exact newly observed original Moto spelling')
        need(access.components(before['settings'][key])-{m.HEPTA}==access.components(after['settings'][key]),
             'same canonical non-Hepta services')
        key=str(user)+':accessibility_enabled'
        need(before['settings'][key]==after['settings'][key]=='1\n','original global flags unchanged')
    m.sections_ok(before,after,False)
    need(after['binding']['hepta_bound']is False and after['binding']['hepta_service_records']==[]
         and set(after['binding']['enabled_components'])==set(before['binding']['enabled_components'])-{m.HEPTA},
         'Hepta actually missing and already clear; no removal permitted')
    return MOTO+':'+m.HEPTA+'\n'

def validate_prior(m,d,access,original_ref):
    failed=d['decode'](d['checked'](PRIOR))
    need(failed['schema']==m.SCHEMA and failed['passed']is False and failed['original_failed_result']==original_ref
         and failed.get('error')=='RuntimeError: both users original settings must match byte for byte'
         and 'service_reset_progress'not in failed and len(failed['commands'])==81,
         'exact prior write-before-admission refusal retained')
    need(all('remove-once'not in x['label'] and 'add-once'not in x['label'] for x in failed['commands']),
         'prior service operation issued no settings mutation')
    current=d['decode'](d['checked'](OBSERVED))
    need(access.binding(d['checked'](current['accessibility_dump']),d['checked'](current['services_dump']))==current['binding'],
         'actual latest missing service Binder evidence')
    old,cfg,contract,before=m.load_failure(d,access,original_ref)
    completion={'original_instrumentation_finished':True,'original_instrumentation_process_absent':True,
                'native_cleanup_known':True,'probe_entry_excluded':False}
    desired=missing_plan(m,access,before,current,completion)
    nonce=d['decode'](d['checked'](old['invocation']))['args']['nonce']
    need(d['absent'](OWN/('service-reset-'+nonce+'.claim.json')),'same invocation reset/add claim remains unused')
    return desired

def add_once(m,d,access,phone,before,completion):
    current,ref=access.snapshot(phone,'service-add-initial')
    desired=missing_plan(m,access,before,current,completion)
    inv_ref=phone.result['invocation'];nonce=d['decode'](d['checked'](inv_ref))['args']['nonce']
    need(re.fullmatch('[0-9a-f]{32}',nonce)is not None,'original nonce')
    claim=OWN/('service-reset-'+nonce+'.claim.json')
    intent={'schema':'hepta.completed-numeric-missing-service-add-claim.v1','invocation':inv_ref,
            'prior_readonly_refusal':PRIOR,'latest_observation':OBSERVED,'fresh_observation':ref,
            'component':m.HEPTA,'user':0,'observed_settings':current['settings'],'desired_user0':desired,
            'maximum_setting_writes':1,'remove_permitted':False,'automatic_retry':False,'operation_output':str(phone.out)}
    r={'schema':'hepta.qualification-accessibility-recovery.v1','method':'completed-instrumentation-missing-service-add.v1',
       'passed':False,'completion':completion,'initial_observation':ref,'maximum_setting_writes':1,
       'remove_attempted':False,'add_attempted':False,'user10_written':False,'global_accessibility_flag_written':False,
       'existing_raw_token_order_and_spelling_preserved':True,'prior_raw_alias_difference_observed':True,
       'prior_readonly_refusal':PRIOR,'observations':[]}
    phone.result['service_reset_progress']=r
    access.put(claim,access.encoded(intent));r['exclusive_claim']=access.pin(claim)
    access.put(phone.out/'SERVICE-ADD-INTENT.json',access.encoded(intent))
    need(access.settings(phone,'service-add-before-write')==current['settings'],'fresh settings race before sole add')
    r['add_attempted']=True
    phone.call('service-add-original-hepta-once',['settings','--user','0','put','secure','enabled_accessibility_services',desired[:-1]])
    for i in range(8):
        final,ref=access.snapshot(phone,'service-add-rebound-'+str(i));r['observations'].append(ref)
        for user in (0,10):
            need(final['settings'][str(user)+':enabled_accessibility_services']==desired,'exact deduplicated desired service string')
            need(final['settings'][str(user)+':accessibility_enabled']=='1\n','unchanged original global flags')
        m.sections_ok(before,final)
        if final['binding']['hepta_bound']:
            access.final_required(before,final);m.sections_ok(before,final,False)
            r.update(passed=True,actual_bound_service_verified=True,original_components_restored=True,
                     canonical_original_component_set_restored=True,original_settings_byte_identical=False,
                     current_desired_settings_byte_identical=True,duplicate_alias_restored=False,
                     final_observation=ref,desired_setting=desired)
            path=phone.out/'ACCESSIBILITY-RECOVERY.json';access.put(path,access.encoded(r));return access.pin(path)
        if i<7:time.sleep(0.25)
    raise RuntimeError('no live Hepta Binder after one missing-component add')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source-sha256',required=True)
    p.add_argument('--original-result',type=Path,required=True);p.add_argument('--original-sha256',required=True)
    p.add_argument('--name',required=True);g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--check-host',action='store_true');g.add_argument('--restore-once',action='store_true');a=p.parse_args()
    need(not sys.flags.optimize and Path(__file__).resolve().parent==OWN,'fixed reviewed entry')
    os.umask(0o077);sys.dont_write_bytecode=True;m,d,access,wait,sources=load()
    m.read_source(Path(__file__).resolve(),a.source_sha256);ref=d['pin'](a.original_result)
    need(ref['sha256']==a.original_sha256,'reviewed original numeric result');desired=validate_prior(m,d,access,ref)
    need(re.fullmatch('[a-z][a-z0-9-]{1,79}',a.name),'fresh output name');out=OWN/a.name;out.mkdir(mode=0o700,exist_ok=False)
    if a.check_host:
        r={'schema':'hepta.completed-numeric-missing-add-host-check.v1','passed':True,'phone_operations':0,
           'original_failed_result':ref,'prior_readonly_refusal':PRIOR,'latest_observation':OBSERVED,
           'desired_service_value':desired,'maximum_setting_writes':1,'remove_permitted':False}
    else:
        m.restore_once=lambda phone,before,completion,unused:add_once(m,d,access,phone,before,completion)
        r=m.run_once(d,access,wait,ref,out);r['prior_readonly_refusal']=PRIOR
        r['original_raw_alias_difference_preserved_explicitly']=True
    r['adapter_source']=d['pin'](Path(__file__).resolve());d['put'](out/'RESULT.json',d['encoded'](r))
    print(json.dumps({'passed':r['passed'],'result':d['pin'](out/'RESULT.json'),'error':r.get('error'),
                      'phone_operations':len(r.get('commands',[]))}),flush=True)
    return 0 if r['passed']else 1

if __name__=='__main__':raise SystemExit(main())
