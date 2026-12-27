import collections,datetime as dt,gzip,hashlib,json,os,re,stat,time
from pathlib import Path
from worker_metadata_projection import project,REQUEST_ALLOW,REQUEST_OPAQUE,executable_class
ROOT=Path('/home/alex/.local/state/hepta-runtime-mac-worker/jobs')
DEST=Path('/home/alex/hcsn_stem49878/rsi_worker_cost')
KNOWN='65564ce756f3a341def2cf34b2c0d54ef3e75960923c6002c4c56db13564ebf1'
BEGIN=int(dt.datetime(2026,12,4,tzinfo=dt.timezone.utc).timestamp()*1000)
END=int(dt.datetime(2026,12,27,tzinfo=dt.timezone.utc).timestamp()*1000)
ALLOW={'job_id','launch_nonce','at_unix_ms','exit_code','timed_out','cancelled','output_complete','output_durable','status_authoritative','effect_outcome','terminal_publication_protocol','exit_sha256','backend'}
def sha(b):return hashlib.sha256(b).hexdigest()
def read_private(p):
 fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
 try:
  a=os.fstat(fd)
  if not stat.S_ISREG(a.st_mode) or a.st_uid!=os.geteuid() or a.st_mode&0o077 or a.st_nlink!=1 or a.st_size>1048576:raise ValueError('unsafe_metadata_file')
  with os.fdopen(fd,'rb',closefd=False) as f:b=f.read(1048577)
  z=os.fstat(fd)
  if (a.st_ino,a.st_size,a.st_mtime_ns)!=(z.st_ino,z.st_size,z.st_mtime_ns) or len(b)!=a.st_size:raise ValueError('changed_metadata')
  return b
 finally:os.close(fd)
def inspect(name):
 r={'source_job_id':name,'source_id':sha(('pocket4:'+name).encode()),'host':'pocket4','source_hashes':{},'issues':[]};files={}
 for fn in ['runner.py','request.json','started.json','exit.json','exit.witness.json','child.json','launch.json']:
  try:
   b=read_private(ROOT/name/fn);files[fn]=b;r['source_hashes'][fn]=sha(b)
  except FileNotFoundError:r['issues'].append('missing:'+fn)
  except Exception as e:r['issues'].append('unreadable:'+fn+':'+type(e).__name__)
 if not all(x in files for x in ['runner.py','request.json','started.json']):r['disposition']='missing_start_metadata';return r
 q,opaque,keys=project(files['request.json'],REQUEST_ALLOW,REQUEST_OPAQUE);s,_,_=project(files['started.json'],ALLOW)
 r.update(runner_reviewed=r['source_hashes']['runner.py']==KNOWN,executable_class=executable_class(q.get('executable')),request_digest=q.get('request_digest'),request_fingerprint=q.get('request_fingerprint'),request_opaque_field_hashes=opaque,stdin_path_present='stdin_path' in keys,start_unix_ms=s.get('at_unix_ms'))
 r['request_resources']={k:q.get(k) for k in ['timeout_seconds','cpu_quota_percent','memory_max_bytes','nice']}
 r['resource_field_presence']={k:k in keys for k in r['request_resources']}
 r['start_binding_valid']=q.get('job_id')==s.get('job_id')==name and isinstance(q.get('launch_nonce'),str) and q.get('launch_nonce')==s.get('launch_nonce')
 r['execution_identity']=sha(json.dumps(['pocket4',name,q.get('launch_nonce')],separators=(',',':')).encode())
 if 'launch.json' in files:r['launch_backend_audit_only']=project(files['launch.json'],{'backend'})[0].get('backend')
 if 'exit.json' not in files or 'exit.witness.json' not in files:r.update(disposition='missing_terminal_or_witness',duration_target_mask=False,nonzero_exit_target_mask=False);return r
 e,_,ek=project(files['exit.json'],ALLOW);w,_,_=project(files['exit.witness.json'],ALLOW)
 r['end_unix_ms']=e.get('at_unix_ms');r['terminal_binding_valid']=all(x.get('job_id')==name and x.get('launch_nonce')==q.get('launch_nonce') for x in [e,w])
 r['terminal_witness_valid']=e.get('terminal_publication_protocol')==w.get('terminal_publication_protocol')==1 and w.get('exit_sha256')==r['source_hashes']['exit.json']
 r['terminal']={k:e.get(k) for k in ['exit_code','timed_out','cancelled','output_complete','output_durable','status_authoritative','effect_outcome']}
 r['terminal'].update(launch_error_present='launch_error' in ek,supervisor_error_present='supervisor_error' in ek)
 a,b=r.get('start_unix_ms'),r.get('end_unix_ms');clock=type(a)==int and type(b)==int and BEGIN<=a<END and b>=a
 r['wallclock_order_valid']=clock;r['observed_wall_elapsed_ms_audit_only']=b-a if clock else None
 valid=r['runner_reviewed'] and r['start_binding_valid'] and r['terminal_binding_valid'] and r['terminal_witness_valid'] and clock;code=e.get('exit_code')
 if not valid:d='unqualified_receipt_or_clock'
 elif e.get('status_authoritative') is False or e.get('effect_outcome')=='unknown' or 'supervisor_error' in ek:d='supervisor_outcome_unknown'
 elif 'launch_error' in ek:d='launch_failure'
 elif 'child.json' not in files:d='missing_child_receipt'
 elif e.get('timed_out') is True:d='timeout_censored'
 elif e.get('cancelled') is True:d='cancelled_censored'
 elif type(code)==int and code<0:d='signal_termination_censored'
 elif type(code)!=int:d='missing_exit_code'
 elif e.get('output_complete') is not True or e.get('output_durable') is not True:d='output_receipt_incomplete'
 else:d='observed_zero_exit' if code==0 else 'observed_nonzero_exit'
 mask=d in ('observed_zero_exit','observed_nonzero_exit');r.update(disposition=d,duration_target_mask=mask,nonzero_exit_target_mask=mask,target_supervised_wall_elapsed_ms=r['observed_wall_elapsed_ms_audit_only'] if mask else None,target_process_nonzero_exit=int(code!=0) if mask else None)
 return r
def main():
 DEST.mkdir(parents=True,exist_ok=True);out=DEST/'worker_cost_census_v1.jsonl.gz'
 if out.exists():raise RuntimeError('output exists; reconcile original job')
 names=sorted(e.name for e in os.scandir(ROOT) if e.is_dir(follow_symlinks=False) and re.fullmatch(r'[0-9a-f]+-[0-9a-f]+-[0-9a-f]+',e.name))
 selected=[n for n in names if BEGIN<=int(n.split('-')[0],16)<END]
 counts,runners,exes,fields=(collections.Counter() for _ in range(4));logical=hashlib.sha256();began=time.time()
 with gzip.open(out,'xt',encoding='utf-8',compresslevel=3) as f:
  for i,name in enumerate(selected):
   try:r=inspect(name)
   except Exception as e:r={'source_job_id':name,'source_id':sha(('pocket4:'+name).encode()),'disposition':'projection_error','error_type':type(e).__name__}
   counts[r['disposition']]+=1;runners[r.get('source_hashes',{}).get('runner.py','missing')]+=1;exes[r.get('executable_class','unavailable')]+=1
   for k,v in r.get('request_resources',{}).items():
    if v is not None:fields[k]+=1
   line=json.dumps(r,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n';logical.update(line.encode());f.write(line)
   if (i+1)%5000==0:
    f.flush();print(json.dumps({'progress_rows':i+1,'total_candidates':len(selected),'elapsed_seconds':round(time.time()-began,3)}),flush=True)
 m={'schema_version':1,'source_root':str(ROOT),'source_host':'pocket4','directory_count_at_enumeration':len(names),'candidate_creation_id_interval_ms':[BEGIN,END],'candidate_count':len(selected),'disposition_counts':dict(counts),'runner_sha256_counts':dict(runners),'executable_class_counts':dict(exes),'nonnull_requested_resource_counts':dict(fields),'output_path':str(out),'output_bytes':out.stat().st_size,'output_sha256':sha(out.read_bytes()),'uncompressed_rows_sha256':logical.hexdigest(),'scanner_sha256':sha(Path(__file__).read_bytes()),'projector_sha256':sha((DEST/'worker_metadata_projection.py').read_bytes()),'source_sha256_scope':'Every opened allowlisted metadata/producer file per row; stdin/stdout/stderr files never opened','runtime_seconds':time.time()-began,'split_and_group_purge_completed':False,'content_policy':'Excluded request values structurally skipped; opaque digests only; no argv/env/stdin/error/log text decoded or exported','inference_scope':'Hepta-supervised mixed underlying workloads; observed execution cost, not task semantics or utility'}
 (DEST/'worker_cost_census_v1.manifest.json').write_text(json.dumps(m,indent=2)+'\n');print(json.dumps({'completed':True,**m}),flush=True)
if __name__=='__main__':main()
