#!/usr/bin/env python3
"""Prepare isolated022 sources and run actual HOST-only qualification."""
from pathlib import Path
import hashlib,json,os,subprocess,sys,time,traceback
sys.dont_write_bytecode=True
R=Path('/home/qq/hepta-razr-final-e20-20261229')
D=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
C=D/'ctrip'
O=R/'ctrip021-prepared-route-candidate-r1'
J='7eb0ec8737b2ce739aace6f860a094ddce370e408135e714ce3dd02c0c9a985b'
PINS={
 'SOURCE-MANIFEST.json':'78988255bc22b8e3954a8dbf74c96e65a4dd1bc1028c8f9457b50462f54500da',
 'build_candidate.py':'254953e20c3a1a1322653fa0ab7898979486a0d72e48417276ecd39af6d6e303',
 'qualify_final_jar.py':'78c2f1bd76e537bcb6e9fa8a2a0303767bb4e1a25595491a979d3901fe7190e7',
 'qualify_consumer_r2.py':'887c28030b10490f43af2586ead4f9c68a7b33d72b7731f639a5796a75b44c65',
 'tests/CtripPreparedRouteRegression.java':'84f918e9307a40151261afb4e3c940665ef7b0f2a3a2725371778345ada6951b',
 'tools/PatchCtripPreparedRoute.java':'44f044e9a5d65c0ee12710b73786083f434e93a6b2d61dadbf2e4c792e8eec10',
 'consumer-r2/ordinary_hcsn_flight_workflow.py':'21766f2da4a0c338c02788252e412f7238aa11868de033cf08f7c7107aa2b512'}
def need(ok,reason):
 if not ok:raise ValueError(reason)
def pin(p):
 p=Path(p)
 need(p.is_absolute() and p.resolve()==p and p.is_file() and not p.is_symlink() and p.stat().st_nlink==1,'canonical input '+str(p))
 raw=p.read_bytes();return dict(path=str(p),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def fixed(p,h):
 need(pin(p)['sha256']==h,'hash mismatch '+str(p));return Path(p)
def save(p,v):
 need(Path(p).is_relative_to(D),'isolated output')
 with Path(p).open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,sort_keys=True,indent=2);f.write('\n')
def main():
 need(Path(__file__).resolve()==D/'prepare022.py','isolated script')
 need(not C.exists(),'fresh output');C.mkdir(mode=0o700)
 (D/'compiler-tmp').mkdir(mode=0o700)
 report={'schema':'hepta022.host-qualification.v1','pass':False,'phone_calls':0,'signed':False,'installed':False,
  'device_acceptance':'NOT_RUN','commands':[],'runner':pin(__file__)}
 def run(label,argv):
  argv=list(map(str,argv));save(C/(label+'.ARGV.json'),argv);start=time.monotonic()
  env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',TMPDIR=str(D/'compiler-tmp'))
  with (C/(label+'.stdout')).open('xb') as so,(C/(label+'.stderr')).open('xb') as se:
   p=subprocess.run(argv,stdin=subprocess.DEVNULL,stdout=so,stderr=se,env=env,timeout=240)
  row=dict(label=label,returncode=p.returncode,seconds=time.monotonic()-start)
  report['commands'].append(row);print(json.dumps(row),flush=True)
  need(p.returncode==0,label+': '+(C/(label+'.stderr')).read_text(errors='replace')[-6000:]+'\n'+(C/(label+'.stdout')).read_text(errors='replace')[-3000:])
 try:
  previous=json.loads(fixed(O/'qualification-r1/RESULT.json','057ad6b21372eb741322c40c0da1315b7aa98704ab9bac187f9b0e206adeb26d').read_bytes())
  PINS['tools/VerifyCtripPreparedRouteBoundary.java']=next(x['sha256'] for x in previous['sources'] if x['path'].endswith('/tools/VerifyCtripPreparedRouteBoundary.java'))
  derivation=[]
  for rel,h in PINS.items():
   src=fixed(O/rel,h);dst=C/rel;dst.parent.mkdir(parents=True,exist_ok=True);raw=src.read_bytes()
   if rel=='qualify_consumer_r2.py':
    a=b"D=R/'ctrip021-prepared-route-candidate-r1'";b=b'D=Path(__file__).resolve().parent'
    need(raw.count(a)==1,'output root replacement');raw=raw.replace(a,b)
    change='Only output root isolation; fixtures, assertions and consumer unchanged'
   else:change='Byte identical'
   with dst.open('xb') as f:f.write(raw)
   derivation.append(dict(source=pin(src),copy=pin(dst),change=change))
  save(C/'RUNNER-DERIVATION.json',derivation)
  run('build-candidate',[sys.executable,'-I','-B',C/'build_candidate.py','--out',C/'build-r1'])
  jar=fixed(C/'build-r1/compiled-app.jar',J)
  run('actual-jar-qualification',[sys.executable,'-I','-B',C/'qualify_final_jar.py','--jar',jar,'--jar-sha256',J,'--out',C/'qualification-r1'])
  run('actual-consumer-qualification',[sys.executable,'-I','-B',C/'qualify_consumer_r2.py','--source',C/'consumer-r2/ordinary_hcsn_flight_workflow.py','--out',C/'qualification-consumer-r2'])
  build=json.loads((C/'build-r1/RESULT.json').read_bytes())
  jq=json.loads((C/'qualification-r1/RESULT.json').read_bytes());cq=json.loads((C/'qualification-consumer-r2/RESULT.json').read_bytes())
  need(build['pass'] is True and jq['pass'] is True and cq['passed'] is True,'qualification')
  need(build['compiled_jar']==pin(jar) and jq['actual_final_jar']==pin(jar),'actual JAR binding')
  need(cq['source']['sha256']==PINS['consumer-r2/ordinary_hcsn_flight_workflow.py'],'consumer binding')
  report.update({'pass':True,'compiled_jar':pin(jar),'byte_identical_to_reviewed_candidate':True,
   'build':pin(C/'build-r1/RESULT.json'),'actual_jar':pin(C/'qualification-r1/RESULT.json'),
   'consumer':pin(C/'qualification-consumer-r2/RESULT.json'),'consumer_source':pin(C/'consumer-r2/ordinary_hcsn_flight_workflow.py'),
   'runner_derivation':pin(C/'RUNNER-DERIVATION.json'),'regression_checks':jq['regression']['check_count'],
   'boundary_checks':jq['boundary']['check_count'],'consumer_cases':cq['case_count'],'full_business_success_fixture':False})
 except BaseException as e:report.update(error=repr(e),traceback=traceback.format_exc())
 save(D/'QUALIFICATION-RESULT.json',report)
 print(json.dumps(dict(**{'pass':report['pass']},result=pin(D/'QUALIFICATION-RESULT.json'),error=report.get('error'))),flush=True)
 return 0 if report['pass'] else 1
if __name__=='__main__':raise SystemExit(main())
