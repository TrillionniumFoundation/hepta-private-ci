"""One synchronous full-vector fixed-A baseline on the same exact endpoint gate."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,importlib.util,json,resource,sys,time
HERE=Path(__file__).resolve().parent
BASE=Path('/tmp/pft-debb7f791085/prior/PFT_HCSN_Async_Prepared_Source_V1')
PROOF=Path('/tmp/pft-debb7f791085/analysis/q_binary_recheck/result/BINARY_Q_RESULT.json')
GRAPH=BASE/'fixture_root/tools/hcsn/feature_centered_inverse_20261230_r2/centered.py'
DESIGN=BASE/'fixture_root/tools/hcsn/feature_window_inverse_20261230_r2/DESIGN.json'
OUT=Path(sys.argv[1])
RHO=F(1,100000);QB=F(3,10);EPS=F(1,10**14);TOL=F(1,10**10);BITS=48
result={'schema':'hepta.hcsn.synchronous-fixed-A.v1','status':'started','goal_success':False,
 'target':'clean_d2','updates_attempted':0,'updates_completed':0,
 'strict_point_attempts':0,'strict_point_returns':0,'old_inverse_solver_calls':0,
 'old_async_runs':0,'truth_files_read':0,'automatic_retries':0,
 'new_graph_q_evaluations':0,'trace':[],'errors':[]}
started,cpu=time.perf_counter(),time.process_time()
def need(ok,why):
 if not ok:raise ValueError(why)
def ident(p):
 b=p.read_bytes();return{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def encode(v):
 if type(v)is F:return[str(v.numerator),str(v.denominator)]
 if isinstance(v,dict):return{k:encode(x)for k,x in v.items()}
 if isinstance(v,(list,tuple)):return[encode(x)for x in v]
 return v
def ri(v):return tuple(F(*map(int,w))for w in v['rational_endpoints'])
def residual(A,target,values):
 rows=[]
 for row in A:
  lo=hi=F(0)
  for a,y,(l,h)in zip(row,target,values):
   p,q=y-h,y-l
   lo+=a*(p if a>=0 else q);hi+=a*(q if a>=0 else p)
  rows.append((lo,hi))
 return rows,max(max(abs(l),abs(h))for l,h in rows)
def quantize(x):
 k,r=divmod(x.numerator*(1<<BITS),x.denominator)
 if 2*r>x.denominator or (2*r==x.denominator and k%2):k+=1
 return F(k,1<<BITS)
try:
 freeze=json.loads((HERE/'SOURCE_FREEZE.json').read_text())
 paths={name:Path(name)for name in freeze['dependencies']}
 before={name:ident(p)for name,p in paths.items()}
 need(before==freeze['dependencies'],'frozen dependency mismatch')
 need(ident(Path(__file__))==freeze['script'],'synchronous script freeze')
 result['sources_before']=before
 import mpmath as mp
 need(mp.__version__=='1.3.0','fixed mpmath version')
 spec=importlib.util.spec_from_file_location('sync_centered',GRAPH)
 C=importlib.util.module_from_spec(spec);spec.loader.exec_module(C)
 sys.path.insert(0,str(BASE))
 from observed_point import ObservedPoint
 proof=json.loads(PROOF.read_text());design=json.loads(DESIGN.read_text())
 need(proof['status']=='passed'and proof['source_unchanged']and proof['all_domain_checks']and
      proof['all_margin_lowers_positive'],'valid original whole-box proof')
 for relative,record in proof['sources_before'].items():
  need(ident(BASE/'fixture_root'/relative)==record,'q proof source graph binding')
 need(F(*map(int,proof['q_exact_upper']))<QB,'exact q below three tenths')
 rows=json.loads((BASE/'TARGETS_ORIGINAL.json').read_text())['targets']
 selected=[row for row in rows if row['name']=='clean_d2'];need(len(selected)==1,'one target')
 target=tuple(F(x)for x in selected[0]['target'])
 A=[[F(x)for x in row]for row in design['preconditioner']]
 state=tuple(F(0)for _ in range(7))
 values=tuple(ri(o['value'])for o in proof['center_observations'])
 initial_intervals,initial_bound=residual(A,target,values)
 need(initial_bound<=F(5,10**6),'same center target admission')
 result['center_admission']={'bound':initial_bound,'intervals':initial_intervals,
  'scope':'Reused exact center point intervals from separately timed q setup; no new center call.'}
 observed={};result['strict_observer']=observed
 observer=ObservedPoint(C,observed)
 for iteration in range(11):
  need(time.perf_counter()-started<90,'internal wall limit')
  intervals,bound=residual(A,target,values);posterior=bound/(1-QB)
  record={'iteration':iteration,'state':state,'transformed_intervals':intervals,
   'root_distance_upper':posterior,'strict_point_calls':result['strict_point_returns']}
  result['trace'].append(record)
  if posterior<=TOL:
   result['goal_success']=True;result['status']='passed';break
  if iteration==10:
   result['status']='update_budget_exhausted';break
  result['updates_attempted']+=1
  T=[(v+lo,v+hi)for v,(lo,hi)in zip(state,intervals)]
  proposal=tuple(quantize((lo+hi)/2)for lo,hi in T)
  error=max(max(abs(p-lo),abs(p-hi))for p,(lo,hi)in zip(proposal,T))
  record.update(proposed=proposal,total_coordinate_error_upper=error)
  need(error<=EPS,'same per-coordinate numerical error budget')
  need(all(abs(v)<=RHO for v in proposal),'same parameter box')
  state=proposal;result['updates_completed']+=1
  result['strict_point_attempts']+=1
  values=observer(state,'synchronous_full_vector_'+str(iteration+1))
  result['strict_point_returns']+=1
 result['final_state']=state
 result['final_observation_intervals']=values
 result['final_root_distance_upper']=posterior
 result['same_grid_bits']=BITS;result['tolerance']=TOL
except BaseException as exc:
 result['status']='failed';result['errors'].append({'type':type(exc).__name__,'message':str(exc)})
finally:
 if 'paths'in globals():
  result['sources_after']={name:ident(p)for name,p in paths.items()}
  result['source_unchanged']=result.get('sources_before')==result['sources_after']
  if not result['source_unchanged']:result['goal_success']=False;result['status']='failed'
 result['prefix_cost']={'wall_seconds':time.perf_counter()-started,'cpu_seconds':time.process_time()-cpu,
 'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
 'scope':'after imports before final serialization; complete child cost in operator receipt'}
 result['method_scope']='Full-vector fixed-A contraction; no gradients, same frozen graph and final exact gate.'
 OUT.write_text(json.dumps(encode(result),sort_keys=True,indent=2)+'\n')
 print(json.dumps({'status':result['status'],'goal_success':result['goal_success'],
 'updates':result['updates_completed'],'strict_points':result['strict_point_returns'],'errors':result['errors']}),flush=True)
sys.exit(0 if result['goal_success']else 1)
