from pathlib import Path
import ast,difflib,hashlib,json,subprocess
R=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
C=R/'controller568766024-r1/controller'
Q=R/'ctrip-preparation-budget-candidate-r1/consumer-next-r1'
O=R/'failure-cleanup-candidate-r1'
OUT=Q/'actual024-controller-qualified-r1'
def ref(p):
 p=Path(p);b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def need(v,m):
 if not v:raise ValueError(m)
def replace(s,a,b):
 need(s.count(a)==1,(a,s.count(a)));return s.replace(a,b)
def save(p,v):
 with p.open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
binding=json.loads((C/'BINDING.json').read_text())
need(binding['product']=={'apk_sha256':'56b40c184cb397961fa8bc7400fd8ab257d6a973786dec3ab44b1a657d8cf14b','version_code':568766024,'version_name':'0.568766024.0-hcsn-local-bg'},'actual024 signed binding')
need(binding['source_count']==41 and len(binding['sources'])==41,'closed41')
for name,pin in binding['sources'].items():
 need(ref(C/name)==pin,'bound source mismatch '+name)
installed=binding['actual_install_result'];need(ref(installed['path'])==installed,'actual install pin')
receipt=json.loads(Path(installed['path']).read_text());need(receipt.get('passed') is True and receipt.get('installed') is True,'actual passed install')
OUT.mkdir()
for name in ['ordinary_task_driver.py','ordinary_controller_handoff.py']:
 (OUT/name).write_bytes((C/'source'/name).read_bytes())
save(OUT/'DERIVATION.json',{'schema':'hepta.actual024-controller-regression-inputs.v1','exact_product':binding['product'],'source_binding':ref(C/'BINDING.json'),'actual_install_result':installed,'sources':[ref(C/'source'/name) for name in ['ordinary_task_driver.py','ordinary_controller_handoff.py']],'synthetic_timing_and_layout_fields_not_device_success':True,'phone_operations':0})
p53=Q/'qualify_bound_overlay_with_readiness.py'
need(ref(p53)['sha256']=='f0a4b9434359aac441e7f85d440c0bbd394512df2d5e526b638adde90812c204','original53 qualifier')
s53=p53.read_text()
s53=replace(s53,"LIVE=ROOT/'controller568766022-r1/controller/source'","LIVE=ROOT/'controller568766024-r1/controller/source'")
s53=replace(s53,"'synthetic_new_product_and_future_layout_fields_only':True,'new_product_installed':False","'synthetic_timing_and_future_layout_fields_only':True,'source_bound_to_actual_signed_installed_product':True,'installation_performed_by_test':False")
p53new=Q/'qualify_actual024_controller.py'
with p53new.open('x',encoding='utf-8') as f:f.write(s53)
with (OUT/'53-qualifier.patch').open('x',encoding='utf-8') as f:f.write(''.join(difflib.unified_diff(p53.read_text().splitlines(True),s53.splitlines(True),fromfile=str(p53),tofile=str(p53new))))
r53=subprocess.run(['/usr/bin/python3',str(p53new),str(OUT)],capture_output=True,text=True)
save(OUT/'53-EXECUTION.json',{'returncode':r53.returncode,'stdout':r53.stdout,'stderr':r53.stderr})
need(r53.returncode==0,'actual024 53-case qualification failed: '+r53.stderr)

p122=O/'qualify_failure_cleanup.py';need(ref(p122)['sha256']=='b29ee78a940b9bdfbf8c058ca88023db444315579bf8cb6ca55fcb93b6f33709','original122 qualifier')
s122=p122.read_text();p122new=OUT/'qualify_actual024_failure_cleanup.py'
s122=replace(s122,"SRC=C/'source/ordinary_task_driver.py'","SRC=Path("+repr(str(C/'source/ordinary_task_driver.py'))+")")
s122=replace(s122,"source=(O/('PARENT-ordinary_task_driver.py' if label=='parent' else 'ordinary_task_driver.py')).read_bytes()","source=((O/'PARENT-ordinary_task_driver.py') if label=='parent' else SRC).read_bytes()")
s122=replace(s122,"'source':ref(O/('PARENT-ordinary_task_driver.py' if label=='parent' else 'ordinary_task_driver.py'))","'source':ref((O/'PARENT-ordinary_task_driver.py') if label=='parent' else SRC)")
s122=s122.replace("O/'QUALIFICATION.json'","Path("+repr(str(OUT/'122-QUALIFICATION.json'))+")").replace("O/'PARENT-REPLAY.json'","Path("+repr(str(OUT/'122-PARENT-REPLAY-NOT-EXECUTED.json'))+")")
s122=replace(s122,"'fc61ab1ccac4d6ff940027ba5fb654857b72da02a2812f039208b42dea6d096e'",repr(ref(C/'source/ordinary_task_driver.py')['sha256']))
s122=replace(s122,"'e8b4bd5beff746bd1e35b100905a39451610d42975ce865b1f0dbaa0e3924ce0'","'418a07fd53ac082f7fc4a546f0cd03cd5fcb02f36aee1eb55daf465d31224287'")
s122=s122.replace('original_source_unchanged','actual024_source_unchanged').replace('original_binding_unchanged','current022_parent_binding_unchanged')
ast.parse(s122)
with p122new.open('x',encoding='utf-8') as f:f.write(s122)
with (OUT/'122-qualifier.patch').open('x',encoding='utf-8') as f:f.write(''.join(difflib.unified_diff(p122.read_text().splitlines(True),s122.splitlines(True),fromfile=str(p122),tofile=str(p122new))))
r122=subprocess.run(['/usr/bin/python3',str(p122new),'candidate'],capture_output=True,text=True)
save(OUT/'122-EXECUTION.json',{'returncode':r122.returncode,'stdout':r122.stdout,'stderr':r122.stderr})
need(r122.returncode==0,'actual024 122-case qualification failed: '+r122.stderr)
a=json.loads((OUT/'QUALIFICATION.json').read_text());b=json.loads((OUT/'122-QUALIFICATION.json').read_text())
need(a['pass'] is True and a['checks']==53 and b['passed'] is True and b['negative_count']==122,'expected checks')
need(b['actual_fixture']['failure_retained'] is True and b['runtime_enabled_replay']['runtime_verified'] is True and b['runtime_enabled_replay']['goal_verified'] is False,'original failure and runtime retained')
summary={'schema':'hepta.actual024-controller-combined-qualification.v1','passed':True,'actual_product':binding['product'],'binding':ref(C/'BINDING.json'),'delivery':ref(C/'DELIVERY.json'),'driver':ref(C/'source/ordinary_task_driver.py'),'handoff':ref(C/'source/ordinary_controller_handoff.py'),'review_helper':ref(C/'REVIEW_START.py'),'source_count':41,'budget_and_visible_npu_checks':53,'failure_cleanup_negative_cases':122,'strict_runtime_validation_retained':True,'original_failure_retained':True,'no_business_success_inferred':True,'phone_operations':0,'prior_controller_modified':False,'qualifications':[ref(OUT/'QUALIFICATION.json'),ref(OUT/'122-QUALIFICATION.json')],'scripts':[{'parent':ref(p53),'candidate':ref(p53new),'patch':ref(OUT/'53-qualifier.patch')},{'parent':ref(p122),'candidate':ref(p122new),'patch':ref(OUT/'122-qualifier.patch')}],'copied_test_source_bytes_equal_actual_controller':all((OUT/n).read_bytes()==(C/'source'/n).read_bytes() for n in ['ordinary_task_driver.py','ordinary_controller_handoff.py'])}
need(summary['copied_test_source_bytes_equal_actual_controller'],'actual code equality')
save(OUT/'ACTUAL024-QUALIFICATION.json',summary)
print(json.dumps({'passed':True,'result':ref(OUT/'ACTUAL024-QUALIFICATION.json'),'summary':summary},ensure_ascii=False),flush=True)
