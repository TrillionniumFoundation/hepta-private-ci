"""Additional saved-value identity comparison only; never imports a candidate."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json
import os
import struct

ROOT=Path(__file__).resolve().parent
ACTUAL=ROOT.parent/'hepta-private-ci/experiments/multimodal_output_portfolio/supervised_joint_once_20261227_9325'
inputs={}
def get(path):
    raw=path.read_bytes();inputs[str(path)]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    return json.loads(raw)
before=get(ACTUAL/'original/HARD_BEFORE.json')
after=get(ACTUAL/'original/HARD_AFTER.json')
cp=get(ACTUAL/'original/CHECKPOINTS.json')
b2=get(ROOT/'B2_PUBLIC_REFERENCE_PROJECTION.json')
checks=[]
def check(name,ok):
    checks.append({'name':name,'passed':bool(ok)})
    if not ok:raise ValueError(name)

check('before is actual B2 shared actuator',cp['before']['actuator_identity']==b2['actuator_owner_identities']['shared'])
check('before is actual B2 shared critic',cp['before']['critic_identity']==b2['critic_owner_identities']['shared'])
old=b2['phases']['shared']
for field in ('recursive_NDU','external_CE','best_static_development_diagnostic','CE_minus_best_static','NDU_minus_best_static'):
    check('same saved B2 shared global '+field,before[field]==old['global'][field])
for mask,item in enumerate(old['global']['static_comparators']):
    check('same saved B2 shared static '+str(mask),before['constant_static_values'][mask]==item['value'])
row_reports=[]
for i,(row,previous) in enumerate(zip(before['rows'],old['rows'],strict=True)):
    check('same original observation '+str(i),row['packet_identity']==previous['packet_identity'])
    check('same original base '+str(i),cp['frozen_base_identity']==previous['base_identity'])
    qraw=bytes.fromhex(previous['action_values_public_projection']['data_hex'])
    check('same five public action-value words '+str(i),struct.pack('<5d',*row['action_values'])==qraw)
    check('same row NDU '+str(i),row['recursive_NDU']==previous['recursive_ndu'])
    check('same row external CE '+str(i),row['external_CE']==previous['machine_raw_log_external_ce'])
    old15=previous['static15'];hard15=next(v for v in row['hard_bundles'] if v['key']==['static',15])
    frac=lambda v:F(int(v['numerator']),int(v['denominator']))
    check('same exact hard static15 joint '+str(i),F(hard15['joint_exact'])==frac(old15['joint']))
    check('same exact hard static15 modalities '+str(i),tuple(F(v) for v in hard15['per_modality_exact'])==tuple(frac(v) for v in old15['per_modality']))
    gaps=[]
    for phase,endpoint in (('before',before),('after',after)):
        q=tuple(F.from_float(v) for v in endpoint['rows'][i]['action_values'])
        gap=q[0]-max(q[1:])
        check('Stop strictly best saved action '+str((i,phase)),gap>0)
        gaps.append({'phase':phase,'exact_saved_word_Stop_margin':str(gap),
                     'decimal':float(gap),'Stop_probability':endpoint['rows'][i]['routing_policy'][0]})
    row_reports.append({'row':i,'packet_identity':row['packet_identity'],
        'before_B2_coefficient_public_float_projections':previous['coefficient_public_float_projections'],
        'post_preference_words_not_in_small_export':True,'Stop_diagnostics':gaps})
answer={'schema':'ndu.supervised-once.prior-saved-value-comparison.v1','passed':True,
        'new_scientific_calls':0,'new_target_reads':0,'source_pins':inputs,'checks':checks,
        'rows':row_reports,'raw_word_equalities_are_saved_scalar_comparisons_not_IEEE_enclosures':True,
        'no_new_policy_or_objective_evaluation':True}
raw=(json.dumps(answer,sort_keys=True,indent=2)+'\n').encode()
path=ROOT/'PRIOR_SAVED_VALUE_COMPARISON.json'
with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
assert path.read_bytes()==raw
print(json.dumps({'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'checks':len(checks)}))
