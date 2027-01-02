#!/usr/bin/env python3
"""Freeze actual Calculator030 recovery refs and run HOST-only installer check."""
import ast,copy,difflib,hashlib,json,os,subprocess,sys,types
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
PARENT=ROOT/'product032-readonly-lifecycle-r1/installer-source-r4'
OUT=ROOT/'product032-readonly-lifecycle-r1/installer-final-r1'
RELEASE=ROOT/'release568766032-r1'
PARENT_PIN={'bytes':44214,'sha256':'4c93b0f070af8ae68c02b9d9d324cff127c745b2a0b106ffd0f895517e9c2c68'}
RECOVERY={'path':'/home/qq/hepta-razr-d1b5e200-controller030-readonly-r1/calculator-orphan1057-emergency-r1/continuation-r4/ARCHIVE-RESULT.json',
 'bytes':55979,'sha256':'1c0ac8c7312fc15f37ebcf5147971e4b7e1d217b31401672db5f26e9432d9ea7'}
VERIFIER={'path':'/home/qq/hepta-razr-d1b5e200-controller030-readonly-r1/calculator-orphan1057-emergency-r1/continuation-r4/calculator030_emergency_continuation_r4.py',
 'bytes':40974,'sha256':'4148f7c4072e29e764593f320d8fc9ce1d8e12dae5c06ebba2aeef6b8c67f4a6'}
def need(x,m):
 if not x:raise RuntimeError(m)
def encoded(v):return(json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def pin(b):return{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def ref(p):return{'path':str(p),**pin(p.read_bytes())}
def read_ref(p):
 b=Path(p['path']).read_bytes();need(pin(b)=={k:p[k]for k in('bytes','sha256')},'actual input pin '+p['path']);return b
def write(p,b):
 with p.open('xb')as f:f.write(b);f.flush();os.fsync(f.fileno())
 need(p.read_bytes()==b,'readback');return ref(p)
def functions(text):
 out={}
 def walk(nodes,prefix=''):
  for n in nodes:
   if isinstance(n,ast.FunctionDef):out[prefix+n.name]=ast.get_source_segment(text,n)
   elif isinstance(n,ast.ClassDef):walk(n.body,prefix+n.name+'.')
 walk(ast.parse(text).body);return out
def main():
 need(not OUT.exists()and not(RELEASE/'INSTALL-BINDING.json').exists(),'new final install binding only')
 source_ref={'path':str(PARENT/'install_hcsn_candidate032_functional_r4.py'),**PARENT_PIN}
 old=read_ref(source_ref).decode();read_ref(RECOVERY);read_ref(VERIFIER)
 need(old.count('RECOVERY_PROOF=None')==1,'one pending proof')
 new=old.replace('RECOVERY_PROOF=None','RECOVERY_PROOF='+repr(RECOVERY),1)
 need(functions(new)==functions(old),'every installer function is byte-identical to qualified r4')
 candidate=json.loads((PARENT/'CANDIDATE-INPUT.PENDING-RECOVERY.json').read_bytes())
 need(candidate['recovery_verifier']==VERIFIER and candidate['original_owner_recovery']is None,'frozen r4 pending input')
 candidate['original_owner_recovery']=RECOVERY
 entry=OUT/'install_hcsn_candidate032_functional_final_r1.py'
 m=types.ModuleType('hepta032_final_handoff_readonly');m.__file__=str(entry);exec(compile(new,str(entry),'exec'),m.__dict__)
 actual=m.require_current_release(candidate,{'serial':candidate['serial'],'boot_id':candidate['boot_id']})
 need(actual['passed']is True and actual['current_phone_idle_verified']is False,'actual recovery is not fresh installer idle')
 OUT.mkdir(mode=0o700);entry_ref=write(entry,new.encode());candidate['installer']=entry_ref
 binding_ref=write(RELEASE/'INSTALL-BINDING.json',encoded(candidate))
 handoff_ref=write(OUT/'RECOVERY-HANDOFF-VERIFIED.json',encoded(actual))
 diff=write(OUT/'FINAL-r4-PROOF-ONLY.patch',''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),
  fromfile=source_ref['path'],tofile=str(entry))).encode())
 write(OUT/'SOURCE-DELTA.json',encoded({'schema':'hepta.032.final-installer-proof-only-delta.v1','passed':True,
  'parent':source_ref,'candidate':entry_ref,'only_changed_constant':'RECOVERY_PROOF','all_functions_byte_identical':True,
  'original_recovery':RECOVERY,'verifier':VERIFIER,'phone_operations':0}))
 argv=[sys.executable,'-I','-B',str(entry),'--binding',binding_ref['path'],'--binding-sha256',binding_ref['sha256'],
  '--out',str(RELEASE/'install-host-check032-final-r1'),'--check-only']
 write(OUT/'HOST-CHECK.argv.json',encoded(argv))
 done=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,timeout=180)
 stdout_ref=write(OUT/'HOST-CHECK.stdout',done.stdout);stderr_ref=write(OUT/'HOST-CHECK.stderr',done.stderr)
 write(OUT/'HOST-CHECK.exit.json',encoded({'exit_code':done.returncode,'phone_operations':0,'mode':'check-only'}))
 need(done.returncode==0,'actual HOST check-only failed')
 result=RELEASE/'install-host-check032-final-r1/RESULT.json';checked=json.loads(result.read_bytes())
 need(checked['passed']is True and checked['mode']=='check-only'and checked['installed']is False
  and checked['install_attempted']is False and checked['binding']==binding_ref
  and checked['commands']==[],'HOST check remains phone-free')
 commands={}
 for mode,name in [('preflight-only','install-preflight032-final-r1'),('install-once','install-functional032-r1')]:
  commands[mode]=[sys.executable,'-I','-B',str(entry),'--binding',binding_ref['path'],'--binding-sha256',binding_ref['sha256'],
   '--out',str(RELEASE/name),'--'+mode]
 delivery={'schema':'hepta.032.actual-final-installer-delivery.v1','passed':True,'installer':entry_ref,'binding':binding_ref,
  'actual_recovery_handoff':handoff_ref,'host_check_result':ref(result),'host_check_stdout':stdout_ref,'host_check_stderr':stderr_ref,
  'minimal_source_diff':diff,'reviewable_commands_not_executed':commands,'phone_operations':0,'installation_attempted':False,
  'fresh_live_idle_identity_accessibility_preferences_choices_required':True,'npu_unknown_cleanup_latch_preserved':True}
 dref=write(OUT/'DELIVERY.json',encoded(delivery))
 print(json.dumps({'passed':True,'delivery':dref,'installer':entry_ref,'binding':binding_ref,'host_check_result':ref(result),
  'commands_not_executed':commands},ensure_ascii=False))
if __name__=='__main__':
 try:main()
 except BaseException as e:
  import traceback
  OUT.mkdir(mode=0o700,exist_ok=True)
  p=OUT/'FAILURE.json'
  if not p.exists():write(p,encoded({'passed':False,'error':type(e).__name__+': '+str(e),'traceback':traceback.format_exc(),
   'phone_operations':0,'installation_attempted':False}))
  raise
