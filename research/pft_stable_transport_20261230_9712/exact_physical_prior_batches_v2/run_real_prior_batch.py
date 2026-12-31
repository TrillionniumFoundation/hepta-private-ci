"""One exact physical-prior batch; source checking only, no solver/model."""
import argparse,hashlib,importlib.metadata,json,os,platform,re,resource,sys,time
from fractions import Fraction
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def need(v,m):
 if not v:raise ValueError(m)
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()
def identity(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def local(name):
 need(type(name) is str and not Path(name).is_absolute() and '..' not in Path(name).parts,'Relative frozen path')
 p=ROOT/name
 need(p.resolve().is_relative_to(ROOT) and not p.is_symlink(),'Path outside root')
 return p
def pin(name,spec,cap):
 need(type(spec) is dict and set(spec)=={'bytes','sha256'} and type(spec['bytes']) is int and 0<spec['bytes']<=cap,'Bounded pin')
 with local(name).open('rb') as f:b=f.read(spec['bytes']+1)
 need(identity(b)==spec,'Frozen bytes differ: '+name);return b
def write_new(path,b,cap):
 need(len(b)<=cap,'Artifact byte cap')
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 with os.fdopen(fd,'wb') as f:
  need(f.write(b)==len(b),'Incomplete write');f.flush();os.fsync(f.fileno())
 return identity(b)
def run(args):
 started,cpu=time.monotonic(),time.process_time();out=Path(args.output)
 result={'schema':'pft.real-prior-source-batch-result.v1','status':'STARTED',
  'make_attempts':0,'make_returned':0,'verify_attempts':0,'verify_returned':0,
  'observed_verified_records':0,'flushed_verified_records':0,'complete_pairs':0,'events_fsynced':0,
  'model_loads':0,'model_forwards':0,'SVD_calls':0,'solves':0,'physical_distributed_workers':0,
  'regularizer_applications':0,'source_bookends_match':False,'input_bookends_match':False,
  'external_scientific_completion_admitted':False}
 ledger=None;ledger_hash=hashlib.sha256();ledger_bytes=0;budget=None;code=1
 try:
  raw=Path(args.protocol).read_bytes()
  need(len(raw)<=131072 and hashlib.sha256(raw).hexdigest()==args.protocol_sha256,'External protocol pin')
  protocol=json.loads(raw);need(canonical(protocol)==raw,'Canonical protocol')
  need(protocol['schema']=='pft.real-physical-prior-normal-owner-contract.v2'
       and protocol['state']=='FROZEN_OWNER_RECEIPTS_REQUIRED','Prepared inputs are not admission')
  need(protocol['requested_resource_profile']=='private-ml-cpu600-as16g-art96m-v1','Reviewed normal profile')
  owner_raw=pin('owner_receipts.py',protocol['sources']['owner_receipts.py'],65536)
  owner={'__file__':str(ROOT/'owner_receipts.py'),'__name__':'frozen_normal_owner_receipts'}
  exec(compile(owner_raw,owner['__file__'],'exec'),owner)
  result['owner_receipts_before']=owner['verify_chain'](ROOT,protocol,raw,args.protocol_sha256,'worker')
  binding=result['owner_receipts_before']['binding']
  runtime=protocol['expected_runtime']
  need(platform.python_version()==runtime['python_version'],'Frozen Python patch')
  wanted={}
  for name,version in runtime['distribution_versions'].items():
   key=re.sub('[-_.]+','-',name).lower();need(key not in wanted,'Duplicate expected distribution')
   wanted[key]=version
  actual={}
  for dist in importlib.metadata.distributions():
   name=dist.metadata.get('Name');need(type(name) is str and name,'Distribution name')
   key=re.sub('[-_.]+','-',name).lower();need(key not in actual,'Duplicate actual distribution')
   actual[key]=dist.version
  need(actual==wanted,'Complete metadata-frozen distribution set')
  limits={'CPU_seconds':[550,560],'AS_bytes':512<<20,'wall_seconds':575,'threads':1,
          'nice':15,'FSIZE_bytes':4<<20,'NOFILE':64,'CORE':0,'PDEATHSIG':9}
  need(protocol['worker_limits']==limits,'Reviewed worker limits')
  for key,want in ((resource.RLIMIT_CPU,(550,560)),(resource.RLIMIT_AS,(512<<20,512<<20)),
                   (resource.RLIMIT_FSIZE,(4<<20,4<<20)),(resource.RLIMIT_NOFILE,(64,64)),(resource.RLIMIT_CORE,(0,0))):
   need(resource.getrlimit(key)==want,'Actual rlimit')
  need(len(os.sched_getaffinity(0))==1 and os.getpriority(os.PRIO_PROCESS,0)==15,'One core/nice15')
  need(len(protocol['sources'])==23 and 'run_real_prior_batch.py' in protocol['sources']
       and 'run_one_prior_batch.py' in protocol['sources'] and 'owner_receipts.py' in protocol['sources'],'Full frozen source roster')
  need(sum(len(pin(n,v,2<<20)) for n,v in protocol['sources'].items())<=2<<20,'Total sources')
  sys.path[:0]=[str(ROOT),str(ROOT/'mathlib')]
  import numpy as np
  from threadpoolctl import threadpool_info
  import prior_adapter as adapter
  import stream_composition as stream
  from prior_codec import encode_prior_cache
  from protected_reduction import array_identity
  need(protocol['batch_limits']==stream.DEFAULT_BATCH,'Unchanged original cumulative gates')
  pools=threadpool_info();need(pools and all(x['num_threads']==1 for x in pools),'One numeric thread')
  inp=protocol['input'];bp,gr,br=inp['basis'],inp['global_contract'],inp['batch_contract']
  B,meta=adapter.read_bound_basis(local(bp['path']),bp['identity'],protocol['parent'],bp['array_identity'])
  p=np.zeros(768,dtype=np.float64);d=np.zeros(768,dtype=np.float64)
  metadata={'source_identity':meta['source_identity'],'source_array_ids':{
   'basis':array_identity(B),'physical_prior':array_identity(p),'offset':array_identity(d)}}
  need(metadata==inp['metadata'] and meta['source_array_identities']==inp['original_five_array_ids'],'Original source identities')
  need(array_identity(p)==inp['original_five_array_ids']['physical_prior'],'Original zero prior')
  gc_raw=pin(gr['path'],gr['identity'],65536);bc_raw=pin(br['path'],br['identity'],65536)
  gc,bc=json.loads(gc_raw),json.loads(bc_raw)
  need(canonical(gc)==gc_raw and canonical(bc)==bc_raw,'Canonical math contracts')
  need(bc['batch_index']==protocol['batch_index'] and bc['row_interval'] in ([0,512],[512,768]),'One physical batch')
  result.update(parent=protocol['parent'],batch_index=protocol['batch_index'],row_interval=bc['row_interval'],
   global_contract_sha256=gr['identity']['sha256'],batch_contract_sha256=br['identity']['sha256'],
   protocol_sha256=args.protocol_sha256,request_identity=protocol['request_identity'])
  budget=stream.BatchBudget(protocol['batch_limits'],started_wall=started)
  ledger=(out/'EVENTS.private.jsonl').open('xb')
  def emit(value):
   nonlocal ledger_bytes
   kind=value.get('kind')
   if kind=='prior_source_statistic':result['observed_verified_records']+=1
   if kind=='prior_pair_complete':result['complete_pairs']+=1
   line=canonical(value)+b'\n'
   need(len(line)<=2048 and ledger_bytes+len(line)<=4<<20,'Bounded event ledger')
   need(ledger.write(line)==len(line),'Incomplete event write')
   ledger.flush();os.fsync(ledger.fileno())
   ledger_hash.update(line);ledger_bytes+=len(line);result['events_fsynced']+=1
   if kind=='prior_source_statistic':result['flushed_verified_records']+=1
  # Counter wrappers preserve original math functions and their Work traces.
  original_make,original_verify=adapter.make_dyadic_stat,adapter.decode_verify_dyadic_stat
  def counted_make(*a,**k):
   result['make_attempts']+=1;v=original_make(*a,**k);result['make_returned']+=1;return v
  def counted_verify(*a,**k):
   result['verify_attempts']+=1;v=original_verify(*a,**k);result['verify_returned']+=1;return v
  adapter.make_dyadic_stat=counted_make;adapter.decode_verify_dyadic_stat=counted_verify
  try:
   assembled=adapter.compose_prior_batch(B,p,d,metadata,Fraction(1),protocol['implementation'],
      gc,bc,gr['identity']['sha256'],br['identity']['sha256'],budget,emit)
  finally:
   adapter.make_dyadic_stat=original_make;adapter.decode_verify_dyadic_stat=original_verify
  count=bc['record_count'];work=protocol['static_work']
  need(count==work['source_records']==(1680 if protocol['batch_index']==0 else 840),'Declared record count')
  for key in ('make_attempts','make_returned','verify_attempts','verify_returned',
              'observed_verified_records','flushed_verified_records'):
   need(result[key]==count,'Incomplete attempt/return/validate/fsync roster: '+key)
  need(result['complete_pairs']==105 and result['events_fsynced']==count+106,'Complete pair/event roster')
  need(assembled['records_verified']==count and assembled['source_verification']=='ORIGINAL_V3_RECOMPUTED','Original checker complete')
  need(budget.totals['typed_arithmetic']==work['all_original_Work_arithmetic_without_postprocessing']
       and budget.totals['typed_operations']==work['original_Typed_operations'],'Declared original Work totals')
  cache,info=encode_prior_cache(assembled,bc)
  result['cache']=write_new(out/'PRIOR_CACHE.private.bin',cache,4<<20)
  need(result['cache']=={k:info[k] for k in ('bytes','sha256')},'Cache identity')
  budget.check(phase='encoded_cache_before_bookends')
  for name,spec in protocol['sources'].items():pin(name,spec,2<<20)
  for item in (bp,gr,br):pin(item['path'],item['identity'],1536*1024)
  need(Path(args.protocol).read_bytes()==raw,'Protocol bookend')
  need('torch' not in sys.modules,'No model framework')
  result['owner_receipts_after']=owner['verify_chain'](ROOT,protocol,raw,args.protocol_sha256,'worker')
  need(result['owner_receipts_before']==result['owner_receipts_after'],'Same owner receipts and child process')
  result.update(status='COMPLETED_SOURCE_BATCH_PENDING_EXTERNAL_RECEIPT',source_records_verified=count,
   source_bookends_match=True,input_bookends_match=True,summary=assembled['summary'],cache_details=info,
   normal_owner_binding=binding,python_version=platform.python_version(),
   distribution_versions=runtime['distribution_versions'],
   threadpools=[{k:r.get(k) for k in ('internal_api','version','num_threads')} for r in pools])
  code=0
 except BaseException as e:
  result.update(status='FAILED',error_type=type(e).__name__,error=str(e)[:2048])
 finally:
  if budget is not None:result['batch_budget']=budget.snapshot()
  if ledger is not None:
   try:ledger.flush();os.fsync(ledger.fileno());ledger.close()
   except BaseException as e:
    result.update(status='FAILED_LEDGER_FINALIZE',ledger_error=str(e)[:512]);code=1
  result['ledger_fsynced_prefix']={'bytes':ledger_bytes,'sha256':ledger_hash.hexdigest()}
  try:
   q=out/'EVENTS.private.jsonl'
   if q.exists():
    with q.open('rb') as f:body=f.read((4<<20)+1)
    need(len(body)<=4<<20,'Final ledger bound');result['ledger_file_identity']=identity(body)
    if code==0:need(result['ledger_file_identity']==result['ledger_fsynced_prefix'],'Ledger whole/prefix mismatch')
  except BaseException as e:
   result.update(status='FAILED_LEDGER_IDENTITY',ledger_error=str(e)[:512]);code=1
  result['cost']={'entry_cpu_seconds':time.process_time()-cpu,'entry_wall_seconds':time.monotonic()-started,
                  'max_rss_bytes':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
  try:write_new(out/'RESULT.private.json',canonical(result),64<<10)
  except BaseException as e:
   print(json.dumps({'event':'terminal_write_failed','error':str(e)[:512],
       **{k:result[k] for k in ('status','make_attempts','make_returned','verify_attempts','verify_returned',
                              'observed_verified_records','flushed_verified_records')}}),file=sys.stderr,flush=True);code=1
  print(json.dumps({'status':result['status'],'observed_verified_records':result['observed_verified_records'],
                    'flushed_verified_records':result['flushed_verified_records'],'cost':result['cost']}),flush=True)
 return code
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--protocol',required=True);p.add_argument('--protocol-sha256',required=True);p.add_argument('--output',required=True)
 raise SystemExit(run(p.parse_args()))
