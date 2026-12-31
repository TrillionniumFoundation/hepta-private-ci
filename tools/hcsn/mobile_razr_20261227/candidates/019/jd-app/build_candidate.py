#!/usr/bin/env python3
"""Isolated family build. No APK/signing/deployment/Android operation."""
from pathlib import Path
import argparse,hashlib,json,os,subprocess,traceback,zipfile
R=Path('/home/qq/hepta-razr-final-e20-20261229');D=Path(__file__).resolve().parent
BASE_SHA='3ecdd3bcb73614e482ab0879d7ccc2556cc3ba56a0c7f544563b74480f18bcdf'
SOURCE_SHA='30980a465fdd60184f7850c2b21fe0be7f32fe1e08c4ae4d52c0c2c72d74dcdf'
PREFIX='org/trillionnium/hepta/local/GeneralAppHcsnJdQuery'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pin(p):p=Path(p);return {'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p)}
def checked(p,s):
 p=Path(p);assert p.is_file() and not p.is_symlink() and sha(p)==s,str(p);return p
def save(p,v):
 with Path(p).open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def family(n):return n==PREFIX+'.class' or (n.startswith(PREFIX+'$') and n.endswith('.class'))
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--out',required=True);a=ap.parse_args()
 O=Path(a.out);assert O.parent==D;O.mkdir()
 result={'schema':'hepta.jd019.family-build.v1','pass':False,'phone_calls':0,'signed':False,'deployed':False,'runtime_qualified':False}
 try:
  base=checked(R/'app-candidate018/build-r3/compiled-app.jar',BASE_SHA)
  source=checked(D/'source/src/org/trillionnium/hepta/local/GeneralAppHcsnJdQuery.java',SOURCE_SHA)
  cfgp=checked(R/'app-candidate016/inputs-r2.json','ea745f874a4754af4a9061ea0dd67123a9a3e7bf94d52f37c41217c08eee3e78');cfg=json.loads(cfgp.read_text())
  def tool(v):
   p=checked(v['path'],v['sha256']);assert p.is_relative_to(R/'app-candidate013'),str(p);return p
  javac=tool(cfg['pins']['javac']);android=tool(cfg['pins']['android_jar'])
  deps=[tool(v) for v in cfg['dependencies'] if Path(v['path']).name!='json-20240303.jar']
  C=O/'classes';C.mkdir();E=O/'empty-sourcepath';E.mkdir()
  argv=list(map(str,[javac,'--release','8','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',E,'-cp',os.pathsep.join(map(str,[android,base,*deps])),'-d',C,source]))
  save(O/'JAVAC-ARGV.json',argv);p=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,timeout=120)
  (O/'javac.stdout').write_bytes(p.stdout);(O/'javac.stderr').write_bytes(p.stderr)
  assert p.returncode==0,p.stderr.decode(errors='replace')
  changed={p.relative_to(C).as_posix():p for p in sorted(C.rglob('*.class'))}
  assert changed and all(family(n) for n in changed),list(changed)
  J=O/'compiled-app.jar';Z=O/'class-overlay.zip';retained=[];added=[]
  with zipfile.ZipFile(base) as old:
   names=old.namelist();assert len(names)==len(set(names))
   assert {n for n in names if family(n)}<=set(changed)
   stamp=old.getinfo(PREFIX+'.class').date_time
   with zipfile.ZipFile(J,'x') as new:
    for info in old.infolist():
     if info.filename in changed:new.writestr(info,changed[info.filename].read_bytes())
     else:new.writestr(info,old.read(info.filename));retained.append(info.filename)
    for name in sorted(set(changed)-set(names)):
     info=zipfile.ZipInfo(name,stamp);info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
     new.writestr(info,changed[name].read_bytes());added.append(name)
   with zipfile.ZipFile(Z,'x',compression=zipfile.ZIP_DEFLATED) as new:
    for name,p in sorted(changed.items()):
     info=zipfile.ZipInfo(name,stamp);info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16;new.writestr(info,p.read_bytes())
  with zipfile.ZipFile(base) as old,zipfile.ZipFile(J) as new:
   assert len(new.namelist())==len(set(new.namelist()))
   assert set(new.namelist())==set(old.namelist())|set(added)
   for n in retained:assert old.read(n)==new.read(n),n
   for n,p in changed.items():assert new.read(n)==p.read_bytes(),n
  result.update({'pass':True,'base':pin(base),'source':pin(source),'compiler':pin(javac),'android':pin(android),'dependencies':[pin(p) for p in deps],'input_manifest':pin(cfgp),'jar':pin(J),'overlay':pin(Z),'class_family':{n:pin(p) for n,p in sorted(changed.items())},'preserved_parent_entry_count':len(retained),'new_class_names':added,'production_family_only':True})
 except BaseException as e:result.update(error=repr(e),traceback=traceback.format_exc())
 save(O/'RESULT.json',result);print(json.dumps({'pass':result['pass'],'result':pin(O/'RESULT.json'),'jar':result.get('jar'),'error':result.get('error')}),flush=True)
 return 0 if result['pass'] else 1
if __name__=='__main__':raise SystemExit(main())
