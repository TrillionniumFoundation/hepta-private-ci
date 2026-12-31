#!/usr/bin/env python3
"""Pinned actual-JAR JD019 qualification; HOST only and no production writes."""
from pathlib import Path
import argparse,hashlib,json,os,subprocess,traceback,zipfile
R=Path('/home/qq/hepta-razr-final-e20-20261229');D=Path(__file__).resolve().parent
BASE_SHA='3ecdd3bcb73614e482ab0879d7ccc2556cc3ba56a0c7f544563b74480f18bcdf'
PREFIX='org/trillionnium/hepta/local/GeneralAppHcsnJdQuery'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pin(p):p=Path(p);return {'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p)}
def checked(p,s):
 p=Path(p);assert p.is_file() and not p.is_symlink() and sha(p)==s,str(p);return p
def save(p,v):
 with Path(p).open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def family(n,k):return n==k+'.class' or n.startswith(k+'$') and n.endswith('.class')
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--jar',required=True);ap.add_argument('--jar-sha256',required=True);ap.add_argument('--out',required=True);a=ap.parse_args()
 J=checked(a.jar,a.jar_sha256);O=Path(a.out);assert O.parent==D;O.mkdir()
 result={'schema':'hepta.jd019.actual-jar-qualification.v1','pass':False,'phone_calls':0,'model_calls':0,'full_workflow_executed':False,'phone_success_demonstrated':False}
 def run(label,argv):
  argv=list(map(str,argv));save(O/(label+'.ARGV.json'),argv)
  p=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,timeout=120)
  (O/(label+'.stdout')).write_bytes(p.stdout);(O/(label+'.stderr')).write_bytes(p.stderr)
  print(label,p.returncode,flush=True);assert p.returncode==0,p.stderr.decode(errors='replace')[-10000:];return p.stdout
 try:
  inputs=json.loads((D/'QUALIFICATION-INPUTS-r2.json').read_text())
  snapshot=O/'input-snapshot';snapshot.mkdir()
  result.update({'jar':pin(J),'inputs':pin(D/'QUALIFICATION-INPUTS-r2.json')})
  save(snapshot/'QUALIFICATION-INPUTS.json',inputs)
  for name,digest in inputs['owned_files'].items():
   p=(D/name).resolve();assert p.is_relative_to(D.resolve()),name;checked(p,digest)
   q=snapshot/name;q.parent.mkdir(parents=True,exist_ok=True)
   with q.open('xb') as f:f.write(p.read_bytes())
  for v in inputs['shared_files']:checked(v['path'],v['sha256'])
  cfgp=checked(R/'app-candidate016/inputs-r2.json','ea745f874a4754af4a9061ea0dd67123a9a3e7bf94d52f37c41217c08eee3e78');cfg=json.loads(cfgp.read_text())
  def tool(v):
   p=checked(v['path'],v['sha256']);assert p.is_relative_to(R/'app-candidate013'),str(p);return p
  java=tool(cfg['pins']['java']);javac=tool(cfg['pins']['javac']);android=tool(cfg['pins']['android_jar'])
  deps=[tool(v) for v in cfg['dependencies'] if Path(v['path']).name!='json-20240303.jar']
  aosp=checked(R/'app-candidate013/qualification-final-r3/runtime/aosp-android16-json.jar','1a17f2ecbdae2f8107367d687e123f5e02abad2d5e3a6ad59519c71e03160d2b')
  base=checked(R/'app-candidate018/build-r3/compiled-app.jar',BASE_SHA)
  C=O/'test-classes';C.mkdir();E=O/'empty-sourcepath';E.mkdir()
  sources=[R/'jd016-candidate-r1/tests/JdDispatchLifetimeRegression.java',R/'jd016-candidate-r1/tests/android/os/SystemClock.java',R/'jd017-ax-repair-r1/tests-r2/JdAuthenticationDismissRegression.java',D/'tests/JdNewRoundRetirementRegression.java']
  run('compile-tests',[javac,'--release','8','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',E,'-cp',os.pathsep.join(map(str,[android,J,*deps])),'-d',C,*sources])
  evidence=R/'controller568766018-r1/controller/source/sessions/jd018-a1/entry-1798664941223330442-capture'
  jobs=[('old-dispatch','JdDispatchLifetimeRegression',J,[R/'jd014-current-diagnostic-r1']),
        ('old-authentication','JdAuthenticationDismissRegression',J,[R/'jd017-ax-repair-r1/evidence']),
        ('frozen018-counterexample','JdNewRoundRetirementRegression',base,['baseline',evidence]),
        ('new-round','JdNewRoundRetirementRegression',J,['candidate',evidence])]
  java_runs=[]
  for label,name,jar,args in jobs:
   log=O/(label+'-class-load.log')
   v=json.loads(run(label,[java,'-Xverify:all','-Xlog:class+load=info:file='+str(log),'-cp',os.pathsep.join(map(str,[C,aosp,jar,*deps,android])),'org.trillionnium.hepta.local.'+name,*args]))
   assert v['pass'] and v['phone_calls']==0
   for key in ['producer_class_source','production_class_source','policy_class_source']:
    if key in v:assert v[key]=='file:'+str(jar),(key,v[key])
   java_runs.append({'label':label,'result':v})
  V=O/'boundary-classes';V.mkdir()
  exports=['--add-exports','java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED','--add-exports','java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED']
  tools=[D/'tools/VerifyJdAuthenticationBoundary019.java',D/'tools-r2/VerifyJdNewRoundBoundary.java']
  run('compile-boundaries',[javac,*exports,'-d',V,*tools])
  prior=checked(R/'app-candidate017/build-r1/compiled-app.jar','c0eaf9e87833c9d796aa6a18723d4694fd2a1dcb1b86b4fa2752a53e096d120f')
  boundaries=[]
  for label,name,parent in [('preserved-authentication','VerifyJdAuthenticationBoundary019',prior),('new-round-boundary','VerifyJdNewRoundBoundary',base)]:
   v=json.loads(run(label,[java,*exports,'-cp',V,name,parent,J]));assert v['pass'];boundaries.append({'label':label,'result':v})
  preserved=[];actual_family={}
  guard_names=['GeneralAppObservation','GeneralAppAxTargetContinuity','GeneralAppActionPolicy','GeneralAppToolWorkflowOrigins','ActionDecision','GeneralAppJdReadOnlyRequest','GeneralAppReadTaskResult','GeneralAppSession']
  with zipfile.ZipFile(base) as old,zipfile.ZipFile(J) as now:
   assert len(now.namelist())==len(set(now.namelist()))
   for n in old.namelist():
    if any(family(n,'org/trillionnium/hepta/local/'+k) for k in guard_names):
     assert old.read(n)==now.read(n),n;preserved.append(n)
   for p in (D/'build-r1/classes').rglob('*.class'):
    n=p.relative_to(D/'build-r1/classes').as_posix();assert family(n,PREFIX) and now.read(n)==p.read_bytes(),n;actual_family[n]=sha(p)
   assert actual_family
   assert {n for n in now.namelist() if family(n,PREFIX)}==set(actual_family)
   for p in C.rglob('*.class'):assert p.relative_to(C).as_posix() not in now.namelist()
  result.update({'pass':True,'jar':pin(J),'parent':pin(base),'inputs':pin(D/'QUALIFICATION-INPUTS-r2.json'),'source':pin(D/'source/src/org/trillionnium/hepta/local/GeneralAppHcsnJdQuery.java'),'java_runs':java_runs,'boundaries':boundaries,'original_java_checks':sum(r['result']['check_count'] for r in java_runs if r['label'].startswith('old-')),'new_java_checks':java_runs[-1]['result']['check_count'],'frozen_counterexample_checks':java_runs[-2]['result']['check_count'],'static_boundary_checks':sum(r['result']['check_count'] for r in boundaries),'unchanged_guard_classes':preserved,'qualified_class_family':actual_family,'test_sources':[pin(p) for p in sources],'boundary_sources':[pin(p) for p in tools],'original_auth_guard_checks_preserved_with_exact_one_log_call_normalization':True})
 except BaseException as e:result.update(error=repr(e),traceback=traceback.format_exc())
 save(O/'RESULT.json',result);print(json.dumps({'pass':result['pass'],'result':pin(O/'RESULT.json'),'error':result.get('error')}),flush=True)
 return 0 if result['pass'] else 1
if __name__=='__main__':raise SystemExit(main())
