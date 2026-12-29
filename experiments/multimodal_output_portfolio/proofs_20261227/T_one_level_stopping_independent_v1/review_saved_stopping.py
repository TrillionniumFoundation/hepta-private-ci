"""Read-only independent rational audit; no producer or proof-script import."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json

BASE = Path('/workspace/scratch/29c21622cfa1')
HERE = Path(__file__).resolve().parent
INPUT = BASE / 'repo_audit_text_block_actual_readonly_v2/actual_readback/ALL6_MODE_COMPLETE_OBJECTIVE_WORDS.json'
INPUT_SHA = '2ccfff5437e90bc496a68c0a9a3112c0e8ec17bcad553c8348081fe279b72410'
ORIGINAL_RESULT = BASE / 'root_T_stopping_bound_v1/RESULT.json'
RESULT_SHA = '97d237c1ce1f4175dcdaf24012d13c5b5a6e862e532aa20a4592f6724af56254'


def key(v):
    if type(v) is dict and set(v) == {'tuple'}:
        return tuple(key(x) for x in v['tuple'])
    if type(v) in (str, int):
        return v
    raise ValueError('Bounded retained mapping key')


def mapping(v):
    if type(v) is not dict or set(v) != {'dict_items'}:
        raise ValueError('Original explicit mapping projection')
    pairs = [(key(k), x) for k, x in v['dict_items']]
    if len(dict(pairs)) != len(pairs):
        raise ValueError('Unique original mapping keys')
    return dict(pairs)


def tup(v):
    if type(v) is not dict or set(v) != {'tuple'}:
        raise ValueError('Original tuple projection')
    return tuple(v['tuple'])


def rational(v):
    if type(v) is dict and set(v) == {'numerator', 'denominator'}:
        return F(int(v['numerator']), int(v['denominator']))
    if type(v) is dict and set(v) == {'f64_hex', 'raw_le_hex'}:
        raw = bytes.fromhex(v['raw_le_hex'])
        if len(raw) != 8:
            raise ValueError('One saved IEEE word')
        n = int.from_bytes(raw, 'little'); e = (n >> 52) & 2047
        m = n & ((1 << 52) - 1); sign = -1 if n >> 63 else 1
        if e == 2047:
            raise ValueError('Finite value operands required')
        if e == 0:
            return F(sign*m, 1 << 1074)
        n = sign*((1 << 52)+m); s=e-1075
        return F(n << s) if s >= 0 else F(n, 1 << -s)
    raise ValueError('Exact saved rational or IEEE operand')


def q(v):
    return {'numerator': str(v.numerator), 'denominator': str(v.denominator)}


def main():
    raw = INPUT.read_bytes(); original = ORIGINAL_RESULT.read_bytes()
    if len(raw) != 1242395 or hashlib.sha256(raw).hexdigest() != INPUT_SHA:
        raise ValueError('Exact original complete objective projection')
    if hashlib.sha256(original).hexdigest() != RESULT_SHA:
        raise ValueError('Published stopping result identity')
    modes = mapping(json.loads(raw)); result = json.loads(original)
    checks = []
    def check(name, condition):
        checks.append({'name': name, 'passed': bool(condition)})
        if not condition:
            raise ValueError(name)
    reported = {(r['family'], r['row'], r['action']): r for r in result['rows']}
    out = []
    paths = {(), ((1,-1),), ((1,1),), ((2,-1),), ((2,1),)}
    for family in ('zero_T', 'shared_T'):
        dynamic = mapping(modes[family+'_dynamic'])
        static = mapping(modes[family+'_static'])
        dr = tup(dynamic['rows']); sr = tup(static['rows'])
        check(family+':exactN2', len(dr) == len(sr) == 2)
        for i, (de, se) in enumerate(zip(dr, sr)):
            d = mapping(de); s = mapping(se)
            check(family+':rowIdentity'+str(i), d['ordinal'] == s['ordinal'] == i)
            gross = {k: rational(v) for k,v in mapping(d['gross_exact']).items()}
            sgross = {k: rational(v) for k,v in mapping(s['gross_exact']).items()}
            terms = {k: rational(v) for k,v in mapping(d['terminal_values']).items()}
            st = {k: rational(v) for k,v in mapping(s['terminal_values']).items()}
            check(family+':oneLevelDomain'+str(i), set(gross) == set(terms) == paths and set(sgross) == set(st) == {()})
            check(family+':sameRootGross'+str(i), gross[()] == sgross[()])
            check(family+':sameRootTerminalWordValue'+str(i), terms[()] == st[()])
            steps = mapping(d['fresh_native_steps'])
            check(family+':exactActions'+str(i), set(steps) == {1,2})
            for a in (1,2):
                label=f'{family}:{i}:{a}'
                step=mapping(steps[a]); scalar_rows=tup(step['scalar_steps'])
                check(label+':oneScalar', len(scalar_rows) == 1)
                scalar=mapping(scalar_rows[0]); fee_rows=tup(step['current_fees'])
                check(label+':oneOutsideFee', len(fee_rows) == 1)
                # Bind the actual saved fee, not a new machine multiplication.
                check(label+':actualRefineFeeWord', fee_rows[0]['raw_le_hex'] == '3cdf4f8d976e823f')
                c=rational(fee_rows[0]); w0=rational(scalar['complement']); w1=rational(scalar['probability_plus'])
                rho,kappa,A=map(rational,tup(scalar['coefficients']))
                check(label+':positiveLawAndDriver', w0>0 and w1>0 and rho>0 and kappa>=0 and A>=0)
                children=(((a,-1),),((a,1),))
                mu=(w0*terms[children[0]]+w1*terms[children[1]])/(w0+w1)
                upper=max(F(),mu/(1+rho))-c
                margin=terms[()]-upper
                exact_e=gross[()]-F(1,200)
                exact_mu=(w0*(gross[children[0]]-F(1,200))+w1*(gross[children[1]]-F(1,200)))/(w0+w1)
                exact_upper=max(F(),exact_mu/(1+rho))-F(9,1000)
                exact_margin=exact_e-exact_upper
                gross_gap=min(gross[()]-gross[k] for k in children)
                check(label+':strictAllThree', margin>0 and exact_margin>0 and gross_gap>0)
                p=reported[family,i,a]
                check(label+':savedMean', mu==rational(p['saved_leaf_reference']['normalized_mean']))
                check(label+':savedUpper', upper==rational(p['saved_leaf_reference']['continuation_upper']))
                check(label+':savedMargin', margin==rational(p['saved_leaf_reference']['strict_emit_margin']))
                check(label+':normativeMean', exact_mu==rational(p['exact_quality_normative_fee_reference']['normalized_mean']))
                check(label+':normativeUpper', exact_upper==rational(p['exact_quality_normative_fee_reference']['continuation_upper']))
                check(label+':normativeMargin', exact_margin==rational(p['exact_quality_normative_fee_reference']['strict_emit_margin']))
                check(label+':exactGrossGap', gross_gap==rational(p['all_gross_continuation_payoffs_lower_by_at_least']))
                out.append({'family':family,'row':i,'action':a,'actual_fee':q(c),
                            'saved_leaf_margin':q(margin),'normative_margin':q(exact_margin),
                            'gross_decrease':q(gross_gap),'event_raw_mass':q(w0+w1)})
    check('allEightRows',len(out)==len(reported)==8)
    check('minimumSaved',min(rational(r['saved_leaf_margin']) for r in out)==rational(result['minimum_saved_leaf_emit_margin']))
    check('minimumNormative',min(rational(r['normative_margin']) for r in out)==rational(result['minimum_exact_quality_emit_margin']))
    check('minimumGross',min(rational(r['gross_decrease']) for r in out)==rational(result['minimum_gross_payoff_decrease']))
    output={'schema':'ndu.T.stopping.independent-saved-word-review.v1','passed':True,
            'checks':checks,'check_count':len(checks),'rows':out,
            'input_sha256':INPUT_SHA,'published_result_sha256':RESULT_SHA,
            'new_model_native_codec_LP_scoring_target_source_calls':0,
            'candidate_or_published_proof_functions_imported':0,
            'scope':'Fixed one-level saved development trees; normalized real-action control; no full-IEEE or unseen claim'}
    b=(json.dumps(output,sort_keys=True,indent=2)+'\n').encode()
    with (HERE/'SAVED_VALUE_REVIEW.json').open('xb') as f:
        f.write(b)
    print(json.dumps({'passed':True,'checks':len(checks),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'new_science':0},sort_keys=True))


if __name__=='__main__':
    main()
