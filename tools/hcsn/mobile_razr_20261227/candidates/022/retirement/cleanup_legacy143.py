#!/usr/bin/python3
"""Exact 143-file cleanup; optional exact three-probe retirement.
Use python3 -I -B. Check mode is host-only; preflight is read-only.
Only execute-once mutates. Root chooses execution after background-session
release. Original lock and unmodified CURRENT_DOMAIN_GUARD remain mandatory.
No Activity/input/display operations, recursive deletion, or shared storage.
"""
import argparse, hashlib, importlib.util, json, os, re, shlex, stat, subprocess, sys, time, traceback
from pathlib import Path, PurePosixPath

ROOT=Path('/tmp/hepta-retirement-audit-20261231-hexagon')
PKG='org.trillionnium.hepta.local'
BASE='/data/user/0/'+PKG+'/'
PINS={
 'inventory':(str(ROOT/'legacy-regular-files-and-probe-metadata.json'),81421,'f37c0cb2a768b61e884a00e3f27eb81ff82633140658f3d07235ca7f11609cda'),
 'binding':('/home/qq/hepta-razr-daf91a-20261231/release022/release568766022-r1/INSTALL-BINDING.json',9303,'46991c4097dc7391fc1dfc8bee90078afd15e7ec208ba53d5540eb74b59c4233'),
 'installer':('/home/qq/hepta-razr-daf91a-20261231/release022/install_hcsn_candidate022.py',17938,'e1c3fef011bc8d7970364e6fd22f09c647849754cade36ad5219f7a77f24dde9'),
 'dependencies':(str(ROOT/'probe-dependency-audit.json'),6470,'f32d7b80d137f394c8b19f62c79e16da99855d3db80cf7f387490a180edf1681')}
APK_SHA='c3db897fe2ef5e06d736afcfa56ce4bb7d459de0ebe430812cd94bbcc0be321c'
CONFIG_SHA='de7fae87a15164f7372e50b5c05525bdac961ff4cb8395a28a9342a5cda9843e'
DIRS=('gui-owl-2b-q8-model','gui-owl-model-only','lfm3-vl-model','minicpm5-moe15b-q3k-compact','mobi047-model','mobi048-app-owned','mobi048-qwen4-app-owned','mobi048-qwen4-atomic-transfer162','mobi048-qwen4-file-publish163','sico-gui-2b-model','sico-gui-model')
KEEP=(('files/model/runtime-config.json',365,CONFIG_SHA),
 ('files/hcsn-qnn237-dsp-v1/libQnnHtpV79.so',12455388,'df08dd31e5cb9d257d8afcf9ff3b542cf93bf0e05a16262f37e893bbb110a9d8'),
 ('files/hcsn-qnn237-dsp-v1/libQnnHtpV79Skel.so',9452344,'73ef9a1740e89e6abb858bee54b19f0d6c2a1f26a64399a14d51609d94ed8bc1'))
PROBES=(('org.trillionnium.hepta.mobi059probe',4,10492,72107636,'a9d9dc3f0652507d640b379bfdcf1accc59b7e13c0570f7e4e1f49d7d0405d50',{0}),
 ('org.trillionnium.hepta.litert021probe',7,10491,26341566,'b85a1e4acb6e39c047aacd39d06a486043101d9721d53e7f57a4f05b2c544309',{0,10}),
 ('org.trillionnium.hepta.mobi0510runtime',1,10409,24528303,'eeed941888d6116d538b13bd4cdf702ca9227016dea99ce6059db4f1da6037e6',{0}))
FMT='%u|%g|%f|%s|%i|%d|%h|%b|%Y|%Z|%y|%z'

def need(ok,why):
 if not ok: raise RuntimeError(why)

def pin(name):
 path,size,sha=PINS[name]; p=Path(path); a=p.lstat()
 need(p.resolve()==p and stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size==size,'host pin type/size')
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
 try:
  with os.fdopen(fd,'rb',closefd=False) as f: raw=f.read(size+1)
  b=os.fstat(fd)
 finally: os.close(fd)
 need(all(getattr(a,k)==getattr(b,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns'))
      and len(raw)==size and hashlib.sha256(raw).hexdigest()==sha,'host pin changed')
 return raw

def parents(rows):
 paths={str(a) for row in rows for a in PurePosixPath(row['relative_path']).parents if str(a)!='.'}
 lines=['set -eu','cd '+shlex.quote(BASE.rstrip('/')),'[ "$(id -u)" = 10481 ]',
        '[ ! -L '+shlex.quote(BASE.rstrip('/'))+' ]','[ "$(stat -c %u .)" = 10481 ]']
 for p in sorted(paths):
  q=shlex.quote(p); lines+=['[ -d '+q+' ] && [ ! -L '+q+' ]','[ "$(stat -c %u '+q+')" = 10481 ]']
 return lines

def file_script(rows,expected=None,delete=False):
 lines=parents(rows)
 need(not delete or expected is not None,'deletion needs a fresh full-stat snapshot')
 lines+=['_hepta_exact_file() {',
  'i="$1"; p="$2"; expected_sha="$3"; expected_stat="$4"',
  '[ -f "$p" ] && [ ! -L "$p" ]','a=$(stat -c '+shlex.quote(FMT)+' -- "$p")',
  'h=$(sha256sum -- "$p" | cut -c 1-64)','b=$(stat -c '+shlex.quote(FMT)+' -- "$p")',
  '[ "$a" = "$b" ]','[ "$h" = "$expected_sha" ]']
 if expected is not None: lines+=['[ "$a" = "$expected_stat" ]']
 if delete: lines+=['rm -- "$p"','[ ! -e "$p" ] && [ ! -L "$p" ]','printf "REMOVED|%s\\n" "$i"']
 else: lines+=['printf "%s|%s\\n" "$i" "$a"']
 lines+=['}']
 lines += [shlex.join(['_hepta_exact_file',str(i),row['relative_path'],row['sha256'],expected[i] if expected is not None else '']) for i,row in enumerate(rows)]
 return '\n'.join(lines)+'\n'

def snapshot(raw,rows):
 lines=raw.splitlines(); need(len(lines)==143,'complete 143-file snapshot'); result=[]
 for i,(line,row) in enumerate(zip(lines,rows)):
  v=line.split('|'); need(len(v)==13 and v[0]==str(i),'snapshot format')
  uid,gid,mode,size,inode,dev,nlink,blocks,mtime,ctime=v[1:11]
  need(all(x.isdigit() for x in (uid,gid,size,inode,dev,nlink,blocks,mtime,ctime)),'numeric metadata')
  need(int(uid)==10481 and stat.S_ISREG(int(mode,16)) and int(mode,16)==int(row['mode_hex'],16)
   and int(size)==row['bytes'] and int(inode)==row['inode'] and int(nlink)==1
   and int(mtime)==row['mtime_epoch'],'type/UID/size/inode/link/mtime changed')
  result.append('|'.join(v[1:]))
 return result

def private(r,label,script):
 return r.call(label,['run-as',PKG,'sh','-c',script])[0]

def keep(r,label):
 lines=parents([{'relative_path':p} for p,_,_ in KEEP])
 for p,size,sha in KEEP:
  q=shlex.quote(p); lines+=['[ -f '+q+' ] && [ ! -L '+q+' ]','[ "$(stat -c %s '+q+')" = '+str(size)+' ]',
    'h=$(sha256sum -- '+q+' | cut -c 1-64)','[ "$h" = '+shlex.quote(sha)+' ]']
 lines+=['printf "RETAINED_PINS_OK\\n"']
 need(private(r,label,'\n'.join(lines))=='RETAINED_PINS_OK','config/QNN pins changed')

def handles(r,label):
 raw=r.call(label+'-ps',['ps','-A','-o','UID,PID,NAME'])[0]; lines=raw.splitlines()
 need(lines and lines[0].split()==['UID','PID','NAME'],'complete process header'); found=[]
 for line in lines[1:]:
  v=line.split(None,2); need(len(v)==3 and v[0].isdigit() and v[1].isdigit(),'complete process row')
  need(not(v[2].startswith('org.trillionnium.hepta.') and v[2]!=PKG),'other Hepta process exists')
  need(int(v[0]) not in {item[2]+100000*user for item in PROBES for user in (0,10)},
       'legacy probe UID has a live process, irrespective of process name')
  if int(v[0])==10481: need(v[2]==PKG,'unknown app-UID process'); found.append(int(v[1]))
 need(len(found)<=1,'ambiguous app process')
 patterns='|'.join('*/files/'+d+'|*/files/'+d+'/*' for d in DIRS); regex='/files/('+'|'.join(DIRS)+')(/|[[:space:]]|$)'
 for pid in found:
  s='set -eu; n=0\nfor f in /proc/'+str(pid)+'/fd/[0-9]*; do\n'
  s+='t=$(readlink "$f") || exit 70; n=$((n+1)); case "$t" in '+patterns+') exit 71;; esac\ndone\n'
  s+='set +e\ngrep -E '+shlex.quote(regex)+' /proc/'+str(pid)+'/maps >/dev/null\nrc=$?\nset -e\n[ "$rc" = 1 ]\n'
  s+='printf "READABLE_FDS|%s\\n" "$n"\n'
  need(re.fullmatch(r'READABLE_FDS\|[1-9][0-9]*',private(r,label+'-fd-'+str(pid),s)),'FD/maps visibility incomplete')
 return {'app_uid':10481,'pids':found,'selected_legacy_fd_and_maps_matches':0,'point_in_time_only':True}

def probe(r,label,item):
 pkg,version,uid,size,sha,users=item; meta=r.call(label+'-package',['dumpsys','package',pkg])[0]
 need(re.findall(r'(?m)^\s*appId=(\d+)\s*$',meta)==[str(uid)]
  and re.findall(r'(?m)^\s*versionCode=(\d+)(?:\s|$)',meta)==[str(version)]
  and re.search(r'(?m)^\s*sharedUser',meta) is None,'probe version/UID/shared UID differs')
 path=r.call(label+'-path',['pm','path',pkg])[0]
 need(re.fullmatch(r'package:/data/app/[A-Za-z0-9_~=+./-]+/base\.apk',path),'one probe base APK required')
 need(r.call(label+'-sha',['sha256sum',path[8:]])[0].split()[0]==sha,'probe APK hash differs')
 need(r.call(label+'-size',['sh','-c','stat -c %s '+shlex.quote(path[8:])])[0]==str(size),'probe APK size differs')
 for user in (0,10):
  actual=r.call(label+'-u'+str(user),['pm','list','packages','--user',str(user),'-U',pkg])[0]
  need(actual==('package:'+pkg+' uid:'+str(uid+100000*user) if user in users else ''),'probe installed users differ')
 return {'package':pkg,'version_code':version,'uid':uid,'apk_bytes':size,'apk_sha256':sha,'installed_users':sorted(users)}

def dependencies(m,b):
 need(json.loads(pin('dependencies'))['source_hits']==[],'controller probe reference')
 with __import__('zipfile').ZipFile(b['signed_apk']['path']) as z:
  for name in z.namelist():
   if name.endswith(('.dex','.so')):
    raw=z.read(name); need(not any(p.encode() in raw or p.replace('.','/').encode() in raw for p,*_ in PROBES),'probe code reference')
 m.pinned(b['tools']['aapt2'])
 done=subprocess.run([b['tools']['aapt2']['path'],'dump','xmltree',b['signed_apk']['path'],'--file','AndroidManifest.xml'],capture_output=True,timeout=30,check=True)
 stack=[]
 for line in done.stdout.decode().splitlines():
  element=re.match(r'(\s*)E: (\S+)',line)
  if element:
   depth=len(element[1]); stack=[x for x in stack if x[0]<depth]; stack.append((depth,element[2]))
  if any(p in line for p,*_ in PROBES): need([x[1] for x in stack][-2:]==['queries','package'],'non-visibility manifest dependency')
  need('sharedUserId' not in line and not any('E: '+x in line for x in ('uses-library','uses-static-library','uses-sdk-library')),'shared UID/library requires review')

def main():
 p=argparse.ArgumentParser(description=__doc__); modes=p.add_mutually_exclusive_group(required=True)
 for mode in ('check-only','preflight-only','execute-once'): modes.add_argument('--'+mode,action='store_true')
 p.add_argument('--uninstall-probes',action='store_true'); p.add_argument('--out',type=Path,required=True); args=p.parse_args()
 need(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize,'use python3 -I -B')
 pin('installer'); spec=importlib.util.spec_from_file_location('cleanup_installer022',PINS['installer'][0])
 m=importlib.util.module_from_spec(spec); sys.modules[spec.name]=m; spec.loader.exec_module(m)
 b=m.decode(pin('binding')); inv=m.decode(pin('inventory')); rows=next(x['regular_files'] for x in inv['legacy'] if x['package']==PKG and x['user']==0)
 need(len(rows)==143 and len({x['relative_path'] for x in rows})==143 and sum(x['bytes'] for x in rows)==2360115,'exact inventory count/bytes')
 for row in rows:
  q=PurePosixPath(row['relative_path'])
  need(str(q)==row['relative_path'] and len(q.parts)>=3 and q.parts[:2] in [('files',d) for d in DIRS]
   and '..' not in q.parts and row['path']==BASE+str(q) and row['metadata_stable_during_hash'] is True
   and re.fullmatch(r'[A-Za-z0-9_./@+=:, -]+',str(q)) is not None,'noncanonical/out-of-scope file')
 need(b['signed_apk']['sha256']==APK_SHA and m.CONFIG_SHA==CONFIG_SHA,'current022 binding')
 for x in b['dependencies'].values(): m.pinned(x)
 m.pinned(b['tools']['adb']); m.pinned(b['signed_apk'])
 if args.uninstall_probes: dependencies(m,b)
 need(ROOT.resolve()==ROOT and stat.S_IMODE(ROOT.stat().st_mode)==0o700,'private audit root')
 need(args.out.is_absolute() and args.out.parent==ROOT and args.out.resolve()==args.out and not args.out.exists(),'new private output directory')
 mode=next(x for x in ('check-only','preflight-only','execute-once') if getattr(args,x.replace('-','_')))
 intent=ROOT/'RETIREMENT-EXECUTION-INTENT.json'
 if mode=='execute-once': need(not intent.exists() and not intent.is_symlink(),'already attempted; no automatic retry')
 args.out.mkdir(mode=0o700); r=m.Runner(b,args.out,mode)
 r.r.update(schema='hepta.exact-legacy-retirement.v1',passed=False,executed=False,deleted_file_count=0,verified_removed_logical_bytes=0,
  uninstall_probes=args.uninstall_probes,probe_outcomes=[],no_recursive_deletion=True,nondebuggable_private_data_inspected=False)
 try:
  subprocess.run(['/bin/sh','-n'],input=file_script(rows).encode(),check=True,capture_output=True)
  if mode=='check-only': r.r.update(passed=True,phone_operations=0)
  else:
   r.fd=os.open(m.LOCK,os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC); r.lock_check(); r.boot_check()
   guard=r.guards(); guard['scoped_users']('retire-users')
   r.r['identity_before']=r.identity('retire-before',568766022,'0.568766022.0-hcsn-local-bg',APK_SHA)
   r.r['census_before']=guard['readonly_census']('retire-census-before'); r.no_runtime_pending('retire-pending')
   keep(r,'retire-keep-before'); state=snapshot(private(r,'retire-files',file_script(rows)),rows)
   r.r['handles_before']=handles(r,'retire-handles-before')
   if args.uninstall_probes: r.r['probe_identities']=[probe(r,'retire-probe-'+str(i),x) for i,x in enumerate(PROBES)]
   r.r['census_prechange']=guard['readonly_census']('retire-census-prechange')
   need(snapshot(private(r,'retire-files-recheck',file_script(rows)),rows)==state,'file state changed')
   r.r['handles_prechange']=handles(r,'retire-handles-prechange'); keep(r,'retire-keep-prechange')
   r.r['df_before']=r.call('retire-df-before',['df','-Pk','/data'])[0]; r.r['preflight_passed']=True; r.progress()
   if mode=='preflight-only': r.r['passed']=True
   else:
    script=file_script(rows,state,True); subprocess.run(['/bin/sh','-n'],input=script.encode(),check=True,capture_output=True)
    m.write_new(intent,{'schema':'hepta.legacy-retirement-once.v1','inventory_pin':PINS['inventory'],
     'binding_pin':PINS['binding'],'optional_three_probes':args.uninstall_probes,'automatic_retry':False})
    r.r['executed']=True; r.progress()
    raw,rc=r.command('retire-delete-exact143',r.prefix+['shell',shlex.join(['run-as',PKG,'sh','-c',script])],required=False,timeout=120)
    receipts=raw.splitlines(); need(receipts==['REMOVED|'+str(i) for i in range(len(receipts))] and len(receipts)<=143,'partial receipt format')
    r.r.update(unlink_receipts=len(receipts),delete_returncode=rc); r.progress(); need(rc==0 and len(receipts)==143,'incomplete deletion; no retry')
    lines=parents(rows)+['[ ! -e '+shlex.quote(x['relative_path'])+' ] && [ ! -L '+shlex.quote(x['relative_path'])+' ]' for x in rows]+['printf "ABSENT143\\n"']
    need(private(r,'retire-absence','\n'.join(lines))=='ABSENT143','absence verification')
    r.r.update(deleted_file_count=143,verified_removed_logical_bytes=2360115,previous_file_allocated_bytes=sum(int(x.split('|')[7])*512 for x in state),directories_retained=True)
    r.r['df_after_exact_files']=r.call('retire-df-after-files',['df','-Pk','/data'])[0]; r.progress()
    if args.uninstall_probes:
     for i,item in enumerate(PROBES):
      label='retire-uninstall-'+str(i); r.r[label+'-census']=guard['readonly_census'](label+'-census')
      handles(r,label+'-handles'); identity=probe(r,label+'-identity',item)
      r.r['probe_outcomes'].append({'identity':identity,'attempted':True,'outcome':'UNOBSERVED'}); r.progress()
      answer,code=r.command(label+'-once',r.prefix+['uninstall',item[0]],required=False,timeout=120)
      outcome=r.r['probe_outcomes'][-1]; outcome.update(returncode=code,package_manager_response=answer); r.progress()
      need(code==0 and re.search(r'(?m)^Success\s*$',answer) is not None,'uninstall not observed successful; no retry')
      for user in (0,10): need(r.call(label+'-absent-u'+str(user),['pm','list','packages','--user',str(user),item[0]])[0]=='','probe still installed')
      outcome.update(outcome='PACKAGE_MANAGER_SUCCESS_AND_ABSENCE_OBSERVED',
       df_after=r.call(label+'-df-after',['df','-Pk','/data'])[0]); r.progress()
    keep(r,'retire-keep-after'); r.r['identity_after']=r.identity('retire-after',568766022,'0.568766022.0-hcsn-local-bg',APK_SHA)
    need(r.r['identity_after']==r.r['identity_before'],'main package changed')
    r.r['census_final']=guard['readonly_census']('retire-census-final'); r.no_runtime_pending('retire-pending-final')
    r.r.update(passed=True,config_hcsn_qnn_ocr_preserved=True,df_after=r.call('retire-df-after',['df','-Pk','/data'])[0],
      free_space_delta_is_observed_not_causally_exclusive=True)
 except Exception as exc:
  r.r.update(passed=False,error=str(exc),error_type=type(exc).__name__,automatic_retry=False)
  if r.r['executed']: r.r['partial_outcome_requires_readonly_reconciliation']=True
  m.write_new(args.out/'ERROR.txt',traceback.format_exc().encode())
 finally:
  r.r['finished_unix_ns']=time.time_ns(); receipt=m.write_new(args.out/'RESULT.json',r.r)
  if r.fd is not None: os.close(r.fd)
 print(json.dumps({'result':receipt,**{k:r.r.get(k) for k in ('passed','executed','deleted_file_count','verified_removed_logical_bytes','error')}},ensure_ascii=False))
 return 0 if r.r['passed'] else 1

if __name__=='__main__': raise SystemExit(main())
