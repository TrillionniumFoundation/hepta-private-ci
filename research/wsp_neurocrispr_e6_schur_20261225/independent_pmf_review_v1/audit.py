"""Independent saved-PMF audit. No Actor, graph evaluation, or model import."""
import os,sys,json,gzip,hashlib,struct,time,signal,resource
from pathlib import Path
from fractions import Fraction as F
from collections import defaultdict
from datetime import datetime,timezone
HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent.parent/'root/neurocrispr_e6_v1'
sha=lambda data:hashlib.sha256(data).hexdigest()
CPU0=time.process_time();WALL0=time.perf_counter()
assert len(sys.argv)==2
freeze_path=HERE/'AUDIT_FREEZE.json';assert sha(freeze_path.read_bytes())==sys.argv[1]
freeze=json.loads(freeze_path.read_text());OUT=HERE/'run_v1';OUT.mkdir(exist_ok=False)
COUNTS=defaultdict(int)
def save(name,value):
 data=(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode();target=OUT/name
 with target.open('xb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
 fd=os.open(OUT,os.O_RDONLY)
 try:os.fsync(fd)
 finally:os.close(fd)
def deadline(*unused):raise TimeoutError('READ_ONLY_PMF_AUDIT_BUDGET')
def q48(x):
 lo,rem=divmod(x.numerator*(1<<48),x.denominator)
 return [lo,lo+bool(rem)]
def verify_display(x,encoded):
 assert encoded['Q48']==q48(x)
 assert struct.pack('!d',encoded['display'])==struct.pack('!d',float(x))
 COUNTS['scalar_Q48_and_display_checks']+=1
def parse(encoded):
 x=F(int(encoded['numerator_hex'],16),int(encoded['denominator_hex'],16))
 verify_display(x,encoded);return x
def tail_risk(pmf):
 """Quantile-plus-excess loss identity; not the source tail-filling loop."""
 cumulative=F(0);threshold=None
 for loss,mass in sorted((-payoff,mass) for payoff,mass in pmf.items()):
  cumulative+=mass
  if cumulative>=F(19,20):threshold=loss;break
 assert threshold is not None
 return threshold+20*sum((mass*max(-payoff-threshold,F(0)) for payoff,mass in pmf.items()),F(0))
def compact(metrics):return {k:{'display':float(v),'Q48':q48(v)} for k,v in metrics.items()}
report={'schema':'hepta-schur-saved-PMF-independent-audit-v1','completed':False,
 'started_at_utc':datetime.now(timezone.utc).isoformat(),'audit_source_SHA256':sys.argv[1],
 'new_Actor_calls':0,'new_DP_calls':0,'new_gradient_calls':0,'new_model_or_weight_reads':0,
 'new_world_generation':0,'source_study_executed':False,'counts':{}}
signal.signal(signal.SIGALRM,deadline);signal.signal(signal.SIGXCPU,deadline);signal.alarm(30)
try:
 os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});os.nice(10)
 resource.setrlimit(resource.RLIMIT_CPU,(19,20));resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30))
 for row in freeze['source_files']:
  p=SOURCE/row['path'];raw=p.read_bytes();assert len(raw)==row['bytes'] and sha(raw)==row['sha256']
 for row in freeze['audit_program_files']:
  raw=(HERE/row['path']).read_bytes();assert len(raw)==row['bytes'] and sha(raw)==row['sha256']
 assert tail_risk({F(-10):F(1,100),F(0):F(99,100)})==2
 assert tail_risk({F(-1):F(1,10),F(1):F(9,10)})==1
 assert tail_risk({F(2):F(1)})==-2
 COUNTS['synthetic_tail_identity_checks']=3
 expected=json.loads((SOURCE/'run/AGGREGATES.json').read_text())
 old_result=json.loads((SOURCE/'run/RESULT.json').read_text());assert old_result['completed']
 action_summary=json.loads((SOURCE/'public/ACTION_TRANSITIONS.json').read_text())
 prior_summary=json.loads((SOURCE/'public/SAVED_RESULTS_SUMMARY.json').read_text())
 rows=[];transitions={};action_hashes=[];unique_policies=0
 for entry in freeze['audit_files']:
  path=SOURCE/entry;data=json.loads(gzip.decompress(path.read_bytes()))
  case=data['case'];split=data['split'];assert split in ['iid','ood']
  diagnostics=json.loads((SOURCE/'run/diagnostics'/(case+'.json')).read_text())
  assert diagnostics['role']=='audit' and diagnostics['split']==split
  actions={k:bytes.fromhex(v) for k,v in data['actions'].items()}
  assert len(actions)==14 and set(actions)==set(diagnostics['arms'])
  base=actions['parent_f64'];assert all(len(v)==len(base) for v in actions.values())
  assert all(all(a<6 for a in v) for v in actions.values())
  unique_policies+=len(set(actions.values()))
  for arm,action in actions.items():
   d=diagnostics['arms'][arm];assert sha(action)==d['actions_sha256']
   assert len(action)==d['states']
   assert sum(a!=b for a,b in zip(action,base))==d['masked_action_changes']
   COUNTS['action_vector_hash_checks']+=1
   action_hashes.append({'case':case,'arm':arm,'sha256':sha(action),'states':len(action)})
   table=transitions.setdefault(split,{}).setdefault(arm,[[0]*6 for _ in range(6)])
   for a,b in zip(base,action):table[a][b]+=1
   if arm.endswith('_f64'):
    other=arm[:-3]+'f32_roundtrip';assert action==actions[other];COUNTS['F64_F32_action_pairs']+=1
  metrics={}
  assert set(data['laws'])=={'independent','learned'}
  for law,arms in data['laws'].items():
   assert set(arms)==set(actions);metrics[law]={};cache={}
   for arm,record in arms.items():
    pmf={}
    for atom in record['PMF']:
     payoff,mass=parse(atom['payoff']),parse(atom['mass']);assert mass>=0 and payoff not in pmf
     pmf[payoff]=mass
    assert sum(pmf.values(),F(0))==1;COUNTS['unit_PMF_checks']+=1
    mean=sum((v*p for v,p in pmf.items()),F(0));risk=tail_risk(pmf)
    calls=parse(record['calls']);assert calls>=0
    values={'mean':mean,'risk':risk,'calls':calls,'J':mean-risk/4-calls/100}
    assert all(parse(record[k])==v for k,v in values.items())
    identity=(tuple(sorted(pmf.items())),tuple(sorted(values.items())))
    if actions[arm] in cache:
     assert identity==cache[actions[arm]];COUNTS['same_policy_exact_PMF_identity_checks']+=1
    else:cache[actions[arm]]=identity;COUNTS['distinct_saved_policy_law_records']+=1
    metrics[law][arm]={'pmf':pmf,**values}
   COUNTS['law_records']+=1
  rows.append({'case':case,'split':split,'metrics':metrics});COUNTS['audit_worlds']+=1
 assert len(rows)==16 and len({x['case'] for x in rows})==16
 aggregates={};passing={};nonzero_average_risk_differences=0;max_risk_gap=F(0)
 for split in ['iid','ood']:
  selected=[x for x in rows if x['split']==split];assert len(selected)==8;aggregates[split]={}
  for law in ['independent','learned']:
   arms={};aggregates[split][law]={}
   for arm in expected[split][law]:
    pmf=defaultdict(F);calls=F(0);average_risk=F(0)
    for row in selected:
     item=row['metrics'][law][arm];calls+=item['calls']/8;average_risk+=item['risk']/8
     for payoff,mass in item['pmf'].items():pmf[payoff]+=mass/8
    assert sum(pmf.values(),F(0))==1
    mean=sum((v*p for v,p in pmf.items()),F(0));risk=tail_risk(pmf)
    values={'mean':mean,'risk':risk,'calls':calls,'J':mean-risk/4-calls/100}
    assert mean==sum((r['metrics'][law][arm]['mean']/8 for r in selected),F(0))
    for k,v in values.items():verify_display(v,expected[split][law][arm]['metrics'][k])
    diff=risk-average_risk;nonzero_average_risk_differences+=diff!=0;max_risk_gap=max(max_risk_gap,abs(diff))
    arms[arm]=values;COUNTS['pooled_PMF_recomputations']+=1
   for arm,values in arms.items():
    delta={k:v-arms['parent_f64'][k] for k,v in values.items()}
    gate=delta['mean']>=0 and delta['risk']<=0 and delta['calls']<=0 and delta['J']>=0
    assert gate==expected[split][law][arm]['empirical_nonregression']
    for k,v in delta.items():verify_display(v,expected[split][law][arm]['deltas_vs_parent'][k])
    aggregates[split][law][arm]={'metrics':compact(values),'deltas':compact(delta),'all_four_guards':gate}
    if not arm.startswith('parent_'):passing[arm]=passing.get(arm,True) and gate
 for split,arms in transitions.items():
  for arm,matrix in arms.items():
   old=action_summary['splits'][split][arm]
   assert matrix==old['matrix'] and sum(map(sum,matrix))==old['states']
   assert sum(v for i,row in enumerate(matrix) for j,v in enumerate(row) if i!=j)==old['changed_states']
   assert matrix[4][5]+matrix[5][4]==old['submission_direction_flips']
 assert passing==prior_summary['all_four_split_law_empirical_gates']
 assert COUNTS['distinct_saved_policy_law_records']==old_result['counts']['complete_PMF_completions']==2*unique_policies
 assert COUNTS['same_policy_exact_PMF_identity_checks']==old_result['counts']['identical_policy_PMF_reuses']
 assert COUNTS['unit_PMF_checks']==448 and COUNTS['pooled_PMF_recomputations']==56
 report.update(completed=True,all_scalar_and_aggregate_checks_passed=True,
  passing_candidate_count=sum(passing.values()),candidate_all_group_gates=passing,aggregates=aggregates,
  action_hash_list_sha256=sha((json.dumps(action_hashes,sort_keys=True,separators=(',',':'))+'\n').encode()),
  all_224_action_hashes_and_transitions_match=True,
  pooled_risk_differs_from_average_world_risk_count=nonzero_average_risk_differences,
  maximum_absolute_pooling_difference={'display':float(max_risk_gap),'Q48':q48(max_risk_gap)},
  calls_scope='Stored exact inclusive calls were validated as scalars and re-aggregated; the full graph call recursion was not rerun or independently rederived.',
  action_scope='Audit 16 worlds only; no claim that this audit independently checks the additional16 calibration worlds.',
  same_policy_scope='Identity of retained PMFs and metrics for identical action bytes under the same saved world/law; not independent verification of graph evaluation correctness.',
  source_freeze_SHA256=sha((SOURCE/'SOURCE_FREEZE.json').read_bytes()),
  private_actions_and_PMF_arrays_excluded_from_report=True)
except BaseException as error:
 import traceback
 report.update(error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc(),automatic_retry=False)
 raise
finally:
 signal.alarm(0);report.update(counts=dict(COUNTS),CPU_seconds=time.process_time()-CPU0,
  wall_seconds=time.perf_counter()-WALL0,ended_at_utc=datetime.now(timezone.utc).isoformat(),
  maximum_RSS_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
 save('RESULT.json',report)
