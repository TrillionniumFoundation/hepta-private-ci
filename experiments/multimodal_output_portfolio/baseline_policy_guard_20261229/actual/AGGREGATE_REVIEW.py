import hashlib,json
from fractions import Fraction as F
from pathlib import Path
base=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
a=base/'execution/baseline_policy_guard_exact_v1';b=base/'execution/baseline_policy_guard_replay_v1'
def identity(p):
 data=p.read_bytes();return dict(path=str(p),bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
one=json.loads((a/'results/QUALIFICATION.json').read_text())
two=json.loads((b/'results/REPLAY_QUALIFICATION.json').read_text())
decisions=json.loads((b/'results/DECISIONS.json').read_text())
seal=json.loads((b/'results/SEAL.json').read_text())
assert identity(b/'results/DECISIONS.json')['sha256']==seal['decisions']['sha256']
assert one['all_passed'] and len(one['cases'])==160 and two['all_passed'] and len(decisions)==54
manifest_path=base/'execution/baseline_policy_guard_replay_inputs_v1/INPUT_MANIFEST.json'
manifest=json.loads(manifest_path.read_text())
models=json.loads((Path(manifest['stage5_data_root'])/'INPUTS.json').read_text())
groups=[]
for case,label in ((0,'normal'),(1,'reversed_policy'),(2,'zero_anchor')):
 rows=[row for row in decisions if row['case']==case]
 candidates=[F(lower) for row in rows for baseline,lows in zip(row['decision']['baseline'],row['decision']['lower_advantages']) for action,lower in enumerate(lows) if action!=baseline]
 capped=sum(F(row['decision']['baseline_value_error_upper'])==F.from_float(float(models[row['model_id']]['parameters'][4])) for row in rows)
 groups.append(dict(case=case,label=label,cases=len(rows),
  replaced_states=sum(row['decision']['replacements'] for row in rows),cases_evaluation_error_at_domain_cap=capped,
  candidate_lower_max_exact=str(max(candidates)),candidate_lower_max_display=float(max(candidates))))
named={row['name']:row['details'] for row in one['cases'] if row['name'] in ('positive_known_model','unsafe_anchor_difference','unsafe_omitted_model_error','smallest_positive_f64','conservative_contraction_rejection','strict_threshold_equality')}
summary=dict(schema='hepta.baseline-guard.independent-result-summary.v1',
 source_freeze_sha256='5de2c0e70341f800aee563be61ee669b16e9f11c1efbc552bac03c04b4859760',
 exact_cases_passed=sum(row['passed'] for row in one['cases']),exact_case_count=len(one['cases']),
 exact_science_seconds=one['elapsed_seconds'],replay_cases_passed=sum(row['passed'] for row in two['comparisons']),
 replay_case_count=len(two['comparisons']),replay_science_seconds=two['elapsed_seconds'],
 replay_replaced_states=sum(row['decision']['replacements'] for row in decisions),replay_groups=groups,
 all_replay_policy_value_changes_exactly_zero=all(F(value)==0 for row in two['comparisons'] for value in row['observed_value_changes']),
 nontrivial_nonlinear_policy_improvement_observed=False,named_exact_cases=named,
 interpretation='Finite guard consistency and conditional nondecrease validated; all 54 nonlinear cases retained the baseline, so no nonlinear improvement or natural-quality benefit was observed.',
 training_steps=0,natural_model_calls=0,new_nonlinear_reference_root_solves=0,
 raw_artifacts=[identity(p) for p in (a/'results/QUALIFICATION.json',a/'RUN_RECEIPT.json',
 b/'results/REPLAY_QUALIFICATION.json',b/'results/DECISIONS.json',b/'results/SEAL.json',b/'RUN_RECEIPT.json',manifest_path)])
p=b/'RESULT_SUMMARY.json'
with p.open('x') as handle:json.dump(summary,handle,indent=2,allow_nan=False);handle.write('\n')
print(json.dumps(dict(summary=identity(p),replay_groups=groups,exact_cases=160,replay_cases=54,replaced_states=summary['replay_replaced_states'])),flush=True)
