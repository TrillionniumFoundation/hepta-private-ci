#!/usr/bin/env python3
"""Actual-JAR role projection plus unchanged 235 protocol tests and passive-label tests."""
from pathlib import Path
import argparse,ast,hashlib,json,os,subprocess,sys,traceback,zipfile
sys.dont_write_bytecode=True
R=Path('/home/qq/hepta-razr-final-e20-20261229');C=Path(__file__).resolve().parent;D=C.parent;P=R/'jd019-consumer-newround-r2'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pin(p):p=Path(p);return {'path':str(p),'bytes':p.stat().st_size,'sha256':sha(p)}
def checked(p,s):
 p=Path(p);assert p.is_file() and not p.is_symlink() and sha(p)==s,str(p);return p
def save(p,v):
 with Path(p).open('x') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--jar',type=Path,required=True);ap.add_argument('--jar-sha256',required=True);ap.add_argument('--out',type=Path,required=True);a=ap.parse_args()
 O=a.out;assert O.parent==C;O.mkdir(mode=0o700);result={'schema':'hepta.jd019.home-supplement-consumer-qualification.v1','pass':False,'phone_calls':0,'phone_success_claimed':False}
 def run(label,argv):
  argv=list(map(str,argv));save(O/(label+'.ARGV.json'),argv);p=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True,timeout=150)
  (O/(label+'.stdout')).write_bytes(p.stdout);(O/(label+'.stderr')).write_bytes(p.stderr)
  print(label,p.returncode,flush=True);assert p.returncode==0,(label,p.returncode,p.stderr.decode(errors='replace')[-10000:]);return p.stdout
 try:
  J=checked(a.jar,a.jar_sha256)
  source=checked(C/'source/ordinary_hcsn_jd_workflow.py','79e344d067648437234b3d00613ba513e468eec1aa73193e62af1f966a73a327')
  test=checked(C/'test_home_supplement.py','b5f98f0df281548d0be49f8dfcfa55f4f9e2597d868b92bb7c1e073ec70f5ec5')
  jt=checked(D/'tests/JdHomeSupplementRegression.java','05180b925823fcceaf160451e9eda5b56d401e422fe79d84e0f6a7148014ff9d')
  export=checked(D/'tests/ExportJdHomeSupplementRoles.java','2a195969a51596af5cbc2169e62c81c79a28017c4869def53d760b3b009cee80')
  parent_test=checked(P/'test_new_round.py','afdbec03f711e3e56c1f84e96aff31ad6b2c8d07f7f1d32352d178531f774e3a')
  parent_source=checked(P/'candidate/source/ordinary_hcsn_jd_workflow.py','265cddcf5998a7e046226e6f613476081a859a164058deced2aa9593467a17a4')
  component=json.loads((D/'build-r1/RESULT.json').read_text());assert component['pass']
  with zipfile.ZipFile(J) as z:
   assert len(z.namelist())==len(set(z.namelist()))
   for n,p in component['compiled_class_pins'].items():assert hashlib.sha256(z.read(n)).hexdigest()==p['sha256'],n
  cfg=json.loads(checked(R/'app-candidate016/inputs-r2.json','ea745f874a4754af4a9061ea0dd67123a9a3e7bf94d52f37c41217c08eee3e78').read_text())
  def tool(v):
   p=checked(v['path'],v['sha256']);assert p.is_relative_to(R/'app-candidate013');return p
  javac=tool(cfg['pins']['javac']);java=tool(cfg['pins']['java']);android=tool(cfg['pins']['android_jar'])
  deps=[tool(v) for v in cfg['dependencies'] if Path(v['path']).name!='json-20240303.jar']
  aosp=checked(R/'app-candidate013/qualification-final-r3/runtime/aosp-android16-json.jar','1a17f2ecbdae2f8107367d687e123f5e02abad2d5e3a6ad59519c71e03160d2b')
  classes=O/'java-classes';classes.mkdir();empty=O/'empty-sourcepath';empty.mkdir()
  run('compile-role-exporter',[javac,'--release','8','-encoding','UTF-8','-proc:none','-implicit:none','-sourcepath',empty,'-cp',os.pathsep.join(map(str,[android,J,*deps])),'-d',classes,jt,export])
  raw=run('actual-jar-role-export',[java,'-Xverify:all','-Xlog:class+load=info:file='+str(O/'class-load.log'),'-cp',os.pathsep.join(map(str,[classes,aosp,J,*deps,android])),'org.trillionnium.hepta.local.ExportJdHomeSupplementRoles',D/'audit-r1'])
  roles=json.loads(raw);assert roles['actual_class_source']=='file:'+str(J) and roles['phone_calls']==0 and len(roles['rows'])==3
  save(O/'ACTUAL-JAR-DERIVED-ROLES.json',roles)
  t=parent_test.read_text();oldroot="ROOT=Path(__file__).resolve().parent";newroot="ROOT=Path("+repr(str(P))+")"
  assert t.count(oldroot)==1 and t.count("EXPECTED_CONSUMER='265cddcf5998a7e046226e6f613476081a859a164058deced2aa9593467a17a4'")==1
  t=t.replace(oldroot,newroot).replace("EXPECTED_CONSUMER='265cddcf5998a7e046226e6f613476081a859a164058deced2aa9593467a17a4'","EXPECTED_CONSUMER='79e344d067648437234b3d00613ba513e468eec1aa73193e62af1f966a73a327'")
  def without_assigns(s):
   tree=ast.parse(s);tree.body=[n for n in tree.body if not (isinstance(n,ast.Assign) and any(isinstance(q,ast.Name) and q.id in ('ROOT','EXPECTED_CONSUMER') for q in n.targets))];return ast.dump(tree)
  assert without_assigns(t)==without_assigns(parent_test.read_text())
  inherited=O/'test_inherited_235.py'
  with inherited.open('x') as f:f.write(t)
  run('inherited-protocol',[sys.executable,'-I','-B',inherited,'--consumer',source,'--report',O/'INHERITED-RESULT.json'])
  ir=json.loads((O/'INHERITED-RESULT.json').read_text());assert ir['pass'] and ir['current_check_count']==235 and ir['frozen018_control_count']==2
  run('home-supplement-boundaries',[sys.executable,'-I','-B',test,'--consumer',source,'--roles',O/'ACTUAL-JAR-DERIVED-ROLES.json','--report',O/'HOME-RESULT.json','--actual-jar',J,'--actual-jar-sha256',a.jar_sha256])
  hr=json.loads((O/'HOME-RESULT.json').read_text());assert hr['pass'] and hr['phone_calls']==0
  result.update({'pass':True,'actual_jar':pin(J),'consumer':pin(source),'parent_consumer':pin(parent_source),'sources':[pin(p) for p in (test,jt,export,parent_test,inherited)],'inherited_assertions_ast_unchanged_except_root_and_candidate_pin':True,'inherited_current_checks':235,'inherited_frozen018_controls':2,'home_current_checks':hr['check_count'],'inherited_report':pin(O/'INHERITED-RESULT.json'),'home_report':pin(O/'HOME-RESULT.json'),'actual_java_derived_role_fixture':pin(O/'ACTUAL-JAR-DERIVED-ROLES.json'),'original_phone_evidence_rewritten':False,'synthetic_ready_fixture_is_phone_evidence':False,'qualifier':pin(__file__)})
 except BaseException as e:result.update(error=repr(e),traceback=traceback.format_exc())
 save(O/'RESULT.json',result);print(json.dumps({'pass':result['pass'],'result':pin(O/'RESULT.json'),'error':result.get('error')}),flush=True)
 return 0 if result['pass'] else 1
if __name__=='__main__':raise SystemExit(main())
