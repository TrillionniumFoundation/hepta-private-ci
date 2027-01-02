#!/usr/bin/env python3
"""Exercise the real service restoration function using explicit HOST-only observations."""
from pathlib import Path
import copy,json,traceback
from unittest.mock import patch
import accessibility_contract as a
from operator_common import put,encoded,pin
HERE=Path(__file__).resolve().parent
def main():
 out=HERE/'service-writer-tests-r1';out.mkdir(mode=0o700);checks=0;cases=[]
 manager=(HERE/'actual-a11y-fixture/accessibility-after.stdout').read_bytes()
 services=(HERE/'actual-a11y-fixture/services-after-0.stdout').read_bytes()
 actual=a.binding(manager,services)
 before={'binding':actual,'settings':{'0:enabled_accessibility_services':'com.motorola.actioncore/.screenhelper.TalkBackService:'+a.HEPTA+'\n',
  '0:accessibility_enabled':'1\n','10:enabled_accessibility_services':'com.motorola.actioncore/.screenhelper.TalkBackService\n','10:accessibility_enabled':'1\n'}}
 missing=copy.deepcopy(before);missing['settings']['0:enabled_accessibility_services']='com.motorola.actioncore/.screenhelper.TalkBackService\n'
 missing['binding']['hepta_bound']=False;missing['binding']['hepta_service_records']=[]
 missing['binding']['bound_labels'].remove(a.LABEL);missing['binding']['enabled_components'].remove(a.HEPTA)
 transitional=copy.deepcopy(missing);transitional['settings']=copy.deepcopy(before['settings']);transitional['binding']['binding_section']='{'+a.HEPTA+'}'
 completion={'original_instrumentation_finished':True,'original_instrumentation_process_absent':True,'native_cleanup_known':True,'probe_entry_excluded':False}
 report={'schema':'hepta.service-restoration-writer-host-tests.v1','passed':False,'phone_operations':0,'subprocesses_launched':0,
  'actual_fixture_binding':True,'observations_and_phone_writer_synthetic':True}
 try:
  for name in ('restore-once','already-bound','unknown-cleanup','original-still-present','other-service-changed','settings-race','never-rebound','preflight-exclusion'):
   folder=out/name;folder.mkdir();writes=[];samples=[];last=copy.deepcopy(missing);done=copy.deepcopy(completion)
   if name=='already-bound':last=copy.deepcopy(before)
   if name=='unknown-cleanup':done['native_cleanup_known']=False
   if name=='original-still-present':done['original_instrumentation_process_absent']=False
   if name=='other-service-changed':last['settings']['0:enabled_accessibility_services']='other.app/.Service\n'
   if name=='preflight-exclusion':done.update(native_cleanup_known=False,probe_entry_excluded=True)
   class Phone:
    out=folder
    def call(self,label,args):
     writes.append((label,args))
     if label!='restore-original-hepta-once' or args!=['settings','--user','0','put','secure','enabled_accessibility_services',
       'com.motorola.actioncore/.screenhelper.TalkBackService:'+a.HEPTA]:raise AssertionError('wrong or non-Hepta settings write')
     return b'',0
   def snapshot(phone,label):
    samples.append(label)
    if label=='accessibility-post-finish':value=last
    elif name=='never-rebound':value=transitional
    elif label.endswith('-0')and name!='already-bound':value=transitional
    else:value=before
    return copy.deepcopy(value),{'synthetic_host_only':True,'label':label}
   def settings(phone,label):
    value=copy.deepcopy(last['settings'])
    if name=='settings-race':value['10:accessibility_enabled']='0\n'
    return value
   accepted=False;failure=None
   with patch.object(a,'snapshot',snapshot),patch.object(a,'settings',settings),patch.object(a.time,'sleep',lambda _:None):
    try:
     ref=a.restore_after_finish(Phone(),before,done)
     accepted=True;value=json.loads(Path(ref['path']).read_bytes())
     assert value['passed'] and value['actual_bound_service_verified'] and value['original_components_restored']
    except RuntimeError as e:failure=str(e)
   expected=name in ('restore-once','already-bound','preflight-exclusion')
   assert accepted==expected,(name,accepted,failure);checks+=1
   target=1 if name in ('restore-once','never-rebound','preflight-exclusion')else 0
   assert len(writes)==target,(name,writes);checks+=1
   if name=='never-rebound':
    assert len([x for x in samples if x.startswith('accessibility-rebound-')])==6;checks+=1
   cases.append({'name':name,'accepted':accepted,'synthetic_single_component_writes':len(writes),'sample_labels':samples,'error':failure})
  report['passed']=True
 except BaseException as e:report['error']=str(e);report['traceback']=traceback.format_exc()
 report.update(checks=checks,cases=cases);put(out/'RESULT.json',encoded(report))
 print(json.dumps({'passed':report['passed'],'checks':checks,'result':pin(out/'RESULT.json'),'error':report.get('error')}))
 return 0 if report['passed']else 1
if __name__=='__main__':raise SystemExit(main())
