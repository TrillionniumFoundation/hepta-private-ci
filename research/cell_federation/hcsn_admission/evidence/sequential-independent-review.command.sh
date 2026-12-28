/opt/homebrew/bin/python3 - <<'PY'
from fractions import Fraction as F
import itertools,hashlib,json,pathlib,sys,time
root=pathlib.Path.cwd()
files=['tools/cell_learning/sequential_utility.py','tools/cell_learning/test_sequential_utility.py','research/cell_federation/sequential_utility/qualify.py','research/cell_federation/sequential_utility/README.zh-CN.md','research/cell_federation/sequential_utility/PROTOCOL.json']
sources={p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in files}
sys.path.insert(0,str(root/'tools/cell_learning'))
from sequential_utility import Contract,CostAxis,PairedUnit,replay
start,cpu=time.perf_counter_ns(),time.process_time_ns()
N=12
alpha=F(1,20)
plan=Contract('independent-first-crossing','a'*64,'b'*64,'finite-sign-world','exact-cost-axis','source-component',alpha,F(0),N,(CostAxis('cost','utility',F(1),F(1)),))
positive=[[((1+s)**n) for n in range(N+1)] for s in plan.stakes]
negative=[[((1-s)**n) for n in range(N+1)] for s in plan.stakes]
table={(n,h):sum((positive[j][h]*negative[j][n-h] for j in range(len(plan.stakes))),F(0))/len(plan.stakes) for n in range(1,N+1) for h in range(n+1)}
fair=[F(0)]*(N+1)
adaptive=[F(0)]*(N+1)
fair_expectation=adaptive_expectation=F(0)
for signs in itertools.product((-1,1),repeat=N):
 rows=tuple(PairedUnit(i+1,'u-'+str(i+1),('s-'+str(i+1),),'a'*64,'b'*64,F(v<0),F(v>0),(F(v>0),),(F(v<0),)) for i,v in enumerate(signs))
 observed=replay(plan,rows)
 h=0
 first=None
 mass=F(1)
 previous=0
 for i,v in enumerate(signs,1):
  h+=int(v>0)
  if first is None and table[i,h]>=1/alpha:first=i
  chance=F(1,4) if previous==1 else F(1,2)
  mass*=chance if v>0 else 1-chance
  previous=v
 if observed.first_crossing!=first or observed.mixture!=table[N,h]:raise AssertionError('public replay/independent prefix-count disagreement')
 fair[first or 0]+=F(1,2**N)
 adaptive[first or 0]+=mass
 fair_expectation+=observed.mixture/F(2**N)
 adaptive_expectation+=mass*observed.mixture
if sum(fair)!=1 or sum(adaptive)!=1:raise AssertionError('path mass lost')
if sum(fair[1:])>alpha or sum(adaptive[1:])>alpha:raise AssertionError('conditional-null crossing bound exceeded')
if fair_expectation!=1 or adaptive_expectation>1:raise AssertionError('expected e-value bound failed')
correlated=[]
for v in (-1,1):
 rows=tuple(PairedUnit(i+1,'z-u-'+str(i+1),('declared-z-s-'+str(i+1),),'a'*64,'b'*64,F(v<0),F(v>0),(F(v>0),),(F(v<0),)) for i in range(N))
 observed=replay(plan,rows)
 correlated.append({'shared_sign':v,'first_crossing':observed.first_crossing,'mixture':str(observed.mixture)})
correlated_crossing=F(sum(x['first_crossing'] is not None for x in correlated),2)
if correlated_crossing!=F(1,2) or correlated_crossing<=alpha:raise AssertionError('marginal-null counterexample missing')
if sources!={p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in files}:raise AssertionError('reviewed source changed during execution')
result={'schema':'hcsn-agent-sequential-utility-independent-review-v1','source_sha256':sources,'horizon':N,'enumerated_paths':2**N,'alpha':str(alpha),'fair_first_crossing_mass':[str(x) for x in fair],'fair_terminal_expectation':str(fair_expectation),'adaptive_conditional_null':{'plus_probability':'1/4 after +1; 1/2 otherwise','first_crossing_mass':[str(x) for x in adaptive],'terminal_expectation':str(adaptive_expectation)},'marginal_zero_shared_sign_counterexample':{'crossing_probability':str(correlated_crossing),'paths':correlated,'conditional_null_is_violated':True,'declared_distinct_sources_do_not_establish_the_conditional_null':True},'cpu_ns':time.process_time_ns()-cpu,'wall_ns':time.perf_counter_ns()-start,'model_tokens':None,'real_user_evidence':False,'production_reward_authorized':False}
output=root.parent/'hcsn-runs/sequential-independent-review-v1.json'
with output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
print(json.dumps(result,sort_keys=True))
PY