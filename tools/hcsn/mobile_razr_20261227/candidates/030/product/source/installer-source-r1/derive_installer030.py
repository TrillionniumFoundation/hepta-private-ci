"""Derive029->030 installer with live binding checks and unchanged phone guards."""
import ast,difflib,hashlib,json,textwrap
from pathlib import Path
HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'product029/install_hcsn_candidate029_functional_r1.py'
raw=OLD.read_bytes();assert len(raw)==39642 and hashlib.sha256(raw).hexdigest()=='68d9eb4c0b8d088e7b07cc0ca487384ce6b00c33766f799dd0de6e684752b847'
s=raw.decode();context=json.loads((HERE/'installer-inputs-r1/INPUT-CONTEXT.json').read_bytes());f=context['files']
new=(HERE/'installer030_release.py.inc').read_text()
new_functions={n.name:ast.get_source_segment(new,n) for n in ast.parse(new).body if isinstance(n,ast.FunctionDef)}
def sha(raw):return hashlib.sha256(raw).hexdigest()
def replace(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a));s=s.replace(a,b)
def body(name):return ast.get_source_segment(s,next(n for n in ast.parse(s).body if isinstance(n,ast.FunctionDef) and n.name==name))
def versions(value):return value.replace('568766029','__NEW030__').replace('568766028','568766029').replace('__NEW030__','568766030')
replace('One ordinary same-key functional HCSN 028 to 029 upgrade','One ordinary same-key functional HCSN 029 to 030 upgrade')
replace("RELEASE=TASK/'release568766029-r1'","RELEASE=TASK/'release568766030-r1'")
replace("OLD_APK_SHA='dd2848d9c394215dfc5b36f700cd287d63047f77d4f6b2959fbffd125a15d6c8'","OLD_APK_SHA='6ebcc7a230780d3477c1f94565c68c01d211fcb4c9077f3379d9445b355fd1f4'")
host='/home/qq/hepta-razr-daf91a-20261231/release022/product030-monitor-completion-r1/'
a11y=(HERE/'accessibility_binding030.py').read_bytes();gate=(HERE/'controller_factory_functional_gate030.py').read_bytes()
values={
 'UPGRADE_SCHEMA':'hepta.hcsn.ordinary-package-upgrade030-binding.v1',
 'PARENT_INSTALL_BINDING':f['parent_binding'],'PARENT_INSTALL_RESULT':f['parent_install'],
 'PARENT_INSTALLER_SHA':sha(raw),'SIGNED030_SHA':'ea52b9b2f5628439a23918e371bb3275d4bce68a83a4e161bd45e1213649176e',
 'FUNCTIONAL_SCOPE':'FUNCTIONAL_EXACT_COMPLETED_RPC_MONITOR_DISCARD',
 'FUNCTIONAL_GATE':{'path':host+'source-gate-r1/controller_factory_functional_gate030.py','bytes':len(gate),'sha256':sha(gate)},
 'RELEASE_STATE':f['release_state'],'RELEASE_RESULT':f['release_result'],'RELEASE_QUIESCENCE':f['quiescence'],
 'RELEASE_DRIVER':next(r for r in context['readonly_source_files'] if r['path'].endswith('/readonly_controller029.py')),
 'RUNTIME_SNAPSHOT':f['runtime_snapshot'],
 'ACCESSIBILITY_RESTORATION':f['restore'],'ACCESSIBILITY_MANAGER_FIXTURE':f['manager_connected'],'ACCESSIBILITY_SERVICE_FIXTURE':f['service_connected'],
 'ACCESSIBILITY_MODULE':{'path':host+'installer-source-r1/accessibility_binding030.py','bytes':len(a11y),'sha256':sha(a11y)}}
tree=ast.parse(s);gpu=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='GPU_RUNTIME' for t in n.targets))
gpu_text=ast.get_source_segment(s,gpu)
keys=ast.literal_eval(next(n.value.args[0] for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='UPGRADE_KEYS' for t in n.targets)))
keys=sorted(set(keys)|{'accessibility_binding_gate','accessibility_restoration'})
constants='\n# Actual029 ->030 lineage; all historical observations still require fresh phone checks.\n'
constants+=''.join(k+'='+repr(v)+'\n' for k,v in values.items())
constants+="NPU_UNKNOWN_CLEANUP=Path('/home/qq/hepta-razr-d1b5e200-npu-groups-r1/INSTRUMENTATION-UNKNOWN-CLEANUP.json')\n"+gpu_text+'\nUPGRADE_KEYS=set('+repr(keys)+')\nSELECTION_API=None\n'
start=s.index('# Actual functional028 ->029 lineage;');end=s.index('SELECTION_API=None',start)+len('SELECTION_API=None')
s=s[:start]+constants+s[end:]
for name in ('require_parent_install','require_upgrade_metadata','configure_upgrade','validate'):
 original=body(name);candidate=versions(original)
 if name=='require_parent_install':candidate=candidate.replace('actual028','actual029').replace('historical_installed028_verified','historical_installed029_verified')
 if name=='require_upgrade_metadata':
  candidate=candidate.replace('upgrade028-binding','upgrade029-binding').replace("parent['installer']['bytes']==34876","parent['installer']['bytes']==39642")
  candidate=candidate.replace('ordinary029 binding','ordinary030 binding').replace('actual installed028','actual installed029')
  candidate=candidate.replace('actual E1 GPU runtime snapshot','actual restored GPU runtime snapshot')
  candidate=candidate.replace('actual029_build','actual030_build').replace('SIGNED029_SHA','SIGNED030_SHA').replace("binding['signed_apk']['bytes']==110207648","binding['signed_apk']['bytes']==110211744")
  candidate=candidate.replace('hepta.hcsn029.','hepta.hcsn030.').replace('hepta.029.functional-flight-async-build','hepta.030.functional-monitor-completion-build')
  candidate=candidate.replace('actual029','actual030').replace('same-certificate029','same-certificate030').replace('functional029','functional030')
 if name=='configure_upgrade':
  candidate=candidate.replace('ordinary029 binding','ordinary030 binding').replace('fixed actual028 binding','fixed actual029 binding')
  candidate=candidate.replace('actual029 functional gate','actual030 functional gate').replace('hepta029_installer','hepta030_installer').replace('verify_actual029','verify_actual030')
  candidate=candidate.replace('hepta.029.normal-functional-upgrade','hepta.030.normal-functional-upgrade')
  candidate=candidate.replace(" require_gpu_runtime(pinned(metadata_pin(binding['runtime_config'])))"," require_gpu_runtime(pinned(metadata_pin(binding['runtime_config'])))\n accessibility_proof=require_accessibility_restoration(binding)")
  candidate=candidate.replace("'functional_successor':proof,","'functional_successor':proof,'actual_accessibility_restoration':accessibility_proof,")
 replace(original,candidate)
replace(body('require_current_release'),new_functions['require_current_release'])
position=s.index('def configure_upgrade(');s=s[:position]+new_functions['require_accessibility_restoration']+'\n\n'+s[position:]
tree=ast.parse(s);runner=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Runner')
run_node=next(n for n in runner.body if isinstance(n,ast.FunctionDef) and n.name=='run');run_old=ast.get_source_segment(s,run_node)
run_new=versions(run_old)
run_new=run_new.replace("        self.r['preflight_passed']=True;self.progress()","        self.r['accessibility_binding_before']=self.accessibility_connected('binding-preinstall',settings)\n        self.r['preflight_passed']=True;self.progress()")
run_new=run_new.replace("        self.no_runtime_pending('pending-after')","        self.no_runtime_pending('pending-after')\n        self.r['accessibility_binding_after']=self.accessibility_connected('binding-after-install',settings)")
run_new=run_new.replace('accessibility_settings_preserved=True,runtime_config_preserved=True,','accessibility_settings_preserved=True,runtime_config_preserved=True,accessibility_binding_verified=True,')
replace(run_old,run_new)
position=s.index('    def run(self):');s=s[:position]+textwrap.indent(new_functions['accessibility_connected'],'    ')+'\n\n'+s[position:]
ast.parse(s);dest=HERE/'install_hcsn_candidate030_functional_r1.py';dest.write_text(s)
def sections(text):
 out={}
 for n in ast.parse(text).body:
  if isinstance(n,ast.FunctionDef):out[n.name]=ast.get_source_segment(text,n)
  elif isinstance(n,ast.ClassDef):
   for m in n.body:
    if isinstance(m,ast.FunctionDef):out[n.name+'.'+m.name]=ast.get_source_segment(text,m)
 return out
before,after=sections(raw.decode()),sections(s)
changed=sorted(n for n in before if before[n]!=after[n]);added=sorted(set(after)-set(before))
assert changed==['Runner.run','configure_upgrade','require_current_release','require_parent_install','require_upgrade_metadata','validate'],changed
assert added==['Runner.accessibility_connected','require_accessibility_restoration'],added
assert after['Runner.run']==run_new and after['Runner.lock_check']==before['Runner.lock_check'] and after['main']==before['main']
unchanged={n:sha(x.encode()) for n,x in before.items() if after[n]==x}
report={'schema':'hepta.030.functional-installer-source-transform.v1','passed':True,'original':f['parent_binding'],
 'original_installer':{'path':str(OLD),'bytes':len(raw),'sha256':sha(raw)},'candidate':{'filename':dest.name,'bytes':len(s.encode()),'sha256':sha(s.encode())},
 'changed_functions':changed,'added_functions':added,'unchanged_function_source_sha256':unchanged,
 'original_runner_except_versions_and_two_readonly_binding_checks_preserved':True,'original_guard_dependencies_preserved':True,
 'original_atomic_install_intent_preserved':True,'native_unknown_cleanup_latch_unchanged':True,
 'accessibility_binding_source':values['ACCESSIBILITY_MODULE'],'historical_readonly_no_start_preserved':True,'phone_operations':0}
(HERE/'INSTALLER-TRANSFORM.json').write_text(json.dumps(report,indent=2)+'\n')
(HERE/'install030.patch').write_text(''.join(difflib.unified_diff(raw.decode().splitlines(True),s.splitlines(True),fromfile='actual029-installer.py',tofile=dest.name)))
print(json.dumps({'passed':True,'candidate':report['candidate'],'unchanged_functions':len(unchanged),'changed':changed,'added':added}))
