"""Aggregate probabilities from already-saved exact binomial weights only."""
from pathlib import Path
from fractions import Fraction as F
import json
root=Path(__file__).resolve().parent
src=Path('/workspace/scratch/282018167c22/root_ndu_recovery/r361_finite_actual')
review=json.loads((root/'SAVED_REVIEW_RESULT.json').read_text())
rows=[json.loads(x) for x in (src/'ROWS.jsonl').read_text().splitlines()]
profiles={}
for profile,ks in review['accepted_k'].items():
    selected=set(ks)
    mass=sum((F(r['exact_weight']) for r in rows if r['kind']=='Q1' and r['profile']==profile and r['k'] in selected),F(0))
    choices={(d['Gbar'],d['actual_displacement']) for r in rows if r['kind']=='Q1' and r['profile']==profile for d in r['decisions'] if d['adopt']}
    assert choices=={('-5/8','-1/16')}
    profiles[profile]={'accepted_k':sorted(selected),'accepted_type_count':len(selected),
       'exact_probability_mass':str(mass),'decimal_for_display_only':float(mass),
       'frozen_Gbar':'-5/8','actual_displacement':'-1/16'}
report={'schema':'hepta.r361.saved-type-probability-aggregation.v1',
    'scope':'Model probability from saved exact weights; not an observed training success frequency',
    'profiles':profiles,'exact_event_tail':review['exact_tail'],
    'tail_decimal_for_display_only':float(F(review['exact_tail'])),
    'new_sampling':0,'new_candidate_or_model_calls':0,'new_inverse_calls':0}
data=(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
with (root/'TYPE_MASS_SUMMARY.json').open('xb') as s:s.write(data)
assert (root/'TYPE_MASS_SUMMARY.json').read_bytes()==data
print(json.dumps({'profiles':{k:v['accepted_type_count'] for k,v in profiles.items()},'saved_only':True}))
