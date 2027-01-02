#!/usr/bin/env python3
"""Reuse the original numeric driver, reviewed service reset and positive exit proof.

Adds explicit completed-leg predecessor admission. Never rewrites an original
failed leg and never changes native numeric work, tolerances or deadlines.
"""
from pathlib import Path
import argparse, json, os, sys, types
OWN=Path('/home/qq/hepta-razr-7981e29f-npu-grouped-r1')
SERVICE=OWN/'restore_completed_numeric_service.py'
SERVICE_SHA='bd4eea310637e4b212046cdfe251c78cca147f394f8411642d3d1849904a034a'
ADD=OWN/'continue_completed_service_add.py'
ADD_SHA='90151fc692d0e75cfc13c97221b0baedf9f22eac7671dcb6abd4a632533b8e05'
PREPARE=OWN/'prepare032_authority.py'
PREPARE_SHA='400cfaaaec6aa61e363e0ae3c2a6fa1db6056658a8f71b4b4a781f4f178928bd'

def need(ok,why):
    if not ok:raise RuntimeError(why)

def service_module():
    import hashlib,stat
    a=SERVICE.lstat();raw=SERVICE.read_bytes();b=SERVICE.lstat()
    need(SERVICE.resolve()==SERVICE and stat.S_ISREG(a.st_mode) and a.st_nlink==1
         and all(getattr(a,k)==getattr(b,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns'))
         and hashlib.sha256(raw).hexdigest()==SERVICE_SHA,'exact reviewed service recovery source')
    m=types.ModuleType('reviewed_service_recovery');m.__file__=str(SERVICE)
    exec(compile(raw,str(SERVICE),'exec'),m.__dict__);return m

def completed_predecessor(d,access,service,cfg,mode,events,original):
    expected={('old11',2):None,('grouped6',2):('old11',2),('old11',0):('grouped6',2),('grouped6',0):('old11',0)}[(mode,events)]
    if expected is None:return original(cfg,mode,events)
    value=d['decode'](d['checked'](cfg['predecessor']))
    if value.get('schema')!=service.SCHEMA:return original(cfg,mode,events)
    need(value['passed']is True and value.get('error')is None and value['original_result_rewritten']is False
         and value['inference_rerun']is False and value['original_numeric_deadline_extended']is False
         and value['new_instrumentation_started']is False and value['physical_display_inputs']==0,
         'reviewed separate completed-leg receipt')
    source=value['adapter_source']; add_module=None
    if source==d['pin'](SERVICE): pass
    else:
        need(source==d['pin'](ADD) and source['sha256']==ADD_SHA,'reviewed add-only continuation source')
        add_module=types.ModuleType('reviewed_completed_add');add_module.__file__=str(ADD)
        exec(compile(service.read_source(ADD,ADD_SHA),str(ADD),'exec'),add_module.__dict__)
    old,oldcfg,contract,before=service.load_failure(d,access,value['original_failed_result'])
    need((old['mode'],old['events_per_case'])==expected
         and (value['mode'],value['events_per_case'])==expected
         and value['invocation']==old['invocation'] and value['native_result']==old['native_result']
         and value['operator_input']==old['operator_input']
         and value['canonical_candidate']==old['canonical_candidate']==cfg['canonical_candidate']
         and value['app_candidate']==old['app_candidate']==cfg['dual_root']['app_candidate']
         and oldcfg['phone_boot']==cfg['phone_boot'],'completed exact predecessor and same original identities')
    for k in ('native_cleanup_known','service_restoration_completed','original_native_deadline_verified',
              'native_qualified_under_original_deadline','service_restoration_is_separate_operation',
              'original_instrumentation_process_absent_after_native_cleanup','physical_census_qualified',
              'fresh_physical_baseline_used','production_configuration_unchanged','original_selection_preserved',
              'actual_accessibility_binding_restored','numeric_qualification_completed_by_separate_service_recovery'):
        need(value[k]is True,'completed original numeric plus recovery: '+k)
    recovery=d['decode'](d['checked'](value['accessibility_recovery']))
    need(recovery['schema']=='hepta.qualification-accessibility-recovery.v1'
         and recovery['passed']is True and recovery['actual_bound_service_verified']is True,'actual reviewed service restoration')
    final=d['decode'](d['checked'](recovery['final_observation']))
    if add_module is None:
        need(recovery['method']=='completed-instrumentation-original-token-reset.v1'
             and recovery['original_settings_byte_identical']is True
             and final['settings']==before['settings'],'both users original settings bytes restored')
    else:
        need(recovery['method']=='completed-instrumentation-missing-service-add.v1'
             and recovery['maximum_setting_writes']==1 and recovery['remove_attempted']is False
             and recovery['add_attempted']is True and recovery['original_settings_byte_identical']is False
             and recovery['current_desired_settings_byte_identical']is True
             and recovery['canonical_original_component_set_restored']is True
             and value['prior_readonly_refusal']==recovery['prior_readonly_refusal']==add_module.PRIOR,
             'explicit add-only completion and raw alias distinction')
        d['checked'](add_module.PRIOR);d['checked'](add_module.OBSERVED)
        initial=d['decode'](d['checked'](recovery['initial_observation']))
        desired=add_module.missing_plan(service,access,before,initial,recovery['completion'])
        need(recovery['desired_setting']==desired,'approved current Moto spelling plus Hepta')
        for user in (0,10):
            need(final['settings'][str(user)+':enabled_accessibility_services']==desired,'exact current desired raw setting')
    need(access.binding(d['checked'](final['accessibility_dump']),d['checked'](final['services_dump']))==final['binding'],
         'actual final Binder evidence')
    access.final_required(before,final);service.sections_ok(before,final,False)
    commands=value['commands'];exits=[x for x in commands if x['label'].startswith('completed-original-process-')]
    need(exits and any(x['returncode']==0 and service.process_absent(d['checked'](x['stdout']),old['instrumentation_wrapper']['pid']) for x in exits),
         'actual fresh original PID absence after known cleanup')
    need(value['fresh_original_exit']['unsupported_activity_instrumentation_dump_used']is False,
         'positive AM and actual ps proof, no unsupported dumpsys')

def install_adapters(d,access,service,source_ref):
    original_predecessor=d['predecessor'];original_run=d['run'];original_restore=d['restore_after_finish']
    def predecessor(cfg,mode,events):
        return completed_predecessor(d,access,service,cfg,mode,events,original_predecessor)
    def original_exit(phone,pid):
        calls=[x for x in phone.result['commands'] if x['label']=='am-instrument-once']
        need(len(calls)==1,'one actual completed original AM call')
        row=calls[0];wrapper=d['am_receipt'](d['checked'](row['stdout']),row['returncode'])
        need(wrapper==phone.result['instrumentation_wrapper'] and wrapper['pid']==pid
             and wrapper['native_returned']is True and wrapper['same_owner_cleanup_known']is True,
             'positive completed original wrapper and native cleanup')
        return service.fresh_exit(phone,pid)
    def restore(phone,before,completion):
        observed,ref=access.snapshot(phone,'service-restore-dispatch')
        phone.result['service_restore_dispatch_observation']=ref
        if observed['binding']['crashed_section']=='{'+service.HEPTA+'}':
            return service.restore_once(phone,before,completion,access)
        # The original reviewed implementation already supports a missing clear
        # component or an already bound service; its independent guards remain.
        return original_restore(phone,before,completion)
    def run(cfg,out,mode,events,preflight_only):
        need(not preflight_only,'this continuation is numeric-only; no Java exclusion substitute')
        result=original_run(cfg,out,mode,events,preflight_only)
        result['host_service_continuation']={'adapter_source':source_ref,'service_source':d['pin'](SERVICE),
            'original_numeric_driver_unchanged':True,'original_native_deadline_unchanged':True,
            'positive_AM_and_ps_exit_required':True,'automatic_numeric_retry':False}
        return result
    d.update(predecessor=predecessor,original_exit=original_exit,restore_after_finish=restore,run=run)
    return predecessor

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source-sha256',required=True)
    p.add_argument('entry',choices=('prepare','run','check-completed'));p.add_argument('arguments',nargs=argparse.REMAINDER);a=p.parse_args()
    need(not sys.flags.optimize and Path(__file__).resolve().parent==OWN,'fixed HOST entry and assertions')
    os.umask(0o077);sys.dont_write_bytecode=True
    service=service_module();service.read_source(Path(__file__).resolve(),a.source_sha256)
    d,access,_,_=service.load_original();source=d['pin'](Path(__file__).resolve())
    predecessor=install_adapters(d,access,service,source)
    args=a.arguments[1:] if a.arguments[:1]==['--'] else a.arguments
    if a.entry=='run':
        need('--preflight-only'not in args,'numeric or HOST check only')
        sys.argv=[str(OWN/'numeric_service_continuation.py'),*args];return d['main']()
    if a.entry=='check-completed':
        q=argparse.ArgumentParser();q.add_argument('--input',type=Path,required=True);q.add_argument('--input-sha256',required=True)
        q.add_argument('--completed',type=Path,required=True);q.add_argument('--completed-sha256',required=True);b=q.parse_args(args)
        cfg=d['decode'](service.read_source(b.input,b.input_sha256));ref=d['pin'](b.completed)
        need(ref['sha256']==b.completed_sha256,'actual completion receipt');cfg['predecessor']=ref
        predecessor(cfg,'grouped6',2)
        print(json.dumps({'passed':True,'phone_operations':0,'completed_predecessor':ref,'source':source}),flush=True);return 0
    # Execute the original preparation source unchanged with its predecessor
    # symbol explicitly supplied by this reviewed completed-leg admission.
    sys.path.insert(0,str(OWN));import run_qualification as original_module
    original_module.predecessor=predecessor
    ns={'__name__':'reviewed_original_prepare','__file__':str(PREPARE)}
    exec(compile(service.read_source(PREPARE,PREPARE_SHA),str(PREPARE),'exec'),ns)
    sys.argv=[str(PREPARE),*args];return ns['main']()

if __name__=='__main__':raise SystemExit(main())
