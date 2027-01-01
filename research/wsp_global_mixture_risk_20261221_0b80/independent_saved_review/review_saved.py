"""Independent saved-interval arithmetic review; never import target code or PMFs."""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import gzip,hashlib,itertools,json,os,resource,sys,time
ROOT=Path(__file__).resolve().parent
INPUT=ROOT.parent/'fixed_c_global_mixture_audit_v1'
def jb(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def unwrap(x):
 if x.get('status')=='fulfilled':x=x['value']
 return x.get('structuredContent') or json.loads(x['content'][0]['text'])
def main():
 cpu=time.process_time();wall=time.monotonic()
 resource.setrlimit(resource.RLIMIT_CPU,(10,11));resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});sys.set_int_max_str_digits(20000)
 protocol=json.loads((ROOT/'PROTOCOL.json').read_bytes());raws={}
 with (ROOT/'ONCE.lock').open('xb') as f:f.write(b'saved interval review only\n')
 for name,ident in protocol['inputs'].items():
  b=(INPUT/name).read_bytes();assert pin(b)==ident;raws[name]=b
 def obj(n):
  b=raws[n];return json.loads(gzip.decompress(b) if n.endswith('.gz') else b)
 event=obj('PROTOCOL_FROZEN.json');start=obj('downloaded_output/START.json');end=obj('downloaded_output/END.json')
 assert start['protocol']==pin(raws['PROTOCOL_FROZEN.json'])
 for n,ident in event['sources'].items():assert pin(raws[n])==ident==start['sources'][n]
 status=unwrap(obj('H_SCIENCE_STATUS_RAW.json'));launch=unwrap(obj('H_SCIENCE_START_RAW.json'));logs=unwrap(obj('H_SCIENCE_LOG_RAW.json'));req=obj('H_EXECUTION_REQUEST.json')
 assert status['job_id']==launch['job']['id']==logs['job_id']=='1a29c6b1d1d-d253-8456'
 assert launch['job']['idempotency_key']==req['idempotency_key']
 assert status['state']=='succeeded' and status['exit_code']==0 and status['output_complete'] and status['output_durable']
 for stream in ('stdout','stderr'):
  got=bytes.fromhex(logs[stream]['bytes_hex']);assert logs[stream]['eof'] and logs[stream]['offset']==0 and len(got)==logs[stream]['size']==logs[stream]['next_offset']==status['log_bytes'][stream]['stored']==status['log_bytes'][stream]['seen']
  assert not status['log_truncated'][stream] and status['log_synced'][stream]
 assert logs['stderr']['size']==0
 for key,name in [('bounds','POOLED_BOUNDS.json'),('comparisons','COMPARISONS.json'),('synthetic_qualification','SYNTHETIC_QUALIFICATION.json'),('input_bindings','INPUT_BINDINGS.json.gz')]:
  b=raws['downloaded_output/'+name];assert pin(b)==end[key]['stored']
  assert pin(gzip.decompress(b) if name.endswith('.gz') else b)==end[key]['raw']
 files=[n for n in raws if n.startswith('downloaded_output/')]
 assert len(files)==6 and sum(len(raws[n]) for n in files)==406010
 bindings=obj('downloaded_output/INPUT_BINDINGS.json.gz');cases=bindings['cases'];assert len(cases)==305
 assert [x['index'] for x in cases]==list(range(305)) and len({x['case_id'] for x in cases})==305
 assert Counter(x['split'] for x in cases)==dict(old=1,train=16,validation=16,iid=136,ood=136)
 assert Counter(x['group'] for x in cases)==dict(development177=177,previous_validation64=64,new_confirmation64=64)
 bounds=obj('downloaded_output/POOLED_BOUNDS.json');comp=obj('downloaded_output/COMPARISONS.json');q=1<<128
 assert bounds['scale']==str(q) and bounds['tail_mass']=='1/20'
 bs={(x['selection'],x['law'],x['model']):x for x in bounds['records']}
 assert len(bs)==24 and set(bs)==set(itertools.product(('all','iid','ood'),('learned','independent'),('candidate','e6','r3','C')))
 for sel in ('all','iid','ood'):
  axes={x['world_axis_sha256'] for k,x in bs.items() if k[0]==sel};assert len(axes)==1
 for (sel,law,model),x in bs.items():
  assert x['worlds']==(305 if sel=='all' else 136) and int(x['scale'])==q
  assert int(x['retained_mass_integer'])+int(x['residual_mass_integer'])==q
  ml,mh=map(F,x['reward_mean_interval']);rl,rh=map(F,x['cvar95_interval'])
  assert ml<=mh and rl<=rh and mh-ml==F(x['reward_mean_width'])<=F(x['mean_width_bound'])
  assert rh-rl==F(x['cvar95_width'])<=F(x['cvar95_width_bound'])
  assert x['lower_loss_measure']['total_mass_integer']==x['upper_loss_measure']['total_mass_integer']==q
  assert ml==-F(x['upper_loss_measure']['mean']) and mh==-F(x['lower_loss_measure']['mean'])
  assert rl==F(x['lower_loss_measure']['cvar95']) and rh==F(x['upper_loss_measure']['cvar95'])
 comparisons=comp['records'];assert len(comparisons)==18
 axis={(x['selection'],x['law'],x['baseline']) for x in comparisons}
 assert axis==set(itertools.product(('all','iid','ood'),('learned','independent'),('e6','r3','C')))
 signs=[]
 for row in comparisons:
  c=bs[row['selection'],row['law'],'candidate'];b=bs[row['selection'],row['law'],row['baseline']]
  cm=list(map(F,c['reward_mean_interval']));bm=list(map(F,b['reward_mean_interval']));cr=list(map(F,c['cvar95_interval']));br=list(map(F,b['cvar95_interval']))
  dm=[cm[0]-bm[1],cm[1]-bm[0]];dr=[cr[0]-br[1],cr[1]-br[0]]
  assert dm==list(map(F,row['mean_delta_interval'])) and dr==list(map(F,row['cvar95_delta_interval']))
  assert row['candidate_world_axis_sha256']==c['world_axis_sha256']==b['world_axis_sha256']
  ms='proved_nonregression' if dm[0]>=0 else 'proved_regression' if dm[1]<0 else 'unresolved'
  rs='proved_nonregression' if dr[1]<=0 else 'proved_regression' if dr[0]>0 else 'unresolved'
  assert (ms,rs)==(row['mean_status'],row['risk_status'])
  assert row['joint_nonregression_proved']==(ms==rs=='proved_nonregression')
  assert [x['kappa'] for x in row['fixed_risk_utility_grid']]==['0','1/4','1','4']
  for item in row['fixed_risk_utility_grid']:
   k=F(item['kappa']);ui=[dm[0]-k*dr[1],dm[1]-k*dr[0]]
   assert ui==list(map(F,item['gain_interval']))
   us='proved_positive' if ui[0]>0 else 'proved_negative' if ui[1]<0 else 'unresolved'
   assert item['status']==us
  if row['baseline'] in ('e6','r3'):assert dm[0]>0 and dr[1]<0
  else:assert dm[1]<0 and dr[1]<0
  signs.append(dict(selection=row['selection'],law=row['law'],baseline=row['baseline'],mean_positive=dm[0]>0,mean_negative=dm[1]<0,risk_strictly_lower=dr[1]<0))
 qualification=obj('downloaded_output/SYNTHETIC_QUALIFICATION.json')
 assert qualification['complete'] and qualification['envelope_checks']==len(qualification['records'])==64
 assert all(x['passed'] for x in qualification['records']) and len(qualification['negative_checks'])==6 and all(x['rejected'] for x in qualification['negative_checks'])
 assert end['complete'] and end['joint_global_nonregression_proved']==12
 result=dict(complete=True,scope='saved metadata and Fraction interval arithmetic only; no target imports or PMF reads',
  source_inputs=protocol['inputs'],original_H_job=status['job_id'],H_durable_exit0_complete_logs=True,
  full_output_files=6,output_bytes=406010,world_axis=305,mixture_interval_records=24,comparison_records=18,
  all_interval_subtractions=True,utility_grid_checks=72,saved_qualification_passes=64,saved_negative_rejections=6,
  strict_mean_up_and_risk_down_vs_E6_R3=12,strict_mean_down_and_risk_down_vs_C=6,signs=signs,
  per_world_failure_repair_claimed=False,registered_NDU_claimed=False,new_PMF=0,new_tail_integration=0,new_Actor=0,new_DP=0,
  CPU_before_save=time.process_time()-cpu,wall_before_save=time.monotonic()-wall)
 raw=jb(result);assert len(raw)<=65536
 with (ROOT/'RESULT.json').open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
 print(json.dumps(dict(complete=True,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),CPU_after_save=time.process_time()-cpu,wall_after_save=time.monotonic()-wall)),flush=True)
if __name__=='__main__':main()
