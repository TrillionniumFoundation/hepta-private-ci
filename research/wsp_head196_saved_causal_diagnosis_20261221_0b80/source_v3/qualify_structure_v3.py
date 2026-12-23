"""One first-world key/shape/type check. No diagnosis modules or scientific arithmetic."""
from pathlib import Path
import encodings.cp437,gzip,hashlib,io,json,os,re,resource,signal,sys,time,zipfile
ROOT=Path(__file__).resolve().parent
ARCHIVE=Path('/home/qian-qi/wsp0b80-ownc-head196-completed-archive-20261221/Hepta_OwnC_Head196_Complete_Comparison_20261221_0b80.private.zip')
PROTOCOL_SHA='a873752500e948d3cda7a41556ce746d19787616a1fce7177b65f967c6ab1eae'
ARMS=('direct_q147','direct_belief49','direct_joint196','pgd20','pgd100','pgd500','pgd2000')
LAWS=('learned','independent')
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def jb(v):return (json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()
def need(v,m):
 if not v:raise ValueError(m)
def exact_string(v):
 need(type(v) is str and len(v)<=100001 and re.fullmatch(r'-?[0-9]+(?:/[0-9]+)?',v) is not None,'exact-string shape')
def scalar(v):
 need(type(v) is dict and 'exact' in v,'saved scalar keys');exact_string(v['exact'])
def string_axis(v,n):
 need(type(v) is list and len(v)==n,'string axis')
 for x in v:exact_string(x)
def main():
 os.umask(0o077);resource.setrlimit(resource.RLIMIT_CPU,(10,12));resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
 resource.setrlimit(resource.RLIMIT_FSIZE,(128*1024,128*1024));signal.alarm(20)
 start,cpu=time.monotonic(),time.process_time()
 qroot=ROOT/'structure_qualification_v3';qroot.mkdir(mode=0o700,exist_ok=False)
 praw=(ROOT/'PROTOCOL_V3_DRAFT.json').read_bytes();need(pin(praw)['sha256']==PROTOCOL_SHA,'frozen v3 protocol')
 p=json.loads(praw)
 for name,ident in p['source_files'].items():need(pin((ROOT/name).read_bytes())==ident,'active source '+name)
 mraw=(ROOT/p['input_manifest']['path']).read_bytes();need(pin(mraw)=={k:p['input_manifest'][k] for k in ('bytes','sha256')},'manifest')
 manifest=json.loads(mraw);case=manifest['cases'][0];n=case['states']
 need(case['output_name']=='development_000' and case['case_id']=='old33_00_old_00' and n==368,'only original first exposed world')
 with ARCHIVE.open('rb') as f:need(hashlib.file_digest(f,'sha256').hexdigest()==p['archive']['sha256'],'complete original archive')
 z=zipfile.ZipFile(ARCHIVE);read_pins={};checks={}
 def raw(key,decode=True):
  ident=manifest['files'][key];need(ident['bytes']<=8*1024**2,'compressed cap')
  inf=z.getinfo('assets/'+ident['sha256']);need(inf.file_size==ident['bytes'],'member length')
  b=z.read(inf);need(pin(b)==ident,'content pin');read_pins[key]=ident
  if decode and b[:2]==b'\x1f\x8b':
   with gzip.GzipFile(fileobj=io.BytesIO(b)) as f:b=f.read(16*1024**2+1)
  need(len(b)<=16*1024**2,'decoded cap');return b
 def obj(key):return json.loads(raw(key))
 world=obj(case['world']);need(type(world['root']) is int and len(world['states'])==len(world['masks'])==n,'world keys')
 for m in world['masks']:need(type(m) is list and len(m)==6 and all(type(x) in (bool,int) for x in m),'mask shape/types')
 teacher=obj(case['teacher_optimal']);string_axis(teacher['values'],n)
 need(len(teacher['q'])==len(teacher['optimal_actions_bitset'])==n,'teacher axes')
 for row,bits in zip(teacher['q'],teacher['optimal_actions_bitset']):
  need(type(row) is list and len(row)==6 and type(bits) is int,'teacher row structure')
  for x in row:
   if x is not None:exact_string(x)
 witness=obj(case['teacher_witness'])
 need(type(witness['passed']) is bool and type(witness['states']) is int and type(witness['new_maxDP']) is int,'saved witness keys/types')
 for field,width in (('hidden',48),('forward50',50),('out0',4),('target',4)):
  need(len(raw(case[field]))==n*width*8,'raw F64 byte shape '+field)
 saved=obj(case['evaluation_summary']);base_saved=obj(case['baseline_summary'])
 for s in (saved,base_saved):
  need(type(s['case_id']) is str and s['case_id']==case['case_id'] and type(s['states']) is int and s['states']==n,'saved summary case metadata')
 need(saved['output_name']==case['output_name'],'current summary output identity')
 baseline_keys={};candidate_keys={}
 for base in ('e6','r3'):
  paths=case['baselines'][base];need(len(raw(paths['actions'],False))==n,'baseline action bytes')
  for law in LAWS:
   for sem in ('legacy','canonical'):string_axis(obj(paths['laws'][law][sem])['values_exact'],n)
   pmf=obj(paths['laws'][law]['pmf']);string_axis(pmf['occupancy_exact'],n)
   scalar(pmf['mean']);scalar(pmf['cvar95'])
   scalar(base_saved['laws'][law][base]['calls'])
   baseline_keys[base+'/'+law]=sorted(pmf.keys())
 for arm in ARMS:
  paths=case['candidates'][arm];need(len(raw(paths['actions'],False))==n,'candidate action bytes')
  need(len(raw(paths['tail']))==n*8*8,'TAIL8 byte shape')
  regret=obj(paths['regret'])
  for field in ('total','terminal','continuation'):scalar(regret['summary'][field])
  for law in LAWS:
   pmf=obj(paths['laws'][law]['pmf']);string_axis(pmf['occupancy_exact'],n)
   need(type(pmf['firsthit_exact']) is dict,'saved firsthit map type')
   for k,v in pmf['firsthit_exact'].items():
    need(type(k) is str and k.isdecimal() and len(k)<=4 and 0<=int(k)<n,'saved state-key shape')
    exact_string(v)
   candidate_keys[arm+'/'+law]=sorted(pmf.keys())
   for sem in ('legacy','canonical'):string_axis(obj(paths['laws'][law][sem])['values_exact'],n)
   row=saved['laws'][law][arm]
   for field in ('cvar95','calls','continuation','task_fees'):scalar(row[field])
   for field in ('cvar95_difference','call_delta','task_fee_delta'):
    for base in ('e6','r3'):scalar(row[field][base])
 top=manifest['top']
 original=obj(top['original_protocol']);seal=obj(top['action_seal']);weights=obj(top['parameter_seal'])
 need(type(original['fit_binding']['parameters_seal']) is dict and type(seal['parameters_seal']) is dict,'seal object types')
 need(type(seal['source_protocol_sha256']) is str and type(seal['original_fit_protocol_sha256']) is str and type(weights['source_protocol_sha256']) is str,'seal digest types')
 need(type(obj(top['application_result'])['completed']) is bool,'application result type')
 evaluation=obj(top['evaluation_result']);need(type(evaluation['completed']) is bool,'evaluation result type')
 for law in LAWS:
  a=evaluation['aggregate']['all']['arms']['direct_joint196']['laws'][law]
  scalar(a['legacy']['e6']['mean_root_gain']);scalar(a['cost']['mean_call_delta']['e6'])
 forbidden=('diagnose','bounded_arithmetic','state_diagnostics','causal_diagnostics','numpy','value_core','exact_graph')
 need(not any(x in sys.modules for x in forbidden),'no science module import')
 result=dict(passed=True,scope='first original saved world key/shape/type only',
  source_protocol=pin(praw),input_manifest=pin(mraw),case={k:case[k] for k in ('output_name','case_id','states')},
  unique_read_assets=len(read_pins),read_assets=read_pins,baseline_PMF_keys=baseline_keys,candidate_PMF_keys=candidate_keys,
  baseline_calls_source=case['baseline_summary'],candidate_calls_source=case['evaluation_summary'],
  no_fraction_conversion=True,no_F64_unpack=True,no_scientific_arithmetic=True,
  counters=dict(Actor=0,head_or_hidden=0,SSE=0,teacher_checks=0,firsthit_identities=0,DP=0,PMF=0,fit=0),
  CPU_seconds_before_output=time.process_time()-cpu,wall_seconds_before_output=time.monotonic()-start)
 b=jb(result);need(len(b)<=128*1024,'qualification output cap')
 with (qroot/'RESULT.json').open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
 fd=os.open(qroot,os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
 need((qroot/'RESULT.json').read_bytes()==b,'full result readback')
 print(json.dumps(dict(passed=True,result=pin(b),unique_read_assets=len(read_pins),scientific_arithmetic=0,
  CPU_seconds_after_fsync_and_readback=time.process_time()-cpu,wall_seconds_after_fsync_and_readback=time.monotonic()-start,
  maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)),flush=True);signal.alarm(0)
if __name__=='__main__':main()
