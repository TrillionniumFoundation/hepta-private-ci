#!/usr/bin/env python3
"""Actual-final-JAR JD021 qualification. No Android capture/model/phone call."""
from pathlib import Path
import argparse,hashlib,importlib.util,json,os,subprocess,traceback,zipfile
R=Path('/home/qq/hepta-razr-final-e20-20261229');D=R/'jd021-dynamic-home-candidate-r1';O=Path(__file__).resolve().parent
BASE=R/'combined020-r1/build-r1/combined-app.jar'
BASE_SHA='e77ec93aaf71abdac6536a4a18e757cde15df49f2823152a202835a749a56731'
QUALIFIED=D/'build-r4/compiled-app.jar'
QUALIFIED_SHA='1c15520954702dfdd9d64122cfc149b7c7703a8d8b9338d56984ecaba24d354b'
PREFIX='org/trillionnium/hepta/local/'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pin(p):p=Path(p);return dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p))
def checked(p,h):
 p=Path(p);assert p.is_file() and not p.is_symlink() and sha(p)==h,str(p);return p
def save(p,v):
 with Path(p).open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--jar',required=True);ap.add_argument('--jar-sha256',required=True);ap.add_argument('--out',required=True);a=ap.parse_args()
 jar=checked(a.jar,a.jar_sha256);out=Path(a.out).resolve();assert O==Path('/tmp/hepta-jd021-final-e20-20261231') and out.is_relative_to(O) and out.parent.is_dir();out.mkdir()
 result={'schema':'hepta.jd021.prepared-home.actual-final-jar-qualification.v1','pass':False,
  'phone_calls':0,'model_calls':0,'full_android_capture_executed':False,'device_success_demonstrated':False}
 def run(label,argv):
  argv=list(map(str,argv));save(out/(label+'.ARGV.json'),argv)
  p=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,timeout=180)
  (out/(label+'.stdout')).write_bytes(p.stdout);(out/(label+'.stderr')).write_bytes(p.stderr)
  print(label,p.returncode,flush=True);assert p.returncode==0,p.stderr.decode(errors='replace')[-16000:];return p.stdout
 try:
  checked(BASE,BASE_SHA);checked(QUALIFIED,QUALIFIED_SHA)
  cfgp=checked(R/'app-candidate016/inputs-r2.json','ea745f874a4754af4a9061ea0dd67123a9a3e7bf94d52f37c41217c08eee3e78');cfg=json.loads(cfgp.read_text())
  def tool(v):
   p=checked(v['path'],v['sha256']);assert p.is_relative_to(R/'app-candidate013');return p
  java=tool(cfg['pins']['java']);javac=tool(cfg['pins']['javac']);android=tool(cfg['pins']['android_jar'])
  deps=[tool(v) for v in cfg['dependencies'] if Path(v['path']).name!='json-20240303.jar']
  aosp=checked(R/'app-candidate013/qualification-final-r3/runtime/aosp-android16-json.jar','1a17f2ecbdae2f8107367d687e123f5e02abad2d5e3a6ad59519c71e03160d2b')
  own=[D/'tests/JdPreparedHomeRegression.java',D/'tools/PatchJdPreparedHome.java',D/'tools/VerifyJdPreparedHomeBoundary.java']
  checked(own[0],'c3075c62586c0afe58a0429afcce895a8fe57e641e0a7de8fe820ece513caba7')
  checked(own[1],'a6674544a56172c837fad1b75bc7eabf26232fbbb28e9979025d4bccd631eac1')
  checked(own[2],'ae8426f35f64856d5eca124344870cf57c6a98c67fb6596ad05520ffee1e5a3c')
  shared=[R/'jd016-candidate-r1/tests/JdDispatchLifetimeRegression.java',
   R/'jd016-candidate-r1/tests/android/os/SystemClock.java',
   R/'jd017-ax-repair-r1/tests-r2/JdAuthenticationDismissRegression.java',
   R/'jd019-new-round-app-recovered-r1/tests/JdNewRoundRetirementRegression.java']
  snapshot=out/'input-snapshot';snapshot.mkdir()
  for p in own+shared:
   with (snapshot/p.name).open('xb') as f:f.write(p.read_bytes())
  result.update(actual_final_jar=pin(jar),parent=pin(BASE),qualified_overlay_jar=pin(QUALIFIED),
    sources=[pin(p) for p in own+shared],qualification_runner=pin(__file__))
  with zipfile.ZipFile(QUALIFIED) as q,zipfile.ZipFile(jar) as j:
   names=[n for n in q.namelist() if n.startswith(PREFIX+'GeneralAppHcsnJdQuery') or n.startswith(PREFIX+'GeneralAppHcsnJdPreparedInput') or n.startswith(PREFIX+'GeneralAppObservation') or n.startswith(PREFIX+'GeneralAppAxTargetContinuity')]
   assert names and all(j.read(n)==q.read(n) for n in names),'related actual class bytes'
  result['qualified_related_classes']=names
  C=out/'test-classes';C.mkdir();E=out/'empty-sourcepath';E.mkdir()
  run('compile-tests',[javac,'--release','8','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',E,
    '-cp',os.pathsep.join(map(str,[android,jar,*deps])),'-d',C,own[0],*shared])
  evidence=R/'controller568766020-r1/controller/source/sessions/jd020-a2/entry-1798691740170454932-capture'
  jobs=[('prepared-home','JdPreparedHomeRegression',[jar,evidence]),
    ('legacy-dispatch','JdDispatchLifetimeRegression',[R/'jd014-current-diagnostic-r1']),
    ('legacy-authentication','JdAuthenticationDismissRegression',[R/'jd017-ax-repair-r1/evidence']),
    ('legacy-new-round','JdNewRoundRetirementRegression',['candidate',R/'controller568766018-r1/controller/source/sessions/jd018-a1/entry-1798664941223330442-capture'])]
  reports=[]
  for label,name,args in jobs:
   log=out/(label+'-class-load.log')
   v=json.loads(run(label,[java,'-Xverify:all','-Xlog:class+load=info:file='+str(log),
    '-cp',os.pathsep.join(map(str,[C,aosp,jar,*deps,android])),'org.trillionnium.hepta.local.'+name,*args]))
   assert v['pass'] and v['phone_calls']==0
   for key in ('production_class_source','producer_class_source','policy_class_source'):
    if key in v:assert v[key]=='file:'+str(jar),(key,v[key])
   reports.append({'label':label,'result':v})
  V=out/'boundary-classes';V.mkdir()
  exports=['--add-exports','java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED','--add-exports','java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED']
  run('compile-boundary',[javac,*exports,'-d',V,*own[1:]])
  boundary=json.loads(run('boundary',[java,*exports,'-cp',V,'VerifyJdPreparedHomeBoundary',BASE,jar]));assert boundary['pass']
  cp=checked(R/'app-candidate018/closure-exact-overlay-r1/synthetic_accessor_closure_exact_overlay.py',
    '55812f18b428a481593738533447189115e20b5ac94ea9a2cde8d3626a49c847')
  spec=importlib.util.spec_from_file_location('jd021_exact_closure',cp);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
  def inventory(p):
   with zipfile.ZipFile(p) as z:
    assert len(z.namelist())==len(set(z.namelist()))
    return {n:z.read(n) for n in z.namelist() if n.endswith('.class')}
  old=inventory(BASE);new=inventory(jar);abi=[]
  assert set(old)<=set(new),'original classes removed'
  for name,body in old.items():
   before=mod.parse(body);after=mod.parse(new[name])
   for kind in ('fields','methods'):
    expected={(m['name'],m['descriptor'],m['access']) for m in before[kind] if not m['access']&2}
    current={(m['name'],m['descriptor'],m['access']) for m in after[kind] if not m['access']&2}
    removed=sorted(expected-current)
    abi.append({'class':name,'kind':kind,'removed_nonprivate_members':removed})
  assert not any(x['removed_nonprivate_members'] for x in abi),'strict ordinary ABI'
  delta={n for n in new if n not in old or new[n]!=old[n]}
  closure=mod.verify(old,new,delta,abi);save(out/'SYNTHETIC-ACCESSOR-CLOSURE.json',closure)
  save(out/'STRICT-ABI.json',{'pass':True,'removed_nonprivate_members':0,'checked_class_count':len(old)})
  assert closure['pass'],{k:v for k,v in closure.items() if k not in ('accessor_method_mapping','app_outer_families')}
  result.update({'pass':True,'behavior_reports':reports,'boundary':boundary,
    'original_accessors':closure['checked_old_accessor_count'],'closure':pin(out/'SYNTHETIC-ACCESSOR-CLOSURE.json'),
    'strict_abi':pin(out/'STRICT-ABI.json'),'related_class_bytes_qualified':True,
    'actual_final_jar_pinned':True,'legacy_recovery_deadlines_unchanged':True,
    'scope':'HOST pure production methods/explicit identity fixtures and exact bytecode; no device acceptance'})
 except BaseException as e:result.update(error=repr(e),traceback=traceback.format_exc())
 save(out/'RESULT.json',result)
 print(json.dumps({'pass':result['pass'],'result':pin(out/'RESULT.json'),'actual_final_jar':result.get('actual_final_jar'),'error':result.get('error')}),flush=True)
 return 0 if result['pass'] else 1
if __name__=='__main__':raise SystemExit(main())
