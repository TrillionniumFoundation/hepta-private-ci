"""One LP proposal and exact positive reweighting checks for fixed HCSN rows."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,math,os,resource,signal,struct,sys,time,warnings
ROOT=Path('/tmp/wsp601614-hcsn-joint-readout-20261220-v1')
OLD=Path('/tmp/wsp601614-hcsn-source-trace-review-20261220-v1')
KEY='wsp601614-hcsn-joint-readout-positive-weights-20261220-v1'
def sha(b):return hashlib.sha256(b).hexdigest()
def need(c,s):
 if not c:raise ValueError(s)
def rat(x):return {'numerator':str(x.numerator),'denominator':str(x.denominator),'approximation':float(x)}
def frac(d):return F(int(d['numerator']),int(d['denominator']))
def word(w):
 x=struct.unpack('<d',struct.pack('<Q',w))[0];need(math.isfinite(x),'finite stored feature');return F(x)
def write(path,obj):
 b=(json.dumps(obj,sort_keys=True,indent=2)+'\n').encode()
 with path.open('xb')as f:f.write(b)
 return {'bytes':len(b),'sha256':sha(b)}
def basis_columns(matrix):
 a=[row[:]for row in matrix];rank=0;pivots=[]
 for j in range(len(a[0])):
  candidates=[i for i in range(rank,len(a))if a[i][j]]
  if not candidates:continue
  p=max(candidates,key=lambda i:abs(a[i][j]));a[rank],a[p]=a[p],a[rank];t=a[rank][j];a[rank]=[v/t for v in a[rank]]
  for i in range(len(a)):
   if i!=rank and a[i][j]:
    t=a[i][j];a[i]=[v-t*u for v,u in zip(a[i],a[rank])]
  pivots.append(j);rank+=1
  if rank==len(a):break
 return pivots
def solve_columns(matrix,rhs):
 a=[row[:]+[v]for row,v in zip(matrix,rhs)];n=len(matrix[0])
 for j in range(n):
  candidates=[i for i in range(j,len(a))if a[i][j]];need(candidates,'full column rank')
  p=max(candidates,key=lambda i:abs(a[i][j]));a[j],a[p]=a[p],a[j];t=a[j][j];a[j]=[v/t for v in a[j]]
  for i in range(len(a)):
   if i!=j and a[i][j]:
    t=a[i][j];a[i]=[v-t*u for v,u in zip(a[i],a[j])]
 need(all(not any(row)for row in a[n:]),'dependent equations exactly consistent')
 return [a[j][-1]for j in range(n)]
def main():
 for k,v in ((resource.RLIMIT_CPU,(20,21)),(resource.RLIMIT_AS,(1<<30,1<<30)),(resource.RLIMIT_FSIZE,(4<<20,4<<20)),(resource.RLIMIT_NOFILE,(64,64)),(resource.RLIMIT_CORE,(0,0))):resource.setrlimit(k,v)
 signal.alarm(25);os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 for n in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[n]='1'
 need(sys.flags.isolated and len(sys.argv)==1,'isolated exact request')
 pb=(ROOT/'PROTOCOL_FROZEN.json').read_bytes();p=json.loads(pb);need(p['key']==KEY and sha(Path(__file__).read_bytes())==p['worker_sha256'],'frozen source')
 out=ROOT/'actual';out.mkdir(exist_ok=False);write(out/'CLAIM.json',{'key':KEY,'protocol_sha256':sha(pb),'pid':os.getpid(),'automatic_retry':False})
 start,cpu=time.monotonic(),time.process_time();raw={}
 for i in p['inputs']:
  b=(OLD/i['path']).read_bytes();need(len(b)==i['bytes']and sha(b)==i['sha256'],'original input');raw[i['role']]=b
 rows=json.loads(raw['rows']);old=json.loads(raw['previous']);need(old['completed']and len(rows)==48,'completed original48')
 errors=[frac(v['exact_base_error'])for v in old['shadow']['all_rows']];need([v['row']for v in old['shadow']['all_rows']]==list(range(48)),'same order')
 X=[[word(w)for w in row[:7]]+[F(1)]for row in rows];signs=[-1 if e<0 else 1 for e in errors]
 B=[[sign*x for x in row]for sign,row in zip(signs,X)];M=[[B[i][j]for i in range(48)]for j in range(8)]
 import numpy as np
 import scipy
 from scipy.optimize import linprog
 need(np.__version__==p['numpy_version']and scipy.__version__==p['scipy_version'],'solver versions')
 with warnings.catch_warnings(record=True)as caught:
  warnings.simplefilter('always');lp=linprog(np.ones(48),A_eq=np.array([[float(v)for v in row]for row in M]),b_eq=np.zeros(8),bounds=[(1,None)]*48,method='highs',options={'threads':1,'time_limit':10.0})
 result={'key':KEY,'protocol_sha256':sha(pb),'completed':True,'row_count':48,'all_rows_previously_exposed':True,'new_holdout':False,'optimizer_library_calls':1,'optimizer_problem':'min sum(lambda), B.T @ lambda = 0, lambda_i >= 1','new_weight_candidates':0,'new_body_steps':0,'backward_calls':0,'lp_status':int(lp.status),'lp_success':bool(lp.success),'lp_message':str(lp.message),'lp_iterations':int(lp.nit),'solver_warnings':[str(w.message)for w in caught],'exact_positive_weight_proof':False}
 if lp.x is not None:
  xs=[float(x)for x in lp.x];need(len(xs)==48 and all(math.isfinite(x)for x in xs),'finite48 proposal');result['original_solver_lambda_F64_hex']=[struct.pack('<d',x).hex()for x in xs]
 if lp.success:
  piv=basis_columns(M);fixed=[F(x)for x in xs];others=[j for j in range(48)if j not in piv]
  rhs=[-sum((row[j]*fixed[j]for j in others),F(0))for row in M];solved=solve_columns([[row[j]for j in piv]for row in M],rhs)
  for j,v in zip(piv,solved):fixed[j]=v
  residual=[sum((a*b for a,b in zip(row,fixed)),F(0))for row in M];positive=all(x>0 for x in fixed);zero=all(x==0 for x in residual)
  result.update({'basis_columns':piv,'exact_feature_rank':len(piv),'exact_lambda':[rat(v)for v in fixed],'exact_residuals':[rat(v)for v in residual],'minimum_exact_lambda':rat(min(fixed)),'all_lambda_strictly_positive':positive,'all_eight_residuals_exactly_zero':zero,'exact_positive_weight_proof':positive and zero,'all_pointwise_no_worse_joint_edits_preserve_all48_exact_predictions':positive and zero})
 for i in p['inputs']:need((OLD/i['path']).read_bytes()==raw[i['role']],'inputs unchanged')
 result.update({'all_input_bytes_unchanged':True,'analysis_CPU_seconds':time.process_time()-cpu,'analysis_wall_seconds':time.monotonic()-start,'process_CPU_seconds':time.process_time(),'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'scope':'Fixed exact real linear readout only; no sequential-F64, new-data or NDU claim.','numerical_infeasibility_alone_not_a_proof':True})
 pin=write(out/'RESULT.json',result);print(json.dumps({'key':KEY,'result':pin,'lp_status':result['lp_status'],'exact_positive_weight_proof':result['exact_positive_weight_proof'],'CPU_seconds':result['analysis_CPU_seconds'],'wall_seconds':result['analysis_wall_seconds']}))
if __name__=='__main__':main()
