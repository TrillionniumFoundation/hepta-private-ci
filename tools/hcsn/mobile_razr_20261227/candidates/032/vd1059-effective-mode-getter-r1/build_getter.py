#!/usr/bin/env python3
import argparse,hashlib,json,pathlib,subprocess,sys,traceback
def ref(p):
 p=pathlib.Path(p);b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def main():
 p=argparse.ArgumentParser();p.add_argument('--root',required=True,type=pathlib.Path);p.add_argument('--jdk-bin',required=True,type=pathlib.Path);p.add_argument('--android-jar',required=True,type=pathlib.Path);p.add_argument('--d8-jar',required=True,type=pathlib.Path);a=p.parse_args()
 root=a.root.resolve();out=root/'build-r1';out.mkdir(exist_ok=False)
 report={'schema':'hepta.vd1059-readonly-getter-build.v1','passed':False,'phone_calls':0,'commands':[]}
 def run(label,argv):
  r=subprocess.run([str(x) for x in argv],capture_output=True,cwd=root,timeout=60)
  (out/(label+'.stdout')).write_bytes(r.stdout);(out/(label+'.stderr')).write_bytes(r.stderr)
  report['commands'].append({'label':label,'argv':[str(x) for x in argv],'exit_code':r.returncode,'stdout':ref(out/(label+'.stdout')),'stderr':ref(out/(label+'.stderr'))})
  if r.returncode:raise RuntimeError(label+' failed: '+r.stderr.decode(errors='replace')[-2000:])
 try:
  assert ref(a.android_jar)['sha256']=='d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a'
  report['tools']=[ref(a.jdk_bin/'javac'),ref(a.jdk_bin/'java'),ref(a.android_jar),ref(a.d8_jar)]
  report['sources']=[ref(p) for p in sorted((root/'source').glob('*.java'))]+[ref(root/'tests/Vd1059ContractTest.java'),ref(root/'build_getter.py')]
  classes=out/'classes';testclasses=out/'test-classes';dexdir=out/'dex'
  for d in [classes,testclasses,dexdir]:d.mkdir()
  run('javac',[a.jdk_bin/'javac','--release','8','-encoding','UTF-8','-Xlint:all','-Werror','-classpath',a.android_jar,'-d',classes,*sorted((root/'source').glob('*.java'))])
  run('compile-host-test',[a.jdk_bin/'javac','--release','8','-encoding','UTF-8','-Xlint:all','-Werror','-classpath',str(classes)+':'+str(a.android_jar),'-d',testclasses,root/'tests/Vd1059ContractTest.java'])
  run('host-contracts',[a.jdk_bin/'java','-classpath',str(testclasses)+':'+str(classes)+':'+str(a.android_jar),'org.trillionnium.hepta.tools.Vd1059ContractTest'])
  tests=json.loads((out/'host-contracts.stdout').read_text());assert tests['passed'] is True and tests['phone_calls']==tests['binder_calls']==0
  report['host_tests']=tests
  run('d8',[a.jdk_bin/'java','-Xmx256m','-cp',a.d8_jar,'com.android.tools.r8.D8','--release','--min-api','29','--lib',a.android_jar,'--output',dexdir,*sorted(classes.rglob('*.class'))])
  dex=(dexdir/'classes.dex').read_bytes();assert dex[:4]==b'dex\n' and len(dex)<262144
  (out/'probe.dex').write_bytes(dex);report['artifact']=ref(out/'probe.dex')
  report['class_files']=[ref(p) for p in sorted(classes.rglob('*.class'))]
  report['passed']=True;report['android_execution']=False
 except BaseException as e:report.update(error=type(e).__name__+': '+str(e),traceback=traceback.format_exc())
 finally:
  (out/'RESULT.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
  print(json.dumps({'passed':report['passed'],'result':ref(out/'RESULT.json'),'artifact':report.get('artifact'),'error':report.get('error'),'phone_calls':0}))
 return 0 if report['passed'] else 1
if __name__=='__main__':sys.exit(main())
