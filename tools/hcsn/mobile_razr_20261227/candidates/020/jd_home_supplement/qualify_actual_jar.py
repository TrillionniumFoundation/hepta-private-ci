#!/usr/bin/env python3
"""HOST actual-class boundaries; retained originals and explicit live-object fixtures."""
from pathlib import Path
import argparse,hashlib,json,os,subprocess,traceback,zipfile
R=Path('/home/qq/hepta-razr-final-e20-20261229');D=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pin(p):p=Path(p);return {'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p)}
def checked(p,s):
 p=Path(p);assert p.is_file() and not p.is_symlink() and sha(p)==s,str(p);return p
def save(p,v):
 with Path(p).open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--jar',required=True);ap.add_argument('--jar-sha256',required=True);ap.add_argument('--out',required=True);a=ap.parse_args()
 O=Path(a.out);assert O.parent==D;O.mkdir(mode=0o700)
 result={'schema':'hepta.jd019.home-supplement-actual-class-qualification.v1','pass':False,'phone_calls':0,'full_observation_constructor_executed':False,'phone_success_claimed':False}
 def run(label,argv):
  argv=list(map(str,argv));save(O/(label+'.ARGV.json'),argv)
  p=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,timeout=120)
  (O/(label+'.stdout')).write_bytes(p.stdout);(O/(label+'.stderr')).write_bytes(p.stderr)
  print(label,p.returncode,flush=True);assert p.returncode==0,(label,p.returncode,p.stderr.decode(errors='replace')[-12000:])
  return p.stdout
 try:
  J=checked(a.jar,a.jar_sha256);parent=checked(R/'flight019-prepare-budget-candidate-r1/build-r1/combined-app.jar','1771d5f9fe7c3f283cd60e6f6a65ba602d837919aac095a111fa02ea6cb16d65')
  Q=D/'QUALIFICATION-INPUTS.json';inp=json.loads(Q.read_text())
  for p in inp['files']:checked(p['path'],p['sha256'])
  snapshot=O/'input-snapshot';snapshot.mkdir()
  for f in inp['files']:
   p=Path(f['path']);target=snapshot/p.name
   with target.open('xb') as w:w.write(p.read_bytes())
  cfgp=checked(R/'app-candidate016/inputs-r2.json','ea745f874a4754af4a9061ea0dd67123a9a3e7bf94d52f37c41217c08eee3e78');cfg=json.loads(cfgp.read_text())
  def tool(v):
   p=checked(v['path'],v['sha256']);assert p.is_relative_to(R/'app-candidate013');return p
  java=tool(cfg['pins']['java']);javac=tool(cfg['pins']['javac']);android=tool(cfg['pins']['android_jar'])
  deps=[tool(v) for v in cfg['dependencies'] if Path(v['path']).name!='json-20240303.jar']
  aosp=checked(R/'app-candidate013/qualification-final-r3/runtime/aosp-android16-json.jar','1a17f2ecbdae2f8107367d687e123f5e02abad2d5e3a6ad59519c71e03160d2b')
  C=O/'classes';C.mkdir();E=O/'empty-sourcepath';E.mkdir()
  test=D/'tests/JdHomeSupplementRegression.java'
  run('compile-tests',[javac,'--release','8','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',E,'-cp',os.pathsep.join(map(str,[android,J,*deps])),'-d',C,test])
  reports=[]
  for mode,jar in [('baseline',parent),('candidate',J)]:
   log=O/(mode+'-class-load.log')
   v=json.loads(run(mode,[java,'-Xverify:all','-Xlog:class+load=info:file='+str(log),'-cp',os.pathsep.join(map(str,[C,aosp,jar,*deps,android])),'org.trillionnium.hepta.local.JdHomeSupplementRegression',mode,D/'audit-r1']))
   assert v['pass'] and v['phone_calls']==0 and not v['phone_success_claimed']
   for key in ['node_class_source','projection_class_source','navigation_class_source']:assert v[key]=='file:'+str(jar),(key,v[key])
   reports.append({'mode':mode,'jar':pin(jar),'report':v})
  kept=[];changed=[];P='org/trillionnium/hepta/local/'
  exact={P+'GeneralAppObservation$Node.class',P+'GeneralAppJdHomeProjection.class'}
  with zipfile.ZipFile(parent) as old,zipfile.ZipFile(J) as new:
   assert len(new.namelist())==len(set(new.namelist()))
   assert set(new.namelist())-set(old.namelist())=={P+'GeneralAppJdHomeSupplement.class'}
   for name in old.namelist():
    if old.read(name)!=new.read(name):changed.append(name)
    else:kept.append(name)
   assert set(changed)==exact
   for p in C.rglob('*.class'):assert p.relative_to(C).as_posix() not in new.namelist()
  build=json.loads((D/'build-r1/RESULT.json').read_text());assert build['pass'] and build['jar']['sha256']==a.jar_sha256
  result.update({'pass':True,'actual_jar':pin(J),'parent_jar':pin(parent),'test_source':pin(test),'runner':pin(__file__),'inputs':pin(Q),'actual_class_runs':reports,'candidate_check_count':reports[1]['report']['check_count'],'baseline_counterexample_check_count':reports[0]['report']['check_count'],'exact_changed_classes':changed,'unchanged_parent_entries':len(kept),'exact_inverse_and_six_mutation_controls':build['patch_result'],'build_result':pin(D/'build-r1/RESULT.json'),'aosp_json':pin(aosp),'canonical_toolchain':[pin(java),pin(javac),pin(android)]})
 except BaseException as e:result.update(error=repr(e),traceback=traceback.format_exc())
 save(O/'RESULT.json',result);print(json.dumps({'pass':result['pass'],'result':pin(O/'RESULT.json'),'error':result.get('error')}),flush=True)
 return 0 if result['pass'] else 1
if __name__=='__main__':raise SystemExit(main())
