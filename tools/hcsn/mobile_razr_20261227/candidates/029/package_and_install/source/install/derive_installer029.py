#!/usr/bin/env python3
"""Derive bounded028->029 installer; inherited device guard helpers stay exact."""
import ast,difflib,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
original=ROOT/'original_install028.py';raw=original.read_bytes()
assert len(raw)==34876 and hashlib.sha256(raw).hexdigest()=='ef2f1f34d339dba64f61e739eb3c63922c198cf46dc885fb42e9416821ce4a5d'
s=raw.decode();context=json.loads((ROOT/'INSTALL-INPUT-CONTEXT.json').read_bytes())
drivers=json.loads((ROOT/'INSTALL-RELEASE-DRIVER.json').read_bytes());assert len(drivers)==1
contract=(ROOT/'installer029_contract.py.inc').read_text();ct=ast.parse(contract)
functions={n.name:ast.get_source_segment(contract,n) for n in ct.body if isinstance(n,ast.FunctionDef)}
def replace_one(old,new):
 global s
 assert s.count(old)==1,old
 s=s.replace(old,new)
replace_one('One ordinary same-key HCSN 027 to 028 upgrade','One ordinary same-key functional HCSN 028 to 029 upgrade')
replace_one("RELEASE=TASK/'release568766028-r1'","RELEASE=TASK/'release568766029-r1'")
replace_one("OLD_APK_SHA='7a465f43e4a677e1f1f563c0eeb3a5204182affc8d82c21c0ef34d738c873e50'","OLD_APK_SHA='dd2848d9c394215dfc5b36f700cd287d63047f77d4f6b2959fbffd125a15d6c8'")
old_gpu=next(n for n in ast.parse(s).body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='GPU_RUNTIME' for t in n.targets))
gpu_text=ast.get_source_segment(s,old_gpu)
keys={'schema','serial','boot_id','certificate_sha256','parent_install_binding','parent_install_result','installer','runtime_config','dependencies','tools','signature_input','signature_result','signed_apk','evidence','build_result','functional_successor_gate','current_release_result','current_release_state','current_release_quiescence'}
constants='\n# Actual functional028 ->029 lineage; historical release is not live idle authority.\n'
values={
 'UPGRADE_SCHEMA':'hepta.hcsn.ordinary-package-upgrade029-binding.v1',
 'PARENT_INSTALL_BINDING':context['parent_binding'],
 'PARENT_INSTALL_RESULT':context['install028']['pin'],
 'PARENT_INSTALLER_SHA':'ef2f1f34d339dba64f61e739eb3c63922c198cf46dc885fb42e9416821ce4a5d',
 'SIGNED029_SHA':'6ebcc7a230780d3477c1f94565c68c01d211fcb4c9077f3379d9445b355fd1f4',
 'FUNCTIONAL_SCOPE':'FUNCTIONAL_FLIGHT_ASYNC_READ_SCOPE_FIX',
 'FUNCTIONAL_GATE':{'path':'/home/qq/hepta-razr-daf91a-20261231/release022/product029-flight-async-r1/source-gate-r1/controller_factory_functional_gate029.py','bytes':18877,'sha256':'74b1a8b350d5f04a9b11290885bdeda7aa6663153198f2da31b64e4a890fce80'},
 'RELEASE_STATE':context['release_state']['pin'],'RELEASE_RESULT':context['release_result']['pin'],
 'RELEASE_QUIESCENCE':context['quiescence']['pin'],'RELEASE_DRIVER':drivers[0],
 'RUNTIME_SNAPSHOT':context['runtime_snapshot']['pin']}
for k,v in values.items():constants+=k+'='+repr(v)+'\n'
constants+="NPU_UNKNOWN_CLEANUP=Path('/home/qq/hepta-razr-d1b5e200-npu-groups-r1/INSTRUMENTATION-UNKNOWN-CLEANUP.json')\n"
constants+=gpu_text+'\nUPGRADE_KEYS=set('+repr(sorted(keys))+')\nSELECTION_API=None\n'
start=s.index('# New ordinary 027 -> 028 contract;');end=s.index('SELECTION_API=None',start)+len('SELECTION_API=None')
s=s[:start]+constants+s[end:]
for name in ('require_upgrade_metadata','require_current_release','configure_upgrade'):
 n=next(n for n in ast.parse(s).body if isinstance(n,ast.FunctionDef) and n.name==name)
 replace_one(ast.get_source_segment(s,n),functions[name])
insert=s.index('def require_upgrade_metadata(')
s=s[:insert]+functions['require_native_cleanup_known']+'\n\n'+functions['require_parent_install']+'\n\n'+s[insert:]
tree=ast.parse(s);runner=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Runner')
run=next(n for n in runner.body if isinstance(n,ast.FunctionDef) and n.name=='run')
run_old=ast.get_source_segment(s,run)
run_new=run_old.replace('568766028','__NEW029__').replace('568766027','568766028').replace('__NEW029__','568766029')
replace_one(run_old,run_new)
replace_one("    def lock_check(self):\n        need(self.fd is not None", "    def lock_check(self):\n        require_native_cleanup_known()\n        need(self.fd is not None")
n=next(n for n in ast.parse(s).body if isinstance(n,ast.FunctionDef) and n.name=='validate')
validate=ast.get_source_segment(s,n);replace_one(validate,validate.replace('568766028','568766029'))
out=ROOT/'install_hcsn_candidate029_functional_r1.py';assert not out.exists();out.write_text(s)
old_tree=ast.parse(raw);new_tree=ast.parse(s)
def sections(text,tree):
 out={}
 for n in tree.body:
  if isinstance(n,ast.FunctionDef):out[n.name]=ast.get_source_segment(text,n)
  elif isinstance(n,ast.ClassDef):
   for m in n.body:
    if isinstance(m,ast.FunctionDef):out[n.name+'.'+m.name]=ast.get_source_segment(text,m)
 return out
before=sections(raw.decode(),old_tree);after=sections(s,new_tree)
changed=sorted(n for n in before if before[n]!=after[n]);added=sorted(set(after)-set(before))
assert changed==['Runner.lock_check','Runner.run','configure_upgrade','require_current_release','require_upgrade_metadata','validate']
assert added==['require_native_cleanup_known','require_parent_install']
unchanged={n:hashlib.sha256(x.encode()).hexdigest() for n,x in before.items() if after[n]==x}
assert after['Runner.lock_check']==before['Runner.lock_check'].replace('def lock_check(self):\n','def lock_check(self):\n        require_native_cleanup_known()\n')
assert after['Runner.run']==before['Runner.run'].replace('568766028','__NEW029__').replace('568766027','568766028').replace('__NEW029__','568766029')
report={'schema':'hepta.029.functional-installer-source-transform.v1','passed':True,'original':{'path':context['parent_binding_value']['installer']['path'],'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()},
 'candidate':{'filename':out.name,'bytes':len(s.encode()),'sha256':hashlib.sha256(s.encode()).hexdigest()},'changed_functions':changed,'added_functions':added,'unchanged_function_source_sha256':unchanged,
 'original_runner_except_versions_and_latch_preserved':True,'original_guard_dependencies_preserved':True,'original_atomic_install_intent_preserved':True,'phone_operations':0}
(ROOT/'INSTALLER-TRANSFORM.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
(ROOT/'install029.patch').write_text(''.join(difflib.unified_diff(raw.decode().splitlines(True),s.splitlines(True),fromfile='actual028-installer.py',tofile=out.name)))
print(json.dumps({'passed':True,'candidate':report['candidate'],'unchanged_functions':len(unchanged),'changed':changed,'added':added}))
