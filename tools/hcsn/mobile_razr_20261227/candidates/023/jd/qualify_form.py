#!/usr/bin/env python3
"""HOST-only exact JD header candidate; preserves previous readback deliverables."""
from pathlib import Path
import argparse,hashlib,json,os,re,subprocess,traceback,zipfile
D=Path(__file__).resolve().parent
P=D.parent
R=Path('/home/qq/hepta-razr-final-e20-20261229')
BASE=P.parent/'ctrip/build-r1/compiled-app.jar'
BASE_SHA='7eb0ec8737b2ce739aace6f860a094ddce370e408135e714ce3dd02c0c9a985b'
Q='org/trillionnium/hepta/local/GeneralAppHcsnJdQuery'
T='org/trillionnium/hepta/local/GeneralAppReadTaskResult'
H='org/trillionnium/hepta/local/GeneralAppJdSearchForm.class'
OVERLAY=[Q+'$Request.class',T+'$JdSearch.class',H]
PINS={'source/GeneralAppHcsnJdQuery.java':'8fe2c181231be69c0cb85982652391ff6fef6cb671180034780556c8f4124990',
 'source/GeneralAppReadTaskResult.java':'910260825a61e6ae5207943ab0878a7b13be958f7ced915b28687dd7fb7e611c',
 'source/GeneralAppJdSearchForm.java':'98af5b526079238ee5a5e4d390628a768e9e2a0a7062b04ead068711bb0a4cd3'}
def pin(p):
 p=Path(p);b=p.read_bytes();return dict(path=str(p),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def check(p,h):
 p=Path(p);assert p.is_file() and not p.is_symlink() and pin(p)['sha256']==h,str(p);return p
def save(p,x):
 with p.open('x',encoding='utf-8') as f:json.dump(x,f,ensure_ascii=False,indent=2);f.write('\n')
def methods(text):
 out={};name=None;rows=[]
 for line in text.splitlines():
  if re.match(r'^  [^ ].*\);?$|^  [^ ].*\) throws .*;$',line):
   if name:out[name]='\n'.join(rows).strip()
   name=line.strip();rows=[]
  elif name:rows.append(re.sub(r'#\d+','#',line))
 if name:out[name]='\n'.join(rows).strip().removesuffix('}').strip()
 return out
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--out',required=True);out=Path(ap.parse_args().out);assert out.parent==D;out.mkdir()
 result={'schema':'hepta.jd022.exact-header-qualification.v1','pass':False,'phone_calls':0,'apk_built':False,'published':False,'device_e2e_qualified':False,'business_success_claimed':False}
 def run(label,argv):
  argv=list(map(str,argv));save(out/(label+'.ARGV.json'),argv)
  p=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,timeout=180)
  (out/(label+'.stdout')).write_bytes(p.stdout);(out/(label+'.stderr')).write_bytes(p.stderr)
  print(label,p.returncode,flush=True);assert p.returncode==0,p.stderr.decode(errors='replace')[-10000:];return p.stdout
 try:
  base=check(BASE,BASE_SHA);sources=[check(D/n,h) for n,h in PINS.items()]
  binding=check(D/'SOURCE-BINDING.json','1e6aa280827f4c30a2fb88aca2aa14cb31ebb129f4e78e2cfc68b17816e6b25c')
  oldq=check(R/'jd021-dynamic-home-candidate-r1/source/GeneralAppHcsnJdQuery.java','08e67b1db64ccff6c699e15bd91c7d19611defe058603f1f6cbb8060d6162e90')
  oldt=check(R/'source-coldbuild020-r1/source/src/org/trillionnium/hepta/local/GeneralAppReadTaskResult.java','3bd5f8ec84988bd05bc3470a7a93c9c7ac4509eea6ecaa1c68ad08b3f2d0ae6f')
  immutable_source=check(P/'source/GeneralAppReadTaskResult.java','ea277e0cc7b1adca501043afd9dab9ff8c4ed0bd629b4e7138d6196e7903cfc3')
  immutable_result=check(P/'qualification-r2/RESULT.json','b441fc318d2505b88d85259a67f2e2f846aac5687cda2910411d356bc6ac69c6')
  readback_overlay=P/'qualification-r2/candidate-overlay'
  check(readback_overlay/(T+'$JdSearch.class'),'40f8a2994a48d069007143653e5942461875b7a8680be7cffbed7e5ea5b6e955')
  fixture=check(P/'private/CURRENT-FIXTURE.json','f51350afa294e048dee00419b23f096434f77db7c9594d0f717124b683f07a65')
  selected=check(P/'private/SELECTED-TARGET.json','44baee1fa8ba23fcfa7136e87fee614452f443735fbcd25e2a6eafc4481f2bcd')
  manifest=check(R/'app-candidate016/inputs-r2.json','ea745f874a4754af4a9061ea0dd67123a9a3e7bf94d52f37c41217c08eee3e78');cfg=json.loads(manifest.read_text())
  def tool(v):return check(v['path'],v['sha256'])
  java=tool(cfg['pins']['java']);javac=tool(cfg['pins']['javac']);android=tool(cfg['pins']['android_jar']);javap=java.parent/'javap'
  deps=[tool(v) for v in cfg['dependencies'] if Path(v['path']).name!='json-20240303.jar']
  runtime=check(R/'app-candidate013/qualification-final-r3/runtime/aosp-android16-json.jar','1a17f2ecbdae2f8107367d687e123f5e02abad2d5e3a6ad59519c71e03160d2b')
  clock=check(R/'jd016-candidate-r1/tests/android/os/SystemClock.java','789fec45d8f5c0bf3e03fd3aa653c794d094cec7a9da8003af443273fef03580')
  prior_tests=check(P/'tests/JdCurrentReadbackRegression.java','ebf6a72cabc28ac9e3a24f90cfff67f809de266c54cfcb3d7ed279cf949598b2')
  dirs={n:out/n for n in ['empty-sourcepath','baseline-classes','candidate-classes','candidate-overlay','test-classes']}
  for d in dirs.values():d.mkdir()
  common=[javac,'--release','8','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',dirs['empty-sourcepath']]
  cp=os.pathsep.join(map(str,[android,base,*deps]))
  run('compile-original-families',[*common,'-cp',cp,'-d',dirs['baseline-classes'],oldq,oldt])
  with zipfile.ZipFile(base) as z:
   families={n for n in z.namelist() if (n==Q+'.class' or n.startswith(Q+'$') or n==T+'.class' or n.startswith(T+'$')) and n.endswith('.class')}
   built={p.relative_to(dirs['baseline-classes']).as_posix():p for p in dirs['baseline-classes'].rglob('*.class')}
   assert families==set(built)
   assert all(z.read(n)==built[n].read_bytes() for n in families)
   parent_class_pins={n:dict(bytes=len(z.read(n)),sha256=hashlib.sha256(z.read(n)).hexdigest()) for n in OVERLAY if n!=H}
  run('compile-candidate',[*common,'-cp',cp,'-d',dirs['candidate-classes'],*sources])
  candidate_names={p.relative_to(dirs['candidate-classes']).as_posix() for p in dirs['candidate-classes'].rglob('*.class')}
  assert candidate_names==families|{H},candidate_names
  for n in OVERLAY:
   p=dirs['candidate-overlay']/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((dirs['candidate-classes']/n).read_bytes())
  test=D/'tests/JdObservedFormRegression.java'
  compilecp=os.pathsep.join(map(str,[android,dirs['candidate-overlay'],base,*deps]))
  run('compile-tests',[*common,'-cp',compilecp,'-d',dirs['test-classes'],test,prior_tests,clock])
  basecp=os.pathsep.join(map(str,[dirs['test-classes'],runtime,readback_overlay,base,android,*deps]))
  candcp=os.pathsep.join(map(str,[dirs['test-classes'],runtime,dirs['candidate-overlay'],base,android,*deps]))
  baseline=json.loads(run('readback-only-form-regression',[java,'-cp',basecp,'org.trillionnium.hepta.local.JdObservedFormRegression',fixture,'baseline',selected]))
  candidate=json.loads(run('candidate-form-regression',[java,'-cp',candcp,'org.trillionnium.hepta.local.JdObservedFormRegression',fixture,'candidate',selected]))
  inherited=json.loads(run('inherited-readback-55-regression',[java,'-cp',candcp,'org.trillionnium.hepta.local.JdCurrentReadbackRegression',fixture,'candidate',selected]))
  assert inherited['check_count']==55 and inherited['pass']
  closures={}
  for path in OVERLAY:
   name=path[:-6].replace('/','.')
   new=run('candidate-'+Path(path).stem,[javap,'-p','-c','-classpath',os.pathsep.join(map(str,[dirs['candidate-overlay'],base])),name]).decode()
   if path==H:
    assert not any(t in new for t in ['performAction','dispatch:','claim:','Runtime.exec','java/lang/Process','java/nio/file','Thread.sleep','renew:'])
    closures[path]={'new_class':True,'json_layout_recognition_only':True};continue
   old=run('original-'+Path(path).stem,[javap,'-p','-c','-classpath',base,name]).decode()
   om,nm=methods(old),methods(new);assert set(om)==set(nm),(set(om),set(nm))
   changed=[k for k in om if om[k]!=nm[k]]
   expected=[' searchButtons('] if path.startswith(Q) else [' readback(',' submit(']
   assert len(changed)==len(expected) and all(any(token in m for m in changed) for token in expected),changed
   closures[path]={'same_method_signatures':True,'changed_executable_methods':changed}
   if path.startswith(T):
    previous=run('previous-readback-'+Path(path).stem,[javap,'-p','-c','-classpath',os.pathsep.join(map(str,[readback_overlay,base])),name]).decode()
    pm=methods(previous);assert set(pm)==set(nm)
    delta=[k for k in pm if pm[k]!=nm[k]]
    assert len(delta)==1 and ' submit(' in delta[0],delta
    closures[path]['changed_from_immutable_readback_candidate']=delta
  overlay=out/'class-overlay.zip'
  with zipfile.ZipFile(overlay,'x',compression=zipfile.ZIP_DEFLATED) as z:
   for n in sorted(OVERLAY):
    info=zipfile.ZipInfo(n,(2026,12,31,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
    z.writestr(info,(dirs['candidate-overlay']/n).read_bytes())
  save(out/'METHOD-CLOSURE.json',{'exact_original_family_class_count':len(families),'parent_class_pins':parent_class_pins,'classes':closures,'overlay_entries':OVERLAY,'all_other_actual022_classes_retained':True,'original_authority_and_input_methods_unchanged':True})
  check(immutable_source,'ea277e0cc7b1adca501043afd9dab9ff8c4ed0bd629b4e7138d6196e7903cfc3');check(immutable_result,'b441fc318d2505b88d85259a67f2e2f846aac5687cda2910411d356bc6ac69c6')
  result.update({'pass':True,'actual022_jar':pin(base),'binding':pin(binding),'source_inputs':[pin(p) for p in sources],'test_source':pin(test),'exact_original_family_class_count':len(families),
   'baseline_form_regression':baseline,'candidate_form_regression':candidate,'inherited_readback_regression':inherited,'overlay':pin(overlay),
   'candidate_classes':{n:pin(dirs['candidate-overlay']/n) for n in OVERLAY},'method_closure':pin(out/'METHOD-CLOSURE.json'),
   'immutable_parent_source':pin(immutable_source),'immutable_parent_qualification':pin(immutable_result),'private_fixture':pin(fixture),'runtime_json':pin(runtime),
   'synthetic_receipts_only_in_host_unit_tests':True,'full_live_searchButtons_path_executed':False})
 except BaseException as e:result.update(error=repr(e),traceback=traceback.format_exc())
 save(out/'RESULT.json',result);print(json.dumps({'pass':result['pass'],'result':pin(out/'RESULT.json'),'overlay':result.get('overlay'),'error':result.get('error')}),flush=True)
 return 0 if result['pass'] else 1
if __name__=='__main__':raise SystemExit(main())
