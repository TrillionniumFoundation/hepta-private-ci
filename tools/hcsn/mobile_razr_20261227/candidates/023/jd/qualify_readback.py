#!/usr/bin/env python3
"""HOST-only original022 JD readback reproduction and isolated one-class qualification."""
from pathlib import Path
import argparse,hashlib,json,os,re,subprocess,traceback,zipfile
D=Path(__file__).resolve().parent
R=Path('/home/qq/hepta-razr-final-e20-20261229')
BASE=D.parent/'ctrip/build-r1/compiled-app.jar'
BASE_SHA='7eb0ec8737b2ce739aace6f860a094ddce370e408135e714ce3dd02c0c9a985b'
CLS='org/trillionnium/hepta/local/GeneralAppReadTaskResult$JdSearch.class'
NAME=CLS[:-6].replace('/','.')
def pin(p):
 p=Path(p);b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def check(p,h):
 p=Path(p);assert p.is_file() and not p.is_symlink() and pin(p)['sha256']==h,str(p);return p
def save(p,v):
 with p.open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def main():
 a=argparse.ArgumentParser();a.add_argument('--out',required=True);out=Path(a.parse_args().out);assert out.parent==D;out.mkdir()
 result={'schema':'hepta.jd022.leaf-readback-qualification.v1','pass':False,'phone_calls':0,'apk_built':False,'published':False,'device_e2e_qualified':False,'business_success_claimed':False}
 def run(label,argv):
  argv=list(map(str,argv));save(out/(label+'.ARGV.json'),argv);p=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,timeout=180)
  (out/(label+'.stdout')).write_bytes(p.stdout);(out/(label+'.stderr')).write_bytes(p.stderr);print(label,p.returncode,flush=True)
  assert p.returncode==0,p.stderr.decode(errors='replace')[-8000:];return p.stdout
 try:
  base=check(BASE,BASE_SHA)
  source=check(D/'source/GeneralAppReadTaskResult.java','ea277e0cc7b1adca501043afd9dab9ff8c4ed0bd629b4e7138d6196e7903cfc3')
  original=check(R/'source-coldbuild020-r1/source/src/org/trillionnium/hepta/local/GeneralAppReadTaskResult.java','3bd5f8ec84988bd05bc3470a7a93c9c7ac4509eea6ecaa1c68ad08b3f2d0ae6f')
  fixture=check(D/'private/CURRENT-FIXTURE.json','f51350afa294e048dee00419b23f096434f77db7c9594d0f717124b683f07a65')
  selected=check(D/'private/SELECTED-TARGET.json','44baee1fa8ba23fcfa7136e87fee614452f443735fbcd25e2a6eafc4481f2bcd')
  manifest=check(R/'app-candidate016/inputs-r2.json','ea745f874a4754af4a9061ea0dd67123a9a3e7bf94d52f37c41217c08eee3e78');cfg=json.loads(manifest.read_text())
  def tool(v):return check(v['path'],v['sha256'])
  java=tool(cfg['pins']['java']);javac=tool(cfg['pins']['javac']);android=tool(cfg['pins']['android_jar'])
  javap=java.parent/'javap';deps=[tool(v) for v in cfg['dependencies'] if Path(v['path']).name!='json-20240303.jar']
  runtime=check(R/'app-candidate013/qualification-final-r3/runtime/aosp-android16-json.jar','1a17f2ecbdae2f8107367d687e123f5e02abad2d5e3a6ad59519c71e03160d2b')
  dirs={n:out/n for n in ['empty-sourcepath','baseline-classes','candidate-classes','candidate-overlay','test-classes']}
  for d in dirs.values():d.mkdir()
  cp=os.pathsep.join(map(str,[android,base,*deps]))
  common=[javac,'--release','8','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',dirs['empty-sourcepath']]
  run('compile-original',[*common,'-cp',cp,'-d',dirs['baseline-classes'],original])
  with zipfile.ZipFile(base) as z:
   actual={n for n in z.namelist() if n.startswith('org/trillionnium/hepta/local/GeneralAppReadTaskResult') and n.endswith('.class')}
   built={p.relative_to(dirs['baseline-classes']).as_posix():p for p in dirs['baseline-classes'].rglob('*.class')}
   assert actual==set(built)
   assert all(z.read(n)==built[n].read_bytes() for n in actual)
   parent_class=hashlib.sha256(z.read(CLS)).hexdigest()
  run('compile-candidate',[*common,'-cp',cp,'-d',dirs['candidate-classes'],source])
  target=dirs['candidate-overlay']/CLS;target.parent.mkdir(parents=True);target.write_bytes((dirs['candidate-classes']/CLS).read_bytes())
  test=D/'tests/JdCurrentReadbackRegression.java'
  run('compile-tests',[*common,'-cp',cp,'-d',dirs['test-classes'],test])
  basecp=os.pathsep.join(map(str,[dirs['test-classes'],runtime,base,android,*deps]))
  candcp=os.pathsep.join(map(str,[dirs['test-classes'],runtime,dirs['candidate-overlay'],base,android,*deps]))
  before=json.loads(run('actual022-regression',[java,'-cp',basecp,'org.trillionnium.hepta.local.JdCurrentReadbackRegression',fixture,'baseline',selected]))
  after=json.loads(run('candidate-regression',[java,'-cp',candcp,'org.trillionnium.hepta.local.JdCurrentReadbackRegression',fixture,'candidate',selected]))
  old=run('actual022-disassembly',[javap,'-p','-c','-classpath',base,NAME]).decode()
  new=run('candidate-disassembly',[javap,'-p','-c','-classpath',os.pathsep.join(map(str,[dirs['candidate-overlay'],base])),NAME]).decode()
  def methods(text):
   out={};name=None;rows=[]
   for line in text.splitlines():
    if re.match(r'^  [^ ].*\);?$|^  [^ ].*\) throws .*;$',line):
     if name:out[name]='\n'.join(rows).strip()
     name=line.strip();rows=[]
    elif name:rows.append(re.sub(r'#\d+','#',line))
   if name:out[name]='\n'.join(rows).strip().removesuffix('}').strip()
   return out
  om,nm=methods(old),methods(new);assert set(om)==set(nm),(set(om),set(nm))
  changed=[k for k in om if om[k]!=nm[k]]
  assert len(changed)==1 and ' readback(' in changed[0],changed
  overlay=out/'class-overlay.zip'
  with zipfile.ZipFile(overlay,'x',compression=zipfile.ZIP_DEFLATED) as z:
   info=zipfile.ZipInfo(CLS,(2026,12,31,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16;z.writestr(info,target.read_bytes())
  save(out/'METHOD-CLOSURE.json',{'original_class_sha256':parent_class,'candidate_class':pin(target),'same_method_signatures':True,'only_executable_method_changed':changed,'changed_zip_entries':[CLS],'other_production_class_bytes_untouched':True})
  result.update({'pass':True,'actual022_jar':pin(base),'original_source':pin(original),'candidate_source':pin(source),'fixture_private':pin(fixture),'test_source':pin(test),'source_binding':pin(D/'SOURCE-BINDING.json'),'original_exact_recompile':True,'baseline_regression':before,'candidate_regression':after,'overlay':pin(overlay),'candidate_class':pin(target),'only_executable_method_changed':changed,'runtime_json':pin(runtime),'compile_manifest':pin(manifest)})
 except BaseException as e:result.update({'error':repr(e),'traceback':traceback.format_exc()})
 save(out/'RESULT.json',result);print(json.dumps({'pass':result['pass'],'result':pin(out/'RESULT.json'),'overlay':result.get('overlay'),'candidate_class':result.get('candidate_class'),'error':result.get('error')}),flush=True)
 return 0 if result['pass'] else 1
if __name__=='__main__':raise SystemExit(main())
