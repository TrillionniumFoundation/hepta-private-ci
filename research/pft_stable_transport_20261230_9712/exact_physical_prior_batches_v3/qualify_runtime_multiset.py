"""Finite tests of runtime multiset comparison only; no dependency import or Gram."""
import argparse,copy,hashlib,json,os,platform,resource,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def need(ok,msg):
 if not ok:raise ValueError(msg)
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def read_pin(name,spec,cap):
 need(name==Path(name).name,'Flat frozen filename')
 p=ROOT/name;need(not p.is_symlink(),'No input symlink')
 with p.open('rb') as f:b=f.read(cap+1)
 need(len(b)<=cap and pin(b)==spec,'Frozen bytes '+name);return b
def write_new(path,b):
 need(len(b)<=131072,'Bounded artifact')
 fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,'wb') as f:
  need(f.write(b)==len(b),'Complete write');f.flush();os.fsync(f.fileno())
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--protocol',required=True);ap.add_argument('--protocol-sha256',required=True);ap.add_argument('--output',required=True);args=ap.parse_args()
 start,cpu=time.monotonic(),time.process_time();out=Path(args.output)
 raw=Path(args.protocol).read_bytes();need(len(raw)<=65536 and hashlib.sha256(raw).hexdigest()==args.protocol_sha256,'External protocol pin')
 p=json.loads(raw);need(p['schema']=='pft.runtime-multiset-qualified-run.v3','Qualification schema')
 need(out==ROOT/'actual_attempt1' and out.is_dir() and not out.is_symlink(),'Owned supervisor output')
 for name,spec in p['sources'].items():read_pin(name,spec,65536)
 expected=json.loads(read_pin('EXPECTED_RUNTIME.private.json',p['inputs']['EXPECTED_RUNTIME.private.json'],65536))
 observed=json.loads(read_pin('RUNTIME_METADATA.private.json',p['inputs']['RUNTIME_METADATA.private.json'],65536))
 counts={'cases_attempted':0,'cases_validated':0,'positive_cases':0,'expected_rejections_validated':0,
         'metadata_attempts':0,'metadata_returned':0,'metadata_rejected':0,
         'import_attempts':0,'import_returned':0,'import_rejected':0,'events_fsynced':0}
 cases=[];result={'schema':'pft.runtime-multiset-qualification-result.v3','status':'STARTED','counts':counts,
  'protocol_sha256':args.protocol_sha256,'pid':os.getpid(),'parent_pid':os.getppid(),
  'native_calls':0,'LLM_loads':0,'LLM_forwards':0,'Gram_calls':0,'solver_calls':0,
  'dependency_imports':0,'scientific_batch_runs':0,'source_bookends_match':False}
 ledger=(out/'CASE_EVENTS.jsonl').open('xb');ledger_digest=hashlib.sha256();ledger_bytes=0;exitcode=1
 def emit(event,case,details=None):
  nonlocal ledger_bytes
  row={'event':event,'case':case,'counts':dict(counts)}
  if details is not None:row['details']=details
  b=canonical(row)+b'\n';need(len(b)<=4096 and ledger_bytes+len(b)<=131072,'Ledger cap')
  need(ledger.write(b)==len(b),'Complete ledger line');ledger.flush();os.fsync(ledger.fileno())
  ledger_digest.update(b);ledger_bytes+=len(b);counts['events_fsynced']+=1
 try:
  ns={'__name__':'frozen_runtime_multiset_subject','__file__':str(ROOT/'run_real_prior_batch.py')}
  exec(compile(read_pin('run_real_prior_batch.py',p['sources']['run_real_prior_batch.py'],65536),ns['__file__'],'exec'),ns)
  def metadata(records=None,wanted=None,required=None,patch=None,full=None):
   counts['metadata_attempts']+=1
   try:
    v=ns['check_runtime_metadata_values'](expected if wanted is None else wanted,
      observed['python_version'] if patch is None else patch,observed['python_full'] if full is None else full,
      observed['python_implementation'],observed['all_distributions'] if records is None else records,
      observed['distribution_versions'] if required is None else required)
   except ValueError:counts['metadata_rejected']+=1;raise
   counts['metadata_returned']+=1;return v
  def imported(values):
   counts['import_attempts']+=1
   try:v=ns['check_runtime_import_values'](expected,values)
   except ValueError:counts['import_rejected']+=1;raise
   counts['import_returned']+=1;return v
  def reject(fn):
   try:fn()
   except ValueError as e:
    counts['expected_rejections_validated']+=1;return {'rejection':str(e)}
   raise AssertionError('Expected refusal returned')
  def case(name,fn,positive=False):
   counts['cases_attempted']+=1;emit('STARTED',name)
   details=fn();counts['cases_validated']+=1
   if positive:counts['positive_cases']+=1
   cases.append({'case':name,'status':'PASSED','details':details});emit('VALIDATED',name,details)
  def genuine():
   value=metadata();imported(dict(observed['distribution_versions']))
   need(value['distribution_count']==653 and len(value['duplicate_groups'])==10,'Observed cardinalities')
   groups={r['name']:r for r in value['duplicate_groups']}
   need(groups['distro']=={'name':'distro','count':2,'versions':['1.9.0','1.9.0']},'Same-name same-version multiplicity')
   need(groups['cryptography']=={'name':'cryptography','count':3,'versions':['41.0.7','41.0.7','51.0.1']},'Both duplicate forms')
   need(groups['blinker']=={'name':'blinker','count':2,'versions':['1.7.0','1.9.0']},'Same-name distinct-version multiplicity')
   need(sum(r['count']-1 for r in value['duplicate_groups'])==11,'Eleven extra records')
   need(value['distribution_inventory_sha256']==p['observed_inventory_sha256'],'Independent frozen inventory hash')
   return {'records':653,'normalized_names':642,'duplicate_groups':10,'extra_records':11,
           'inventory_sha256':value['distribution_inventory_sha256'],'comparison_import_values_only':True}
  case('genuine_653_multiset_and_import_values',genuine,True)
  def aliases():
   rows=[{'name':r['name'].upper().replace('-','_'),'version':r['version']} for r in reversed(observed['all_distributions'])]
   value=metadata(records=rows)
   return {'records':value['distribution_count'],'normalized_order_invariant':True}
  case('normalization_and_record_order',aliases,True)
  rows=copy.deepcopy(observed['all_distributions'])
  duplicate=next(i for i,r in enumerate(rows) if r=={'name':'distro','version':'1.9.0'})
  del rows[duplicate]
  case('reject_missing_identical_tuple',lambda:reject(lambda:metadata(records=rows)))
  rows=copy.deepcopy(observed['all_distributions']);rows.append({'name':'distro','version':'1.9.0'})
  case('reject_extra_identical_tuple',lambda:reject(lambda:metadata(records=rows)))
  rows=copy.deepcopy(observed['all_distributions'])
  index=next(i for i,r in enumerate(rows) if r['name']=='blinker');rows[index]['version']='0.0.invalid'
  case('reject_changed_inventory_version',lambda:reject(lambda:metadata(records=rows)))
  values=dict(observed['distribution_versions']);values['numpy']='0.0.invalid'
  case('reject_required_metadata_version',lambda:reject(lambda:metadata(required=values)))
  case('reject_numpy_import_version',lambda:reject(lambda:imported({'numpy':'0.0.invalid','threadpoolctl':'3.8.0'})))
  case('reject_threadpool_import_version',lambda:reject(lambda:imported({'numpy':'2.4.6','threadpoolctl':'0.0.invalid'})))
  case('reject_python_full_same_patch',lambda:reject(lambda:metadata(full=observed['python_full']+' changed')))
  case('reject_python_patch',lambda:reject(lambda:metadata(patch='3.13.17')))
  changed=copy.deepcopy(expected);changed['distribution_inventory_sha256']='0'*64
  case('reject_inventory_digest',lambda:reject(lambda:metadata(wanted=changed)))
  changed=copy.deepcopy(expected);changed['duplicate_groups'][0]['count']+=1
  case('reject_duplicate_group_count',lambda:reject(lambda:metadata(wanted=changed)))
  need([r['case'] for r in cases]==p['case_ids'] and counts==p['expected_counts'],'Declared finite cases and counters')
  for name,spec in p['sources'].items():read_pin(name,spec,65536)
  for name,spec in p['inputs'].items():read_pin(name,spec,65536)
  need(Path(args.protocol).read_bytes()==raw,'Protocol bookend')
  result.update(status='PASSED',source_bookends_match=True,input_bookends_match=True)
  exitcode=0
 except BaseException as e:result.update(status='FAILED',error_type=type(e).__name__,error=str(e)[:2048])
 finally:
  try:ledger.flush();os.fsync(ledger.fileno());ledger.close()
  except BaseException as e:result.update(status='FAILED_LEDGER',ledger_error=str(e)[:512]);exitcode=1
  result['cases']=cases;result['ledger_identity']={'bytes':ledger_bytes,'sha256':ledger_digest.hexdigest()}
  result['actual_limits']={n:list(resource.getrlimit(k)) for n,k in
   (('CPU',resource.RLIMIT_CPU),('AS',resource.RLIMIT_AS),('FSIZE',resource.RLIMIT_FSIZE),('NOFILE',resource.RLIMIT_NOFILE),('CORE',resource.RLIMIT_CORE))}
  result['affinity']=sorted(os.sched_getaffinity(0));result['nice']=os.getpriority(os.PRIO_PROCESS,0)
  result['forbidden_modules']=sorted(n for n in ('numpy','threadpoolctl','torch','prior_adapter','stream_composition') if n in sys.modules)
  result['host_python_version']=platform.python_version()
  result['fixture_python_version']=observed['python_version']
  result['cost']={'entry_cpu_seconds':time.process_time()-cpu,'entry_wall_seconds':time.monotonic()-start,
                  'max_rss_bytes':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
  if result['actual_limits']!=p['limits'] or result['affinity']!=p['affinity'] or result['nice']!=15 or result['forbidden_modules']:
   result['status']='FAILED_RESOURCE_OR_SCOPE';exitcode=1
  try:write_new(out/'RESULT.json',canonical(result)+b'\n')
  except BaseException as e:
   print(json.dumps({'event':'terminal_write_failed','status':result['status'],'counts':counts,'error':str(e)[:512]}),file=sys.stderr,flush=True);exitcode=1
  print(json.dumps({'status':result['status'],'counts':counts,'cost':result['cost']}),flush=True)
 return exitcode
if __name__=='__main__':raise SystemExit(main())
