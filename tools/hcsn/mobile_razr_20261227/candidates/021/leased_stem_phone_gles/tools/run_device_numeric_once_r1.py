#!/usr/bin/python3
"""Single isolated numerical GLES probe using the unchanged operation lock and read-only phone census."""
import pathlib,hashlib,json,subprocess,sys,os,fcntl,time,uuid,shlex,importlib.util,traceback
T=pathlib.Path('/tmp/hepta-root021-final-e20-20261231')
REL=T/'release568766021-r1'
OUT=T/'gles-phone-actual-r1'
def need(x,m):
 if not x:raise RuntimeError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p,h):
 b=pathlib.Path(p).read_bytes();need(sha(b)==h,'pinned input changed: '+str(p));return b
def ref(p):
 b=p.read_bytes();return dict(path=str(p),bytes=len(b),sha256=sha(b))
def write(p,x):
 b=x if isinstance(x,bytes) else (json.dumps(x,sort_keys=True,indent=2,ensure_ascii=False)+'\n').encode()
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 return ref(p)
need(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize,'python3 -I -B required')
helper=T/'install_hcsn_candidate021_r2.py'
read(helper,'65bca00f75bd8a629a7b196fbb47acf33e46e6cce9d9cecec4098e9d57579f70')
spec=importlib.util.spec_from_file_location('root021_original_phone_guard',helper);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m)
binding=m.decode(read(REL/'INSTALL-BINDING-r2.json','6e08a581740d73ddaff0766c5b7a38f13ffec939368731d77b9fd79646dd8d79'))
handoff_path=pathlib.Path('/tmp/hepta-renewal-gles-phone-e20-20261231/DEVICE-PROBE-HANDOFF.json')
handoff=m.decode(read(handoff_path,'4f658c1ec7ca946863a077a138397c27aae4dce4e71a7e716640a16c6f0afa03'))
need(handoff['sole_device_operator']=='ROOT' and handoff['private_numeric_only'] is True,'private numeric owner handoff required')
need([x['device_basename'] for x in handoff['files']]==['probe.jar','stem.bin','phone.f32le','episodes.bin'],'closed staged names required')
for pin in binding['dependencies'].values():m.pinned(pin)
m.pinned(binding['tools']['adb'])
for row in handoff['files']:m.pinned(row['source'])
need(not OUT.exists(),'fresh one-shot output required')
OUT.mkdir(mode=0o700)
r=m.Runner(binding,OUT,'isolated-numeric-probe-once')
r.r.update(schema='hepta021.root-gles-phone-numeric-execution.v1',passed=False,phone_input_calls=0,virtual_displays_created=0,selected_for_business=False,new_model_operated_app=False,probe_invocations=0,phone_files_removed=False)
r.deadline=time.monotonic()+240
suffix=uuid.uuid4().hex
remote='/data/local/tmp/hepta-renewal-gles-'+suffix
name='hepta-renewal-gles-'+suffix
r.r.update(remote_directory=remote,process_name=name,handoff=ref(handoff_path),original_total_host_seconds=240)
try:
 r.fd=os.open(m.LOCK,os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC);r.lock_check();r.boot_check()
 guard=r.guards();guard['scoped_users']('before')
 r.r['identity_before']=r.identity('identity-before',568766021,'0.568766021.0-hcsn-local-bg',binding['signed_apk']['sha256'])
 r.r['census_before']=guard['readonly_census']('census-before');r.no_runtime_pending('pending-before')
 preferences=r.preferences(guard,'preferences-before');settings=r.accessibility('accessibility-before')
 processes,_=r.call('probe-processes-before',['ps','-A','-o','UID,PID,ARGS'])
 need('hepta-renewal-gles-' not in processes and 'hepta-leased-qnn-' not in processes,'prior numerical probe process exists')
 intent=write(OUT/'PROBE-EXECUTION-INTENT.json',dict(schema='hepta.numeric-probe-once.v1',process_name=name,remote_directory=remote,files=handoff['files'],maximum_probe_invocations=1,automatic_retry=False,phone_boot=m.BOOT,serial=m.SERIAL))
 r.r['intent']=intent;r.progress()
 r.command('create-private-numeric-directory',r.prefix+['shell',shlex.join(['mkdir','-m','700',remote])])
 for i,row in enumerate(handoff['files']):
  destination=remote+'/'+row['device_basename'];m.pinned(row['source'])
  r.command('stage-'+str(i),r.prefix+['push',row['source']['path'],destination])
  got,_=r.call('stage-sha-'+str(i),['sha256sum',destination])
  need(got.split()[0]==row['source']['sha256'],'staged bytes differ')
 script='test ! -L '+shlex.quote(remote)+' && test "$(stat -c %u '+shlex.quote(remote)+')" = 2000 && test "$(stat -c %a '+shlex.quote(remote)+')" = 700'
 r.command('stage-directory-identity',r.prefix+['shell','sh','-c',shlex.quote(script)])
 args=[x.replace('<DEVICE_DIR>',remote).replace('<32lowerhex>',suffix) for x in handoff['argv']]
 need(args[:4]==['/system/bin/app_process','/system/bin','--nice-name='+name,'org.trillionnium.hepta.hcsn.renewal.LeasedStemPhoneTrajectoryProbe'],'closed numeric entry required')
 cmd='CLASSPATH='+shlex.quote(remote+'/probe.jar')+' exec '+shlex.join(args)
 r.r['probe_invocations']=1;r.r['probe_outcome']='UNKNOWN_UNTIL_ORIGINAL_PROCESS_RETURNS';r.progress()
 stdout,rc=r.command('execute-numeric-probe',r.prefix+['shell',cmd],required=False,timeout=150)
 rows=[]
 for line in stdout.splitlines():
  if line.startswith('{'):
   q=m.decode(line.encode())
   if q.get('schema')=='hepta.renewal-gles-phone.trajectory-numeric-probe.v1':rows.append(q)
 need(len(rows)==1,'one complete original numeric report required')
 result=rows[0];r.r['device_numeric_result']=result;r.r['probe_returncode']=rc
 r.r['probe_outcome']='ORIGINAL_PROCESS_RETURNED';r.progress()
 processes,_=r.call('probe-processes-after',['ps','-A','-o','UID,PID,ARGS'])
 need(name not in processes,'original numeric process still present')
 r.r['original_process_absent']=True
 need(result.get('cleanup_known') is True,'numeric GPU cleanup is not known')
 for i,row in enumerate(handoff['files']):
  path=remote+'/'+row['device_basename']
  got,_=r.call('cleanup-file-sha-'+str(i),['sha256sum',path])
  need(got.split()[0]==row['source']['sha256'],'owned staged file changed before cleanup')
  r.command('remove-exact-numeric-file-'+str(i),r.prefix+['shell',shlex.join(['rm','--',path])])
 r.command('remove-empty-numeric-directory',r.prefix+['shell',shlex.join(['rmdir',remote])])
 r.r['phone_files_removed']=True
 r.r['census_after']=guard['readonly_census']('census-after')
 need(r.preferences(guard,'preferences-after')==preferences,'numerical probe changed App preferences')
 need(r.accessibility('accessibility-after')==settings,'numerical probe changed accessibility')
 r.no_runtime_pending('pending-after')
 r.r['identity_after']=r.identity('identity-after',568766021,'0.568766021.0-hcsn-local-bg',binding['signed_apk']['sha256'])
 need(r.r['identity_after']==r.r['identity_before'],'installed identity changed')
 expected=handoff['required_output']
 need(rc==0 and all(type(result.get(k)) is type(v) and result[k]==v for k,v in expected.items()),'original numeric acceptance failed')
 need('Adreno' in result.get('runtime_profile','') and 'MOCK' not in result['runtime_profile'],'actual Adreno runtime required')
 need('dispatchAttempts=451;' in result.get('kernel_diagnostics','') and 'completedDense=451;' in result['kernel_diagnostics'],'actual driver dispatch count differs')
 need(result.get('atol')==3e-5 and result.get('rtol')==3e-5 and len(result.get('primary_holdout_pairs',[]))==5 and all(x.get('criteria_pass') is True for x in result['primary_holdout_pairs']),'original fixed numeric and held-out criteria required')
 r.r.update(passed=True,main_screen_observation_preserved=True,preferences_preserved=True,accessibility_settings_preserved=True,hardware_numeric_qualified=True,closed_loop_business_qualified=False)
except BaseException as error:
 r.r.update(error_type=type(error).__name__,error=str(error))
 write(OUT/'ERROR.txt',traceback.format_exc().encode())
finally:
 r.r['finished_unix_ns']=time.time_ns();report=write(OUT/'RESULT.json',r.r)
 if r.fd is not None:os.close(r.fd)
print(json.dumps({'result':report,**{k:r.r.get(k) for k in ('passed','probe_invocations','probe_outcome','probe_returncode','phone_files_removed','hardware_numeric_qualified','error','device_numeric_result')}},ensure_ascii=False))
sys.exit(0 if r.r['passed'] else 1)
