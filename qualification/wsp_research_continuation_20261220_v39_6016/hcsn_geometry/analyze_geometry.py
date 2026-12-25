"""Exact conditioning lower bounds from saved HCSN words and an existing direction."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,math,os,resource,signal,struct,sys,time
ROOT=Path('/tmp/wsp601614-hcsn-geometry-20261220-v1')
KEY='wsp601614-hcsn-geometry-20261220-v1'
def sha(b):return hashlib.sha256(b).hexdigest()
def need(v,s):
 if not v:raise ValueError(s)
def rat(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator),'approximation':float(x)}
def exact(d):return F(int(d['numerator']),int(d['denominator']))
def word(w):
 v=struct.unpack('<d',struct.pack('<Q',w))[0];need(math.isfinite(v),'finite saved feature');return F(v)
def write(p,v):
 raw=(json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
 with p.open('xb') as f:f.write(raw)
 return {'bytes':len(raw),'sha256':sha(raw)}
def lower(numerator,denominator):
 need(numerator>0 and denominator>=0,'valid Rayleigh quotient')
 if denominator==0:return {'rank_deficiency_proved_by_this_direction':True,'condition_number_is_infinite':True}
 squared=numerator/denominator;k=math.isqrt(squared.numerator//squared.denominator)
 need(F(k*k)<=squared<F((k+1)*(k+1)),'integer square-root enclosure')
 return {'condition_squared_lower_bound_exact':rat(squared),'integer_condition_lower_bound':k,
         'integer_bound_checked_exactly':True,'rank_deficiency_proved_by_this_direction':False,
         'full_rank_assumed':False,'holds_with_infinite_condition_if_rank_deficient':True}
def main():
 for k,v in [(resource.RLIMIT_CPU,(8,9)),(resource.RLIMIT_AS,(256<<20,256<<20)),(resource.RLIMIT_FSIZE,(4<<20,4<<20)),(resource.RLIMIT_NOFILE,(64,64)),(resource.RLIMIT_CORE,(0,0))]:resource.setrlimit(k,v)
 signal.alarm(10);os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 need(sys.flags.isolated and len(sys.argv)==1,'fixed isolated entry')
 pb=(ROOT/'PROTOCOL_FROZEN.json').read_bytes();p=json.loads(pb)
 need(p['key']==KEY and p['worker_sha256']==sha(Path(__file__).read_bytes()),'frozen source')
 out=ROOT/'actual';out.mkdir(exist_ok=False);write(out/'CLAIM.json',{'key':KEY,'protocol_sha256':sha(pb),'automatic_retry':False})
 t0,c0=time.monotonic(),time.process_time();raw={}
 for i in p['inputs']:
  b=Path(i['path']).read_bytes();need(len(b)==i['bytes'] and sha(b)==i['sha256'],'whole original input');raw[i['role']]=b
 rows=json.loads(raw['rows']);direction=json.loads(raw['direction']);path=json.loads(raw['path'])
 need(len(rows)==48 and all(len(row)==10 for row in rows),'same48-by10 words')
 need(path['input_result_SHA256'][0]==sha(raw['direction']) and direction['exact_strict_direction_verified'],'same prior direction')
 d=[exact(v) for v in direction['direction_exact']];need(len(d)==8,'eight direction words')
 q=exact(path['quadratic_coefficient_q']);need(q>0,'nonzero saved Rayleigh denominator')
 dnorm=sum((v*v for v in d),F(0));joint=lower(dnorm,q)
 event=[word(row[0]) for row in rows];risk=[word(row[3]) for row in rows]
 gap=[a-b for a,b in zip(event,risk)];qpair=sum((v*v for v in gap),F(0))/48
 paired=lower(F(2),qpair)
 sx,sy=sum(event,F(0)),sum(risk,F(0));sxx=sum((v*v for v in event),F(0));syy=sum((v*v for v in risk),F(0));sxy=sum((a*b for a,b in zip(event,risk)),F(0))
 cov=48*sxy-sx*sy;vx=48*sxx-sx*sx;vy=48*syy-sy*sy
 correlation={'defined':vx>0 and vy>0,'covariance_sign':(cov>0)-(cov<0)}
 if correlation['defined']:correlation['Pearson_correlation_squared_exact']=rat(cov*cov/(vx*vy))
 result={'schema':'hepta.hcsn.saved-feature-conditioning.v1','key':KEY,'completed':True,
   'protocol_sha256':sha(pb),'matrix_shape':[48,8],'columns':['event','content_0','content_1','risk','margin','occupation','call','bias1'],
   'metric':'unscaled raw feature coordinates; Euclidean operator condition number',
   'proof':'sigma_max(X)^2 >= 48 from unit bias; sigma_min(X)^2 <= 48*q/||d||^2; kappa_2(X)^2 >= ||d||^2/q',
   'joint_direction_squared_norm':rat(dnorm),'saved_q':rat(q),'joint_direction_condition_bound':joint,
   'pure_event_minus_risk_q':rat(qpair),'pure_pair_condition_bound':paired,'event_risk_correlation':correlation,
   'max_abs_event_minus_risk':rat(max(abs(v) for v in gap)),
   'event_min':rat(min(event)),'event_max':rat(max(event)),'risk_min':rat(min(risk)),'risk_max':rat(max(risk)),
   'event_minus_risk_negative_rows':[i for i,v in enumerate(gap) if v<0],
   'event_minus_risk_zero_rows':[i for i,v in enumerate(gap) if v==0],
   'all48_event_risk_gaps':[{'row':i,'gap':rat(v)} for i,v in enumerate(gap)],
   'real_reparameterization':{'features':'u=risk; v=event-risk','weights':'a=w_event+w_risk; b=w_event','inverse_weights':'w_event=b; w_risk=a-b','original_pair_edit_L2_squared':'delta_a^2-2*delta_a*delta_b+2*delta_b^2','original_metric_not_relaxed':True,'new_float_feature_or_candidate_created':False},
   'counts':{'direction_square_summands':8,'new_event_risk_differences':48,'pair_square_summands':48,'correlation_square_or_cross_summands':144,'new_full_feature_dot_products':0,'new_head_or_body_forward':0,'optimizer_or_SVD_calls':0,'new_parameter_candidates':0,'new_labels':0},
   'all_rows_previously_exposed':True,'independent_OOS_or_NDU_qualified':False,
   'exact_singular_values_computed':False,'all_weight_spaces_or_other_scalings_covered':False}
 for i in p['inputs']:need(Path(i['path']).read_bytes()==raw[i['role']],'original inputs unchanged')
 result.update(analysis_CPU_seconds=time.process_time()-c0,analysis_wall_seconds=time.monotonic()-t0,process_CPU_seconds=time.process_time(),maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
 r=write(out/'RESULT.json',result);print(json.dumps({'key':KEY,'result':r,'joint_integer_condition_lower_bound':joint['integer_condition_lower_bound'],'pair_condition':paired,'CPU_seconds':result['analysis_CPU_seconds']}))
if __name__=='__main__':main()
