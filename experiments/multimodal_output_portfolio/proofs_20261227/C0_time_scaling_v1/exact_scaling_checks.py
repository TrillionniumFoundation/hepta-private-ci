"""Exact calculations on saved C0 words; no model or target-source calls."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import struct

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'repo_audit_text_block_actual_readonly_v2/actual_readback/ALL6_MODE_COMPLETE_OBJECTIVE_WORDS.json'
PIN = {'bytes':1242395,'sha256':'2ccfff5437e90bc496a68c0a9a3112c0e8ec17bcad553c8348081fe279b72410'}

def decode(x):
    if isinstance(x,list): return [decode(v) for v in x]
    if not isinstance(x,dict): return x
    if 'dict_items' in x:
        rows=[(decode(k),decode(v)) for k,v in x['dict_items']]
        answer=dict(rows); assert len(answer)==len(rows)
        return answer
    if 'tuple' in x: return tuple(decode(v) for v in x['tuple'])
    if 'f64_hex' in x:
        v=float.fromhex(x['f64_hex'])
        assert struct.pack('<d',v).hex()==x['raw_le_hex']
        return F.from_float(v)
    if set(x)=={'numerator','denominator'}: return F(int(x['numerator']),int(x['denominator']))
    return {k:decode(v) for k,v in x.items()}

def encode(x):
    if isinstance(x,F): return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
    if isinstance(x,(list,tuple)): return [encode(v) for v in x]
    if isinstance(x,dict): return {str(k):encode(v) for k,v in x.items()}
    return x

def multiply(a,b):
    result=[F()]*(len(a)+len(b)-1)
    for i,x in enumerate(a):
        for j,y in enumerate(b): result[i+j]+=x*y
    return tuple(result)

def gate(weights,increments,rho,kappa,amplitude):
    assert min(weights)>0 and rho>=0 and kappa>=0 and amplitude>=0
    p=tuple(w/sum(weights,F()) for w in weights)
    d=increments[1]-increments[0]; assert d!=0
    sharp=27*min(p)**2*d**2-16*amplitude**2
    return {'normalized_weights':p,'increment_difference':d,'coefficients':(rho,kappa,amplitude),
        'sharp_squared_margin':sharp,'conservative_margin':min(p)*abs(d)-amplitude,
        'all_real_children_monotone':sharp>=0,
        'sup_norm_lipschitz':1/(1+rho) if sharp>=0 else None,
        'law_and_coefficients_fixed':True,'IEEE_or_full_neural_graph_bound':False}

def main():
    raw=SOURCE.read_bytes()
    assert {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}==PIN
    saved=decode(json.loads(raw))
    factor=multiply(multiply((-F(1,3),F(1)),(-F(1,3),F(1))),(F(4,3),-F(1)))
    assert factor==(F(4,27),-F(1),F(2),-F(1))
    rows=[]
    for family in ('zero_T','shared_T'):
        for row in saved[family+'_dynamic']['rows']:
            for action,step in row['fresh_native_steps'].items():
                c=step['scalar_steps'][0]
                proof=gate((c['complement'],c['probability_plus']),c['increments'],*c['coefficients'])
                assert proof['sharp_squared_margin']>0
                rows.append({'family':family,'ordinal':row['ordinal'],'action':action,'fixed_real_operator':proof})
    assert len(rows)==8
    extended=gate((F(1,2),F(1,2)),(-F(1),F(1)),F(1,10),F(),F(11,10))
    assert extended['conservative_margin']<0<extended['sharp_squared_margin']
    scaling=[]
    for n in (1,2,4,8,16,32,64,128,256):
        h=F(1,n);fixed=F(1,2**n);scaled=(1/(1+h))**n
        assert scaled>F(1,3) and fixed<=scaled
        scaling.append({'steps':n,'h':h,'fixed_rho_1_value':fixed,'rho_h_equals_h_value':scaled,
                        'fixed_physical_horizon':F(1),'terminal':F(1)})
    result={'schema':'ndu.two-atom.time-scaling-exact.v1','passed':True,
        'source':PIN,'source_role':'already_saved_development_reference',
        'derivative_maximum_polynomial_identity':factor,'saved_fixed_operator_locations':rows,
        'all_8_global_real_operator_gates_passed':True,'strict_extension_example':extended,
        'extension_example_is_outside_current_frozen_amplitude_cap':True,
        'constant_terminal_scaling':scaling,
        'analytic_claims_rely_on_companion_proofs_not_finite_grid':True,
        'new_model_encoder_LP_native_codec_target_source_calls':0,
        'current_frozen_experiment_time_scale_changed':False,'global_actual_model_convergence_claimed':False}
    with (HERE/'RESULT.json').open('x') as stream:
        stream.write(json.dumps(encode(result),ensure_ascii=False,sort_keys=True,indent=2)+'\n')
    print(json.dumps({'passed':True,'fixed_operator_locations':len(rows),'constant_terminal_meshes':len(scaling),
        'minimum_sharp_margin':float(min(r['fixed_real_operator']['sharp_squared_margin'] for r in rows)),
        'new_scientific_calls':0}))

if __name__=='__main__': main()
