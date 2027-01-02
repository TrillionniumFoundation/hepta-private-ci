#!/usr/bin/env python3
"""Pure HOST tests; live Binder bytes, synthetic settings and isolated latch."""
import argparse,copy,hashlib,json,sys,tempfile,types
from pathlib import Path
from unittest.mock import patch
def ref(p):
 p=Path(p);b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def main():
 p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 if not(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize):raise RuntimeError('python3 -I -B required')
 a.out.mkdir(mode=0o700,exist_ok=False);checks=[];refusals=[];pins=[]
 def check(ok,name):
  if not ok:raise AssertionError(name)
  checks.append(name)
 def reject(name,fn):
  try:fn()
  except(RuntimeError,OSError)as e:refusals.append({'name':name,'type':type(e).__name__})
  else:raise AssertionError('expected refusal: '+name)
  checks.append(name)
 def load(name):
  path=a.source/(name+'.py');b=path.read_bytes();pins.append(ref(path));m=types.ModuleType(name);m.__file__=str(path);sys.modules[name]=m;exec(compile(b,str(path),'exec'),m.__dict__);return m
 c=load('operator_common');m=load('accessibility_contract')
 paths=[a.source/'actual-a11y-fixture/accessibility-after.stdout',a.source/'actual-a11y-fixture/services-after-0.stdout']
 for path,h in zip(paths,['1e31f5e7fbf90b284dd4b7c068d38f9fcc42bf69f8577795ffe66808cbd272fd','91ae79c9c32618184119c405e01ae9cb715b1402a7a6610fecdb845c0886cdde']):
  r=ref(path);check(r['sha256']==h,'actual root fixture '+path.name);pins.append(r)
 manager,services=[q.read_bytes()for q in paths];positive=m.binding(manager,services)
 check(positive['hepta_bound'] is True and positive['hepta_service_records'][0]['process_pid']==30323,'actual active Binder qualified')
 check(positive['settings_text_mentions_used_as_binding_proof'] is False,'settings alone are not binding proof')
 stale=services[services.index(b'  Connection bindings to services:'):]
 check(m.binding(manager,stale)['hepta_bound'] is False,'historical ConnectionRecord list rejected')
 for old,new in [(b'hasBound=true',b'hasBound=false'),(b'received=true',b'received=false'),(b'binder=android.os.BinderProxy@c589f78',b'binder=null'),(b'/u0a481}',b'/u0a482}'),(b':system/1000}',b':other/1000}'),(b'permission=android.permission.BIND_ACCESSIBILITY_SERVICE',b'permission=android.permission.INTERNET')]:
  check(old in services,'actual mutation anchor '+old.decode());check(m.binding(manager,services.replace(old,new,1))['hepta_bound'] is False,'negative Binder '+old.decode())
 comp=('{'+m.HEPTA+'}').encode()
 for section in (b'Binding',b'Crashed'):
  old=section+b' services:{}';check(old in manager,'manager mutation anchor')
  check(m.binding(manager.replace(old,section+b' services:{'+comp+b'}',1),services)['hepta_bound'] is False,'Hepta transitional '+section.decode())
 check(m.binding(manager,services.replace(b'30323:',b'30324:'))['hepta_service_records'][0]['process_pid']==30324,'new PID remains valid')
 moto='com.motorola.actioncore/.screenhelper.TalkBackService'
 before={'settings':{'0:enabled_accessibility_services':moto+':'+m.HEPTA+'\n','0:accessibility_enabled':'1\n','10:enabled_accessibility_services':'null\n','10:accessibility_enabled':'0\n'},'binding':positive}
 after=copy.deepcopy(before);after['settings']['0:enabled_accessibility_services']=moto+'\n';after['binding']['hepta_bound']=False
 after['binding']['bound_labels']=[v for v in positive['bound_labels']if v!=m.LABEL]
 completion={'original_instrumentation_finished':True,'original_instrumentation_process_absent':True,'native_cleanup_known':True,'probe_entry_excluded':False}
 check(m.restore_plan(before,after,completion)==moto+':'+m.HEPTA,'append only original Hepta preserving Moto raw alias')
 check(m.restore_plan(before,before,completion) is None,'already enabled requires no write')
 check(m.restore_plan(before,after,{**completion,'numeric_suite_passed':False})==moto+':'+m.HEPTA,'known cleanup permits restore after numeric failure')
 check(m.restore_plan(before,after,{**completion,'native_cleanup_known':False,'probe_entry_excluded':True})==moto+':'+m.HEPTA,'real Java-only exclusion permits original restoration')
 for key in ('original_instrumentation_finished','original_instrumentation_process_absent','native_cleanup_known'):
  reject('restore refuses '+key+' false',lambda key=key:m.restore_plan(before,after,{**completion,key:False}))
 for key,value in [('0:enabled_accessibility_services','null\n'),('0:enabled_accessibility_services',moto+':other.pkg/.Service\n'),('10:enabled_accessibility_services','other.pkg/.Service\n'),('0:accessibility_enabled','0\n')]:
  changed=copy.deepcopy(after);changed['settings'][key]=value
  reject('other service/global state '+key+' '+value.strip(),lambda changed=changed:m.restore_plan(before,changed,completion))
 changed=copy.deepcopy(after);changed['binding']['bound_labels']=[]
 reject('other actual service binding removed',lambda:m.restore_plan(before,changed,completion))
 changed=copy.deepcopy(before);changed['binding']['hepta_bound']=False
 reject('enabled list without actual Binder fails final gate',lambda:m.final_required(before,changed))
 with tempfile.TemporaryDirectory(prefix='latch-fixture-',dir=a.out)as directory:
  root=Path(directory);latch=root/'INSTRUMENTATION-UNKNOWN-CLEANUP.json';phone=object.__new__(c.Phone);phone.cfg={'root':str(root)}
  check(c.absent(latch) is True,'absent path allowed');phone.admit_call('fixture',[])
  latch.write_text('{}');check(c.absent(latch) is False,'existing file not absent');reject('existing file refused',lambda:phone.admit_call('fixture',[]));latch.unlink()
  latch.mkdir();check(c.absent(latch) is False,'existing directory not absent');reject('directory refused',lambda:phone.admit_call('fixture',[]));latch.rmdir()
  latch.symlink_to(root/'missing');check(c.absent(latch) is False,'broken symlink not absent');reject('broken symlink refused',lambda:phone.admit_call('fixture',[]));latch.unlink()
  (root/'target').write_text('{}');latch.symlink_to(root/'target');reject('live symlink refused',lambda:phone.admit_call('fixture',[]));latch.unlink()
  for error in (PermissionError('fixture'),OSError('fixture')):
   with patch.object(c.Path,'lstat',side_effect=error):
    reject(type(error).__name__+' is not absence',lambda:c.absent(latch));reject(type(error).__name__+' refuses admission',lambda:phone.admit_call('fixture',[]))
 for r in pins:check(ref(r['path'])==r,'input unchanged '+Path(r['path']).name)
 result={'schema':'hepta.test-v3-service-and-latch-host-qualification.v1','passed':True,'checks':len(checks),'expected_refusals':len(refusals),'check_names':checks,'refusals':refusals,'inputs':pins,'test_source':ref(__file__),'actual_Binder_fixture':True,'settings_and_latches_are_synthetic':True,'restore_plan_only_no_writer_execution':True,'phone_operations':0,'subprocesses_started':0,'shared_source_files_modified':False}
 out=a.out/'RESULT.json';c.put(out,c.encoded(result));print(json.dumps({'passed':True,'checks':len(checks),'expected_refusals':len(refusals),'result':ref(out),'source':ref(__file__),'phone_operations':0}))
if __name__=='__main__':main()
