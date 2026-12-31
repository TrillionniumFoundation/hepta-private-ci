#!/usr/bin/env python3
"""Retained R4 evidence diagnosis. No model imports, new trajectories, or selection."""
import collections,gzip,hashlib,io,json,math,pathlib,resource,signal,time,zipfile
from fractions import Fraction
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_CPU,(20,21))
signal.alarm(30)
started=time.monotonic()
base=pathlib.Path('/tmp/a053-posterior-diagnosis-v26')
archive=base/'POSTERIOR_VALIDATION_V1.original.zip'
def sha(b):return hashlib.sha256(b).hexdigest()
def sign(x):return 1 if x>0 else -1
raw=archive.read_bytes()
assert len(raw)==1566730 and sha(raw)=='72f2f01c5d18858c06842d2cd09d59d456af14c2beca1b7d7be5e138efaf395c'
z=zipfile.ZipFile(io.BytesIO(raw))
assert len(z.infolist())==43 and sum(x.file_size for x in z.infolist())==2407693
summary=json.loads(pathlib.Path('/tmp/a053-posterior-risk-v25/latest_SUMMARY.json').read_text())
science=json.loads(z.read('results/science/RESULTS.json'))
execution=json.loads(z.read('results/EXECUTION_IDENTITY.json'))
pins={}
for source_pins in [science['source_sha256'],execution['source_sha256']]:
 for path,expected in source_pins.items():
  body=z.read('sources/'+path);assert sha(body)==expected
  pins[path]={'bytes':len(body),'sha256':expected}
assert len(pins)==27
assert sha(z.read('results/science/RESULTS.json'))==summary['independent']['result_sha256']
assert sha(z.read('results/science/FROZEN_FIELDS.npz'))==science['field_archive_sha256']
assert z.read('results/science/FROZEN_FIELDS.npz')==z.read('results/INPUT_FIELDS.npz')
scenarios={s['name']:s for s in science['scenarios']}
primary={'hcsn':('hcsn_parent','hcsn_posterior'),'ewma':('ewma_parent','ewma_posterior')}
pairs={name:collections.defaultdict(list) for name in scenarios}
records=[];ids=set();decoded=0
g=gzip.GzipFile(fileobj=io.BytesIO(z.read('results/science/EPISODES.jsonl.gz')))
for i in range(1537):
 line=g.readline(262145)
 if not line:break
 assert len(line)<=262144 and i<1536
 decoded+=len(line);assert decoded<=67108864
 r=json.loads(line);assert r['row_id'] not in ids;ids.add(r['row_id']);s=scenarios[r['scenario']]
 assert len(r['observations'])==len(r['latent_evaluation_path'])==s['length']
 assert set(r['observations'])<=set('+-')
 assert r['seed']==s['seed_start']+r['pair'] and r['mirror'] in [1,-1] and 0<=r['pair']<128
 assert sign(r['scores']['last'])==(1 if r['observations'][-1]=='+' else -1)
 assert r['label']==(1 if r['latent_evaluation_path'][-1]=='+' else -1)
 pairs[r['scenario']][r['pair']].append(r);records.append(r)
assert len(records)==1536
families={}
for name,groups in pairs.items():
 assert len(groups)==128
 for rs in groups.values():
  assert len(rs)==2 and {r['mirror'] for r in rs}=={1,-1}
  a,b=sorted(rs,key=lambda r:-r['mirror'])
  assert a['observations'].translate(str.maketrans('+-','-+'))==b['observations'] and a['label']==-b['label']
 rs=[r for group in groups.values() for r in group]
 counts={model:sum(sign(r['scores'][model])==r['label'] for r in rs) for model in sorted(rs[0]['scores'])}
 for model,acc in summary['quality'][name]['accuracies'].items():assert counts[model]==acc*256
 comparisons={}
 for rep,(parent,child) in primary.items():
  tally=dict(repairs=0,regressions=0,both_correct=0,both_wrong=0)
  for r in rs:
   a=sign(r['scores'][parent])==r['label'];b=sign(r['scores'][child])==r['label']
   key='both_correct' if a and b else 'regressions' if a else 'repairs' if b else 'both_wrong';tally[key]+=1
  reference=summary['quality'][name]['primary_comparisons'][rep]
  assert all(v==reference[k] for k,v in tally.items())
  change=Fraction(tally['repairs']-tally['regressions'],256)
  assert change==Fraction(science['task_admission'][rep]['changes'][name])
  tally['mean_accuracy_change_exact']=str(change)
  tally['pair_delta_counts']=dict(collections.Counter(str(Fraction(sum(int(sign(r['scores'][child])==r['label'])-int(sign(r['scores'][parent])==r['label']) for r in group),2)) for group in groups.values()))
  comparisons[rep]=tally
 reset={rep:{'candidate_correct':counts[child],'reset_correct':counts[child+'_reset_belief'],'parent_correct':counts[parent],'reset_minus_parent_exact':str(Fraction(counts[child+'_reset_belief']-counts[parent],256))} for rep,(parent,child) in primary.items()}
 families[name]={'rows':256,'independent_pairs':128,'model_correct_counts':counts,'primary_comparisons':comparisons,'belief_reset_comparison':reset}
high=scenarios['markov_high_hazard'];p=Fraction(high['reliability']);h=Fraction(high['hazard'])
assert h==Fraction(1,4) and p+h>1
lower=(p+h-1)/(p*h+(1-p)*(1-h));upper=(p-h)/(p*(1-h)+(1-p)*h)
n=p.numerator;d=p.denominator;quant=2**52
names=['hcsn_parent','ewma_parent','hcsn_posterior','ewma_posterior','unknown_bayes','clock_gate','hcsn_posterior_reset_belief','ewma_posterior_reset_belief']
diag={m:dict(disagreements_with_last=0,repairs_vs_last=0,losses_vs_last=0,conditional_floor_units=0,conditional_ceil_units=0) for m in names}
rowout=[];minimum=Fraction(1);maximum=Fraction(0);bayes_disagree=0
for r in records:
 if r['scenario']!='markov_high_hazard':continue
 a=b=1
 for ch in r['observations']:
  ap=3*a+b;bp=a+3*b
  if ch=='+':a,b=n*ap,(d-n)*bp
  else:a,b=(d-n)*ap,n*bp
  common=math.gcd(a,b);a//=common;b//=common
 margin=Fraction(a-b,a+b);last=1 if r['observations'][-1]=='+' else -1;oriented=last*margin
 assert lower<=oriented<=upper and oriented>0 and sign(margin)==last
 bayes_disagree+=sign(r['scores']['known_process_bayes'])!=last
 minimum=min(minimum,oriented);maximum=max(maximum,oriented)
 q,rem=divmod(oriented.numerator*quant,oriented.denominator)
 rr={k:r[k] for k in ['row_id','seed','pair','mirror','label']}
 rr.update(last_prediction=last,known_bayes_prediction=sign(r['scores']['known_process_bayes']),conditional_margin_lower_dyadic=str(Fraction(q,quant)),conditional_margin_upper_dyadic=str(Fraction(q+bool(rem),quant)),models={})
 for model in names:
  pred=sign(r['scores'][model]);dis=pred!=last;oldright=last==r['label'];newright=pred==r['label'];v=diag[model]
  v['disagreements_with_last']+=dis;v['repairs_vs_last']+=newright and not oldright;v['losses_vs_last']+=oldright and not newright
  if dis:v['conditional_floor_units']+=q;v['conditional_ceil_units']+=q+bool(rem)
  rr['models'][model]={'prediction':pred,'differs_from_last':dis}
 rowout.append(rr)
assert len(rowout)==256 and bayes_disagree==0
for model,v in diag.items():
 v['disagreement_fraction_exact']=str(Fraction(v['disagreements_with_last'],256))
 v['observed_accuracy_change_vs_last_exact']=str(Fraction(v['repairs_vs_last']-v['losses_vs_last'],256))
 v['sample_conditional_excess_risk_lower_exact']=str(Fraction(v.pop('conditional_floor_units'),quant*256))
 v['sample_conditional_excess_risk_upper_exact']=str(Fraction(v.pop('conditional_ceil_units'),quant*256))
 v['sample_conditional_excess_risk_interval']=[float(Fraction(v['sample_conditional_excess_risk_lower_exact'])),float(Fraction(v['sample_conditional_excess_risk_upper_exact']))]
 v['structural_bound_at_observed_disagreement_rate']=[str(lower*Fraction(v['disagreements_with_last'],256)),str(upper*Fraction(v['disagreements_with_last'],256))]
assert sha(archive.read_bytes())==sha(raw)
result={'schema':'a053.R4.retained-prediction-diagnosis.v26','status':'completed','original_archive_sha256':sha(raw),'source_commit':science['source_commit'],'science_execution_id':science['execution_id'],'source_pins_verified':pins,'source_pin_count':27,'field_archive_pin_verified':True,'rows':1536,'independent_pairs':768,'decoded_bytes':decoded,'families':families,'high_hazard':{'rows':256,'independent_pairs':128,'p_exact_source_f64':str(p),'h_exact':str(h),'oriented_margin_lower_exact':str(lower),'oriented_margin_upper_exact':str(upper),'observed_min_margin_rounded':float(minimum),'observed_max_margin_rounded':float(maximum),'known_process_bayes_last_disagreements':bayes_disagree,'models':diag},'scope':{'new_trajectories':0,'model_calls':0,'field_changes':0,'candidate_selection':False,'population_quality_proven':False,'conditional_risk_uses_declared_law_only_for_diagnosis':True,'hidden_scenario_routing_proposed':False,'all_original_12_quality_gates_preserved':True,'time_seconds':time.monotonic()-started}}
for name,value in [('R4_RETAINED_DIAGNOSIS_V26.json',result),('R4_HIGH_HAZARD_ROWS_V26.json',{'schema':'a053.R4.high-hazard-retained-row-diagnosis.v26','rows':rowout})]:
 with (base/name).open('x') as f:json.dump(value,f,ensure_ascii=False,indent=2);f.write('\n')
print(json.dumps({'status':'completed','rows':1536,'source_pins':27,'high_hazard':result['high_hazard'],'seconds':result['scope']['time_seconds']},ensure_ascii=False))
