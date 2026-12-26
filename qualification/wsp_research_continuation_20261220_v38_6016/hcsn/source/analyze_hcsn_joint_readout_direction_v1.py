"""One fixed LP direction and one stored eight-word readout endpoint."""
from fractions import Fraction as F
from pathlib import Path
import copy,hashlib,json,math,os,resource,signal,struct,sys,time,warnings
ROOT=Path('/tmp/wsp601614-hcsn-joint-direction-20261220-v1');OLD=Path('/tmp/wsp601614-hcsn-source-trace-review-20261220-v1');KEY='wsp601614-hcsn-joint-direction-20261220-v1'
def sha(b):return hashlib.sha256(b).hexdigest()
def need(c,s):
 if not c:raise ValueError(s)
def rat(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator),'approximation':float(x)}
def prior(d):return F(int(d['numerator']),int(d['denominator']))
def f64(w):
 v=struct.unpack('<d',struct.pack('<Q',w))[0];need(math.isfinite(v),'finite original word');return v
def write(path,v):
 b=(json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
 with path.open('xb')as f:f.write(b)
 return {'bytes':len(b),'sha256':sha(b)}
def main():
 for k,v in ((resource.RLIMIT_CPU,(20,21)),(resource.RLIMIT_AS,(1<<30,1<<30)),(resource.RLIMIT_FSIZE,(4<<20,4<<20)),(resource.RLIMIT_NOFILE,(64,64)),(resource.RLIMIT_CORE,(0,0))):resource.setrlimit(k,v)
 signal.alarm(25);os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 for n in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[n]='1'
 need(sys.flags.isolated and len(sys.argv)==1,'isolated exact request');pb=(ROOT/'PROTOCOL_FROZEN.json').read_bytes();p=json.loads(pb);need(p['key']==KEY and sha(Path(__file__).read_bytes())==p['worker_sha256'],'frozen source')
 out=ROOT/'actual';out.mkdir(exist_ok=False);write(out/'CLAIM.json',{'key':KEY,'protocol_sha256':sha(pb),'automatic_retry':False});t0,c0=time.monotonic(),time.process_time();raw={}
 for i in p['inputs']:
  b=(OLD/i['path']).read_bytes();need(len(b)==i['bytes']and sha(b)==i['sha256'],'complete original pin');raw[i['role']]=b
 c,rows,old,artifact=(json.loads(raw[k])for k in ['contract','rows','previous','artifact']);need(old['completed']and len(rows)==48,'original48');need(artifact['flow']==c['base']['flow'],'same flow')
 head=c['base']['readout'];need(head['weight']['shape']==[1,7]and head['bias']['shape']==[1],'same8 mask');words=head['weight']['bits']+head['bias']['bits'];w=[F(f64(v))for v in words];X=[[F(f64(v))for v in row[:7]]+[F(1)]for row in rows]
 need([v['row']for v in old['shadow']['all_rows']]==list(range(48)),'same row order');r=[prior(v['exact_base_error'])for v in old['shadow']['all_rows']];signs=[-1 if e<0 else 1 for e in r];B=[[s*x for x in row]for s,row in zip(signs,X)]
 import numpy as np
 import scipy
 from scipy.optimize import linprog
 need(np.__version__==p['numpy_version']and scipy.__version__==p['scipy_version'],'solver versions')
 with warnings.catch_warnings(record=True)as caught:
  warnings.simplefilter('always');lp=linprog(np.array([0.]*8+[-1.]),A_ub=np.array([[float(x)for x in row]+[1.]for row in B]),b_ub=np.zeros(48),bounds=[(-1,1)]*8+[(0,None)],method='highs',options={'threads':1,'time_limit':10.0})
 result={'key':KEY,'completed':True,'protocol_sha256':sha(pb),'all_rows_previously_exposed':True,'new_holdout':False,'optimizer_library_calls':1,'LP':'maximize t; signed_X @ direction + t <= 0; direction in [-1,1]^8; t>=0','lp_status':int(lp.status),'lp_success':bool(lp.success),'lp_message':str(lp.message),'lp_iterations':int(lp.nit),'solver_warnings':[str(x.message)for x in caught],'exact_strict_direction_verified':False,'stored_checkpoint_created':False,'stored_pointwise_real_loss_pass':False,'stored_sequential_F64_loss_pass':False,'new_body_steps':0,'backward_calls':0,'new_labels':0,'sequential_F64_head_replays':0}
 if lp.x is not None:
  xs=[float(v)for v in lp.x];need(len(xs)==9 and all(math.isfinite(v)for v in xs),'finite9 endpoint');result['LP_endpoint_F64_hex']=[struct.pack('<d',v).hex()for v in xs]
 if lp.success:
  d=[F(v)for v in xs[:8]];dx=[sum((a*b for a,b in zip(x,d)),F(0))for x in X];strict=all(e*v<0 for e,v in zip(r,dx));result.update({'direction_exact':[rat(v)for v in d],'direction_prediction_changes_exact':[rat(v)for v in dx],'exact_strict_direction_verified':strict,'minimum_exact_signed_descent':rat(min(-s*v for s,v in zip(signs,dx)))})
  if strict:
   alpha=min([F(1)]+[-e/v for e,v in zip(r,dx)]);need(alpha>0,'strict analytic step');proposed=[float(a+alpha*b)for a,b in zip(w,d)];need(all(math.isfinite(v)for v in proposed),'finite stored endpoint')
   newwords=[struct.unpack('<Q',struct.pack('<d',v))[0]for v in proposed];stored=[F(v)-a for v,a in zip(proposed,w)];realchanges=[];actualchanges=[];details=[]
   for i,(x,e,row)in enumerate(zip(X,r,rows)):
    delta=sum((a*b for a,b in zip(x,stored)),F(0));change=2*e*delta+delta*delta;realchanges.append(change);pred=proposed[7]
    for j in range(7):pred+=proposed[j]*f64(row[j])
    target=F(f64(row[7]));base_saved=F(f64(row[8]));actual=(F(pred)-target)**2-(base_saved-target)**2;actualchanges.append(actual);details.append({'row':i,'real_squared_error_change':rat(change),'sequential_F64_prediction':pred,'sequential_F64_squared_error_change':rat(actual)})
   model=copy.deepcopy(artifact);model['readout']=copy.deepcopy(head);model['readout']['weight']['bits']=newwords[:7];model['readout']['bias']['bits']=newwords[7:];need(model['flow']==artifact['flow'],'unchanged flow');cp=write(out/'HCSN_SHADOW_READOUT_CANDIDATE.json',model)
   result.update({'alpha_exact':rat(alpha),'stored_endpoint_word_hex':[f'{v:016x}'for v in newwords],'changed_word_count':sum(a!=b for a,b in zip(words,newwords)),'stored_checkpoint_created':True,'candidate':cp,'stored_pointwise_real_loss_pass':all(v<=0 for v in realchanges),'stored_real_improved_rows':sum(v<0 for v in realchanges),'stored_real_worsened_rows':sum(v>0 for v in realchanges),'stored_real_MSE_change':rat(sum(realchanges,F(0))/48),'stored_real_MSE':rat(prior(old['shadow']['exact_real_base_MSE'])+sum(realchanges,F(0))/48),'stored_sequential_F64_loss_pass':all(v<=0 for v in actualchanges),'stored_sequential_F64_improved_rows':sum(v<0 for v in actualchanges),'stored_sequential_F64_worsened_rows':sum(v>0 for v in actualchanges),'stored_sequential_F64_MSE_change':rat(sum(actualchanges,F(0))/48),'sequential_F64_head_replays':48,'all48_rows':details,'full_flow_unchanged':True})
 for i in p['inputs']:need((OLD/i['path']).read_bytes()==raw[i['role']],'originals unchanged')
 result.update({'all_input_bytes_unchanged':True,'analysis_CPU_seconds':time.process_time()-c0,'analysis_wall_seconds':time.monotonic()-t0,'process_CPU_seconds':time.process_time(),'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'adoption_or_NDU_or_population_improvement_claimed':False})
 pin=write(out/'RESULT.json',result);print(json.dumps({'key':KEY,'result':pin,'lp_status':result['lp_status'],'exact_strict_direction':result['exact_strict_direction_verified'],'candidate_created':result['stored_checkpoint_created'],'stored_pointwise_pass':result['stored_pointwise_real_loss_pass'],'stored_F64_pass':result['stored_sequential_F64_loss_pass'],'CPU_seconds':result['analysis_CPU_seconds'],'wall_seconds':result['analysis_wall_seconds']}))
if __name__=='__main__':main()
