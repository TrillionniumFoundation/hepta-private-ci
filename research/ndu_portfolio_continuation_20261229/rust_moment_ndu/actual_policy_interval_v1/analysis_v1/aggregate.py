import hashlib,json,pathlib,sys,time
from fractions import Fraction as F
root=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/rust_policy_interval_candidate_v1')
gate=root/'gates_v1';qroot=gate/'qualification_v1';analysis=root/'analysis_v1'
assert not analysis.exists();analysis.mkdir()
payload=json.load(sys.stdin);(analysis/'aggregate.py').write_text(payload['source'])
def identity(p):
 b=p.read_bytes();return dict(path=str(p),bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def load(p):return json.loads(p.read_text())
started=time.perf_counter()
final=load(gate/'FINAL_GATE_RECEIPT.json')
assert identity(gate/'FINAL_GATE_RECEIPT.json')['sha256']=='67ec569b5f42caa2883e9f8579fe145ce6725f5dea94b6713ed542caba4853ef'
assert final['all_passed'] and all(s['child_exit_code']==0 and not s['source_changed'] for s in final['stages'])
for n,item in final['scientific_reports'].items():
 got=identity(qroot/n);assert {k:got[k] for k in ('bytes','sha256')}==item
freeze=load(pathlib.Path(final['source_freeze']['path']));count=0
for group in ('stage_files','inherited_scientific_sources','build_dependencies'):
 for n,item in freeze[group].items():
  got=identity(root/'repo'/n);assert {k:got[k] for k in ('bytes','sha256')}==item;count+=1
assert count==114
q=load(qroot/'QUALIFICATION.json');d=load(qroot/'DECISIONS.json');seal=load(qroot/'SEAL.json')
assert identity(qroot/'DECISIONS.json')['sha256']==seal['decisions']['sha256']
assert q['passed'] and len(d)==len(q['comparisons'])==54
allow=F(q['comparison_allowance']);margin=F(seal['margin'])
for i,(a,b) in enumerate(zip(d,q['comparisons'])):
 assert (a['model_id'],a['case'])==(b['model_id'],b['case'])==divmod(i,3)
 assert b['replacements']==sum(x!=y for x,y in zip(a['baseline'],a['proposed']))
 for x,y,g,v in zip(a['baseline'],a['proposed'],map(F,a['gains']),map(F,b['observed_value_changes'])):
  assert (g>margin if x!=y else g==0) and v+allow>=g
def show(x):return dict(exact=str(x),display=float(x))
groups=[]
for case,label in enumerate(('normal_baseline','reversed_baseline','same_baseline_without_old_anchor')):
 a=[x for x in d if x['case']==case];b=[x for x in q['comparisons'] if x['case']==case]
 changes=[F(v) for x in b for v in x['observed_value_changes']]
 gains=[F(v) for x in a for v in x['gains']];pos=[v for v in gains if v>0];w=[F(x['width']) for x in a]
 groups.append(dict(case=case,label=label,cases=len(a),validation_passes=sum(x['passed'] for x in b),
 precision_target_cases=sum(x['status']=='target_width' for x in a),
 replaced_states=sum(x['replacements'] for x in b),cases_with_replacement=sum(x['replacements']>0 for x in b),
 observed_value_change_min=show(min(changes)),observed_value_change_max=show(max(changes)),
 positive_selected_lower_min=show(min(pos)) if pos else None,selected_lower_max=show(max(gains)),
 width_min=show(min(w)),width_max=show(max(w)),sweep_min=min(x['sweeps'] for x in a),sweep_max=max(x['sweeps'] for x in a),
 work_min=min(x['operations'] for x in a),work_max=max(x['operations'] for x in a),
 per_case_elapsed_ns_max=max(x['elapsed_ns'] for x in a),per_case_elapsed_ns_sum=sum(x['elapsed_ns'] for x in a)))
assert sum(x['replaced_states'] for x in groups)==q['replaced_states']==66
summary=dict(schema='hepta.stationary-policy-interval.independent-summary.v1',passed=q['passed'],
 precision_target_met=q['precision_target_met'],nontrivial_improvement_observed=q['nontrivial_improvement_observed'],
 groups=groups,cases=54,distinct_model_baseline_pairs=36,models=18,replaced_states=66,cases_with_replacement=18,
 source_files_rechecked=count,source=identity(analysis/'aggregate.py'),science_seconds=q['elapsed_seconds'],
 probe_wall_seconds=load(qroot/'PROBE_RUN.json')['elapsed_seconds'],new_scalar_reference_roots=144,
 reused_policy_reference_records=576,new_policy_root_solves=0,training_steps=0,natural_model_calls=0,natural_quality_claimed=False,
 old_guard_zero_replacement_and_scipy_failures_preserved=True,raw_artifacts=[identity(gate/'FINAL_GATE_RECEIPT.json')]+[identity(qroot/n) for n in final['scientific_reports']],
 scope='Known finite development models; normal and zero-anchor repeat the same baseline. Complete learned-model and online computation-cost conditions remain additional.')
out=gate/'QUALIFICATION_SUMMARY.json'
with out.open('x') as h:json.dump(summary,h,indent=2);h.write('\n')
receipt=dict(schema='hepta.postrun-aggregation.receipt.v1',new_scientific_solves=0,source=identity(analysis/'aggregate.py'),
 output=identity(out),elapsed_seconds=time.perf_counter()-started,scientific_inputs_changed=False)
with (analysis/'ANALYSIS_RUN_RECEIPT.json').open('x') as h:json.dump(receipt,h,indent=2);h.write('\n')
print(json.dumps(dict(summary=identity(out),groups=groups,receipt=identity(analysis/'ANALYSIS_RUN_RECEIPT.json'))),flush=True)
