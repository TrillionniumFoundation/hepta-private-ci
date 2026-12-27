"""One LP proposes dual weights; an exact residual gives a valid global gain bound."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,math,os,resource,signal,struct,sys,time,warnings
ROOT=Path('/tmp/wsp601614-hcsn-protected-gain-bound-20261220-v1')
KEY=ROOT.name
def sha(b):return hashlib.sha256(b).hexdigest()
def need(v,s):
 if not v:raise ValueError(s)
def rat(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator),'approximation':float(x)}
def prior(x):return F(int(x['numerator']),int(x['denominator']))
def word(w):
 v=struct.unpack('<d',struct.pack('<Q',w))[0];need(math.isfinite(v),'finite original word');return F(v)
def save(p,v):
 b=(json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
 with p.open('xb') as f:f.write(b)
 return {'bytes':len(b),'sha256':sha(b)}
def main():
 for k,v in [(resource.RLIMIT_CPU,(20,21)),(resource.RLIMIT_AS,(1<<30,1<<30)),(resource.RLIMIT_FSIZE,(4<<20,4<<20)),(resource.RLIMIT_CORE,(0,0))]:resource.setrlimit(k,v)
 signal.alarm(30);os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});os.nice(15)
 for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[k]='1'
 need(sys.flags.isolated and len(sys.argv)==1,'one fixed isolated invocation')
 pb=(ROOT/'PROTOCOL_FROZEN.json').read_bytes();p=json.loads(pb)
 need(p['key']==KEY and p['worker_sha256']==sha(Path(__file__).read_bytes()),'frozen identity')
 out=ROOT/'actual';out.mkdir(exist_ok=False);save(out/'CLAIM.json',{'key':KEY,'protocol_sha256':sha(pb),'automatic_retry':False})
 c0,t0=time.process_time(),time.monotonic();raw={}
 for i in p['inputs']:
  b=Path(i['path']).read_bytes();need(len(b)==i['bytes'] and sha(b)==i['sha256'],'full original input');raw[i['role']]=b
 rows,old,contract,joint=(json.loads(raw[k]) for k in ['rows','analysis','contract','joint'])
 need(len(rows)==48 and all(len(x)==10 for x in rows),'same48x10')
 need([x['row'] for x in old['shadow']['all_rows']]==list(range(48)),'original baseline order')
 X=[[word(v) for v in row[:7]]+[F(1)] for row in rows]
 r=[prior(x['exact_base_error']) for x in old['shadow']['all_rows']]
 need(all(x!=0 for x in r),'strict residual signs')
 A=[[(1 if r_i>0 else -1)*x for x in row] for r_i,row in zip(r,X)]
 c=[-sum((r[i]*X[i][j] for i in range(48)),F(0))/24 for j in range(8)]
 import numpy as np,scipy
 from scipy.optimize import linprog
 from threadpoolctl import threadpool_info
 save(out/'BEFORE_UNIQUE_LP.json',{'LP_calls_about_to_enter':1,'method':'highs-ds','variables':8,'inequalities':48,'box':[-1,1],'options':p['LP_options']})
 with warnings.catch_warnings(record=True) as caught:
  warnings.simplefilter('always')
  lp=linprog([-float(v) for v in c],A_ub=[[float(v) for v in row] for row in A],b_ub=[0.0]*48,bounds=[(-1.0,1.0)]*8,method='highs-ds',options=p['LP_options'])
 # Any nonnegative multipliers suffice. No optimality claim depends on the LP.
 ms=list(lp.ineqlin.marginals) if lp.success and lp.ineqlin.marginals is not None else [0.0]*48
 need(len(ms)==48 and all(math.isfinite(float(v)) for v in ms),'finite48dualproposal')
 lam=[max(F(0),-F(float(v))) for v in ms]
 residual=[c[j]-sum((lam[i]*A[i][j] for i in range(48)),F(0)) for j in range(8)]
 B=sum((abs(v) for v in residual),F(0))
 need(B>=0 and all(v>=0 for v in lam),'exact nonnegative dual and box residual')
 w=contract['base']['readout'];need(w['weight']['shape']==[1,7] and w['bias']['shape']==[1],'same8readout')
 base=[word(v) for v in w['weight']['bits']+w['bias']['bits']]
 stored=[word(int(v,16)) for v in joint['stored_endpoint_word_hex']]
 need(len(stored)==8 and joint['stored_pointwise_real_loss_pass'] and joint['full_flow_unchanged'],'previous unique stored point')
 rho=max(abs(a-b) for a,b in zip(base,stored));saved_gain=-prior(joint['stored_real_MSE_change'])
 baseline=prior(old['shadow']['exact_real_base_MSE'])
 result={'schema':'hepta.hcsn.protected-readout-global-gain-bound.v1','key':KEY,'completed':True,'protocol_sha256':sha(pb),
  'LP_status':int(lp.status),'LP_success':bool(lp.success),'LP_message':str(lp.message),'LP_iterations':int(lp.nit),
  'LP_primal_vector_returned':None if lp.x is None else [float(v) for v in lp.x],
  'LP_objective_returned':None if lp.fun is None else float(lp.fun),'LP_warnings':[str(x.message) for x in caught],
  'nonnegative_exact_multipliers':[rat(v) for v in lam],
  'linear_gain_objective_c_exact':[rat(v) for v in c],
  'box_dual_residual_exact':[rat(v) for v in residual],
  'all8_real_parameter_edits_Linf_radius1_MSE_gain_upper_bound':rat(B),
  'general_radius_rho_upper_bound':'rho * B; same original coordinate metric',
  'baseline_exact_real_MSE':rat(baseline),'radius1_relative_gain_upper_bound':rat(B/baseline),
  'previous_stored_endpoint_actual_Linf_radius':rat(rho),
  'previous_stored_endpoint_saved_gain':rat(saved_gain),
  'previous_stored_endpoint_radius_adjusted_gain_upper_bound':rat(rho*B),
  'previous_stored_gain_below_exact_radius_adjusted_bound':saved_gain<=rho*B,
  'proof':'MSE(w)-MSE(w+d)=c^T d-||Xd||^2/48. All original pointwise no-worse constraints imply A d<=0. For any lambda>=0 and ||d||inf<=rho, c^T d=(c-A^T lambda)^T d+lambda^T A d <=rho*||c-A^T lambda||1. The rational bound is valid even if the LP is inaccurate or not optimal.',
  'domain':'all eight readout coordinates, fixed body and these48protected rows; exact real interpretation of original F64 words',
  'zero_multipliers_used_if_LP_failed':not bool(lp.success),
  'counts':{'LP_calls':1,'exact_objective_product_terms':384,'exact_dual_residual_product_terms':384,'original_feature_values_decoded':336,'stored_and_original_parameter_values_decoded':16,'new_head_body_forward':0,'new_model_checkpoints':0,'new_labels':0,'backward_calls':0},
  'all_rows_previously_exposed':True,'global_F64_or_HIA_or_OOS_or_NDU_bound_claimed':False,
  'numpy_version':np.__version__,'scipy_version':scipy.__version__,'threadpool_info':threadpool_info()}
 for i in p['inputs']:need(Path(i['path']).read_bytes()==raw[i['role']],'all inputs unchanged')
 result.update(analysis_CPU_seconds=time.process_time()-c0,analysis_wall_seconds=time.monotonic()-t0,process_CPU_seconds=time.process_time())
 receipt=save(out/'RESULT.json',result)
 print(json.dumps({'result':receipt,'LP_success':bool(lp.success),'MSE_gain_upper_bound_radius1':float(B),'relative_gain_upper_bound_radius1':float(B/baseline),'saved_gain':float(saved_gain),'saved_gain_below_bound':saved_gain<=rho*B,'analysis_CPU_seconds':result['analysis_CPU_seconds']}))
if __name__=='__main__':main()
