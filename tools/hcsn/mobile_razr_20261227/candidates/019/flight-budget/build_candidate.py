#!/usr/bin/env python3
"""HOST-only combined019 JAR; all production parents are immutable inputs."""
from pathlib import Path
import hashlib,json,subprocess,traceback,zipfile,os
R=Path('/home/qq/hepta-razr-final-e20-20261229');D=Path(__file__).resolve().parent
PARENT='3ecdd3bcb73614e482ab0879d7ccc2556cc3ba56a0c7f544563b74480f18bcdf'
JD='fbaf0ba6cb91d83442d0c2d486632e14620b4bbac4cd1a326b4eedb01be1ac3a'
RESOURCE='org/trillionnium/hepta/local/GeneralAppResource.class'
HELPER='org/trillionnium/hepta/local/GeneralAppPrepareRequestBudget.class'
EXPORTS=['--add-exports','java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED','--add-exports','java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED']
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pin(p):p=Path(p);return {'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p)}
def check(p,s):
 p=Path(p);assert p.is_file() and not p.is_symlink() and sha(p)==s,str(p);return p
def save(p,v):
 with Path(p).open('x') as f:json.dump(v,f,sort_keys=True,indent=2);f.write('\n')
def main():
 O=D/'build-r1';O.mkdir();result={'schema':'hepta.flight019.prepare-budget-build.v1','pass':False,'phone_calls':0,'socket_calls':0,'signed':False,'installed':False,'business_success_demonstrated':False}
 def run(label,argv,timeout=120):
  argv=list(map(str,argv));save(O/(label+'.ARGV.json'),argv)
  p=subprocess.run(argv,capture_output=True,stdin=subprocess.DEVNULL,timeout=timeout)
  (O/(label+'.stdout')).write_bytes(p.stdout);(O/(label+'.stderr')).write_bytes(p.stderr)
  print(label,p.returncode,flush=True)
  assert p.returncode==0,p.stderr.decode(errors='replace')[-12000:]
  return p.stdout
 try:
  inputs=json.loads((D/'INPUTS.json').read_text())
  for name,digest in inputs['owned_files'].items():check(D/name,digest)
  parent=check(R/'app-candidate018/build-r3/compiled-app.jar',PARENT)
  jd=check(R/'jd019-new-round-app-recovered-r1/build-r1/compiled-app.jar',JD)
  freeze=check(R/'jd019-new-round-app-recovered-r1/FREEZE-JD019-APP.json','1d52ba27321463908174a5f5ff7cf336f20c554e8bb71bb16fcaf6226222642e')
  cfgp=check(R/'app-candidate016/inputs-r2.json','ea745f874a4754af4a9061ea0dd67123a9a3e7bf94d52f37c41217c08eee3e78');cfg=json.loads(cfgp.read_text())
  def tool(v):
   p=check(v['path'],v['sha256']);assert p.is_relative_to(R/'app-candidate013');return p
  java=tool(cfg['pins']['java']);javac=tool(cfg['pins']['javac']);android=tool(cfg['pins']['android_jar'])
  deps=[tool(v) for v in cfg['dependencies'] if Path(v['path']).name!='json-20240303.jar']
  aosp=check(R/'app-candidate013/qualification-final-r3/runtime/aosp-android16-json.jar','1a17f2ecbdae2f8107367d687e123f5e02abad2d5e3a6ad59519c71e03160d2b')
  with zipfile.ZipFile(parent) as a,zipfile.ZipFile(jd) as b:assert a.read(RESOURCE)==b.read(RESOURCE)
  C=O/'classes';C.mkdir();T=O/'tool-classes';T.mkdir();E=O/'empty-sourcepath';E.mkdir()
  source=D/'source/src/org/trillionnium/hepta/local/GeneralAppPrepareRequestBudget.java'
  run('compile-helper',[javac,'--release','8','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',E,'-d',C,source])
  run('compile-tools',[javac,*EXPORTS,'-encoding','UTF-8','-d',T,D/'tools/PatchFlightPrepareBudget.java',D/'tools/VerifyFlightPrepareBudget.java'])
  run('patch-exact-resource',[java,*EXPORTS,'-cp',T,'PatchFlightPrepareBudget',jd,C/RESOURCE])
  classes={p.relative_to(C).as_posix():p.read_bytes() for p in C.rglob('*.class')};assert set(classes)=={RESOURCE,HELPER}
  overlay=O/'class-overlay.zip'
  with zipfile.ZipFile(overlay,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
   for n,b in sorted(classes.items()):
    i=zipfile.ZipInfo(n,(2026,12,30,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;z.writestr(i,b)
  jar=O/'combined-app.jar'
  with zipfile.ZipFile(jd) as old,zipfile.ZipFile(jar,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as new:
   for i in old.infolist():new.writestr(i,classes.get(i.filename,old.read(i.filename)))
   assert HELPER not in old.namelist()
   i=zipfile.ZipInfo(HELPER,(2026,12,30,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;new.writestr(i,classes[HELPER])
  result.update(jar=pin(jar),class_overlay=pin(overlay),parent_018=pin(parent),parent_jd019=pin(jd),jd_freeze=pin(freeze))
  boundary=json.loads(run('budget-bytecode-boundary',[java,*EXPORTS,'-cp',T,'VerifyFlightPrepareBudget',parent,jar]));assert boundary['pass']
  TC=O/'test-classes';TC.mkdir()
  run('compile-tests',[javac,'--release','8','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',E,'-cp',os.pathsep.join(map(str,[android,jar,*deps])),'-d',TC,D/'tests/FlightPrepareBudgetRegression.java',D/'tests/android/os/SystemClock.java'])
  log=O/'actual-class-load.log'
  tests_result=json.loads(run('actual-jar-regression',[java,'-Xverify:all','-Xlog:class+load=info:file='+str(log),'-cp',os.pathsep.join(map(str,[TC,aosp,jar,*deps,android])),'org.trillionnium.hepta.local.FlightPrepareBudgetRegression']))
  assert tests_result['pass'] and tests_result['phone_calls']==0 and tests_result['socket_calls']==0
  for k in ['budget_class_source','transport_class_source','resource_class_source']:assert tests_result[k]=='file:'+str(jar)
  preserved=[];delta=[];added=[]
  with zipfile.ZipFile(parent) as a,zipfile.ZipFile(jar) as b:
   assert len(b.namelist())==len(set(b.namelist()))
   for n in a.namelist():
    assert n in b.namelist(),n
    if a.read(n)==b.read(n):preserved.append(n)
    else:
     assert n==RESOURCE or n.startswith('org/trillionnium/hepta/local/GeneralAppHcsnJdQuery'),n
     delta.append({'name':n,'parent_sha256':hashlib.sha256(a.read(n)).hexdigest(),'sha256':hashlib.sha256(b.read(n)).hexdigest()})
   for n in sorted(set(b.namelist())-set(a.namelist())):
    assert n==HELPER or n=='org/trillionnium/hepta/local/GeneralAppHcsnJdQuery$Request$HomeProposalRetirement.class',n
    added.append({'name':n,'sha256':hashlib.sha256(b.read(n)).hexdigest()})
   for p in TC.rglob('*.class'):assert p.relative_to(TC).as_posix() not in b.namelist()
  save(O/'CLASS-DELTA.json',{'parent':pin(parent),'jar':pin(jar),'changed':delta,'added':added,'preserved_entries':preserved,'all_non_declared_bytes_preserved':True})
  qualifier=check(R/'jd019-new-round-app-recovered-r1/qualify_final_jar_r2.py','1e5ff2c1f345ad482f83a3aa96e2733393168b381d15bf9efc841705dbfb54cc')
  qout=R/'jd019-new-round-app-recovered-r1/qualification-combined-flight019-r1'
  run('jd-final-qualification',['/usr/bin/python3','-B',qualifier,'--jar',jar,'--jar-sha256',sha(jar),'--out',qout],timeout=240)
  jdq=json.loads((qout/'RESULT.json').read_text());assert jdq['pass'] and jdq['jar']['sha256']==sha(jar)
  result.update(budget_boundary=boundary,budget_regression=tests_result,jd_qualification=pin(qout/'RESULT.json'),class_delta=pin(O/'CLASS-DELTA.json'),changed_entries=delta,added_entries=added,preserved_entry_count=len(preserved),source=pin(source),inputs=pin(D/'INPUTS.json'),shared_inputs=[pin(p) for p in [cfgp,java,javac,android,aosp,*deps]],source_files=[pin(D/n) for n in inputs['owned_files']])
  result['pass']=True
 except BaseException as e:result.update(error=repr(e),traceback=traceback.format_exc())
 save(O/'RESULT.json',result);print(json.dumps({'pass':result['pass'],'result':pin(O/'RESULT.json'),'error':result.get('error')}),flush=True)
 return 0 if result['pass'] else 1
if __name__=='__main__':raise SystemExit(main())
