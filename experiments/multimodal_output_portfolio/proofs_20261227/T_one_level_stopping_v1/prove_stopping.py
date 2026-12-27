"""Exact rational stopping dominance on the saved one-level T development trees.

This is a finite-tree value oracle for diagnosis, not a deployable label-free
critic. It does not execute a model, solver, native operator or target source.
"""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent/'repo_audit_text_block_actual_readonly_v2/actual_readback/ALL6_MODE_COMPLETE_OBJECTIVE_WORDS.json'
EXPECTED = {'bytes':1242395,'sha256':'2ccfff5437e90bc496a68c0a9a3112c0e8ec17bcad553c8348081fe279b72410'}

def decode(x):
    if isinstance(x,list): return [decode(v) for v in x]
    if not isinstance(x,dict): return x
    if 'dict_items' in x:
        rows=[(decode(k),decode(v)) for k,v in x['dict_items']]
        if len(dict(rows))!=len(rows): raise ValueError('Duplicate dictionary')
        return dict(rows)
    if 'tuple' in x: return tuple(decode(v) for v in x['tuple'])
    if 'f64_hex' in x:
        v=float.fromhex(x['f64_hex'])
        if struct.pack('<d',v).hex()!=x['raw_le_hex']: raise ValueError('F64 raw mismatch')
        return F.from_float(v)
    if set(x)=={'numerator','denominator'}: return F(int(x['numerator']),int(x['denominator']))
    if 'raw_hex' in x: return x  # Array operands are not used by this rational proof.
    return {k:decode(v) for k,v in x.items()}

def encode(x):
    if isinstance(x,F): return {'numerator':str(x.numerator),'denominator':str(x.denominator)}
    if isinstance(x,(tuple,list)): return [encode(v) for v in x]
    if isinstance(x,dict): return {str(k):encode(v) for k,v in x.items()}
    return x

def main():
    raw=SOURCE.read_bytes()
    if {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}!=EXPECTED: raise ValueError('Frozen complete T words')
    modes=decode(json.loads(raw)); rows=[]
    for family in ('zero_T','shared_T'):
        dynamic=modes[family+'_dynamic']; static=modes[family+'_static']
        for row in dynamic['rows']:
            ordinal=row['ordinal']; paired=static['rows'][ordinal]
            if row['gross_exact'][()]!=paired['gross_exact'][()]: raise ValueError('Same actual root output required')
            for action, step in row['fresh_native_steps'].items():
                scalar=step['scalar_steps'][0]
                q,p=scalar['complement'],scalar['probability_plus']
                rho,kappa,A=scalar['coefficients']
                if not(q>0 and p>0 and rho>0 and kappa>=0 and A>=0): raise ValueError('Monotone cubic reference')
                paths=(((action,-1),),((action,1),))
                # First reference: the saved leaf F64 words, as exact reals.
                emitter=row['terminal_values'][()]
                children=tuple(row['terminal_values'][s] for s in paths)
                mean=(q*children[0]+p*children[1])/(q+p)
                outside=F.from_float(18*.0005)
                upper=max(F(),mean/(1+rho))-outside
                gap=emitter-upper
                # Second reference: exact saved quality and exact normative fees.
                real_emitter=row['gross_exact'][()]-F(10,2000)
                real_children=tuple(row['gross_exact'][s]-F(10,2000) for s in paths)
                real_mean=(q*real_children[0]+p*real_children[1])/(q+p)
                real_upper=max(F(),real_mean/(1+rho))-F(18,2000)
                real_gap=real_emitter-real_upper
                gross_gap=min(row['gross_exact'][()]-row['gross_exact'][s] for s in paths)
                if not(gap>0 and real_gap>0 and gross_gap>0): raise ValueError('Strict stopping dominance required')
                rows.append({'family':family,'row':ordinal,'action':action,
                    'raw_law':(q,p),'rho_kappa_A':(rho,kappa,A),
                    'saved_leaf_reference':{'emitter':emitter,'normalized_mean':mean,'continuation_upper':upper,'strict_emit_margin':gap},
                    'exact_quality_normative_fee_reference':{'emitter':real_emitter,'normalized_mean':real_mean,'continuation_upper':real_upper,'strict_emit_margin':real_gap},
                    'all_gross_continuation_payoffs_lower_by_at_least':gross_gap})
    if len(rows)!=8: raise ValueError('All two actions, two rows, two owners')
    result={'schema':'ndu.T.exact-stopping-dominance.v1','passed':True,'input':EXPECTED,
        'finite_C0_locations':len(rows),'exact_rational_only':True,
        'new_model_LP_codec_score_native_target_calls':0,
        'minimum_saved_leaf_emit_margin':min(r['saved_leaf_reference']['strict_emit_margin'] for r in rows),
        'minimum_exact_quality_emit_margin':min(r['exact_quality_normative_fee_reference']['strict_emit_margin'] for r in rows),
        'minimum_gross_payoff_decrease':min(r['all_gross_continuation_payoffs_lower_by_at_least'] for r in rows),
        'optimal_normalized_action_distribution_at_all_four_roots':'pure Emit',
        'outer_context_CE_monotone':True,
        'static_avoids_one_normative_root_unit':F(1,2000),
        'deployment_uses_targets':False,'this_is_a_saved_development_oracle_not_a_deployed_critic':True,
        'claim':'Under the fixed real C0 profile and normalized action probabilities, all continuation actions are strictly dominated. Raw saved log-mass behavior is not silently normalized.',
        'unseen_generalization_or_arbitrary_horizon_proved':False,
        'rows':rows}
    (ROOT/'RESULT.json').write_text(json.dumps(encode(result),ensure_ascii=False,indent=2,sort_keys=True)+'\n')
    print(json.dumps({'passed':True,'locations':8,'minimum_emit_margin':float(result['minimum_saved_leaf_emit_margin']),'minimum_gross_decrease':float(result['minimum_gross_payoff_decrease']),'new_scientific_calls':0}))

if __name__=='__main__': main()
