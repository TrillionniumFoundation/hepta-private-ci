#!/usr/bin/env python3
"""Actual-final-JAR Ctrip prepared-route qualification; no Android/phone calls."""
from pathlib import Path
import argparse,hashlib,importlib.util,json,os,subprocess,traceback,zipfile
R=Path('/home/qq/hepta-razr-final-e20-20261229');D=Path(__file__).resolve().parent
BASE=Path('/tmp/hepta-root021-final-e20-20261231/combined021-r1/build-r1/combined-app.jar')
BASE_SHA='4deb2717dffc446b62c1548795231a70a702639b38528182fa6e93327979cfd5'
QUALIFIED=D/'build-r1/compiled-app.jar';QUALIFIED_SHA='7eb0ec8737b2ce739aace6f860a094ddce370e408135e714ce3dd02c0c9a985b'
PREFIX='org/trillionnium/hepta/local/'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def ref(p):p=Path(p);return dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))
def checked(p,h):
 p=Path(p);assert p.is_file() and not p.is_symlink() and sha(p)==h,(str(p),sha(p));return p
def save(p,v):
 with Path(p).open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--jar',required=True);ap.add_argument('--jar-sha256',required=True);ap.add_argument('--out',required=True);a=ap.parse_args()
 out=Path(a.out).resolve();assert out.parent==D and not out.exists();out.mkdir()
 result={'schema':'hepta.ctrip021.prepared-route.actual-final-jar.v1','pass':False,'phone_calls':0,'model_calls':0,'device_acceptance':'NOT_RUN','full_android_capture_executed':False}
 def run(name,argv):
  argv=list(map(str,argv));save(out/(name+'.ARGV.json'),argv)
  p=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,timeout=180)
  (out/(name+'.stdout')).write_bytes(p.stdout);(out/(name+'.stderr')).write_bytes(p.stderr)
  print(name,p.returncode,flush=True);assert p.returncode==0,(name,p.returncode,p.stderr.decode(errors='replace')[-12000:])
  return p.stdout
 try:
  jar=checked(a.jar,a.jar_sha256);checked(BASE,BASE_SHA);checked(QUALIFIED,QUALIFIED_SHA)
  manifest=json.loads(checked(D/'SOURCE-MANIFEST.json','78988255bc22b8e3954a8dbf74c96e65a4dd1bc1028c8f9457b50462f54500da').read_text())
  source_files=[checked(x['path'],x['sha256']) for x in manifest['source_files']]
  original=checked(R/'source-coldbuild020-r1/source/src/org/trillionnium/hepta/local/GeneralAppHcsnSearchProposal.java','20981464d144077344c6708ab9d6c0f8e491109d815658a745a9f9b0d6b79d1b')
  old=original.read_text();new=source_files[0].read_text()
  first='        void requireRoutedOrigin(';last='        JSONObject routingEvidence('
  assert old[old.index(first):old.index(last)]==new[new.index(first):new.index(last)],'original guard source'
  start='        private RecoveredRoute recoverUnclaimedHomeRead('
  old_prefix=old[old.index(start):old.index('                fresh=GeneralAppObservation.capture(run);routingReads++;',old.index(start))]
  new_prefix=new[new.index(start):new.index('                RecoveredRoute preparation=prepareRoutedInput(source,plan,deadline);',new.index(start))]
  assert old_prefix==new_prefix,'all original private recovery admission source'
  cfg=json.loads(checked(R/'app-candidate016/inputs-r2.json','ea745f874a4754af4a9061ea0dd67123a9a3e7bf94d52f37c41217c08eee3e78').read_text())
  def tool(v):
   p=checked(v['path'],v['sha256']);assert p.is_relative_to(R/'app-candidate013');return p
  java=tool(cfg['pins']['java']);javac=tool(cfg['pins']['javac']);android=tool(cfg['pins']['android_jar'])
  deps=[tool(x) for x in cfg['dependencies'] if Path(x['path']).name!='json-20240303.jar']
  aosp=checked(R/'app-candidate013/qualification-final-r3/runtime/aosp-android16-json.jar','1a17f2ecbdae2f8107367d687e123f5e02abad2d5e3a6ad59519c71e03160d2b')
  related=[]
  with zipfile.ZipFile(QUALIFIED) as q,zipfile.ZipFile(jar) as j:
   for n in q.namelist():
    if n.startswith(PREFIX+'GeneralAppHcsnSearchProposal') or n.startswith(PREFIX+'GeneralAppHcsnFlightPreparedInput') or n==PREFIX+'GeneralAppObservation.class':
     assert j.read(n)==q.read(n),('reviewed related class changed',n);related.append(n)
  own=[D/'tests/CtripPreparedRouteRegression.java',D/'tools/PatchCtripPreparedRoute.java',D/'tools/VerifyCtripPreparedRouteBoundary.java']
  clock=checked(R/'jd016-candidate-r1/tests/android/os/SystemClock.java','789fec45d8f5c0bf3e03fd3aa653c794d094cec7a9da8003af443273fef03580')
  C=out/'test-classes';C.mkdir();E=out/'empty-sourcepath';E.mkdir()
  run('compile-tests',[javac,'--release','8','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',E,
    '-cp',os.pathsep.join(map(str,[android,jar,*deps])),'-d',C,own[0],clock])
  log=out/'regression-class-load.log'
  regression=json.loads(run('regression',[java,'-Xverify:all','-Xlog:class+load=info:file='+str(log),
    '-cp',os.pathsep.join(map(str,[C,aosp,jar,*deps,android])),'org.trillionnium.hepta.local.CtripPreparedRouteRegression',
    jar,R/'ctrip021-live-route-audit-r1/originals']))
  assert regression['pass'] and regression['production_class_source']=='file:'+str(jar)
  V=out/'boundary-classes';V.mkdir();exports=['--add-exports','java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED','--add-exports','java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED']
  run('compile-boundary',[javac,*exports,'-d',V,*own[1:]])
  boundary=json.loads(run('boundary',[java,*exports,'-cp',V,'VerifyCtripPreparedRouteBoundary',BASE,jar]));assert boundary['pass']
  cp=checked(R/'app-candidate018/closure-exact-overlay-r1/synthetic_accessor_closure_exact_overlay.py','55812f18b428a481593738533447189115e20b5ac94ea9a2cde8d3626a49c847')
  spec=importlib.util.spec_from_file_location('ctrip_qual_closure',cp);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
  def inventory(p):
   with zipfile.ZipFile(p) as z:
    assert len(z.namelist())==len(set(z.namelist()))
    return {n:z.read(n) for n in z.namelist() if n.endswith('.class')}
  oldc=inventory(BASE);newc=inventory(jar);abi=[]
  assert set(oldc)<=set(newc)
  for n,b in oldc.items():
   before=mod.parse(b);after=mod.parse(newc[n])
   for k in ('fields','methods'):
    expected={(m['name'],m['descriptor'],m['access']) for m in before[k] if not m['access']&2}
    current={(m['name'],m['descriptor'],m['access']) for m in after[k] if not m['access']&2}
    abi.append({'class':n,'kind':k,'removed_nonprivate_members':sorted(expected-current)})
  assert not any(x['removed_nonprivate_members'] for x in abi),'strict nonprivate ABI'
  delta={n for n in newc if n not in oldc or newc[n]!=oldc[n]}
  closure=mod.verify(oldc,newc,delta,abi);save(out/'SYNTHETIC-ACCESSOR-CLOSURE.json',closure);assert closure['pass']
  save(out/'STRICT-ABI.json',{'pass':True,'checked_class_count':len(oldc),'removed_nonprivate_members':0})
  result.update({'pass':True,'actual_final_jar':ref(jar),'parent':ref(BASE),'qualified_component_jar':ref(QUALIFIED),
   'qualification_runner':ref(__file__),'sources':[ref(p) for p in source_files+own+[clock]],'related_classes':related,
   'regression':regression,'boundary':boundary,'qualification_check_count':regression['check_count']+boundary['check_count'],
   'strict_abi':ref(out/'STRICT-ABI.json'),'accessor_closure':ref(out/'SYNTHETIC-ACCESSOR-CLOSURE.json'),
   'original_private_origin_source_preserved':True,'original_recovery_admission_source_preserved':True,
   'new_full_preparation_and_input_device_path':'NOT_RUN; ROOT must validate actual same-budget virtual-display flow'})
 except BaseException as e:result.update(error=repr(e),traceback=traceback.format_exc())
 save(out/'RESULT.json',result)
 print(json.dumps({'pass':result['pass'],'result':ref(out/'RESULT.json'),'checks':result.get('qualification_check_count'),'error':result.get('error')}),flush=True)
 return 0 if result['pass'] else 1
if __name__=='__main__':raise SystemExit(main())
