#!/usr/bin/env python3
"""HOST-only exact-parent Ctrip prepared-route compilation; no phone or model."""
from pathlib import Path
import argparse,hashlib,importlib.util,json,os,subprocess,traceback,zipfile
R=Path('/home/qq/hepta-razr-final-e20-20261229')
D=Path(__file__).resolve().parent
BASE=Path('/home/qq/hepta-razr-daf91a-20261231/release022/ctrip/build-r1/compiled-app.jar')
BASE_SHA='7eb0ec8737b2ce739aace6f860a094ddce370e408135e714ce3dd02c0c9a985b'
PREFIX='org/trillionnium/hepta/local/'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def ref(p):p=Path(p);return dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))
def checked(p,h):
 p=Path(p);assert p.is_file() and not p.is_symlink() and sha(p)==h,(str(p),sha(p));return p
def save(p,v):
 with Path(p).open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--out',required=True);a=ap.parse_args()
 out=Path(a.out).resolve();assert out.parent==D and not out.exists();out.mkdir()
 result={'schema':'hepta.ctrip.new-preparation-envelope.build.v1','pass':False,'phone_calls':0,'model_calls':0}
 def run(name,argv):
  argv=list(map(str,argv));save(out/(name+'.ARGV.json'),argv)
  p=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,timeout=180)
  (out/(name+'.stdout')).write_bytes(p.stdout);(out/(name+'.stderr')).write_bytes(p.stderr)
  assert p.returncode==0,(name,p.returncode,p.stderr.decode(errors='replace')[-12000:])
  return p.stdout
 try:
  checked(BASE,BASE_SHA)
  manifest_path=checked(D/'SOURCE-MANIFEST.json','9ef0716d10487b55b1f53732aa157397755a20c8ad7ed3d49dfc489c41111361')
  manifest=json.loads(manifest_path.read_text());sources=[checked(x['path'],x['sha256']) for x in manifest['source_files']]
  cfgp=checked(R/'app-candidate016/inputs-r2.json','ea745f874a4754af4a9061ea0dd67123a9a3e7bf94d52f37c41217c08eee3e78');cfg=json.loads(cfgp.read_text())
  def tool(v):
   p=checked(v['path'],v['sha256']);assert p.is_relative_to(R/'app-candidate013');return p
  java=tool(cfg['pins']['java']);javac=tool(cfg['pins']['javac']);android=tool(cfg['pins']['android_jar'])
  deps=[tool(x) for x in cfg['dependencies'] if Path(x['path']).name!='json-20240303.jar']
  C=out/'classes';C.mkdir();E=out/'empty-sourcepath';E.mkdir()
  run('compile',[javac,'--release','8','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',E,'-cp',
      os.pathsep.join(map(str,[android,BASE,*deps])),'-d',C,*sources])
  V=out/'tool-classes';V.mkdir();exports=['--add-exports','java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED','--add-exports','java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED']
  patch=D/'tools/PatchNewPreparationBudget.java'
  run('compile-patch',[javac,*exports,'-d',V,patch])
  patched=C
  transformed=json.loads(run('patch',[java,*exports,'-cp',V,'PatchNewPreparationBudget',BASE,patched]))
  assert transformed['pass']
  cp=checked(R/'app-candidate018/closure-exact-overlay-r1/synthetic_accessor_closure_exact_overlay.py','55812f18b428a481593738533447189115e20b5ac94ea9a2cde8d3626a49c847')
  spec=importlib.util.spec_from_file_location('ctrip_exact_closure',cp);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
  with zipfile.ZipFile(BASE) as z:
   assert len(z.namelist())==len(set(z.namelist()))
   old={n:z.read(n) for n in z.namelist()};entries=z.infolist()
  replacements={str(p.relative_to(C)):p.read_bytes() for p in C.rglob('*.class')}
  assert set(replacements)=={PREFIX+n+'.class' for n in ('GeneralAppPrepareRequestBudget','GeneralAppPermissionPreparation','GeneralAppResource')} | {'org/trillionnium/hepta/background/'+n+'.class' for n in ('GeneralAppPreparationEnvelopeBudget','GeneralAppPrepareBrokerBudget','GeneralAppPermissionRequest','GeneralAppCompletedRecovery')}
  new=dict(old);new.update(replacements)
  oldc={n:b for n,b in old.items() if n.endswith('.class')};newc={n:b for n,b in new.items() if n.endswith('.class')}
  abi=[]
  for n,b in oldc.items():
   before=mod.parse(b);after=mod.parse(newc[n])
   for k in ('fields','methods'):
    expect={(x['name'],x['descriptor'],x['access']) for x in before[k] if not x['access']&2}
    got={(x['name'],x['descriptor'],x['access']) for x in after[k] if not x['access']&2}
    abi.append(dict(class_name=n,kind=k,removed_nonprivate_members=sorted(expect-got)))
  assert not any(x['removed_nonprivate_members'] for x in abi),'strict ABI'
  delta={n for n,b in newc.items() if n not in oldc or b!=oldc[n]}
  closure=mod.verify(oldc,newc,delta,abi);save(out/'SYNTHETIC-ACCESSOR-CLOSURE.json',closure);assert closure['pass'],'closure'
  save(out/'STRICT-ABI.json',{'pass':True,'checked_classes':len(oldc),'removed_nonprivate_members':0})
  def writezip(path,values,infos=None):
   with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    order=[i.filename for i in infos] if infos else []
    for n in sorted(set(values)-set(order)):order.append(n)
    for n in order:
     i=zipfile.ZipInfo(n,(1980,1,1,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;i.external_attr=0o644<<16
     z.writestr(i,values[n])
  jar=out/'compiled-app.jar';writezip(jar,new,entries)
  overlay=out/'qualified-class-overlay.zip';writezip(overlay,{n:newc[n] for n in sorted(delta)})
  mapping=[]
  for n in sorted(delta):mapping.append(dict(entry=n,before_sha256=hashlib.sha256(oldc[n]).hexdigest() if n in oldc else None,after_sha256=hashlib.sha256(newc[n]).hexdigest(),bytes=len(newc[n])))
  save(out/'CLASS-DELTA.json',mapping)
  result.update({'pass':True,'parent':ref(BASE),'source_manifest':ref(manifest_path),'source_files':[ref(p) for p in sources],
   'builder':ref(__file__),'transform_source':ref(patch),'compiled_jar':ref(jar),'overlay':ref(overlay),
   'class_delta':ref(out/'CLASS-DELTA.json'),'changed_classes':mapping,'strict_abi':ref(out/'STRICT-ABI.json'),
   'accessor_closure':ref(out/'SYNTHETIC-ACCESSOR-CLOSURE.json'),'transform':transformed,
   'all_other_entries_byte_identical':True,'shared_inputs':[ref(p) for p in [java,javac,android,*deps,cp]]})
 except BaseException as e:result.update(error=repr(e),traceback=traceback.format_exc())
 save(out/'RESULT.json',result)
 print(json.dumps({'pass':result['pass'],'result':ref(out/'RESULT.json'),'jar':result.get('compiled_jar'),'error':result.get('error')},ensure_ascii=False),flush=True)
 return 0 if result['pass'] else 1
if __name__=='__main__':raise SystemExit(main())
