"""Only synthetic metadata in isolated temporary directories; no worker jobs."""
from pathlib import Path
import contextlib, hashlib, io, json, os, struct, tempfile, time
from unittest.mock import patch
import worker_observer_v1 as mod

SENTINEL='PRIVATE_BODY_SENTINEL_DO_NOT_EXPORT_49878'
RUNNER=Path(__file__).parent/'worker_sources/runner_65564ce7.py'
checks={}

def write(path,value):
 raw=value if isinstance(value,bytes) else json.dumps(value,sort_keys=True).encode()
 tmp=path.with_name(path.name+'.tmp')
 with open(tmp,'xb') as f:f.write(raw)
 os.chmod(tmp,0o600);os.replace(tmp,path);return raw

def make_job(root,n,started=None,terminal=None):
 name=f'{int(time.time()*1000):x}-abcd-{n:x}';p=root/name;p.mkdir(mode=0o700)
 nonce=f'{n:032x}';at=int(time.time()*1000) if started is None else started
 req={'job_id':name,'launch_nonce':nonce,'request_digest':hashlib.sha256(str(n).encode()).hexdigest(),'executable':'/usr/bin/python3','timeout_seconds':30,'cpu_quota_percent':25,'memory_max_bytes':268435456,'nice':19,'args':[SENTINEL],'env':{'SAMPLE':SENTINEL},'stdin_path':'/'+SENTINEL}
 write(p/'runner.py',RUNNER.read_bytes());write(p/'request.json',req)
 write(p/'started.json',{'job_id':name,'launch_nonce':nonce,'at_unix_ms':at});write(p/'child.json',{'pid':123,'private_fixture_field':SENTINEL})
 for file in ('stdin.bin','stdout.log','stderr.log'):write(p/file,SENTINEL.encode())
 if terminal is not None:finish(p,nonce,at,**terminal)
 return p,nonce,at

def finish(p,nonce,at,**extra):
 e={'job_id':p.name,'launch_nonce':nonce,'at_unix_ms':max(int(time.time()*1000),at),'exit_code':0,'timed_out':False,'cancelled':False,'output_complete':True,'output_durable':True,'terminal_publication_protocol':1,**extra}
 raw=write(p/'exit.json',e);write(p/'exit.witness.json',{'job_id':p.name,'launch_nonce':nonce,'terminal_publication_protocol':1,'exit_sha256':hashlib.sha256(raw).hexdigest()})

def drain(o):
 for _ in range(5):o.pump(.01)

def close(o,reason='duration_complete'):
 with contextlib.redirect_stdout(io.StringIO()):summary=o.finish(reason)
 rows=[json.loads(s) for s in (o.out/'events.jsonl').read_text().splitlines()];chain='0'*64
 for i,r in enumerate(rows,1):
  assert r['sequence']==i and r['previous_record_sha256']==chain
  h=r.pop('record_sha256');assert mod.digest(mod.canonical(r))==h;r['record_sha256']=h;chain=h
 assert chain==summary['final_chain_sha256']
 assert SENTINEL not in (o.out/'events.jsonl').read_text()
 return rows,summary

def main():
 os.umask(0o077)
 with tempfile.TemporaryDirectory(prefix='hcsn_observer_qualification_') as temp:
  base=Path(temp);root=base/'jobs';root.mkdir(mode=0o700)
  old=make_job(root,1,started=int(time.time()*1000)-10000,terminal={})
  with patch.object(mod.os,'scandir',side_effect=AssertionError('no startup directory enumeration')):
   o=mod.Observer(root,base/'capture',duration=30,synthetic=True)
  p,n,a=make_job(root,2);drain(o);finish(p,n,a);drain(o)
  p3,n3,a3=make_job(root,3,terminal={});drain(o)
  p4,n4,a4=make_job(root,4,started=int(time.time()*1000)-10000);drain(o);finish(p4,n4,a4);drain(o)
  for number,flags in [(5,{'timed_out':True,'exit_code':124}),(6,{'cancelled':True,'exit_code':-15}),(7,{'status_authoritative':False,'effect_outcome':'unknown','supervisor_error':SENTINEL,'exit_code':125}),(8,{'timed_out':True,'cancelled':True,'exit_code':124})]:
   p,n,a=make_job(root,number);drain(o);finish(p,n,a,**flags);drain(o)
  p9,n9,a9=make_job(root,9);drain(o);write(p9/'request.json',{'job_id':p9.name,'private_fixture':SENTINEL});drain(o)
  p10,n10,a10=make_job(root,10);(p10/'started.json').unlink();os.symlink(p3/'started.json',p10/'started.json');drain(o)
  rows,summary=close(o)
  starts={r['job_id']:r for r in rows if r['event']=='start_observed'};terms={r['job_id']:r for r in rows if r['event']=='terminal_observed'}
  checks['startup_backfill_not_enumerated']=old[0].name not in starts
  checks['new_start_candidate_before_terminal']=starts[next(k for k in starts if k.endswith('-2'))]['predictable_episode_candidate']
  checks['same_snapshot_completed_short_job_excluded']=not starts[p3.name]['predictable_episode_candidate']
  checks['old_producer_start_time_excluded']=not starts[p4.name]['predictable_episode_candidate']
  checks['normal_targets_require_prior_start_candidate']=terms[next(k for k in terms if k.endswith('-2'))]['normal_supervised_target_eligible'] and not terms[p3.name]['normal_supervised_target_eligible']
  checks['censor_and_unknown_targets_masked']=all(not r['normal_supervised_target_eligible'] and r['normal_supervisor_elapsed_ms'] is None for k,r in terms.items() if k.endswith(('-5','-6','-7','-8')))
  checks['cooccurring_timeout_cancel_preserved']=all(terms[next(k for k in terms if k.endswith('-8'))]['terminal_flags'][k] for k in ('timed_out','cancelled'))
  checks['source_mutation_quarantined']=any(r['event']=='job_quarantined' and r['job_id']==p9.name for r in rows)
  checks['symlink_metadata_not_accepted']=p10.name not in starts
  checks['quarantined_candidate_remains_unknown']=summary['pending_candidates_without_observed_terminal']>=1
  checks['label_sequence_after_start']=all(r['sequence']>r['start_observation_sequence'] for r in terms.values())
  checks['hash_chain_and_private_body_sentinel']=True
  for kind in ('overflow','clock'):
   q=base/kind;q.mkdir(mode=0o700);v=mod.Observer(q,base/('out_'+kind),duration=1,synthetic=True)
   try:
    if kind=='overflow':
     with patch.object(mod.select,'select',return_value=([v.notifyfd],[],[])),patch.object(mod.os,'read',return_value=struct.pack('iIII',-1,mod.OVERFLOW,0,0)):v.pump(0)
    else:
     w=time.time_ns()
     with patch.object(mod.time,'time_ns',return_value=w+6_000_000_000):v.now()
    raise AssertionError('fault did not close gate')
   except mod.StopCapture:pass
   _,summary=close(v,v.stop_reason);checks[kind+'_stops_qualified_capture']=not summary['gap_free_duration_complete']
  q=base/'budget';q.mkdir(mode=0o700);v=mod.Observer(q,base/'out_budget',duration=1,max_watches=1,synthetic=True)
  make_job(q,20);drain(v);make_job(q,21)
  try:drain(v);raise AssertionError('watch budget not enforced')
  except mod.StopCapture:pass
  _,summary=close(v,v.stop_reason);checks['watch_budget_stops_capture']=summary['stop_reason']=='watch_or_job_budget'
  q=base/'moved_root';q.mkdir(mode=0o700);v=mod.Observer(q,base/'out_moved',duration=1,synthetic=True);q.rename(base/'moved_root_new')
  try:drain(v);raise AssertionError('source root move not detected')
  except mod.StopCapture:pass
  _,summary=close(v,v.stop_reason);checks['root_identity_loss_stops_capture']=summary['stop_reason']=='source_root_watch_lost'
  q=base/'bounded';q.mkdir(mode=0o700);v=mod.Observer(q,base/'out_bounded',duration=.03,synthetic=True)
  with contextlib.redirect_stdout(io.StringIO()):summary=v.run()
  checks['bounded_duration_finishes_with_summary']=summary['stop_reason']=='duration_complete' and summary['gap_free_duration_complete']
 assert all(checks.values()),checks
 result={'passed':True,'source_kind':'synthetic_qualification_only','checks':checks,'production_worker_read_or_modified':False,'gpu_used':False,'script_sha256':mod.digest(Path(mod.__file__).read_bytes()),'test_script_sha256':mod.digest(Path(__file__).read_bytes()),'projector_sha256':mod.digest(Path(mod.__file__).with_name('worker_metadata_projection.py').read_bytes())}
 out=Path(__file__).with_name('WORKER_OBSERVER_SYNTHETIC_QUALIFICATION.json');out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))

if __name__=='__main__':main()
