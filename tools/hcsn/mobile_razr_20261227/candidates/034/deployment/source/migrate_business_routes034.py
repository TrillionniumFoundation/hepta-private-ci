#!/usr/bin/env python3
"""Migrate actual032 Notes HTP316 and Ctrip GPU routes without phone calls."""
import ast,copy,hashlib,json,os,re,stat,sys,types
from pathlib import Path
ROOT=Path('/home/qq/hepta-razr-7981e29f-unified034-r1')
PARENT=Path('/home/qq/hepta-razr-d1b5e200-controller032-business-r1')
OUT=ROOT/'controller-business034-r1'
FACTORY=ROOT/'controller-source-r1/factory034.py'
OLD_APK='7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905'
NEW_APK='d44366f7868c5c4689ac108cf4c5f6eaa2a4e0eca3d92bcf8f7205ccae63094f'
PINS={'notes-r1':(437894,'420a175f4bae71bf10ac3b9ddcc511b461d80c141891b540fb5cb4f129c1b9d0'),
      'ctrip-r1':(440832,'32ae834d9850af9be474641fafdbc847e7c137f597fed2689c0d35cc5b8f6ccc')}
RENAMES={n:n.replace('032','034')for n in(
 'htp316_controller_support032_functional.py','ordinary_activation_consumer032_functional.py',
 'ordinary_start_refusal032_functional.py','edit1gpu032_functional_scope.py')}
def need(ok,why):
 if not ok:raise RuntimeError('BUSINESS034_'+why)
def enc(value):return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def pin(raw):return {'bytes':len(raw),'sha256':sha(raw)}
def read(p):
 s=p.lstat();need(p.resolve()==p and stat.S_ISREG(s.st_mode)and s.st_nlink==1,'regular input')
 b=p.read_bytes();z=p.lstat();need((s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns),'stable input');return b
def ref(p):return {'path':str(p),**pin(read(p))}
def put(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb')as f:f.write(b)
 return ref(p)
def replace_function(source,name,replacement):
 nodes=[n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef)and n.name==name]
 need(len(nodes)==1,'single function '+name);n=nodes[0];lines=source.splitlines(True)
 lines[n.lineno-1:n.end_lineno]=[replacement.strip('\n')+'\n'];return ''.join(lines)
def target_text(text):
 return text.replace('568766032','568766034').replace(OLD_APK,NEW_APK)
def normalize(text):
 text=text.replace('568766034','568766032').replace(NEW_APK,OLD_APK)
 for old,new in RENAMES.items():text=text.replace(repr(new),repr(old))
 return text
def main():
 need(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize,'isolated Python')
 raw=read(FACTORY);need(sha(raw)=='fdf58357be253f41651ce60412901b883d815bf6b68024cf59bfa0240c6184d6','reviewed factory')
 f=types.ModuleType('business034_factory_helpers');f.__file__=str(FACTORY);exec(compile(raw,str(FACTORY),'exec'),f.__dict__)
 proof=json.loads(read(ROOT/'controller-readygo034-r1/ACTUAL034-PACKAGE-PROOF.json'));f.require_proof(proof)
 canonical=json.loads(read(ROOT/'controller-readygo034-r1/PRODUCT-BINDING.json'))
 need(canonical['product']==proof['product'],'canonical binding')
 prepared=[]
 for route in ('notes-r1','ctrip-r1'):
  leaf=route.split('-')[0];parent=PARENT/route;controller=parent/'controller';dest=OUT/route
  oldname='ordinary_task_driver032_'+leaf+'_wireless.py';newname=oldname.replace('032','034')
  files={};original_refs=[]
  for path in sorted(parent.rglob('*')):
   if not path.is_file():continue
   relative=path.relative_to(parent)
   if 'sessions'in relative.parts or '__pycache__'in relative.parts or path.suffix=='.pyc':continue
   need(not any(x.startswith('entry-')or x in('STATE.json','PROGRESS.json')for x in relative.parts),'no copied session state')
   data=read(path);files[str(relative)]=data;original_refs.append({'path':str(path),**pin(data)})
  driver=files['controller/'+oldname]
  need((len(driver),sha(driver))==PINS[route],'actual route driver')
  oldbinding=json.loads(files['PRODUCT-BINDING.json'])
  need(f.literal(driver,'HTP316_BUILD_BINDING')==oldbinding
       and sha(enc(oldbinding))==f.literal(driver,'HTP316_BUILD_BINDING_SHA256'),'actual complete binding')
  need(oldbinding['product']['apk']['sha256']==OLD_APK,'actual032 product')
  binding=copy.deepcopy(oldbinding)
  for key in('schema','product','signature_verification','functional_successor'):binding[key]=copy.deepcopy(canonical[key])
  binding['controller_protocol']=oldbinding['controller_protocol'].replace('032','034')
  binding['deployment']['apk_sha256']=NEW_APK
  for key in('unsigned_build_result','unsigned_build_complete','build_identity','signed_apk_payloads','unsigned_apk_payloads'):
   binding['build_evidence'][key]=copy.deepcopy(canonical['build_evidence'][key])
  need(binding['model_payloads']==oldbinding['model_payloads']and binding['source_requirements']==oldbinding['source_requirements'],'native model ABI preserved')
  need(binding['functional_successor']['build_parent032_apk']==oldbinding['product']['apk'],'direct032 parent')
  binding_sha=sha(enc(binding));outputs=dict(files);outputs['PRODUCT-BINDING.json']=enc(binding)
  method_audits={};changed_files=[];active_changes={}
  for name in RENAMES:
   before=files['controller/'+name];text=target_text(before.decode())
   if name.startswith('htp316_controller_support'):
    for k,v in {'PROTOCOL':binding['controller_protocol'],'BINDING_SCHEMA':binding['schema'],'VERSION_CODE':568766034,'VERSION_NAME':'0.568766034.0-hcsn-local-bg'}.items():text=f.constant(text,k,v)
    text=replace_function(text,'require_functional_successor',f.FUNCTIONAL_SUCCESSOR_VALIDATOR.replace('__PROOF_SHA__',sha(enc(proof))))
   elif name.startswith('ordinary_start_refusal'):
    text=f.constant(text,'PROTOCOL',f.literal(before,'PROTOCOL').replace('032','034'))
   elif name.startswith('edit1gpu'):
    for k in('PROTOCOL','ROUTE','START_PROTOCOL'):text=f.constant(text,k,f.literal(before,k).replace('032','034'))
    text=f.constant(text,'PRODUCT_SOURCE_SHA',binding_sha)
   after=text.encode();ast.parse(after)
   oldfunc=f.functions(before);newfunc=f.functions(after);need(set(oldfunc)==set(newfunc),'companion function inventory')
   changed=[k for k in oldfunc if oldfunc[k]!=newfunc[k]]
   for k in changed:
    need(name.startswith('htp316_controller_support')and k=='require_functional_successor'
         or normalize(newfunc[k])==oldfunc[k],'unreviewed companion function '+name+':'+k)
   method_audits[name]={'functions':len(oldfunc),'changed_functions':changed,'unchanged_functions':len(oldfunc)-len(changed)}
   del outputs['controller/'+name];outputs['controller/'+RENAMES[name]]=after
   active_changes[name]=after;changed_files.append({'old':name,'new':RENAMES[name],'before':pin(before),'after':pin(after)})
  preparation='controller/ordinary_htp316_start_preparation.py'
  before=files[preparation];after=target_text(before.decode()).encode()
  need(f.functions(before)==f.functions(after),'start preparation function bodies unchanged')
  outputs[preparation]=after
  if before!=after:changed_files.append({'old':preparation,'new':preparation,'before':pin(before),'after':pin(after)})
  text=target_text(driver.decode())
  for old,new in RENAMES.items():text=text.replace(repr(old),repr(new))
  guard=f.literal(driver,'_PRECREATE_BUSY_GUARD');guard['path']=str(dest/'controller/deps/admission/CURRENT_DOMAIN_GUARD.py')
  values={'CONTROLLER_PROTOCOL':f.literal(driver,'CONTROLLER_PROTOCOL').replace('032','034'),
   'CONTROLLER_EVIDENCE_ROUTE':f.literal(driver,'CONTROLLER_EVIDENCE_ROUTE').replace('032','034'),
   'WIRELESS_DOMAIN':f.literal(driver,'WIRELESS_DOMAIN').replace('032','034'),
   'HTP316_BUILD_BINDING':binding,'HTP316_BUILD_BINDING_SHA256':binding_sha,
   'HTP316_PRODUCT_BINDING':{'version_code':568766034,'version_name':'0.568766034.0-hcsn-local-bg','apk_sha256':NEW_APK},
   'HTP316_SUPPORT_PIN':pin(active_changes['htp316_controller_support032_functional.py']),
   'ACTIVATION_CONSUMER_SHA':sha(active_changes['ordinary_activation_consumer032_functional.py']),
   'START_REFUSAL_PIN':pin(active_changes['ordinary_start_refusal032_functional.py']),
   'HTP316_START_PREPARATION_PIN':pin(after),'_PRECREATE_BUSY_GUARD':guard}
  if route=='ctrip-r1':values['EDIT1GPU_SCOPE_PIN']=pin(active_changes['edit1gpu032_functional_scope.py'])
  for k,v in values.items():text=f.constant(text,k,v)
  after_driver=text.encode();ast.parse(after_driver);oldfunc=f.functions(driver);newfunc=f.functions(after_driver)
  need(set(oldfunc)==set(newfunc),'driver function inventory')
  changed=[k for k in oldfunc if oldfunc[k]!=newfunc[k]]
  for k in changed:need(normalize(newfunc[k])==oldfunc[k],'identity-only driver function '+k)
  critical=['Phone.allow','Phone.wire','Phone.original_wire032','Phone.command','Phone.installed','Phone.lock_check','physical','create','release','tap','load_protocol','operation_lock_identity','acquire_operation_lock','operation_lock_deadline','collect_general_observation']
  for k in critical:need(oldfunc[k]==newfunc[k],'exact original UI guard '+k)
  need(f.literal(after_driver,'MODULE_PINS')==f.literal(driver,'MODULE_PINS'),'actual transport cohort pins preserved')
  need(f.literal(after_driver,'HTP316_PAYLOAD_PINS')==f.literal(driver,'HTP316_PAYLOAD_PINS'),'model payloads unchanged')
  need(outputs['controller/fixed_wireless_transport032.py']==files['controller/fixed_wireless_transport032.py'],'exact fixed wireless transport')
  for n in files:
   if n.startswith('controller/htp316/'):need(outputs[n]==files[n],'HTP316 workflow and ABI unchanged')
  del outputs['controller/'+oldname];outputs['controller/'+newname]=after_driver
  support=f.module(active_changes['htp316_controller_support032_functional.py'],dest/'controller'/RENAMES['htp316_controller_support032_functional.py'],'business034_'+leaf+'_support')
  support.binding(binding,binding_sha)
  for name,data in outputs.items():
   if name.endswith('.py'):compile(data,name,'exec')
  audit={'schema':'hepta.034.actual-business-route-preservation.v1','passed':True,'route':route,
   'parent_driver':{'path':str(controller/oldname),**pin(driver)},'driver_functions':len(oldfunc),'identity_only_changed_driver_functions':changed,
   'unchanged_driver_functions':len(oldfunc)-len(changed),'exact_original_ui_guard_functions':critical,'companion_methods':method_audits,
   'changed_files':changed_files,'native_model_payloads_unchanged':True,'notes_htp316_workflow_unchanged':True,
   'fixed_wireless_transport_unchanged':True,'transport_cohort_pins_unchanged':True,'ctrip_preparation_cap_preserved':True,
   'phone_operations':0,'controller_executed':False,'old_sessions_copied':False,'business_success_claimed':False}
  prepared.append((route,newname,outputs,audit,original_refs))
 need(not OUT.exists(),'fresh route tree');OUT.mkdir()
 receipts=[]
 for route,newname,outputs,audit,original_refs in prepared:
  dest=OUT/route;dest.mkdir();published=[]
  for name,data in sorted(outputs.items()):published.append(put(dest/name,data))
  (dest/'controller/sessions').mkdir(mode=0o700)
  audit_ref=put(dest/'SOURCE-PRESERVATION.json',enc(audit))
  for row in original_refs:need(ref(Path(row['path']))==row,'original route input unchanged')
  result={'schema':'hepta.034.actual-business-route-migration.v1','passed':True,'route':route,
   'controller_entry':ref(dest/'controller'/newname),'binding':ref(dest/'PRODUCT-BINDING.json'),
   'source_preservation':audit_ref,'source':ref(Path(__file__).resolve()),'actual034_proof':ref(ROOT/'controller-readygo034-r1/ACTUAL034-PACKAGE-PROOF.json'),
   'original_inputs':original_refs,'files':published,'phone_operations':0,'controller_executed':False,
   'new_empty_sessions':str(dest/'controller/sessions'),'native_model_or_abi_changed':False,'business_success_claimed':False}
  result_ref=put(dest/'RESULT.json',enc(result));receipts.append({'result':result_ref,'entry':result['controller_entry'],'binding':result['binding'],'audit':audit_ref})
 print(json.dumps({'passed':True,'routes':receipts,'phone_operations':0,'controller_executed':False}),flush=True)
 return 0
if __name__=='__main__':raise SystemExit(main())
