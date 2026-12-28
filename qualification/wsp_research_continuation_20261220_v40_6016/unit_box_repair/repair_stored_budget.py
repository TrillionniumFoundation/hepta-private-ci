"""One deterministic inward-ULP repair of the saved HCSN readout candidate."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,math,os,resource,signal,struct,sys,time,copy
ROOT=Path('/tmp/wsp601614-hcsn-unit-box-repair-20261220-v1')
def sha(b):return hashlib.sha256(b).hexdigest()
def need(x,s):
 if not x:raise ValueError(s)
def rat(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator),'approximation':float(x)}
def prior(x):return F(int(x['numerator']),int(x['denominator']))
def f64(w):
 v=struct.unpack('<d',struct.pack('<Q',w))[0];need(math.isfinite(v),'finite original word');return v
def word(v):return struct.unpack('<Q',struct.pack('<d',v))[0]
def save(p,v):
 b=(json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
 with p.open('xb') as f:f.write(b)
 return {'bytes':len(b),'sha256':sha(b)}
def main():
 resource.setrlimit(resource.RLIMIT_CPU,(8,9));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20));resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20));resource.setrlimit(resource.RLIMIT_CORE,(0,0));signal.alarm(10)
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 need(sys.flags.isolated and len(sys.argv)==1,'fixed isolated request')
 pb=(ROOT/'PROTOCOL_FROZEN.json').read_bytes();p=json.loads(pb)
 need(p['key']==ROOT.name and p['worker_sha256']==sha(Path(__file__).read_bytes()),'frozen source')
 out=ROOT/'actual';out.mkdir(exist_ok=False);save(out/'CLAIM.json',{'key':ROOT.name,'protocol_sha256':sha(pb),'automatic_retry':False})
 c0,t0=time.process_time(),time.monotonic();raw={}
 for i in p['inputs']:
  b=Path(i['path']).read_bytes();need(len(b)==i['bytes'] and sha(b)==i['sha256'],'complete input');raw[i['role']]=b
 contract,rows,old,previous,bound=(json.loads(raw[k]) for k in ['contract','rows','analysis','candidate','bound'])
 h=contract['base']['readout'];basewords=h['weight']['bits']+h['bias']['bits'];base=[F(f64(v)) for v in basewords]
 ph=previous['readout'];beforewords=ph['weight']['bits']+ph['bias']['bits'];values=[f64(v) for v in beforewords]
 need(len(base)==len(values)==8 and len(rows)==48,'same8by48')
 need(previous['flow']==contract['base']['flow'],'same analytic body')
 before=max(abs(F(v)-b) for v,b in zip(values,base));need(before==prior(bound['previous_stored_endpoint_actual_Linf_radius']),'discovered actual radius')
 changes=[]
 for j in range(8):
  if abs(F(values[j])-base[j])>1:
   original=values[j];values[j]=math.nextafter(original,f64(basewords[j]))
   need(abs(F(values[j])-base[j])<=1,'one inward ULP must satisfy exact original box')
   changes.append({'coordinate':j,'old_word_hex':format(word(original),'016x'),'new_word_hex':format(word(values[j]),'016x'),'one_nextafter_toward_original':True})
 newwords=[word(v) for v in values];delta=[F(v)-b for v,b in zip(values,base)];rho=max(abs(v) for v in delta);need(rho<=1,'all8exactunitbox')
 r=[prior(v['exact_base_error']) for v in old['shadow']['all_rows']]
 need([v['row'] for v in old['shadow']['all_rows']]==list(range(48)),'original baseline order')
 real=[];sequential=[];details=[]
 for i,row in enumerate(rows):
  X=[F(f64(v)) for v in row[:7]]+[F(1)]
  d=sum((x*v for x,v in zip(X,delta)),F(0));change=2*r[i]*d+d*d;real.append(change)
  y=values[7]
  for j in range(7):y+=values[j]*f64(row[j])
  need(math.isfinite(y),'finite sequential head')
  target,old_saved=F(f64(row[7])),F(f64(row[8]))
  diff=(F(y)-target)**2-(old_saved-target)**2;sequential.append(diff)
  details.append({'row':i,'exact_real_squared_error_change':rat(change),'sequential_F64_prediction':y,'sequential_F64_squared_error_change':rat(diff)})
 candidate=copy.deepcopy(previous);candidate['readout']['weight']['bits']=newwords[:7];candidate['readout']['bias']['bits']=newwords[7:]
 need(candidate['flow']==previous['flow'],'same complete flow')
 cp=save(out/'HCSN_UNIT_BOX_CANDIDATE.json',candidate)
 mse=sum(real,F(0))/48;gain=-mse;upper=prior(bound['all8_real_parameter_edits_Linf_radius1_MSE_gain_upper_bound'])
 passed=rho<=1 and all(v<=0 for v in real) and all(v<=0 for v in sequential)
 result={'schema':'hepta.hcsn.stored-unit-box-repair.v1','key':ROOT.name,'completed':True,'protocol_sha256':sha(pb),'candidate':cp,
  'previous_actual_radius':rat(before),'new_actual_radius':rat(rho),'exact_original_unit_box_pass':rho<=1,'modified_words_from_previous_candidate':changes,
  'changed_words_from_original_base':sum(a!=b for a,b in zip(basewords,newwords)),
  'original_48_real_no_worse_pass':all(v<=0 for v in real),'original_48_sequential_F64_no_worse_pass':all(v<=0 for v in sequential),
  'real_improved_rows':sum(v<0 for v in real),'sequential_F64_improved_rows':sum(v<0 for v in sequential),'exact_real_MSE_change':rat(mse),
  'sequential_F64_MSE_change':rat(sum(sequential,F(0))/48),'new_real_gain_below_saved_radius1_bound':gain<=upper,
  'shadow_readout_unit_box_and_pointwise_gates_pass':passed,'full_flow_unchanged':True,'all48_rows':details,
  'counts':{'new_nextafter_calls':len(changes),'new_model_checkpoints':1,'new_exact_feature_dot_products':48,'new_exact_dot_terms':384,'new_sequential_F64_head_evaluations':48,'new_body_or_LP_or_backward_or_labels':0},
  'old_candidate_and_its_tiny_budget_failure_preserved':True,'all_rows_previously_exposed':True,'independent_OOS_or_global_NDU_or_production_qualified':False}
 for i in p['inputs']:need(Path(i['path']).read_bytes()==raw[i['role']],'originals unchanged')
 result.update(analysis_CPU_seconds=time.process_time()-c0,analysis_wall_seconds=time.monotonic()-t0,process_CPU_seconds=time.process_time())
 pin=save(out/'RESULT.json',result)
 print(json.dumps({'result':pin,'candidate':cp,'changed_words':len(changes),'passed':passed,'actual_radius':rat(rho),'real_gain':float(gain),'analysis_CPU_seconds':result['analysis_CPU_seconds']}))
if __name__=='__main__':main()
