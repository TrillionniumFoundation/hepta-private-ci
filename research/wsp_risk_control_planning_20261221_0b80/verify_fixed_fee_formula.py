"""Compare the closed formula with prior exact mixture results, without DP."""
import hashlib,json
from fractions import Fraction as F
from pathlib import Path
r=Path(__file__).resolve().parent
new_raw=(r/'Fixed_Fee_CVaR_Threshold_Exact.json').read_bytes()
old_raw=(r/'Risk_Case_Exact.json').read_bytes()
new,old=json.loads(new_raw),json.loads(old_raw)
checks=[]
for row in new['rows']:
    saved=old['laws'][row['law']]['whole_episode_mixtures']
    assert len(row['mixtures'])==len(saved)==5
    for n,o in zip(row['mixtures'],saved):
        assert F(n['t'])==F(o['candidate_probability'])
        assert F(n['cvar95']['exact'])==F(o['cvar95_loss']['exact'])
        checks.append({'law':row['law'],'t':n['t'],'exact_equal':True})
x={'schema':'wsp.fixed-fee-closed-form-readback.v1',
   'formula_result_sha256':hashlib.sha256(new_raw).hexdigest(),
   'saved_mixture_sha256':hashlib.sha256(old_raw).hexdigest(),
   'checks':checks,'all_exact':True,'new_Actor':0,'new_DP':0,
   'preliminary_readback_failure':'An initial metadata parser passed the {display,exact} CVaR object to Fraction and raised TypeError before writing a result. This readback selects its existing exact member; scientific inputs and formula outputs are unchanged.'}
p=r/'Fixed_Fee_CVaR_Threshold_Verification.json'
with p.open('x') as f:f.write(json.dumps(x,indent=2,sort_keys=True)+'\n')
print(json.dumps({'checks':len(checks),'all_exact':True,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}))
