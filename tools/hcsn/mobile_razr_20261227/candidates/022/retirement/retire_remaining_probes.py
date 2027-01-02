#!/usr/bin/python3
"""Retire only probes left unattempted after HOST /tmp quota failure.
The completed 143 file removals are never repeated. Original operation lock,
identity, idle, dependency and process guards remain mandatory.
"""
import argparse, hashlib, importlib.util, json, os, shlex, stat, sys, time, traceback
from pathlib import Path
BASE=Path('/home/qq/hepta-razr-daf91a-20261231/release022')
OLD=Path('/tmp/hepta-retirement-audit-20261231-hexagon/cleanup-execute-r1')
CLEANUP=Path('/tmp/hepta-retirement-audit-20261231-hexagon/cleanup_legacy143_noheredoc.py')
CLEANUP_SHA='4b0dcc576e1a4cc9afc86b7d1e1a31ee6fd59ae9b1bda5e1d73cf26c66163435'
PROGRESS_SHA='1ea029c7750c500314efe41c511d09b8adcbc1187e690cbea87c3f94b681c2ca'
def need(ok,message):
 if not ok: raise RuntimeError(message)
def pinned(path,length,digest):
 a=path.lstat();need(path.resolve()==path and stat.S_ISREG(a.st_mode) and a.st_nlink==1,'regular unaliased input required')
 b=path.read_bytes();z=path.lstat()
 need(all(getattr(a,k)==getattr(z,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns'))
  and len(b)==length and hashlib.sha256(b).hexdigest()==digest,'pinned input changed')
 return b
def module(path,name):
 s=importlib.util.spec_from_file_location(name,path);v=importlib.util.module_from_spec(s);sys.modules[name]=v;s.loader.exec_module(v);return v
def main():
 p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
 g.add_argument('--preflight-only',action='store_true');g.add_argument('--execute-once',action='store_true');args=p.parse_args()
 need(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize,'use python3 -I -B')
 pinned(CLEANUP,16316,CLEANUP_SHA);previous=json.loads(pinned(OLD/'PROGRESS.json',117859,PROGRESS_SHA))
 need(previous['executed'] is True and previous['delete_returncode']==0
  and previous['unlink_receipts']==previous['deleted_file_count']==143
  and previous['verified_removed_logical_bytes']==2360115 and previous['probe_outcomes']==[],'previous partial state differs')
 need(not list(OLD.glob('retire-uninstall-*-once.*')),'previous uninstall command exists: reconciliation required')
 c=module(CLEANUP,'original_exact_retirement');c.pin('installer');m=module(Path(c.PINS['installer'][0]),'remaining_probe_installer')
 b=m.decode(c.pin('binding'));inv=m.decode(c.pin('inventory'))
 rows=next(x['regular_files'] for x in inv['legacy'] if x['package']==c.PKG and x['user']==0);need(len(rows)==143,'complete inventory required')
 for item in b['dependencies'].values():m.pinned(item)
 m.pinned(b['tools']['adb']);m.pinned(b['signed_apk']);c.dependencies(m,b)
 mode='execute-once' if args.execute_once else 'preflight-only';out=BASE/('remaining-probes-'+mode+'-r1');intent=BASE/'REMAINING-PROBES-EXECUTION-INTENT.json'
 need(BASE.resolve()==BASE and not out.exists() and not out.is_symlink(),'new private output directory required')
 if args.execute_once:need(not intent.exists() and not intent.is_symlink(),'already attempted; no automatic retry')
 out.mkdir(mode=0o700);r=m.Runner(b,out,mode)
 r.r.update(schema='hepta.remaining-exact-probe-retirement.v1',previous_file_removals_repeated=False,
  previous_progress_sha256=PROGRESS_SHA,verified_absent_legacy_files=0,probe_outcomes=[],executed=False)
 ref=None
 try:
  r.fd=os.open(m.LOCK,os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC);r.lock_check();r.boot_check();guard=r.guards();guard['scoped_users']('remaining-users')
  r.r['identity_before']=r.identity('remaining-before',568766022,'0.568766022.0-hcsn-local-bg',c.APK_SHA)
  r.r['census_before']=guard['readonly_census']('remaining-census-before');r.no_runtime_pending('remaining-pending-before');c.keep(r,'remaining-keep-before')
  lines=c.parents(rows)+['[ ! -e '+shlex.quote(x['relative_path'])+' ] && [ ! -L '+shlex.quote(x['relative_path'])+' ]' for x in rows]+['printf "ABSENT143\\n"']
  need(c.private(r,'remaining-original-file-absence','\n'.join(lines))=='ABSENT143','original 143-file absence differs')
  r.r['verified_absent_legacy_files']=143;r.r['handles_before']=c.handles(r,'remaining-handles-before')
  r.r['probe_identities']=[c.probe(r,'remaining-probe-'+str(i),item) for i,item in enumerate(c.PROBES)]
  r.r['df_before']=r.call('remaining-df-before',['df','-Pk','/data'])[0];r.r['preflight_passed']=True;r.progress()
  if args.execute_once:
   m.write_new(intent,{'schema':'hepta.remaining-probes-once.v1','previous_progress_sha256':PROGRESS_SHA,
    'source':m.reference(Path(__file__)),'probe_identities':r.r['probe_identities'],'file_removals':0,'automatic_retry':False})
   r.r['executed']=True;r.progress()
   for i,item in enumerate(c.PROBES):
    label='remaining-uninstall-'+str(i);r.r[label+'-census']=guard['readonly_census'](label+'-census');c.handles(r,label+'-handles')
    identity=c.probe(r,label+'-identity',item);outcome={'identity':identity,'attempted':True,'outcome':'UNOBSERVED'};r.r['probe_outcomes'].append(outcome);r.progress()
    answer,code=r.command(label+'-once',r.prefix+['uninstall',item[0]],required=False,timeout=120)
    outcome.update(returncode=code,package_manager_response=answer);r.progress();need(code==0 and answer=='Success','uninstall not observed successful; no retry')
    for user in (0,10):need(r.call(label+'-absent-u'+str(user),['pm','list','packages','--user',str(user),item[0]])[0]=='','probe package still installed')
    outcome.update(outcome='PACKAGE_MANAGER_SUCCESS_AND_ABSENCE_OBSERVED',df_after=r.call(label+'-df',['df','-Pk','/data'])[0]);r.progress()
   c.keep(r,'remaining-keep-after');r.r['identity_after']=r.identity('remaining-after',568766022,'0.568766022.0-hcsn-local-bg',c.APK_SHA)
   need(r.r['identity_after']==r.r['identity_before'],'main package changed')
   r.r['census_after']=guard['readonly_census']('remaining-census-after');r.no_runtime_pending('remaining-pending-after')
   r.r.update(config_hcsn_qnn_ocr_preserved=True,df_after=r.call('remaining-df-after',['df','-Pk','/data'])[0],free_space_delta_is_observed_not_causally_exclusive=True)
  r.r['passed']=True
 except Exception as e:
  r.r.update(passed=False,error_type=type(e).__name__,error=str(e),partial_outcome_requires_readonly_reconciliation=r.r['executed'])
  try:m.write_new(out/'ERROR.txt',traceback.format_exc().encode())
  except OSError:r.r['error_file_write_failed']=True
 finally:
  r.r['finished_unix_ns']=time.time_ns()
  try:ref=m.write_new(out/'RESULT.json',r.r)
  finally:
   if r.fd is not None:os.close(r.fd)
 print(json.dumps({'result':ref,'passed':r.r['passed'],'executed':r.r['executed'],'error':r.r.get('error'),'probe_outcomes':r.r['probe_outcomes']},ensure_ascii=False))
 return 0 if r.r['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
