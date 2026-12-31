"""One structured candidate and one rigorous seven-observation validation.
Internal high-precision solves propose a point; only the exact final gate
can report success. No old inverse solver, truth file, or async trajectory.
"""
from fractions import Fraction as F
from pathlib import Path
from types import SimpleNamespace
import hashlib,importlib.util,itertools,json,os,resource,sys,time

HERE=Path(__file__).resolve().parent
BASE=Path('/tmp/pft-debb7f791085/prior/PFT_HCSN_Async_Prepared_Source_V1')
PROOF=Path('/tmp/pft-debb7f791085/analysis/q_binary_recheck/result/BINARY_Q_RESULT.json')
GRAPH=BASE/'fixture_root/tools/hcsn/feature_centered_inverse_20261230_r2/centered.py'
DESIGN=BASE/'fixture_root/tools/hcsn/feature_window_inverse_20261230_r2/DESIGN.json'
OUT=Path(sys.argv[1])
RHO=F(1,100000);QB=F(3,10);GRID_BITS=48;ROOT_TOL=F(1,10**10)
COUNTS={};PHASES={};phase='setup'
result={'schema':'hepta.hcsn.structured-inverse-candidate.v1','status':'started','goal_success':False,
 'target':'clean_d2','graph_q_setup_reused':True,'new_graph_q_evaluations':0,
 'new_strict_point_attempts':0,'new_strict_point_returns':0,'old_inverse_solver_calls':0,
 'old_async_runs':0,'truth_files_read':0,'automatic_retries':0,'candidates_generated':0,
 'counts':COUNTS,'phase_counts':PHASES,'trace':[],'errors':[]}
started,cpu=time.perf_counter(),time.process_time()

def need(ok,why):
 if not ok:raise ValueError(why)
def tick(name):
 COUNTS[name]=COUNTS.get(name,0)+1
 PHASES.setdefault(phase,{})[name]=PHASES.setdefault(phase,{}).get(name,0)+1
 need(COUNTS.get('scalar_cdf',0)<=15000,'scalar CDF cap')
 need(time.perf_counter()-started<90,'internal wall limit')
def ident(p):
 b=p.read_bytes();return{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def encode(v):
 if type(v)is F:return[str(v.numerator),str(v.denominator)]
 if isinstance(v,dict):return{k:encode(x)for k,x in v.items()}
 if isinstance(v,(tuple,list)):return[encode(x)for x in v]
 if hasattr(v,'_mpf_'):return mp.nstr(v,75)
 return v
def ri(v):return tuple(F(*map(int,p))for p in v['rational_endpoints'])
def residual(A,target,values):
 answer=[]
 for row in A:
  lo=hi=F(0)
  for a,y,(l,h)in zip(row,target,values):
   p,q=y-h,y-l
   lo+=a*(p if a>=0 else q);hi+=a*(q if a>=0 else p)
  answer.append((lo,hi))
 return answer,max(max(abs(l),abs(h))for l,h in answer)
def quantize(z):
 x=F(mp.nstr(z,75));k,r=divmod(x.numerator*(1<<GRID_BITS),x.denominator)
 if 2*r>x.denominator or (2*r==x.denominator and k%2):k+=1
 return F(k,1<<GRID_BITS)

try:
 freeze=json.loads((HERE/'SOURCE_FREEZE.json').read_text())
 paths={name:Path(name)for name in freeze['dependencies']}
 before={name:ident(p)for name,p in paths.items()}
 need(before==freeze['dependencies'],'frozen dependency mismatch')
 need(ident(Path(__file__))==freeze['script'],'structured script freeze')
 result['sources_before']=before
 import mpmath as mp
 need(mp.__version__=='1.3.0','fixed mpmath 1.3.0')
 mp.mp.dps=80
 spec=importlib.util.spec_from_file_location('structured_centered',GRAPH)
 C=importlib.util.module_from_spec(spec);spec.loader.exec_module(C)
 sys.path.insert(0,str(BASE))
 from observed_point import ObservedPoint
 proof=json.loads(PROOF.read_text());design=json.loads(DESIGN.read_text())
 need(proof['status']=='passed'and proof['source_unchanged']and proof['all_domain_checks']and
      proof['all_margin_lowers_positive'],'valid original binary whole-box proof')
 for relative,record in proof['sources_before'].items():
  need(ident(BASE/'fixture_root'/relative)==record,'q proof source graph binding')
 q_exact=F(*map(int,proof['q_exact_upper']))
 need(q_exact<QB,'exact q gate')
 records=json.loads((BASE/'TARGETS_ORIGINAL.json').read_text())['targets']
 selected=[row for row in records if row['name']=='clean_d2'];need(len(selected)==1,'one target')
 target_exact=tuple(F(x)for x in selected[0]['target'])
 target=[mp.mpf(x)for x in selected[0]['target']]
 A=[[F(x)for x in row]for row in design['preconditioner']]
 center_values=[ri(o['value'])for o in proof['center_observations']]
 center_intervals,center_bound=residual(A,target_exact,center_values)
 need(center_bound<=F(5,10**6),'same center target admission')
 result['center_admission']={'bound':center_bound,'intervals':center_intervals,
  'scope':'Reused exact center point intervals from independently timed q setup; no new center oracle call.'}
 centers=[mp.mpf(x)for x in design['center']];scales=[mp.mpf(x)for x in design['coordinate_scales']]
 m=mp.mpf(design['fixed_maturity']);coupon=mp.mpf(design['fixed_coupon'])
 tol=mp.mpf('1e-40');rho=mp.mpf('1e-5')
 def phi(x):
  tick('scalar_cdf');need(abs(x)<6,'same normal CDF domain')
  return mp.erfc(-x/mp.sqrt(2))/2
 def density(x):
  tick('normal_density');return mp.exp(-x*x/2)/mp.sqrt(2*mp.pi)
 def solve(K,y):
  tick('linear_3_by_3_solve');return mp.lu_solve(K,y)
 phase='initial_model'
 tick('scalar_closedhx_constructor')
 model=C.REF.ClosedHX(C.REF.physical_theta(centers,m,coupon),context=mp,cdf=phi)
 b0,a0,s0=model.b,model.a,model.s
 b_bounds=ri(proof['boundary'])
 betalo,betahi=[mp.log(mp.mpf(v.numerator)/v.denominator)for v in b_bounds]
 slo,shi=centers[2]-scales[2]*rho,centers[2]+scales[2]*rho
 rlo,rhi=(centers[0]-scales[0]*rho)/m,(centers[0]+scales[0]*rho)/m
 dlo,dhi=(centers[1]-scales[1]*rho)/m,(centers[1]+scales[1]*rho)/m
 # Conservative projection of a=(r-delta)/sigma^2-1/2; numerator positive here.
 alo=(rlo-dhi)/(shi*shi/m)-mp.mpf('.5')
 ahi=(rhi-dlo)/(slo*slo/m)-mp.mpf('.5')
 projection=((betalo,betahi),(alo,ahi),(slo,shi))
 def fblock(t,jac=True):
  tick('F_block_evaluation');beta,a,s=t;values=[];rows=[]
  for V in (80,90,100):
   x=mp.log(V)-beta;u=-x/s-a*s;v=-x/s+a*s;e=mp.exp(-2*a*x)
   tail=phi(v);values.append(phi(u)+e*tail)
   if jac:
    p=density(u);rows.append([2*p/s+2*a*e*tail,-2*x*e*tail,2*x*p/(s*s)])
  return mp.matrix(values),mp.matrix(rows)if jac else None
 phase='F_inverse';t=mp.matrix([mp.log(b0),a0,s0]);yf=mp.matrix([target[i]for i in(0,1,6)])
 for it in range(8):
  v,J=fblock(t);err=v-yf;norm=max(abs(x)for x in err)
  result['trace'].append({'phase':phase,'iteration':it,'residual':norm})
  if norm<=tol:break
  step=solve(J,err);accepted=False
  for power in range(16):
   proposal=t-step/(2**power)
   if not all(lo-mp.mpf('1e-60')<=x<=hi+mp.mpf('1e-60')for x,(lo,hi)in zip(proposal,projection)):continue
   fv,_=fblock(proposal,False)
   if max(abs(x)for x in(fv-yf))<norm:t=proposal;accepted=True;break
  need(accepted,'F candidate line search')
 else:raise ValueError('F iteration cap')
 beta,a,s=t;b=mp.exp(beta);sigma=s/mp.sqrt(m);s2=sigma*sigma
 phase='G_inverse';x80=mp.log(80)-beta
 def gblock(R):
  tick('G_scalar_evaluation');zeta=mp.sqrt(a*a+2*R/s2)
  plus=mp.exp((-a+zeta)*x80)*phi(-x80/s-zeta*s)
  minus=mp.exp((-a-zeta)*x80)*phi(-x80/s+zeta*s)
  return plus+minus,x80*(plus-minus)/(s2*zeta)
 Rlo=(centers[0]+centers[5]-(scales[0]+scales[5])*rho)/m
 Rhi=(centers[0]+centers[5]+(scales[0]+scales[5])*rho)/m
 need(0<target[4]<target[0],'G target between zero and F')
 gl,_=gblock(Rlo);gh,_=gblock(Rhi)
 need(gl>=target[4]>=gh,'G candidate bracket')
 R=(centers[0]+centers[5])/m
 for it in range(12):
  value,derivative=gblock(R);err=value-target[4]
  result['trace'].append({'phase':phase,'iteration':it,'residual':abs(err)})
  if abs(err)<=tol:break
  need(derivative<0,'negative G derivative')
  if err>0:Rlo=R
  else:Rhi=R
  proposal=R-err/derivative
  R=proposal if Rlo<proposal<Rhi else(Rlo+Rhi)/2
 else:raise ValueError('G iteration cap')
 phase='r_inverse';discount=mp.exp(-R*m);zeta=mp.sqrt(a*a+2*R/s2)
 assets=(80,100,150);E=[b*target[i]/(1-target[i])for i in(5,2,3)]
 need(all(0<target[i]<1 for i in(5,2,3)),'Call target domain')
 def equations(r):
  tick('linear_coefficient_system');z=mp.sqrt(a*a+2*r/s2);eta=z-a;gamma=z+a
  need(r>0 and eta>0 and gamma>0,'r ordinary domain')
  basis=SimpleNamespace(ctx=mp,Phi=phi,a=a,s=s,z=z,eta=eta,gamma=gamma)
  def afun(x,y):
   tick('source_A_basis_call');need(abs(z-y)>mp.mpf('.01')*(1+z)and abs(z+y)>mp.mpf('.01')*(1+z),'A quotient margin')
   return C.REF.ClosedHX.A(basis,x,y)
  def bfun(y):
   tick('source_B_basis_call');need(abs(z+y)>mp.mpf('.001')*(1+z),'B quotient margin')
   return C.REF.ClosedHX.B(basis,y)
  IF=bfun(-a)+bfun(a);IG=bfun(-zeta)+bfun(zeta)
  delta=r-s2*(a+mp.mpf('.5'));rows=[];rhs=[]
  for V,eq in zip(assets,E):
   x=mp.log(V)-beta;ex=mp.exp(-gamma*x)
   base=b*mp.exp(x)-delta*b*ex/(z*s2*(gamma+1))
   rows.append([-(1/eta-(ex-1)/gamma)/(z*s2),discount*afun(x,a)/(z*s2),-afun(x,zeta)/(z*s2)])
   rhs.append(eq-base)
  rows.append([1/eta,discount*IF,-IG]);rhs.append(b*s2*(gamma+1)/2)
  return rows,rhs
 rows0,rhs0=equations(centers[0]/m)
 choices=[]
 for ids in itertools.combinations(range(4),3):
  tick('candidate_submatrix_determinant');K=mp.matrix([rows0[i]for i in ids]);det=mp.det(K)
  scale=mp.fprod(max(abs(v)for v in rows0[i])for i in ids)
  choices.append((abs(det)/scale,ids))
 score,chosen=max(choices);need(score>mp.mpf('1e-35'),'numerically nonsingular candidate elimination block')
 remaining=next(i for i in range(4)if i not in chosen)
 result['elimination']={'rows':chosen,'remaining_row':remaining,'center_scaled_determinant':score,
  'scope':'candidate numerical pivot only; final exact seven-output gate determines success'}
 def scalar_residual(r):
  rows,rhs=equations(r);w=solve(mp.matrix([rows[i]for i in chosen]),mp.matrix([rhs[i]for i in chosen]))
  error=sum(rows[remaining][j]*w[j]for j in range(3))-rhs[remaining]
  return error,w
 low,high=rlo,rhi;fl,_=scalar_residual(low);fh,_=scalar_residual(high)
 need(fl*fh<0,'r candidate bracket')
 previous,fp=low,fl;current,fc=high,fh;w=None
 for it in range(12):
  need(fc!=fp,'secant denominator')
  candidate=current-fc*(current-previous)/(fc-fp)
  if not low<candidate<high:candidate=(low+high)/2
  value,w=scalar_residual(candidate)
  result['trace'].append({'phase':phase,'iteration':it,'residual':abs(value),'r':candidate})
  if abs(value)<=tol:r=candidate;break
  if fl*value>0:low,fl=candidate,value
  else:high,fh=candidate,value
  previous,fp,current,fc=current,fc,candidate,value
 else:raise ValueError('r iteration cap')
 cost,qfin,Hfin=w
 delta=r-s2*(a+mp.mpf('.5'));liquidity=R-r
 P=m*qfin+coupon/R;alpha=(m*Hfin+coupon/R)/b;tax=1-(cost-(1-discount)*qfin)/coupon
 eta=mp.matrix([r*m,delta*m,s,alpha,tax,liquidity*m,P])
 z=[(eta[i]-centers[i])/scales[i]for i in range(7)]
 point=tuple(quantize(v)for v in z)
 need(all(abs(v)<=RHO for v in point),'final quantized parameter box')
 result['candidates_generated']=1
 result['candidate']={'normalized_approximation':z,'canonical_coordinates':list(eta),'stored_grid_point':point,
 'block_variables':{'b':b,'a':a,'s':s,'R':R,'r':r,'cost':cost,'q_fin':qfin,'H_fin':Hfin}}
 phase='strict_final_validation';observer_progress={}
 observer=ObservedPoint(C,observer_progress)
 result['strict_observer']=observer_progress
 result['new_strict_point_attempts']+=1
 values=observer(point,'structured_candidate_final_gate')
 result['new_strict_point_returns']+=1
 result['strict_observer']=observer_progress
 intervals,bound=residual(A,target_exact,values);posterior=bound/(1-QB)
 result['final_gate']={'observation_intervals':values,'transformed_intervals':intervals,
 'transformed_residual_upper':bound,'root_distance_upper':posterior,'tolerance':ROOT_TOL,
 'same_box':True,'same_grid_bits':GRID_BITS,'passed':posterior<=ROOT_TOL}
 need(posterior<=ROOT_TOL,'strict final root-distance gate')
 result['goal_success']=True;result['status']='passed'
except BaseException as exc:
 result['status']='failed';result['errors'].append({'type':type(exc).__name__,'message':str(exc)})
finally:
 if 'paths'in globals():
  result['sources_after']={name:ident(p)for name,p in paths.items()}
  result['source_unchanged']=result.get('sources_before')==result['sources_after']
  if not result['source_unchanged']:result['goal_success']=False;result['status']='failed'
 result['prefix_cost']={'wall_seconds':time.perf_counter()-started,'cpu_seconds':time.process_time()-cpu,
 'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
 'scope':'child after imports to before final result serialization; complete child cost is in operator receipt'}
 result['method_scope']='Fixed clean_d2 candidate. Internal scalar calculations are not interval proofs; the final seven-observation exact gate is decisive.'
 OUT.write_text(json.dumps(encode(result),indent=2,sort_keys=True)+'\n')
 print(json.dumps({'status':result['status'],'goal_success':result['goal_success'],'counts':COUNTS,
 'strict_point_calls':result['new_strict_point_returns'],'errors':result['errors']}),flush=True)
sys.exit(0 if result['goal_success']else 1)
