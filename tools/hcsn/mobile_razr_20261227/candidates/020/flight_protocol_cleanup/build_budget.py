#!/usr/bin/env python3
"""HOST-only exact first-prepare BrokerState overlay and actual-class qualification."""
from pathlib import Path
import hashlib,json,subprocess,traceback,zipfile
R=Path('/home/qq/hepta-razr-final-e20-20261229');D=Path(__file__).resolve().parent
P=R/'flight019-prepare-budget-candidate-r1/build-r1/combined-app.jar'
P_SHA='1771d5f9fe7c3f283cd60e6f6a65ba602d837919aac095a111fa02ea6cb16d65'
C='org/trillionnium/hepta/background/GeneralAppLaunchBudget$BrokerState.class'
H='org/trillionnium/hepta/background/GeneralAppPrepareBrokerBudget.class'
EXPORTS=['--add-exports','java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED','--add-exports','java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED']
def ref(p):
 b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def put(p,v):
 with p.open('x') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def main():
 O=D/'budget-build-r1';O.mkdir();result={'schema':'hepta.first-prepare-budget-build.v1','pass':False,'phone_operations':0}
 def run(n,args):
  args=list(map(str,args));put(O/(n+'.argv.json'),args);p=subprocess.run(args,capture_output=True,timeout=120)
  (O/(n+'.stdout')).write_bytes(p.stdout);(O/(n+'.stderr')).write_bytes(p.stderr)
  put(O/(n+'.result.json'),{'exit_code':p.returncode});print(n,p.returncode,flush=True)
  if p.returncode:raise RuntimeError(n+': '+p.stderr.decode(errors='replace')[-8000:])
  return p.stdout
 try:
  assert ref(P)['sha256']==P_SHA
  cfg=json.loads((R/'app-candidate016/inputs-r2.json').read_text());tools={}
  for name in ('java','javac','android_jar'):
   v=cfg['pins'][name];p=Path(v['path']);assert p.is_relative_to(R/'app-candidate013') and ref(p)['sha256']==v['sha256'];tools[name]=p
  aosp=R/'app-candidate013/qualification-final-r3/runtime/aosp-android16-json.jar';assert ref(aosp)['sha256']=='1a17f2ecbdae2f8107367d687e123f5e02abad2d5e3a6ad59519c71e03160d2b'
  classes=O/'classes';classes.mkdir();t=O/'tools';t.mkdir();tests=O/'tests';tests.mkdir();empty=O/'empty';empty.mkdir()
  source=D/'source/src/org/trillionnium/hepta/background/GeneralAppPrepareBrokerBudget.java'
  run('helper-javac',[tools['javac'],'--release','8','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',empty,'-cp',str(P)+':'+str(aosp)+':'+str(tools['android_jar']),'-d',classes,source])
  run('tools-javac',[tools['javac'],*EXPORTS,'-encoding','UTF-8','-d',t,D/'tools/PatchPrepareBrokerBudget.java',D/'tools/VerifyPrepareBrokerBudget.java'])
  run('patch',[tools['java'],*EXPORTS,'-cp',t,'PatchPrepareBrokerBudget',P,classes/C])
  delta={p.relative_to(classes).as_posix():p.read_bytes() for p in classes.rglob('*.class')};assert set(delta)=={C,H}
  jar=O/'compiled-app.jar';overlay=O/'class-overlay.zip'
  with zipfile.ZipFile(P) as old,zipfile.ZipFile(jar,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
   for i in old.infolist():z.writestr(i,delta.get(i.filename,old.read(i.filename)))
   assert H not in old.namelist();i=zipfile.ZipInfo(H,(2026,12,30,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;z.writestr(i,delta[H])
  with zipfile.ZipFile(overlay,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
   for n,b in sorted(delta.items()):i=zipfile.ZipInfo(n,(2026,12,30,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;z.writestr(i,b)
  boundary=json.loads(run('inverse-boundary',[tools['java'],*EXPORTS,'-cp',t,'VerifyPrepareBrokerBudget',P,jar]));assert boundary['pass']
  cp=str(jar)+':'+str(aosp)+':'+str(tools['android_jar'])
  run('test-javac',[tools['javac'],'--release','8','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',empty,'-cp',cp,'-d',tests,D/'tests/PrepareBrokerBudgetRegression.java'])
  journal=R/'controller568766019-r1/controller/source/sessions/flight019-a1/entry-1798683035846741423-capture/after-capture-general-01.json'
  start=R/'flight019-a1-readonly-diagnostics-r2/owned-GENERAL-PERMISSION-START-json.stdout'
  assert ref(journal)['sha256']=='3b5d7e5433c63794f337355afa630357a8613b8f7151f2f3b59fe23301c7a5d6'
  assert ref(start)['sha256']=='bb7336cef851037a5eb2adf9de0942892fe8af4228dd7f709be9c8e11f7e0fbd'
  regression=json.loads(run('actual-joint-regression',[tools['java'],'-Xverify:all','-cp',str(tests)+':'+cp,'org.trillionnium.hepta.background.PrepareBrokerBudgetRegression',journal,start]));assert regression['pass']
  for k in ('actual_broker_class_source','actual_parser_class_source','helper_class_source'):assert regression[k]=='file:'+str(jar)
  legacy=json.loads(run('original019-counterexample',[tools['java'],'-Xverify:all','-cp',str(tests)+':'+str(P)+':'+str(aosp)+':'+str(tools['android_jar']),'org.trillionnium.hepta.background.PrepareBrokerBudgetRegression',journal,start,'legacy']));assert legacy['pass']
  old=R/'flight019-prepare-budget-candidate-r1/build-r1'
  client=json.loads(run('original-client-regression',[tools['java'],'-Xverify:all','-cp',str(old/'test-classes')+':'+str(aosp)+':'+str(jar)+':'+str(tools['android_jar']),'org.trillionnium.hepta.local.FlightPrepareBudgetRegression']));assert client['pass']
  original_boundary=json.loads(run('original-client-boundary',[tools['java'],*EXPORTS,'-cp',old/'tool-classes','VerifyFlightPrepareBudget',R/'app-candidate018/build-r3/compiled-app.jar',jar]));assert original_boundary['pass']
  with zipfile.ZipFile(P) as a,zipfile.ZipFile(jar) as b:
   assert set(b.namelist())==set(a.namelist())|{H}
   assert all(a.read(n)==b.read(n) for n in a.namelist() if n!=C)
  result.update(pass_=True,parent=ref(P),jar=ref(jar),overlay=ref(overlay),boundary=boundary,regression=regression,legacy_counterexample=legacy,client_regression=client,client_boundary=original_boundary,changed_classes=[C],added_classes=[H],all_other_parent_entries_byte_identical=True,source=ref(source),fixtures=[ref(journal),ref(start)],shared_inputs=[ref(p) for p in tools.values()]+[ref(aosp)])
  result['pass']=True
 except BaseException as e:result.update(error=repr(e),traceback=traceback.format_exc())
 put(O/'RESULT.json',result);print(json.dumps({'pass':result['pass'],'result':ref(O/'RESULT.json'),'error':result.get('error')}),flush=True)
 return 0 if result['pass'] else 1
if __name__=='__main__':raise SystemExit(main())
