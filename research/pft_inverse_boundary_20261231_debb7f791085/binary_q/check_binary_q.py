"""One exact-endpoint recheck of the frozen HCSN whole-box bound.

Two graph evaluations only: center and radius 1e-5. No old verifier,
Hessian finite-difference checks, radius search, inverse solver or trajectories.
"""
from fractions import Fraction as F
from pathlib import Path
import hashlib,importlib.util,json,operator,os,platform,resource,sys,time

BASE=Path('/tmp/pft-debb7f791085/prior/PFT_HCSN_Async_Prepared_Source_V1/fixture_root')
OUT=Path(sys.argv[1])
PINS={
 'tools/hcsn/feature_centered_inverse_20261230_r2/centered.py':'2b72560e5639040a0dcdc9ba9a47a60f14a3674db6fc3a213f695f6399ddd232',
 'tools/hcsn/feature_window_inverse_20261230_r2/interval_ad.py':'2af4792223a24714dd19fa3ec0b625cffd7b0f82e4d40d7e9f7c8b39dbaf5009',
 'tools/hcsn/feature_window_inverse_20261230_r2/DESIGN.json':'1c80b68c78dfb54f61999145d2a0f0b5628d274101d30935ad8e0c5f316e8ff7',
 'tools/hcsn/feature_identifiability_20261230_r2/model.py':'8b3a1bd89ae014e77ad52497ac584839070f227a4e7e7bdcc452656d7f5c90f0'}

def identity(path):
 data=path.read_bytes();return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
def sources():return {name:identity(BASE/name)for name in PINS}
def exact_endpoint(raw):
 if not(type(raw)is tuple and len(raw)==4):raise ValueError('binary endpoint tuple')
 if any(type(v)is bool for v in raw):raise ValueError('boolean endpoint')
 sign,mant,exponent,bits=map(operator.index,raw)
 if sign not in(0,1)or mant<0 or bits!=mant.bit_length():raise ValueError('finite endpoint')
 if mant==0:
  if(sign,exponent,bits)!=(0,0,0):raise ValueError('noncanonical zero')
  return F(0)
 if mant%2!=1 or not(-8192<=exponent<=8192):raise ValueError('endpoint bounds')
 if bits+max(exponent,0)>8192 or 1+max(-exponent,0)>8192:raise ValueError('endpoint bit bound')
 signed=-mant if sign else mant
 return F(signed<<exponent)if exponent>=0 else F(signed,1<<(-exponent))
def interval(value):
 raw=value._mpi_
 lo,hi=map(exact_endpoint,raw)
 if lo>hi:raise ValueError('ordered interval')
 return {'binary_endpoints':[list(map(operator.index,t))for t in raw],
         'rational_endpoints':[[str(v.numerator),str(v.denominator)]for v in(lo,hi)]}
def pack(value):
 if hasattr(value,'_mpi_'):return interval(value)
 if isinstance(value,dict):return{k:pack(v)for k,v in value.items()}
 if isinstance(value,(list,tuple)):return[pack(v)for v in value]
 return value

def evaluate(C,radius):
 start,cpu=time.perf_counter(),time.process_time()
 answer=C.evaluate(radius)
 meta={'radius':radius,'wall_seconds':time.perf_counter()-start,'cpu_seconds':time.process_time()-cpu,
  'refined_nodes':answer['refined_nodes'],'cdf_requests':len(C.M.CDF_ARGUMENTS),'cdf_cached_arguments':len(C.CACHE)}
 return answer,meta

start,cpu=time.perf_counter(),time.process_time()
result={'schema':'hepta.hcsn.exact-binary-whole-box-q.v1','status':'started',
 'scope':'Independent exact-binary-endpoint recheck; not original async trajectory cost.',
 'source_repository':'TrillionniumFoundation/hepta-private-ci','source_ref':'020b83f3208b06d1413e1da5642c6003ea6dd35f',
 'radius':'1e-5','required_q':['3','10'],'graph_evaluations_attempted':0,'graph_evaluations_completed':0,
 'old_verify_calls':0,'old_target_solver_calls':0,'trajectory_runs':0,'printed_q_read':False,'printed_q_guard_used':False,
 'error':None}
try:
 before=sources();result['sources_before']=before
 if any(before[k]['sha256']!=v for k,v in PINS.items()):raise ValueError('frozen source identity mismatch')
 path=BASE/'tools/hcsn/feature_centered_inverse_20261230_r2/centered.py'
 spec=importlib.util.spec_from_file_location('new_binary_q_centered',path)
 C=importlib.util.module_from_spec(spec);spec.loader.exec_module(C)
 if C.mp.__version__!='1.3.0':raise ValueError('mpmath 1.3.0 required')
 result['graph_evaluations_attempted']+=1
 center,center_cost=evaluate(C,'0');result['graph_evaluations_completed']+=1
 result['center_cost']=center_cost
 result['center_checks']=center['checks']
 result['center_observations']=pack([{'value':v.v,'derivatives':v.d,'hessian':v.h}for v in center['observations']])
 result['graph_evaluations_attempted']+=1
 box,box_cost=evaluate(C,'1e-5');result['graph_evaluations_completed']+=1
 result['box_cost']=box_cost;result['box_checks']=box['checks']
 bound=C.centered_bound(center,box,'1e-5')
 result['bound']=pack(bound)
 result['box_margins']=pack(box['margins'])
 result['box_observations']=pack([{'value':v.v,'derivatives':v.d,'hessian':v.h}for v in box['observations']])
 result['maximum_cdf_argument_abs']=pack(box['maximum_cdf_argument_abs'])
 result['boundary']=pack(box['model'].b.v)
 q_lower,q_upper=map(exact_endpoint,bound['q']._mpi_)
 result['q_exact_upper']=[str(q_upper.numerator),str(q_upper.denominator)]
 slack=F(3,10)-q_upper
 result['strict_slack_to_three_tenths']=[str(slack.numerator),str(slack.denominator)]
 result['q_decimal_diagnostic_only']=format(float(q_upper),'.17g')
 result['all_domain_checks']=all(center['checks'].values())and all(box['checks'].values())
 result['all_margin_lowers_positive']=all(exact_endpoint(v._mpi_[0])>0 for v in box['margins'].values())
 result['exact_q_below_three_tenths']=q_upper<F(3,10)
 result['environment']={'python':platform.python_version(),'mpmath':C.mp.__version__,'mpmath_module_path':C.mp.__file__,
  'mpmath_init_identity':identity(Path(C.mp.__file__)),'iv_dps':C.mp.iv.dps,'iv_prec':C.mp.iv.prec,
  'backend':str(C.mp.libmp.BACKEND),'formal_interval_library_verification':False,'affinity':sorted(os.sched_getaffinity(0)),
  'rlimit_as':list(resource.getrlimit(resource.RLIMIT_AS)),'rlimit_cpu':list(resource.getrlimit(resource.RLIMIT_CPU))}
 result['status']='passed'if result['all_domain_checks']and result['all_margin_lowers_positive']and result['exact_q_below_three_tenths']else'failed'
except BaseException as exc:
 result['status']='failed';result['error']={'type':type(exc).__name__,'message':str(exc)}
finally:
 result['sources_after']=sources()
 result['source_unchanged']=result.get('sources_before')==result['sources_after']
 if not result['source_unchanged']:result['status']='failed'
 result['script_identity']=identity(Path(__file__))
 result['child_prefix_cost']={'wall_seconds':time.perf_counter()-start,'cpu_seconds':time.process_time()-cpu,
 'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'scope':'child after imports through source/interval serialization preparation; excludes final JSON encoding/writing'}
 OUT.write_text(json.dumps(result,sort_keys=True,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps({'status':result['status'],'q_diagnostic_only':result.get('q_decimal_diagnostic_only'),
 'domain':result.get('all_domain_checks'),'exact_bound':result.get('exact_q_below_three_tenths'),
 'graph_evaluations_completed':result['graph_evaluations_completed'],'source_unchanged':result['source_unchanged'],'error':result['error']}),flush=True)
sys.exit(0 if result['status']=='passed'else 1)
