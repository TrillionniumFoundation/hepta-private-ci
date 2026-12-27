"""Bounded Linux inotify observer; metadata only, no production-worker writes."""
import argparse, collections, ctypes, errno, fcntl, hashlib, json, os
from pathlib import Path
import re, select, signal, stat, struct, time
from worker_metadata_projection import project, executable_class

SCHEMA='hepta.worker.first-seen-observer.v1'
RUNNER_SHA='65564ce756f3a341def2cf34b2c0d54ef3e75960923c6002c4c56db13564ebf1'
FILES=('runner.py','request.json','started.json','child.json','exit.json','exit.witness.json')
REQUEST_KEYS={'job_id','launch_nonce','request_digest','request_fingerprint','executable','timeout_seconds','cpu_quota_percent','memory_max_bytes','nice'}
META_KEYS={'job_id','launch_nonce','at_unix_ms','exit_code','timed_out','cancelled','output_complete','output_durable','status_authoritative','effect_outcome','terminal_publication_protocol','exit_sha256','child_reaped'}
JOBS=re.compile(r'^[0-9a-f]+-[0-9a-f]+-[0-9a-f]+$')
CREATE=0x100;MOVED_TO=0x80;CLOSE_WRITE=0x8;ATTRIB=0x4
DELETE_SELF=0x400;MOVE_SELF=0x800;UNMOUNT=0x2000;OVERFLOW=0x4000;IGNORED=0x8000;ISDIR=0x40000000
WATCH_MASK=CREATE|MOVED_TO|CLOSE_WRITE|ATTRIB|DELETE_SELF|MOVE_SELF|UNMOUNT

def digest(b):return hashlib.sha256(b).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def stamp(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

class StopCapture(Exception):pass

class Observer:
 def __init__(self,root,out,duration=3600,max_watches=256,synthetic=False):
  self.root=Path(root);self.out=Path(out);self.duration=float(duration);self.max_watches=max_watches;self.synthetic=synthetic
  self.out.mkdir(parents=True,mode=0o700,exist_ok=True)
  self.lock=os.open(self.out/'observer.lock',os.O_RDWR|os.O_CREAT,0o600);fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  if (self.out/'events.jsonl').exists() or (self.out/'events.partial.jsonl').exists():raise FileExistsError('capture output already exists')
  self.stream=open(self.out/'events.partial.jsonl','xb',buffering=0);self.rootfd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
  rs=os.fstat(self.rootfd)
  if rs.st_uid!=os.geteuid() or rs.st_mode&0o022:raise ValueError('unsafe source root')
  self.root_identity=(rs.st_dev,rs.st_ino);self.lib=ctypes.CDLL(None,use_errno=True)
  self.lib.inotify_init1.argtypes=[ctypes.c_int];self.lib.inotify_init1.restype=ctypes.c_int
  self.lib.inotify_add_watch.argtypes=[ctypes.c_int,ctypes.c_char_p,ctypes.c_uint32];self.lib.inotify_add_watch.restype=ctypes.c_int
  self.lib.inotify_rm_watch.argtypes=[ctypes.c_int,ctypes.c_int];self.lib.inotify_rm_watch.restype=ctypes.c_int
  self.notifyfd=self.lib.inotify_init1(os.O_NONBLOCK|os.O_CLOEXEC)
  if self.notifyfd<0:raise OSError(ctypes.get_errno(),'inotify unavailable')
  self.rootwatch=self.add_watch(self.rootfd);self.jobs={};self.finished=set();self.candidates=set();self.terminal_confirmed=set();self.stats=collections.Counter();self.seq=0;self.chain='0'*64
  self.started_mono=time.monotonic_ns();self.started_wall=time.time_ns();self.offset=self.started_wall-self.started_mono;self.last_mono=self.started_mono
  self.read_bytes=0;self.output_bytes=0;self.stop_reason=None;self.stop_requested=False;self.last_heartbeat=self.started_mono
  self.emit('coverage_start',root_identity=list(self.root_identity),cohort='new directory events only; no startup backfill scan',duration_seconds=duration,max_watches=max_watches,clock_segment=digest(canonical([self.started_wall,self.started_mono,os.getpid()])),prediction_point='first START observation before first terminal-file observation; not before child start',source_kind='synthetic_qualification' if synthetic else 'prospective_worker_metadata')

 def add_watch(self,fd):
  wd=self.lib.inotify_add_watch(self.notifyfd,('/proc/self/fd/'+str(fd)).encode(),WATCH_MASK)
  if wd<0:raise OSError(ctypes.get_errno(),'watch failed')
  return wd

 def now(self):
  m=time.monotonic_ns();w=time.time_ns()
  if m<self.last_mono or abs((w-m)-self.offset)>5_000_000_000:
   self.stop_reason='observer_clock_discontinuity';raise StopCapture()
  self.last_mono=m;return {'observer_wall_unix_ns':w,'observer_monotonic_ns':m}

 def emit(self,kind,allow_bad_clock=False,**payload):
  clock={'observer_wall_unix_ns':time.time_ns(),'observer_monotonic_ns':time.monotonic_ns()} if allow_bad_clock else self.now()
  r={'schema':SCHEMA,'sequence':self.seq+1,'event':kind,**clock,**payload,'previous_record_sha256':self.chain}
  next_chain=digest(canonical(r));r['record_sha256']=next_chain;b=canonical(r)+b'\n'
  limit=128*1024*1024 if kind=='coverage_end' else 128*1024*1024-65536
  if self.output_bytes+len(b)>limit:self.stop_reason='output_budget';raise StopCapture()
  pending=memoryview(b)
  while pending:
   written=self.stream.write(pending)
   if not written:raise OSError('event write failed')
   pending=pending[written:]
  self.seq+=1;self.chain=next_chain;self.output_bytes+=len(b);self.stats[kind]+=1
  if kind in ('coverage_start','start_observed','terminal_observed','coverage_end','heartbeat'):os.fsync(self.stream.fileno())
  return r

 def read_file(self,job,name):
  try:fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC|os.O_NONBLOCK,dir_fd=job['fd'])
  except FileNotFoundError:return None
  try:
   a=os.fstat(fd)
   if not stat.S_ISREG(a.st_mode) or a.st_uid!=os.geteuid() or a.st_mode&0o077 or a.st_nlink!=1 or a.st_size>1048576:raise ValueError('unsafe_metadata')
   old=job['files'].get(name)
   if old and old['stamp']==stamp(a):return old
   if old:raise ValueError('source_version_changed')
   with os.fdopen(fd,'rb',closefd=False) as f:b=f.read(1048577)
   z=os.fstat(fd);current=os.stat(name,dir_fd=job['fd'],follow_symlinks=False)
   if stamp(a)!=stamp(z) or stamp(z)!=stamp(current) or len(b)!=a.st_size:raise ValueError('unstable_metadata')
   self.read_bytes+=len(b)
   if self.read_bytes>256*1024*1024:self.stop_reason='metadata_read_budget';raise StopCapture()
   h=digest(b)
   if old and old['sha256']!=h:raise ValueError('source_version_changed')
   if name=='runner.py':values={};keys=[]
   else:
    values,_,keys=project(b,REQUEST_KEYS if name=='request.json' else META_KEYS)
    # Retain bounded scalar metadata only, even if an archive is malformed.
    values={k:v if (v is None or type(v)==bool or type(v)==int and abs(v)<=2**63-1 or isinstance(v,str) and len(v)<=4096) else None for k,v in values.items()}
    keys=set(keys)&{'launch_error','supervisor_error'}
   item={'sha256':h,'stamp':stamp(a),'values':values,'keys':set(keys),'observed':self.now()};job['files'][name]=item
   return item
  finally:os.close(fd)

 def terminal_presence(self,job):
  found=[]
  for name in ('exit.json','exit.witness.json'):
   try:os.stat(name,dir_fd=job['fd'],follow_symlinks=False);found.append(name)
   except FileNotFoundError:pass
  if found and job['first_terminal_sequence'] is None:
   r=self.emit('terminal_file_first_seen',job_id=job['name'],files_present=found)
   job['first_terminal_sequence']=r['sequence']
  return bool(found)

 def discover(self,name):
  if not JOBS.fullmatch(name) or name in self.finished or any(j['name']==name for j in self.jobs.values()):return
  if len(self.jobs)>=self.max_watches or len(self.finished)+len(self.jobs)>=4096:
   self.stop_reason='watch_or_job_budget';raise StopCapture()
  try:
   fd=os.open(name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC,dir_fd=self.rootfd);s=os.fstat(fd)
   if s.st_uid!=os.geteuid() or s.st_mode&0o022:os.close(fd);raise ValueError('unsafe_job_directory')
   wd=self.add_watch(fd)
  except (FileNotFoundError,NotADirectoryError):self.stats['directory_gone_before_watch']+=1;return
  j={'name':name,'fd':fd,'wd':wd,'identity':(s.st_dev,s.st_ino),'files':{},'start_record':None,'first_terminal_sequence':None,'candidate':False,'invalid':False}
  self.jobs[wd]=j;self.emit('new_directory_observed',job_id=name,directory_identity=list(j['identity']));self.scan(j)

 def close_job(self,job):
  self.jobs.pop(job['wd'],None);self.finished.add(job['name']);self.lib.inotify_rm_watch(self.notifyfd,job['wd']);os.close(job['fd'])

 def scan(self,job):
  try:
   current=os.stat(job['name'],dir_fd=self.rootfd,follow_symlinks=False)
   if (current.st_dev,current.st_ino)!=job['identity']:raise ValueError('job_directory_identity_changed')
   self.terminal_presence(job)
   for name in FILES:self.read_file(job,name)
   self.terminal_presence(job)
  except StopCapture:raise
  except (ValueError,OSError) as error:
   self.stats['metadata_retry_or_rejection']+=1
   reason=str(error) if isinstance(error,ValueError) and str(error) in ('unsafe_metadata','source_version_changed','job_directory_identity_changed') else type(error).__name__
   if reason in ('unsafe_metadata','source_version_changed','job_directory_identity_changed'):
    job['invalid']=True;self.emit('job_quarantined',job_id=job['name'],reason=reason);self.close_job(job)
   return
  f=job['files']
  if not all(n in f for n in ('runner.py','request.json','started.json')):return
  req=f['request.json']['values'];start=f['started.json']['values'];nonce=req.get('launch_nonce')
  bound=req.get('job_id')==start.get('job_id')==job['name'] and isinstance(nonce,str) and re.fullmatch(r'[0-9a-f]{32}',nonce) and start.get('launch_nonce')==nonce
  reviewed=f['runner.py']['sha256']==RUNNER_SHA
  if not bound or not reviewed:
   self.emit('job_quarantined',job_id=job['name'],reason='unbound_identity_or_unreviewed_producer');self.close_job(job);return
  klass=executable_class(req.get('executable'));resources={k:req.get(k) if type(req.get(k))==int else None for k in ('timeout_seconds','cpu_quota_percent','memory_max_bytes','nice')}
  group=req.get('request_digest');group=group if isinstance(group,str) and re.fullmatch(r'[0-9a-f]{64}',group) else None
  if job['start_record'] is None:
   timing=self.now();at=start.get('at_unix_ms');age=timing['observer_wall_unix_ns']//1000000-at if type(at)==int else None
   reasons=[]
   if job['first_terminal_sequence'] is not None:reasons.append('terminal_already_observed_or_same_snapshot')
   if type(at)!=int or at<self.started_wall//1000000:reasons.append('startup_backfill_or_unknown_start_time')
   if age is None or age<0 or age>5000:reasons.append('start_observation_age_outside_0_to_5000ms')
   if klass in ('unknown','other_excluded'):reasons.append('unsupported_executable_class')
   if group is None:reasons.append('missing_request_group_digest')
   job['candidate']=not reasons
   if job['candidate']:self.candidates.add(job['name'])
   row=self.emit('start_observed',job_id=job['name'],launch_nonce=nonce,execution_id=digest(canonical(['pocket4',job['name'],nonce])),request_group_id=group,producer_start_unix_ms=at if type(at)==int else None,executable_class=klass,request_resources=resources,resource_field_available={k:type(v)==int for k,v in resources.items()},source_hashes={k:v['sha256'] for k,v in f.items()},start_observation_age_ms_audit_only=age,predictable_episode_candidate=job['candidate'],ineligible_reasons=reasons,prediction_point='first observed START; child may already be running',model_prediction_made=False,prior_observer_prefix_sha256=self.chain)
   job['start_record']=row
  if not all(n in f for n in ('exit.json','exit.witness.json')):return
  end=f['exit.json']['values'];w=f['exit.witness.json']['values'];keys=f['exit.json']['keys']
  valid=all(v.get('job_id')==job['name'] and v.get('launch_nonce')==nonce for v in (end,w)) and end.get('terminal_publication_protocol')==w.get('terminal_publication_protocol')==1 and w.get('exit_sha256')==f['exit.json']['sha256']
  if not valid:
   self.emit('job_quarantined',job_id=job['name'],reason='terminal_binding_or_witness_invalid');self.close_job(job);return
  a=start.get('at_unix_ms');b=end.get('at_unix_ms');clock_ok=type(a)==int and type(b)==int and b>=a
  code=end.get('exit_code');code=code if type(code)==int else None
  flags={k:end.get(k) if type(end.get(k))==bool else None for k in ('timed_out','cancelled','output_complete','output_durable','status_authoritative')};flags['effect_outcome_unknown']=end.get('effect_outcome')=='unknown'
  if not clock_ok:disposition='clock_unknown'
  elif end.get('status_authoritative') is False or end.get('effect_outcome')=='unknown' or 'supervisor_error' in keys:disposition='outcome_unknown'
  elif 'launch_error' in keys:disposition='launch_failure'
  elif 'child.json' not in f:disposition='missing_child_receipt'
  elif end.get('timed_out') is True:disposition='timeout_censored'
  elif end.get('cancelled') is True:disposition='cancelled_censored'
  elif type(code)==int and code<0:disposition='signal_censored'
  elif type(code)!=int or end.get('output_complete') is not True or end.get('output_durable') is not True:disposition='incomplete_or_unknown'
  else:disposition='normal_zero_exit' if code==0 else 'normal_nonzero_exit'
  normal=disposition in ('normal_zero_exit','normal_nonzero_exit')
  self.emit('terminal_observed',job_id=job['name'],launch_nonce=nonce,producer_terminal_unix_ms=b if type(b)==int else None,source_hashes={k:v['sha256'] for k,v in f.items()},disposition=disposition,terminal_flags=flags,observed_exit_code=code,first_terminal_presence_sequence=job['first_terminal_sequence'],start_observation_sequence=job['start_record']['sequence'],predictable_episode_candidate=job['candidate'],normal_supervised_target_eligible=normal and job['candidate'],normal_supervisor_elapsed_ms=b-a if normal else None,normal_exit_nonzero=int(code!=0) if normal else None,observed_terminal_endpoint_ms=b-a if clock_ok else None,model_prediction_made=False)
  self.terminal_confirmed.add(job['name']);self.close_job(job)

 def pump(self,timeout=.5):
  ready,_,_=select.select([self.notifyfd],[],[],timeout)
  if not ready:return
  try:data=os.read(self.notifyfd,65536)
  except BlockingIOError:return
  events=[];offset=0
  while offset<len(data):
   if offset+16>len(data):self.stop_reason='malformed_notification';raise StopCapture()
   wd,mask,cookie,n=struct.unpack_from('iIII',data,offset);offset+=16
   if offset+n>len(data):self.stop_reason='malformed_notification';raise StopCapture()
   name=data[offset:offset+n].split(b'\0',1)[0].decode('ascii',errors='replace');offset+=n;events.append((wd,mask,name))
  self.stats['notification_batches']+=1;self.stats['notifications']+=len(events)
  if any(mask&OVERFLOW for _,mask,_ in events):self.stop_reason='inotify_queue_overflow';raise StopCapture()
  if len(data)==65536:self.stats['large_notification_batches']+=1
  dirty=set()
  for wd,mask,name in events:
   if wd==self.rootwatch:
    if mask&(DELETE_SELF|MOVE_SELF|UNMOUNT|IGNORED):self.stop_reason='source_root_watch_lost';raise StopCapture()
    if mask&ISDIR and mask&(CREATE|MOVED_TO|ATTRIB):self.discover(name)
   elif wd in self.jobs:
    if mask&(DELETE_SELF|MOVE_SELF|UNMOUNT|IGNORED):self.stop_reason='watched_source_directory_lost';raise StopCapture()
    if name in FILES and mask&(CREATE|MOVED_TO|CLOSE_WRITE|ATTRIB):dirty.add(wd)
  for wd in dirty:
   if wd in self.jobs:self.scan(self.jobs[wd])

 def run(self):
  reason='duration_complete'
  try:
   while not self.stop_requested and (time.monotonic_ns()-self.started_mono)/1e9<self.duration:
    self.now();self.pump(min(.5,max(0,self.duration-(time.monotonic_ns()-self.started_mono)/1e9)))
    m=time.monotonic_ns()
    if m-self.last_heartbeat>=30_000_000_000:
     self.emit('heartbeat',counts=dict(self.stats),watched_directories=len(self.jobs),completed_directories=len(self.finished),metadata_bytes_read=self.read_bytes,source_cohort_complete=False,models_run=0)
     self.last_heartbeat=m
   if self.stop_requested:reason='signal_requested'
  except StopCapture:reason=self.stop_reason or 'unqualified_stop'
  except Exception as error:reason='observer_exception_'+type(error).__name__
  return self.finish(reason)

 def finish(self,reason):
  if self.stream.closed:return None
  pending=len(self.candidates-self.terminal_confirmed);complete=reason=='duration_complete'
  # A final control record never silently repairs an invalid event clock.
  self.emit('coverage_end',allow_bad_clock=True,reason=reason,gap_free_duration_complete=complete,pending_candidates_without_observed_terminal=pending,open_observed_directories=len(self.jobs),clock_offset_change_ns=(time.time_ns()-time.monotonic_ns())-self.offset,unfinished_targets_are_unknown=True,model_predictions_made=0)
  self.stream.close();final=self.out/'events.jsonl';os.rename(self.out/'events.partial.jsonl',final)
  h=hashlib.sha256()
  with final.open('rb') as f:
   for chunk in iter(lambda:f.read(1048576),b''):h.update(chunk)
  summary={'schema':SCHEMA,'source_kind':'synthetic_qualification' if self.synthetic else 'prospective_worker_metadata','stop_reason':reason,'gap_free_duration_complete':complete,'counts':dict(self.stats),'event_records':self.seq,'final_chain_sha256':self.chain,'events_sha256':h.hexdigest(),'events_bytes':final.stat().st_size,'metadata_bytes_read':self.read_bytes,'pending_candidates_without_observed_terminal':pending,'duration_monotonic_seconds':(time.monotonic_ns()-self.started_mono)/1e9,'start_wall_unix_ns':self.started_wall,'start_monotonic_ns':self.started_mono,'observer_script_sha256':digest(Path(__file__).read_bytes()),'projector_script_sha256':digest(Path(__file__).with_name('worker_metadata_projection.py').read_bytes()),'models_run':0,'actual_predictions_made':0,'private_body_files_opened':False,'startup_existing_directories_scanned':0}
  with (self.out/'summary.json').open('x') as f:json.dump(summary,f,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
  d=os.open(self.out,os.O_RDONLY|os.O_DIRECTORY);os.fsync(d);os.close(d)
  for j in list(self.jobs.values()):self.close_job(j)
  os.close(self.notifyfd);os.close(self.rootfd);fcntl.flock(self.lock,fcntl.LOCK_UN);os.close(self.lock)
  print(json.dumps(summary),flush=True);return summary

def main():
 os.umask(0o077);p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--output',required=True);p.add_argument('--duration',type=float,default=3600);p.add_argument('--max-watches',type=int,default=256);p.add_argument('--synthetic-qualification',action='store_true');a=p.parse_args()
 if not 0<a.duration<=3600 or not 1<=a.max_watches<=256:p.error('capture exceeds fixed bounds')
 o=Observer(a.root,a.output,a.duration,a.max_watches,a.synthetic_qualification)
 def stop(signum,frame):o.stop_requested=True
 signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
 print(json.dumps({'event':'observer_started','schema':SCHEMA,'output':str(o.out),'duration_seconds':a.duration,'startup_directory_scan':False,'source_kind':'synthetic_qualification' if a.synthetic_qualification else 'prospective_worker_metadata'}),flush=True)
 o.run()

if __name__=='__main__':main()
