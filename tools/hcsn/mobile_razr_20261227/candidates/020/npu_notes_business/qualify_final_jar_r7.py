#!/usr/bin/env python3
"""Run the frozen NPU020 affected suites on a supplied composed JAR. HOST only."""
import argparse,hashlib,json,subprocess,sys,zipfile
from pathlib import Path
R=Path('/home/qq/hepta-razr-final-e20-20261229');C=R/'npu020-business-candidate-r1'
FREEZE_SHA='0db908297136de6b7afe1bc637da8b4c06646d69cb5e0b92f753a53ac44c3ac1'
BASE_JAR_SHA='6c3bd9f14d3bcceeded5e7d9821b534abbe960b788bf6f4882ea3727b926b312'
def digest(b):return hashlib.sha256(b).hexdigest()
def pin(p):
 b=Path(p).read_bytes();return dict(path=str(p),bytes=len(b),sha256=digest(b))
def checked(p,h):
 p=Path(p);assert p.is_absolute() and p.resolve()==p and p.is_file() and p.stat().st_nlink==1
 b=p.read_bytes();assert digest(b)==h,str(p);return b
def save(p,v):
 with p.open('x') as f:json.dump(v,f,indent=2,sort_keys=True);f.write('\n')
def main():
 a=argparse.ArgumentParser(description=__doc__);a.add_argument('--jar',type=Path,required=True);a.add_argument('--jar-sha',required=True);a.add_argument('--out',type=Path,required=True);v=a.parse_args()
 checked(v.jar,v.jar_sha);f=json.loads(checked(C/'FREEZE-NPU020-APP-R4.json',FREEZE_SHA))
 assert v.out.is_absolute() and not v.out.exists() and v.out.parent.resolve()==v.out.parent and v.out.parent==C
 v.out.mkdir();result=dict(schema='hepta020.npu-component-final-jar-qualification.v1',passed=False,actual_jar=pin(v.jar),component_freeze=pin(C/'FREEZE-NPU020-APP-R4.json'),phone_operations=0,native_operations=0,full_inherited_suite_claimed=False)
 rows=[]
 try:
  with zipfile.ZipFile(v.jar) as z:
   for row in f['class_delta']:
    raw=z.read(row['path']);assert len(raw)==row['after']['bytes'] and digest(raw)==row['after']['sha256'],row['path']
  result['actual_frozen_component_classes']=len(f['class_delta'])
  specs=[('boundary','qualify_boundary_final_r4.py','qualification-final-r4'),('bytecode','qualify_bytecode_r3.py','qualification-bytecode-r3')]
  commands=[]
  for label,name,oldout in specs:
   p=f['qualification_drivers'][name];text=checked(p['path'],p['sha256']).decode()
   target='C/"build-r4/compiled-app.jar"';assert text.count(target)==1
   text=text.replace(target,'pathlib.Path('+repr(str(v.jar))+')')
   assert text.count(BASE_JAR_SHA)==1;text=text.replace(BASE_JAR_SHA,v.jar_sha)
   target='O=C/'+json.dumps(oldout);assert text.count(target)==1
   text=text.replace(target,'O=pathlib.Path('+repr(str(v.out/label))+')')
   script=v.out/(label+'-derived.py');script.write_text(text);compile(text,str(script),'exec')
   commands.append((label,[sys.executable,'-I','-B',str(script)],v.out/label/'RESULT.json'))
  for label,name in [('engine','qualify_engine_lifecycle_r1.py'),('ui','qualify_ui_r1.py')]:
   p=f['qualification_drivers'][name];checked(p['path'],p['sha256'])
   destination=v.out.with_name(v.out.name+'-'+label)
   commands.append((label,[sys.executable,'-I','-B',p['path'],'--jar',str(v.jar),'--jar-sha',v.jar_sha,'--out',str(destination)],destination/'RESULT.json'))
  for label,argv,report in commands:
   save(v.out/(label+'.ARGV.json'),argv)
   p=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=240)
   (v.out/(label+'.stdout')).write_bytes(p.stdout);(v.out/(label+'.stderr')).write_bytes(p.stderr)
   row=dict(label=label,returncode=p.returncode,stdout=pin(v.out/(label+'.stdout')),stderr=pin(v.out/(label+'.stderr')))
   if report.exists():
    q=json.loads(report.read_text());row['report']=pin(report);row['passed']=q['passed'];assert q['actual_jar']['sha256']==v.jar_sha
   else:row['passed']=False
   rows.append(row)
  result['passed']=len(rows)==4 and all(r['passed'] and r['returncode']==0 for r in rows)
  result['qualification_counts']=f['qualification_counts']
 except Exception as error:result['error']=str(error)
 result['groups']=rows;save(v.out/'RESULT.json',result)
 print(json.dumps(dict(passed=result['passed'],result=pin(v.out/'RESULT.json'),error=result.get('error'))))
 return 0 if result['passed'] else 2
if __name__=='__main__':raise SystemExit(main())
