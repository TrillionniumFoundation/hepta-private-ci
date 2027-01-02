#!/usr/bin/env python3
"""Create-only HOST normal-empty-close overlay; original historical records are read-only fixtures."""
from pathlib import Path
import hashlib,json,subprocess,traceback,zipfile
R=Path('/home/qq/hepta-razr-final-e20-20261229');D=Path(__file__).resolve().parent
BASE=R/'flight019-prepare-budget-candidate-r1/build-r1/combined-app.jar'
P=D/'budget-build-r1/compiled-app.jar'
BASE_SHA='1771d5f9fe7c3f283cd60e6f6a65ba602d837919aac095a111fa02ea6cb16d65'
P_SHA='55e5ed3d5b215ca04b1db1ddb37252a64159cf94a1614220c858d490efdc50ce'
REPLACED=['org/trillionnium/hepta/background/ReleasedUndispatchedProfileOrigin.class','org/trillionnium/hepta/local/GeneralAppResource$NormalCleanupReply.class','org/trillionnium/hepta/local/BackgroundSession.class']
ADDED=['org/trillionnium/hepta/background/GeneralAppNormalEmptyProtocol.class','org/trillionnium/hepta/local/GeneralAppNormalEmptyClose.class']
EXPORTS=['--add-exports','java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED','--add-exports','java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED']
def ref(p):
 b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def put(p,v):
 with p.open('x') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def main():
 O=D/'normal-build-r2';O.mkdir();result={'schema':'hepta.normal-empty-close-build.v1','pass':False,'phone_operations':0,'original_historical_records_modified':False}
 def run(n,args):
  args=list(map(str,args));put(O/(n+'.argv.json'),args);p=subprocess.run(args,capture_output=True,timeout=180)
  (O/(n+'.stdout')).write_bytes(p.stdout);(O/(n+'.stderr')).write_bytes(p.stderr);put(O/(n+'.result.json'),{'exit_code':p.returncode});print(n,p.returncode,flush=True)
  if p.returncode:raise RuntimeError(n+': '+p.stderr.decode(errors='replace')[-12000:])
  return p.stdout
 try:
  assert ref(P)['sha256']==P_SHA and ref(BASE)['sha256']==BASE_SHA
  cfg=json.loads((R/'app-candidate016/inputs-r2.json').read_text());tools={}
  for name in ('java','javac','android_jar'):
   v=cfg['pins'][name];p=Path(v['path']);assert p.is_relative_to(R/'app-candidate013') and ref(p)['sha256']==v['sha256'];tools[name]=p
  aosp=R/'app-candidate013/qualification-final-r3/runtime/aosp-android16-json.jar';assert ref(aosp)['sha256']=='1a17f2ecbdae2f8107367d687e123f5e02abad2d5e3a6ad59519c71e03160d2b'
  classes=O/'classes';classes.mkdir();t=O/'tools';t.mkdir();tests=O/'tests';tests.mkdir();empty=O/'empty';empty.mkdir()
  run('tools-javac',[tools['javac'],*EXPORTS,'-encoding','UTF-8','-d',t,D/'tools-r2/PatchNormalEmptyClose.java',D/'tools-r2/VerifyNormalEmptyClose.java'])
  run('patch',[tools['java'],*EXPORTS,'-cp',t,'PatchNormalEmptyClose',P,classes])
  sources=[D/'source/src/org/trillionnium/hepta/background/GeneralAppNormalEmptyProtocol.java',D/'source/src/org/trillionnium/hepta/local/GeneralAppNormalEmptyClose.java']
  run('helper-javac',[tools['javac'],'--release','8','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',empty,'-cp',':'.join(map(str,[classes,P,aosp,tools['android_jar']])),'-d',classes,*sources])
  delta={p.relative_to(classes).as_posix():p.read_bytes() for p in classes.rglob('*.class')};assert set(delta)==set(REPLACED+ADDED)
  jar=O/'compiled-app.jar';overlay=O/'normal-class-overlay.zip'
  with zipfile.ZipFile(P) as old,zipfile.ZipFile(jar,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
   for i in old.infolist():z.writestr(i,delta.get(i.filename,old.read(i.filename)))
   for n in sorted(ADDED):assert n not in old.namelist();i=zipfile.ZipInfo(n,(2026,12,30,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;z.writestr(i,delta[n])
  with zipfile.ZipFile(overlay,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
   for n,b in sorted(delta.items()):i=zipfile.ZipInfo(n,(2026,12,30,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;z.writestr(i,b)
  boundary=json.loads(run('inverse-boundary',[tools['java'],*EXPORTS,'-cp',t,'VerifyNormalEmptyClose',BASE,jar]));assert boundary['pass']
  clock=R/'flight019-prepare-budget-candidate-r1/tests/android/os/SystemClock.java'
  cp=':'.join(map(str,[jar,aosp,tools['android_jar']]))
  run('test-javac',[tools['javac'],'--release','8','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',empty,'-cp',cp,'-d',tests,D/'tests/NormalEmptyCloseRegression.java',clock])
  journal=R/'controller568766019-r1/controller/source/sessions/flight019-a1/entry-1798683035846741423-capture/after-capture-general-01.json'
  assert ref(journal)['sha256']=='3b5d7e5433c63794f337355afa630357a8613b8f7151f2f3b59fe23301c7a5d6'
  regression=json.loads(run('actual-normal-regression',[tools['java'],'-Xverify:all','-cp',str(tests)+':'+cp,'org.trillionnium.hepta.local.NormalEmptyCloseRegression',journal]));assert regression['pass']
  for k in ('actual_session_class_source','actual_reply_class_source','actual_origin_class_source'):assert regression[k]=='file:'+str(jar)
  legacy=json.loads(run('original019-counterexample',[tools['java'],'-Xverify:all','-cp',':'.join(map(str,[tests,BASE,aosp,tools['android_jar']])),'org.trillionnium.hepta.local.NormalEmptyCloseRegression',journal,'legacy']));assert legacy['pass']
  with zipfile.ZipFile(P) as a,zipfile.ZipFile(jar) as b:
   assert set(b.namelist())==set(a.namelist())|set(ADDED);assert all(a.read(n)==b.read(n) for n in a.namelist() if n not in REPLACED)
  result.update(parent=ref(P),original019=ref(BASE),jar=ref(jar),normal_overlay=ref(overlay),boundary=boundary,regression=regression,original019_counterexample=legacy,changed_classes=REPLACED,added_classes=ADDED,all_other_parent_entries_byte_identical=True,sources=[ref(p) for p in sources],fixture=ref(journal),shared_inputs=[ref(p) for p in tools.values()]+[ref(aosp),ref(clock)])
  result['pass']=True
 except BaseException as e:result.update(error=repr(e),traceback=traceback.format_exc())
 put(O/'RESULT.json',result);print(json.dumps({'pass':result['pass'],'result':ref(O/'RESULT.json'),'error':result.get('error')}),flush=True)
 return 0 if result['pass'] else 1
if __name__=='__main__':raise SystemExit(main())
