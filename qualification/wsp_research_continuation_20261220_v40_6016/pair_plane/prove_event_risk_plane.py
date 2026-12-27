"""Exact tangent-cone classification for two saved HCSN readout columns."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,math,os,resource,signal,struct,sys,time
ROOT=Path('/tmp/wsp601614-hcsn-pair-plane-20261220-v1')
KEY=ROOT.name
def sha(b):return hashlib.sha256(b).hexdigest()
def need(v,s):
 if not v:raise ValueError(s)
def rat(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator),'approximation':float(x)}
def decode(w):
 f=struct.unpack('<d',struct.pack('<Q',w))[0]
 need(math.isfinite(f),'finite original word');return F(f)
def save(p,v):
 b=(json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
 with p.open('xb') as f:f.write(b)
 return {'bytes':len(b),'sha256':sha(b)}
def main():
 resource.setrlimit(resource.RLIMIT_CPU,(8,9));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20));resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20));resource.setrlimit(resource.RLIMIT_CORE,(0,0));signal.alarm(10)
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 need(sys.flags.isolated and len(sys.argv)==1,'one fixed isolated invocation')
 rawp=(ROOT/'PROTOCOL_FROZEN.json').read_bytes();p=json.loads(rawp)
 need(p['key']==KEY and p['worker_sha256']==sha(Path(__file__).read_bytes()),'frozen identity')
 out=ROOT/'actual';out.mkdir(exist_ok=False)
 save(out/'CLAIM.json',{'key':KEY,'protocol_sha256':sha(rawp),'automatic_retry':False})
 c0,t0=time.process_time(),time.monotonic();raw={}
 for i in p['inputs']:
  b=Path(i['path']).read_bytes();need(len(b)==i['bytes'] and sha(b)==i['sha256'],'full original input');raw[i['role']]=b
 rows=json.loads(raw['rows']);saved=json.loads(raw['direction'])
 need(len(rows)==48 and all(len(x)==10 for x in rows),'48 original ten-word rows')
 changes=saved['direction_prediction_changes_exact']
 need(saved['exact_strict_direction_verified'] and len(changes)==48,'prior strict residual direction proof')
 signs=[-(1 if int(x['numerator'])>0 else -1) for x in changes]
 need(all(int(x['numerator'])!=0 for x in changes),'no zero prior response')
 values=[]
 for i,row in enumerate(rows):
  e,r=decode(row[0]),decode(row[3]);need(r>0,'all risk coordinates strictly positive')
  values.append((i,(e-r)/r,signs[i]))
 P=[x for x in values if x[2]>0];N=[x for x in values if x[2]<0]
 need(len(P)==22 and len(N)==26,'original mixed residual group counts')
 pmin,pmax=min(P,key=lambda x:x[1]),max(P,key=lambda x:x[1])
 nmin,nmax=min(N,key=lambda x:x[1]),max(N,key=lambda x:x[1])
 # t>0 requires -min_N(delta) <= c/t <= -max_P(delta).
 # t<0 requires -min_P(delta) <= c/t <= -max_N(delta).
 positive_blocked=pmax[1]>nmin[1];negative_blocked=pmin[1]<nmax[1]
 witnesses={k:{'row':v[0],'delta':rat(v[1]),'original_residual_sign':v[2]} for k,v in [('P_min',pmin),('P_max',pmax),('N_min',nmin),('N_max',nmax)]}
 unique_zero=positive_blocked and negative_blocked
 result={'schema':'hepta.hcsn.event-risk-plane-exact-domain.v1','key':KEY,'completed':True,'protocol_sha256':sha(rawp),
  'coordinates':'t=delta_w_event; c=delta_w_event+delta_w_risk',
  'row_response':'risk_i*(c+delta_i*t), delta_i=(event_i-risk_i)/risk_i',
  'all_risk_strictly_positive':True,'positive_original_residuals':len(P),'negative_original_residuals':len(N),
  'residual_signs_from_original_strict_direction_not_new_prediction':True,
  't_positive_necessary_interval_for_c_over_t':{'lower':rat(-nmin[1]),'upper':rat(-pmax[1]),'empty':positive_blocked},
  't_negative_necessary_interval_for_c_over_t':{'lower':rat(-pmin[1]),'upper':rat(-nmax[1]),'empty':negative_blocked},
  't_zero_necessary_c':0,'four_extremal_row_witnesses':witnesses,
  'positive_t_contradiction_gap':rat(pmax[1]-nmin[1]),'negative_t_contradiction_gap':rat(nmax[1]-pmin[1]),
  'complete_real_two_parameter_no_worse_domain_is_singleton_zero':unique_zero,
  'complete_real_two_parameter_domain_if_proved':[[0,0]] if unique_zero else None,
  'proof':'For nonzero residual r, (r+d)^2<=r^2 implies r*d<=0. Positive risk reduces this to c+delta*t<=0 on P and >=0 on N. Each sign of t gives the stated closed interval. If both intervals are empty, t=0; mixed signs then imply c=0. Conversely zero is feasible.',
  'all48_ratios':[{'row':i,'delta':rat(v),'original_residual_sign':s} for i,v,s in values],
  'counts':{'new_F64_to_exact_values':96,'new_exact_differences':48,'new_exact_ratios':48,'new_full_feature_dot_products':0,'new_forward_or_optimizer_or_candidates':0,'new_labels':0},
  'all48_rows_previously_exposed':True,'F64_global_impossibility_or_OOS_or_NDU_claimed':False,'eight_parameter_coordinated_edit_excluded':False}
 for i in p['inputs']:need(Path(i['path']).read_bytes()==raw[i['role']],'original inputs unchanged')
 result.update(analysis_CPU_seconds=time.process_time()-c0,analysis_wall_seconds=time.monotonic()-t0,process_CPU_seconds=time.process_time())
 receipt=save(out/'RESULT.json',result)
 print(json.dumps({'key':KEY,'result':receipt,'complete_real_two_parameter_no_worse_domain_is_singleton_zero':unique_zero,'witness_rows':{k:v['row'] for k,v in witnesses.items()},'analysis_CPU_seconds':result['analysis_CPU_seconds']}))
if __name__=='__main__':main()
