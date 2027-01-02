#!/usr/bin/env python3
"""Exact two-class overlay over the frozen actual025 JAR; no device operations."""
from pathlib import Path
import os
import hashlib,json,subprocess,zipfile
A=Path(__file__).resolve().parent;O=Path(os.environ['HEPTA_026_ARCHIVE_ROOT'])
J=A.parent/'leased316-host-consumer-r1/composed025-r2/compiled-app.jar'
def pin(p):
 b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
assert pin(J)['sha256']=='067e332f88f82a3ffaa82ec5825c52c7453fb03d41a50392f27a4614054395f0'
assert json.loads((A/'candidate-compile-r3/RESULT.json').read_text())['pass']
D=A/'assembled-r2';D.mkdir(exist_ok=True);T=A/'tools';T.mkdir(exist_ok=True)
exports=[]
for x in ['asm','asm.tree','asm.util']:exports+=['--add-exports','java.base/jdk.internal.org.objectweb.'+x+'=ALL-UNNAMED']
javac=O/'app-candidate013/toolchain/jdk/bin/javac';java=javac.with_name('java')
stages=[]
for name,cmd in [('compile_assembler',[str(javac),*exports,'-d',str(T),str(T/'ComposeCtripInitialization026R2.java')]),
                 ('compose_methods',[str(java),*exports,'-cp',str(T),'ComposeCtripInitialization026R2',str(A),str(J)])]:
 p=subprocess.run(cmd,capture_output=True,text=True,timeout=90)
 (D/(name+'.stdout.txt')).write_text(p.stdout);(D/(name+'.stderr.txt')).write_text(p.stderr)
 stages.append({'name':name,'argv':cmd,'returncode':p.returncode,'stdout':pin(D/(name+'.stdout.txt')),'stderr':pin(D/(name+'.stderr.txt'))})
 print(name,p.returncode,p.stdout[-18000:],p.stderr[-12000:])
 if p.returncode:
  (D/'RESULT.json').write_text(json.dumps({'pass':False,'stages':stages,'phone_operations':0},indent=2)+'\n')
  raise SystemExit(p.returncode)
classes={str(p.relative_to(D/'classes')):p.read_bytes() for p in (D/'classes').rglob('*.class')}
assert set(classes)=={'org/trillionnium/hepta/background/ProfileOwnedTask.class','org/trillionnium/hepta/background/BackgroundDisplayBroker.class'}
out=D/'compiled-app.jar';overlay=D/'class-overlay.zip'
with zipfile.ZipFile(J) as z,zipfile.ZipFile(out,'w') as w:
 for item in z.infolist():w.writestr(item,classes.get(item.filename,z.read(item.filename)))
with zipfile.ZipFile(overlay,'w',compression=zipfile.ZIP_DEFLATED) as z:
 for n,b in sorted(classes.items()):
  info=zipfile.ZipInfo(n,(2000,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b)
with zipfile.ZipFile(J) as z,zipfile.ZipFile(out) as w:
 assert set(z.namelist())==set(w.namelist())
 changed=[n for n in z.namelist() if z.read(n)!=w.read(n)]
 assert set(changed)==set(classes)
 classmap=[{'entry':n,'before_bytes':len(z.read(n)),'before_sha256':hashlib.sha256(z.read(n)).hexdigest(),
            'bytes':len(w.read(n)),'sha256':hashlib.sha256(w.read(n)).hexdigest()} for n in changed]
 count=sum(n.endswith('.class') for n in w.namelist())
report={'schema':'hepta.ctrip026.actual025-method-composition.v1','pass':True,'parent':pin(J),
 'jar':pin(out),'overlay':pin(overlay),'class_count':count,'changed_classes':classmap,'new_classes':[],
 'stages':stages,'source_delta':pin(A/'SOURCE-r3.diff'),'source_builder':pin(A/'make_candidate_sources_r3.py'),
 'assembler_source':pin(T/'ComposeCtripInitialization026R2.java'),'assembler_recipe':pin(Path(__file__)),
 'unchanged_classes_kept_as_original_bytes':True,'phone_operations':0,'device_validation':'pending'}
(D/'RESULT.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('FINAL',json.dumps(report,ensure_ascii=False,indent=2))
