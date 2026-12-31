#!/usr/bin/env python3
"""Isolated JD021 source + exact020 Observation overlay. HOST only."""
from pathlib import Path
import argparse,hashlib,json,os,subprocess,traceback,zipfile,difflib
R=Path('/home/qq/hepta-razr-final-e20-20261229');D=Path(__file__).resolve().parent
BASE=R/'combined020-r1/build-r1/combined-app.jar'
BASE_SHA='e77ec93aaf71abdac6536a4a18e757cde15df49f2823152a202835a749a56731'
Q='org/trillionnium/hepta/local/GeneralAppHcsnJdQuery'
H='org/trillionnium/hepta/local/GeneralAppHcsnJdPreparedInput'
O='org/trillionnium/hepta/local/GeneralAppObservation.class'
PINS={'source/GeneralAppHcsnJdQuery.java':'08e67b1db64ccff6c699e15bd91c7d19611defe058603f1f6cbb8060d6162e90',
 'source/GeneralAppHcsnJdPreparedInput.java':'46998092d6aacfde38cf00c419f4a9d679c0258526dbbce46fa98bc2da9064cf',
 'tools/PatchJdPreparedHome.java':'a6674544a56172c837fad1b75bc7eabf26232fbbb28e9979025d4bccd631eac1'}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pin(p):p=Path(p);return dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))
def checked(p,h):
 p=Path(p);assert p.is_file() and not p.is_symlink() and sha(p)==h,str(p);return p
def save(p,v):
 with Path(p).open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def family(n,p):return n==p+'.class' or n.startswith(p+'$') and n.endswith('.class')
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--out',required=True);a=ap.parse_args()
 out=Path(a.out);assert out.parent==D;out.mkdir()
 result={'schema':'hepta.jd021.prepared-home.actual-family-build.v1','pass':False,'phone_calls':0,'apk_built':False,'runtime_qualified':False}
 def run(label,argv):
  argv=list(map(str,argv));save(out/(label+'.ARGV.json'),argv)
  p=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,timeout=180)
  (out/(label+'.stdout')).write_bytes(p.stdout);(out/(label+'.stderr')).write_bytes(p.stderr)
  print(label,p.returncode,flush=True);assert p.returncode==0,p.stderr.decode(errors='replace')[-12000:];return p.stdout
 try:
  checked(BASE,BASE_SHA)
  owned=[checked(D/n,h) for n,h in PINS.items()]
  cfgp=checked(R/'app-candidate016/inputs-r2.json','ea745f874a4754af4a9061ea0dd67123a9a3e7bf94d52f37c41217c08eee3e78');cfg=json.loads(cfgp.read_text())
  def tool(v):
   p=checked(v['path'],v['sha256']);assert p.is_relative_to(R/'app-candidate013');return p
  java=tool(cfg['pins']['java']);javac=tool(cfg['pins']['javac']);android=tool(cfg['pins']['android_jar'])
  deps=[tool(v) for v in cfg['dependencies'] if Path(v['path']).name!='json-20240303.jar']
  empty=out/'empty-sourcepath';empty.mkdir()
  tc=out/'tool-classes';tc.mkdir()
  exports=['--add-exports','java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED','--add-exports','java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED']
  run('compile-transform',[javac,*exports,'-d',tc,D/'tools/PatchJdPreparedHome.java'])
  bridges=out/'bridge-classes';(bridges/O).parent.mkdir(parents=True)
  transformed=json.loads(run('transform-observation',[java,*exports,'-cp',tc,'PatchJdPreparedHome',BASE,bridges/O]))
  oldsource=checked(R/'jd019-new-round-app-recovered-r1/source/src/org/trillionnium/hepta/local/GeneralAppHcsnJdQuery.java','30980a465fdd60184f7850c2b21fe0be7f32fe1e08c4ae4d52c0c2c72d74dcdf')
  original=out/'baseline-classes';original.mkdir()
  common=[javac,'--release','8','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',empty]
  run('compile-original-query',[*common,'-cp',os.pathsep.join(map(str,[android,BASE,*deps])),'-d',original,oldsource])
  with zipfile.ZipFile(BASE) as parent:
   expected={n for n in parent.namelist() if family(n,Q)}
   actual={p.relative_to(original).as_posix() for p in original.rglob('*.class')}
   assert actual==expected,(actual,expected)
   for n in expected:assert (original/n).read_bytes()==parent.read(n),n
  classes=out/'classes';classes.mkdir()
  run('compile-candidate',[*common,'-cp',os.pathsep.join(map(str,[android,bridges,BASE,*deps])),'-d',classes,*owned[:2]])
  delta={p.relative_to(classes).as_posix():p.read_bytes() for p in classes.rglob('*.class')}
  assert delta and all(family(n,Q) or family(n,H) for n in delta),list(delta)
  assert expected<=set(delta)
  delta[O]=(bridges/O).read_bytes()
  jar=out/'compiled-app.jar';overlay=out/'class-overlay.zip'
  retained=[];changed=[];added=[]
  with zipfile.ZipFile(BASE) as old:
   names=old.namelist();assert len(names)==len(set(names));stamp=old.getinfo(O).date_time
   with zipfile.ZipFile(jar,'x') as new:
    for info in old.infolist():
     original_bytes=old.read(info.filename);data=delta.get(info.filename,original_bytes);new.writestr(info,data)
     if data==original_bytes:retained.append(info.filename)
     else:changed.append(info.filename)
    for name in sorted(set(delta)-set(names)):
     info=zipfile.ZipInfo(name,stamp);info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
     new.writestr(info,delta[name]);added.append(name)
   with zipfile.ZipFile(overlay,'x') as new:
    for name in sorted(set(changed+added)):
     info=zipfile.ZipInfo(name,stamp);info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
     new.writestr(info,delta[name])
  with zipfile.ZipFile(BASE) as old,zipfile.ZipFile(jar) as new:
   assert len(new.namelist())==len(set(new.namelist()))
   assert set(new.namelist())==set(old.namelist())|set(added)
   for name in retained:assert old.read(name)==new.read(name)
   for name,data in delta.items():assert data==new.read(name)
  diff=''.join(difflib.unified_diff(oldsource.read_text().splitlines(True),(D/'source/GeneralAppHcsnJdQuery.java').read_text().splitlines(True),fromfile=str(oldsource),tofile='candidate/GeneralAppHcsnJdQuery.java'))
  (out/'QUERY.diff').write_text(diff)
  save(out/'CLASS-DELTA.json',{'changed':changed,'added':added,'retained_count':len(retained),
     'classes':{n:{'bytes':len(delta[n]),'sha256':hashlib.sha256(delta[n]).hexdigest()} for n in sorted(changed+added)}})
  result.update(pass_=True,base=pin(BASE),jar=pin(jar),overlay=pin(overlay),transform=transformed,
      exact_old_query_recompiled=True,changed=changed,added=added,preserved_parent_entry_count=len(retained),
      source_inputs=[pin(p) for p in owned],original_query_source=pin(oldsource),input_manifest=pin(cfgp),
      compiler=pin(javac),java=pin(java),android=pin(android),dependencies=[pin(p) for p in deps])
  result['pass']=result.pop('pass_')
 except BaseException as e:result.update(error=repr(e),traceback=traceback.format_exc())
 save(out/'RESULT.json',result);print(json.dumps({'pass':result['pass'],'result':pin(out/'RESULT.json'),'jar':result.get('jar'),'error':result.get('error')}),flush=True)
 return 0 if result['pass'] else 1
if __name__=='__main__':raise SystemExit(main())
