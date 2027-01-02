#!/usr/bin/env python3
"""HOST-only real-JAR regressions with immutable historical fixtures and synthetic clocks."""
from pathlib import Path
import argparse,hashlib,json,os,subprocess,traceback
D=Path(__file__).resolve().parent
R=Path('/home/qq/hepta-razr-final-e20-20261229')
BASE=Path('/home/qq/hepta-razr-daf91a-20261231/release022/ctrip/build-r1/compiled-app.jar')
E=Path('/home/qq/hepta-razr-daf91a-20261231/release022/controller568766022-r1/controller/source/sessions/ctrip022-main-a1/entry-1798709144518733662-tap')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def ref(p):p=Path(p);return dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))
def checked(p,h):
 p=Path(p);assert p.is_file() and not p.is_symlink() and sha(p)==h,(str(p),sha(p));return p
def save(p,v):
 with Path(p).open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--out',required=True);a=ap.parse_args()
 out=Path(a.out).resolve();assert out.parent==D and not out.exists();out.mkdir()
 result={'schema':'hepta.ctrip.new-preparation-envelope.qualification.v1','pass':False,'phone_calls':0,'model_calls':0,'original_phone_failure_rewritten':False,'business_success':False}
 def run(name,argv):
  argv=list(map(str,argv));save(out/(name+'.ARGV.json'),argv)
  p=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,timeout=180)
  (out/(name+'.stdout')).write_bytes(p.stdout);(out/(name+'.stderr')).write_bytes(p.stderr)
  assert p.returncode==0,(name,p.returncode,p.stderr.decode(errors='replace')[-12000:])
  return p.stdout
 try:
  jar=checked(D/'build-r2/compiled-app.jar','760fa7e6a17a23e38b155d677473c52a2688b9b3136306a52db96259e5ef3e1a')
  checked(BASE,'7eb0ec8737b2ce739aace6f860a094ddce370e408135e714ce3dd02c0c9a985b')
  cfgp=checked(R/'app-candidate016/inputs-r2.json','ea745f874a4754af4a9061ea0dd67123a9a3e7bf94d52f37c41217c08eee3e78');cfg=json.loads(cfgp.read_text())
  def tool(v):return checked(v['path'],v['sha256'])
  java=tool(cfg['pins']['java']);javac=tool(cfg['pins']['javac']);android=tool(cfg['pins']['android_jar'])
  deps=[tool(x) for x in cfg['dependencies'] if Path(x['path']).name!='json-20240303.jar']
  aosp=checked(R/'app-candidate013/qualification-final-r3/runtime/aosp-android16-json.jar','1a17f2ecbdae2f8107367d687e123f5e02abad2d5e3a6ad59519c71e03160d2b')
  clock=checked(R/'flight019-prepare-budget-candidate-r1/tests/android/os/SystemClock.java','35599035696aea8f0ba4c03594a29f89162e5a4aba8be29d156466c232bea386')
  oldclient=checked(R/'flight019-prepare-budget-candidate-r1/tests/FlightPrepareBudgetRegression.java','e0be2f5c4bc0b1dd1ec74962cb9866e2ac3153347bf3e6d42f740c30d38f27b3')
  fixture=checked(R/'flight020-protocol-and-close-r1/tests/PrepareBrokerBudgetRegression.java','e79aa517740c5680b3e197b04d564813f13f3fc333a531f4b848e2ee824d3779')
  newtest=D/'tests/NewPreparationBudgetRegression.java'
  t=out/'test-classes';t.mkdir();empty=out/'empty-sourcepath';empty.mkdir()
  run('compile-tests',[javac,'--release','8','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',empty,'-cp',os.pathsep.join(map(str,[android,jar,*deps])),'-d',t,clock,oldclient,fixture,newtest])
  cp=os.pathsep.join(map(str,[t,aosp,jar,*deps,android]))
  journal=E/'after-tap-general-13.json';start=E/'after-tap-general-19.json';end=E/'after-tap-general-20.json';origin=json.loads((E/'after-tap-general-18.json').read_text())
  save(out/'FIXTURE-INPUTS.json',{'private_saved_fixtures':[ref(x) for x in (journal,start,end,E/'after-tap-general-18.json')],'current_authority':False,'mutated_in_memory_only':True})
  new=json.loads(run('new-budget',[java,'-cp',cp,'org.trillionnium.hepta.background.NewPreparationBudgetRegression',journal,start,end,str(origin['observed_elapsed_ms'])]));assert new['pass']
  legacy=json.loads(run('legacy-client',[java,'-cp',cp,'org.trillionnium.hepta.local.FlightPrepareBudgetRegression']));assert legacy['pass']
  result.update({'pass':True,'production_jar':ref(jar),'parent_jar':ref(BASE),'tests':[ref(newtest),ref(oldclient),ref(fixture),ref(clock)],'new_boundaries':new,'legacy_client':legacy,'runner':ref(Path(__file__))})
 except BaseException as e:
  result['error']=type(e).__name__+': '+str(e);result['traceback']=traceback.format_exc()
 finally:
  save(out/'RESULT.json',result);print(json.dumps({'pass':result['pass'],'result':ref(out/'RESULT.json'),'error':result.get('error'),'new_checks':result.get('new_boundaries',{}).get('checks'),'legacy_checks':result.get('legacy_client',{}).get('checks')},ensure_ascii=False))
 if not result['pass']:raise SystemExit(1)
if __name__=='__main__':main()
