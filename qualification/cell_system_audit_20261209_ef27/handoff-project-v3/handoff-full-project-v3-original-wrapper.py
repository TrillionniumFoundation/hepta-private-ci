from pathlib import Path
import os,json,subprocess,hashlib,time,datetime,resource,signal,xml.etree.ElementTree as ET,re,shutil
r=Path('/home/qian-qi/work/hepta-observation-handoff-ef27-20261209');q=r/'qualification/cell-observation-handoff-v2-20261209';prior=json.loads((q/'native-green-build-v3.result.json').read_text())
assert prior['exit_code']==0 and prior['junit_attributed_to_this_run'] and prior['junit']['attributes']['tests']=='4' and prior['junit']['attributes']['failures']=='0'
assert hashlib.sha256(subprocess.check_output(['/usr/bin/git','diff','--binary'],cwd=r)).hexdigest()==prior['source_after_sha256']
source_diff=prior['source_after_sha256'];free=shutil.disk_usage(r).free;assert free>12*1024**3,free
rec={'schema':'hepta.handoff-v3.full-agentd-project.v1','started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source_commit':prior['source_commit'],'source_diff_sha256':source_diff,'scope':'Exact codex-hepta-agentd project, default features, all targets selected by repository just test; no all-features or full workspace.','disk_free_before':free,'stages':[],'behavior_after_format':False}
(q/'native-agentd-project-v3.intent.json').write_text(json.dumps(rec,indent=2)+'\n')
env=os.environ.copy();env['PATH']='/home/qian-qi/hepta-main494-fullsuite-d46ba1d741f5-20261208/tools:/home/qian-qi/.cargo/bin:'+env.get('PATH','');env['TMPDIR']='/home/qian-qi/t-ef27-handoff';env['CARGO_BUILD_JOBS']='2'
def run(stage,cmd,limit,cwd):
 t=time.monotonic();c=resource.getrusage(resource.RUSAGE_CHILDREN);start=datetime.datetime.now(datetime.timezone.utc)
 z={'stage':stage,'command':cmd,'started_utc':start.isoformat(),'limit_seconds':limit}
 with (q/(stage+'.stdout')).open('xb') as so,(q/(stage+'.stderr')).open('xb') as se:
  p=subprocess.Popen(cmd,cwd=cwd,env=env,stdout=so,stderr=se,start_new_session=True)
  try:z['exit_code']=p.wait(timeout=limit);z['timed_out']=False
  except subprocess.TimeoutExpired:
   z['timed_out']=True
   try:os.killpg(p.pid,signal.SIGTERM)
   except ProcessLookupError:pass
   try:z['exit_code']=p.wait(timeout=10)
   except subprocess.TimeoutExpired:
    try:os.killpg(p.pid,signal.SIGKILL)
    except ProcessLookupError:pass
    z['exit_code']=p.wait(timeout=10)
 d=resource.getrusage(resource.RUSAGE_CHILDREN);z.update(wall_seconds=time.monotonic()-t,reaped_child_cpu_seconds=d.ru_utime+d.ru_stime-c.ru_utime-c.ru_stime,ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
 rec['stages'].append(z);(q/'native-agentd-project-v3.result.json').write_text(json.dumps(rec,indent=2)+'\n');print(json.dumps(z),flush=True)
 return z
print(json.dumps({'stage':'BUILD_EXACT_SOURCE_CLI','utc':rec['started_utc'],'source_commit':rec['source_commit'],'disk_free_bytes':free}),flush=True)
z=run('native-agentd-project-v3-cli-build',['/home/qian-qi/.cargo/bin/cargo','build','--locked','-p','codex-cli','--bin','codex'],1800,r/'codex-rs')
if z['exit_code']==0:
 source=r/'codex-rs/target/debug/codex';pinroot=Path('/home/qian-qi/work/hepta-pinned-handoff-cli-ef27-20261209');pinroot.mkdir(exist_ok=True)
 sha=hashlib.file_digest(source.open('rb'),'sha256').hexdigest();target=pinroot/('codex-'+sha[:16]);assert not target.exists();shutil.copyfile(source,target);target.chmod(0o500);assert hashlib.file_digest(target.open('rb'),'sha256').hexdigest()==sha
 rec['pinned_cli']={'path':str(target),'bytes':target.stat().st_size,'sha256':sha,'source_commit':rec['source_commit']}
 env['CARGO_BIN_EXE_codex']=str(target);env['HEPTA_COGNITIVE_TEST_CODEX_EXE']=str(target)
 j=r/'codex-rs/target/nextest/local/junit.xml';old=j.read_bytes();(q/'native-agentd-project-v3.previous-junit.xml').write_bytes(old)
 cmd=['/home/qian-qi/.cargo/bin/just','test','--locked','-p','codex-hepta-agentd','--success-output','immediate','--retries','0','--test-threads','2']
 z=run('native-agentd-project-v3-tests',cmd,3000,r)
 rec['junit_attributed_to_this_run']=False
 if j.exists():
  b=j.read_bytes();x=ET.fromstring(b);cases=list(x.iter('testcase'));txt=(q/'native-agentd-project-v3-tests.stderr').read_text(errors='replace')
  checks={'changed':b!=old,'timestamp_current':datetime.datetime.fromisoformat(x.attrib['timestamp'])>=datetime.datetime.fromisoformat(z['started_utc']),'uuid_in_stderr':x.attrib.get('uuid','NO_UUID') in txt,'more_than_regression_four':len(cases)>4,'declared_count_matches_cases':int(x.attrib['tests'])==len(cases),'regressions_present':sum('cell_learning_handoff_' in c.attrib.get('name','') or 'objective_predecision_handoff_' in c.attrib.get('name','') for c in cases)==4}
  rec['junit_checks']=checks
  if all(checks.values()):
   (q/'native-agentd-project-v3.junit.xml').write_bytes(b);rec['junit_attributed_to_this_run']=True;rec['junit']={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'attributes':x.attrib,'tests':[{'attributes':c.attrib,'outcomes':[{'kind':a.tag,**a.attrib,'text':a.text} for a in c if a.tag in ['failure','error','skipped']]} for c in cases]}
rec['source_after_sha256']=hashlib.sha256(subprocess.check_output(['/usr/bin/git','diff','--binary'],cwd=r)).hexdigest();rec['ended_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
rec['logs']=[{'path':str(f),'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()} for f in sorted(q.glob('native-agentd-project-v3-*.std*'))]
(q/'native-agentd-project-v3.result.json').write_text(json.dumps(rec,indent=2)+'\n')
print(json.dumps({k:v for k,v in rec.items() if k!='junit'}|{'junit_attributes':rec.get('junit',{}).get('attributes')}),flush=True)
