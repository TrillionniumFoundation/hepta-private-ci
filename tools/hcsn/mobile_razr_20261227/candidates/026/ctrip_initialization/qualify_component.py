#!/usr/bin/env python3
"""Run actual production classes with explicit HOST fixtures. No phone operations."""
from pathlib import Path
import os
import argparse,hashlib,json,re,subprocess,shutil
A=Path(__file__).resolve().parent;O=Path(os.environ['HEPTA_026_ARCHIVE_ROOT'])
parser=argparse.ArgumentParser();parser.add_argument('--jar',type=Path,default=A/'assembled-r2/compiled-app.jar');parser.add_argument('--out',type=Path,default=A/'tests-r2')
args=parser.parse_args();D=args.out;D.mkdir(exist_ok=True);(D/'classes').mkdir(exist_ok=True)
J=A.parent/'leased316-host-consumer-r1/composed025-r2/compiled-app.jar';C=args.jar
def pin(p):
 b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
assert pin(J)['sha256']=='067e332f88f82a3ffaa82ec5825c52c7453fb03d41a50392f27a4614054395f0'
sources=[A/'tests-r2/CtripInitializationTransition026Test.java']
for rel,expected in [('org/trillionnium/hepta/background/EarlyLaunchCookieHostTest.java','a75968f23d74b5b0f24d23f495c135901deac8441f184c5e130bf2da939ed823'),('android/os/SystemClock.java',None)]:
 p=O/'vd017-lifecycle-combined-r1/tests'/rel
 if expected:assert pin(p)['sha256']==expected
 q=D/'inherited-source'/rel;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(p.read_bytes());sources.append(q)
android=O/'app-candidate013/deps/compiler/android.jar';jrt=O/'app-candidate013/qualification-final-r3/runtime/aosp-android16-json.jar';jdk=O/'app-candidate013/toolchain/jdk/bin'
commands=[('compile',[str(jdk/'javac'),'-source','8','-target','8','-encoding','UTF-8','-proc:none','-sourcepath',str(A/'empty-sourcepath'),
 '-cp',str(J)+':'+str(jrt)+':'+str(android),'-d',str(D/'classes'),*[str(p) for p in sources]])]
def runtime(jar):return str(D/'classes')+':'+str(jar)+':'+str(jrt)+':'+str(android)
commands.extend([('baseline',[str(jdk/'java'),'-cp',runtime(J),'org.trillionnium.hepta.background.CtripInitializationTransition026Test','baseline',str(D/'BASELINE.json')]),
 ('candidate',[str(jdk/'java'),'-cp',runtime(C),'org.trillionnium.hepta.background.CtripInitializationTransition026Test',str(D/'RESULT.json')]),
 ('inherited_cookie',[str(jdk/'java'),'-cp',runtime(C),'org.trillionnium.hepta.background.EarlyLaunchCookieHostTest'])])
stages=[]
for name,cmd in commands:
 p=subprocess.run(cmd,capture_output=True,text=True,timeout=100)
 (D/(name+'.stdout.txt')).write_text(p.stdout);(D/(name+'.stderr.txt')).write_text(p.stderr)
 stages.append({'name':name,'argv':cmd,'returncode':p.returncode,'stdout':pin(D/(name+'.stdout.txt')),'stderr':pin(D/(name+'.stderr.txt'))})
 print('STAGE',name,p.returncode);print(p.stdout[-18000:])
 if p.returncode:print(p.stderr[-12000:]);break
ok=len(stages)==4 and all(x['returncode']==0 for x in stages)
report={'schema':'hepta.ctrip026.actual-jar-host-regression.v1','pass':ok,'parent':pin(J),'candidate':pin(C),
 'sources':[pin(p) for p in sources],'recipe':pin(Path(__file__)),'stages':stages,'phone_operations':0,'android_validation':'pending',
 'fixture_scope':'Production Owner/Transient/root/global/recents code; synthetic HOST platform observations and original HOST SystemClock port.'}
if ok:
 old=json.loads((D/'BASELINE.json').read_text());new=json.loads((D/'RESULT.json').read_text())
 m=re.search(r'RESULT checks=(\d+) passed=true',(D/'inherited_cookie.stdout.txt').read_text());assert m
 report.update(baseline_tests=old['passed'],candidate_tests=new['passed'],inherited_cookie_tests=int(m.group(1)),
  baseline_result=pin(D/'BASELINE.json'),candidate_result=pin(D/'RESULT.json'))
(D/'RUN.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('SUMMARY',json.dumps({k:v for k,v in report.items() if k not in ['stages','sources']},ensure_ascii=False,indent=2))
raise SystemExit(0 if ok else 1)
