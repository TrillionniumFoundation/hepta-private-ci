#!/usr/bin/env python3
"""Pinned isolated JD label/parser build; no APK, signature or phone operation."""
from pathlib import Path
import argparse,hashlib,json,os,subprocess,traceback,zipfile
R=Path('/home/qq/hepta-razr-final-e20-20261229');D=Path(__file__).resolve().parent
P='org/trillionnium/hepta/local/';OLD='1771d5f9fe7c3f283cd60e6f6a65ba602d837919aac095a111fa02ea6cb16d65'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pin(p):p=Path(p);return {'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p)}
def checked(p,s):
 p=Path(p);assert p.is_file() and not p.is_symlink() and sha(p)==s,str(p);return p
def save(p,v):
 with Path(p).open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--out',required=True);a=ap.parse_args();O=Path(a.out);assert O.parent==D;O.mkdir(mode=0o700)
 result={'schema':'hepta.jd019.home-supplement-build.v1','pass':False,'phone_calls':0,'signed':False,'installed':False,'runtime_qualified':False}
 def run(label,argv):
  argv=list(map(str,argv));save(O/(label+'.ARGV.json'),argv);p=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,timeout=120)
  (O/(label+'.stdout')).write_bytes(p.stdout);(O/(label+'.stderr')).write_bytes(p.stderr)
  assert p.returncode==0,(label,p.returncode,p.stderr.decode(errors='replace')[-10000:]);return p.stdout
 try:
  J=checked(R/'flight019-prepare-budget-candidate-r1/build-r1/combined-app.jar',OLD)
  cfgp=checked(R/'app-candidate016/inputs-r2.json','ea745f874a4754af4a9061ea0dd67123a9a3e7bf94d52f37c41217c08eee3e78');cfg=json.loads(cfgp.read_text())
  def tool(v):
   p=checked(v['path'],v['sha256']);assert p.is_relative_to(R/'app-candidate013');return p
  javac=tool(cfg['pins']['javac']);java=tool(cfg['pins']['java']);android=tool(cfg['pins']['android_jar'])
  deps=[tool(v) for v in cfg['dependencies'] if Path(v['path']).name!='json-20240303.jar']
  helper=checked(D/'source/src/org/trillionnium/hepta/local/GeneralAppJdHomeSupplement.java','566ec53baebd04cab0b929e9c8b950f8c3cd5c2e23f12dd308c10fecfbd1e297')
  patch=checked(D/'tools/PatchJdHomeSupplement.java','314620b3c7266a5664c41732a61e94029318d4fbc0be1fa90aeaa58fe08201c3')
  C=O/'classes';C.mkdir();E=O/'empty-sourcepath';E.mkdir();T=O/'tools';T.mkdir()
  run('javac-helper',[javac,'--release','8','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',E,'-cp',os.pathsep.join(map(str,[android,J,*deps])),'-d',C,helper])
  assert {p.relative_to(C).as_posix() for p in C.rglob('*.class')}=={P+'GeneralAppJdHomeSupplement.class'}
  exports=['--add-exports','java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED','--add-exports','java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED']
  run('javac-patch',[javac,*exports,'-d',T,patch])
  boundary=json.loads(run('patch-and-inverse-check',[java,*exports,'-cp',T,'PatchJdHomeSupplement',J,O/'patched']))
  assert boundary['pass'] and boundary['changed_classes']==2 and boundary['mutation_controls']==6
  changed={p.relative_to(C).as_posix():p for p in C.rglob('*.class')}
  changed.update({p.relative_to(O/'patched').as_posix():p for p in (O/'patched').rglob('*.class')})
  expected={P+'GeneralAppObservation$Node.class',P+'GeneralAppJdHomeProjection.class',P+'GeneralAppJdHomeSupplement.class'}
  assert set(changed)==expected
  out=O/'compiled-app.jar';overlay=O/'class-overlay.zip'
  with zipfile.ZipFile(J) as old:
   assert len(old.namelist())==len(set(old.namelist()))
   stamp=old.getinfo(P+'GeneralAppJdHomeProjection.class').date_time
   def info(name):
    q=zipfile.ZipInfo(name,stamp);q.compress_type=zipfile.ZIP_DEFLATED;q.external_attr=0o100644<<16;return q
   with zipfile.ZipFile(out,'x') as new:
    for q in old.infolist():new.writestr(q,changed[q.filename].read_bytes() if q.filename in changed else old.read(q.filename))
    added=set(changed)-set(old.namelist());assert added=={P+'GeneralAppJdHomeSupplement.class'}
    for name in sorted(added):new.writestr(info(name),changed[name].read_bytes())
   with zipfile.ZipFile(overlay,'x') as z:
    for name,p in sorted(changed.items()):z.writestr(info(name),p.read_bytes())
  keep=[];delta=[]
  with zipfile.ZipFile(J) as old,zipfile.ZipFile(out) as new:
   assert len(new.namelist())==len(set(new.namelist())) and set(new.namelist())==set(old.namelist())|added
   for name in old.namelist():
    same=old.read(name)==new.read(name)
    if name not in changed:assert same,name;keep.append(name)
    else:assert not same;delta.append(name)
   for name,p in changed.items():assert new.read(name)==p.read_bytes()
  assert set(delta)==expected-{P+'GeneralAppJdHomeSupplement.class'}
  result.update({'pass':True,'parent_jar':pin(J),'jar':pin(out),'overlay':pin(overlay),'source':pin(helper),'patch_tool':pin(patch),'builder':pin(__file__),'patch_result':boundary,'changed_classes':sorted(delta),'new_classes':sorted(added),'preserved_original_entries':len(keep),'all_unrelated_original_entries_byte_identical':True,'original_jd_workflow_navigation_currentness_dispatch_and_budgets_unchanged':True,'compiled_class_pins':{n:pin(p) for n,p in sorted(changed.items())},'canonical_toolchain':[pin(javac),pin(java),pin(android)],'dependencies':[pin(p) for p in deps],'input_manifest':pin(cfgp)})
 except BaseException as e:result.update(error=repr(e),traceback=traceback.format_exc())
 save(O/'RESULT.json',result);print(json.dumps({'pass':result['pass'],'result':pin(O/'RESULT.json'),'jar':result.get('jar'),'error':result.get('error')}),flush=True)
 return 0 if result['pass'] else 1
if __name__=='__main__':raise SystemExit(main())
