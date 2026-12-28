"""Eight predeclared pure-source cases. No model/codec/native/RNG source calls."""
from bisect import bisect_right
from fractions import Fraction
from . import contract as C
from .prepare import prepare_log_words, prepare_event_words
from .law import validate, draw, locate, allocate
from .error_bounds import ce_eta4_law_error, c0_common_constants, c0_error, preserved_improvement

ZERO = '0000000000000000'
LOW = '00000000000070c0'
HIGH = '0000000000007040'
QWORD = '000000000000e83f'
PWORD = '000000000000d03f'
HALF = '000000000000e03f'
CONTEXT = {k: format(i+1, '064x') for i, k in enumerate(C.CONTEXT_KEYS)}


def run(retain, guard):
    results = []; prepared = []
    def unit(name, request, fn):
        guard(); C.keep(retain, name+'.request', request)
        try:
            value = fn()
            C.keep(retain, name+'.return', value)
            results.append({'name': name, 'passed': True, 'value': value})
            return value
        except BaseException as exc:
            C.keep(retain, name+'.failure', {'type': type(exc).__name__, 'message': str(exc)})
            raise
    def check(condition, label):
        if not condition: raise AssertionError(label)
    def log_case(role, words, allowed=None):
        result = prepare_log_words(role, words, CONTEXT, allowed=allowed, retain=retain, guard=guard)
        prepared.append(result['value']['law'])
        return result['value']
    def uniform94():
        result = log_case('ascii94', (ZERO,)*94)
        law = result['law']; counts, _ = validate(law)
        check(C.unfrac(law['reference_to_ideal_TV_upper']) == 0, 'Exact exp(0) intervals')
        check(max(counts)-min(counts) <= 1 and len(counts) == 94, 'Uniform-law integer partition')
        return result
    unit('Q01_uniform94', {'words_le': [ZERO]*94}, uniform94)
    def wide94():
        result = log_case('ascii94', tuple(LOW if i%2 == 0 else HIGH for i in range(94)))
        bounds = result['law']['definition']['exp_bounds_q192_hex']
        check(all(int(bounds[i][0], 16) == 0 < int(bounds[i][1], 16) for i in range(0,94,2)),
              'Wide positive tails are bounded, not silently deleted')
        check(len(result['law']['counts_hex']) == 94 and all(int(x,16) >= 1 for x in result['law']['counts_hex']),
              'Complete finite support despite zero interval lower endpoints')
        return result
    unit('Q02_wide94', {'words_le': [LOW if i%2 == 0 else HIGH for i in range(94)]}, wide94)
    def action5():
        result = log_case('action', (ZERO,)*5, (True,)*5)
        off = result['law']['definition']['raw_CE_eta4_mass_offset_q192_hex']
        check(int(off[1],16) < 0, 'Raw log-mass offset is not normalized CE')
        return result
    unit('Q03_action5_mass', {'words_le': [ZERO]*5, 'allowed': [True]*5}, action5)
    def masked():
        result = log_case('action', (ZERO,None,ZERO,None,None), (True,False,True,False,False))
        law = result['law']; counts, _ = validate(law)
        check(law['labels'] == ['stop','I'] and counts == (C.M//2,C.M//2), 'Input-only mask and exact halves')
        return result
    unit('Q04_action_mask', {'words_le': [ZERO,None,ZERO,None,None]}, masked)
    def event():
        result = prepare_event_words(QWORD,PWORD,CONTEXT,retain=retain)
        law = result['value']['law']; prepared.append(law)
        counts, _ = validate(law)
        check(counts == (3*C.M//4-1,C.M//4+1), 'Mandatory-one event allocation')
        check(C.unfrac(law['machine_to_reference_TV_exact']) == Fraction(1,C.M), 'Exact finite event TV')
        return result['value']
    unit('Q05_original_event_words', {'q_le': QWORD, 'p_le': PWORD}, event)
    def edges():
        all_returns = []; draws = []
        for law in prepared:
            counts, cuts = validate(law)
            row = []
            for i in range(len(counts)):
                for u in (cuts[i],cuts[i+1]-1):
                    got = locate(cuts,u)
                    check(got == i == bisect_right(cuts,u)-1, 'Exact half-open interval edge')
                    row.append({'u_hex':format(u,'x'),'index':got})
            all_returns.append({'law':law['identity'],'edge_returns':row})
            for u in (0,C.M-1):
                draws.append(draw(law,u.to_bytes(16,'big'),retain=retain))
        check(sum(len(x['edge_returns']) for x in all_returns)==394 and len(draws)==10,
              'Fixed exhaustive partition edges plus complete draw calls')
        return {'partition_edge_returns':all_returns,'complete_draw_returns':draws,
                'random_generator_calls':0,'uniformity_not_empirically_tested':True}
    unit('Q06_partition_edges', {'law_identities':[x['identity'] for x in prepared]}, edges)
    def rejections():
        bad = dict(prepared[0]); bad['random_bits']=64
        cases = (
            ('NaN word', lambda: prepare_log_words('ascii94',('000000000000f87f',)+(ZERO,)*93,
                CONTEXT,retain=retain,guard=guard)),
            ('wire complement mismatch', lambda: prepare_event_words(HALF,PWORD,CONTEXT,retain=retain)),
            ('short random word', lambda: draw(prepared[0],bytes(15),retain=retain)),
            ('changed law identity', lambda: draw(bad,bytes(16),retain=retain)),
            ('Stop excluded', lambda: prepare_log_words('action',(None,ZERO,None,None,None),
                CONTEXT,allowed=(False,True,False,False,False),retain=retain,guard=guard)),
            ('zero reference weight', lambda: allocate('event',C.EVENTS,(0,1),CONTEXT,
                interval_tv=Fraction(),extra={})),
        )
        out=[]
        for label,fn in cases:
            try: fn()
            except (ValueError,TypeError) as exc:
                out.append({'case':label,'expected_rejection':True,'type':type(exc).__name__,'message':str(exc)})
            else: raise AssertionError('Missing fixed rejection: '+label)
        return out
    unit('Q07_six_rejections', {'cases':6,'no_retry_or_precision_escalation':True}, rejections)
    def propagation():
        ce0=ce_eta4_law_error(Fraction(1,8),Fraction())
        constants=c0_common_constants(Fraction(21,20),Fraction(1,32),Fraction(1,4),
            Fraction(1),Fraction(2),Fraction(1,4))
        value=c0_error(Fraction(1,10),Fraction(1,128),a=Fraction(21,20),kappa=Fraction(),
            amplitude=Fraction(),width=Fraction(1),span=Fraction(2),min_probability=Fraction(1,4))
        result=preserved_improvement(Fraction(3,4),Fraction(2,3),Fraction(1,100),Fraction(1,100))
        check(ce0==0 and constants['q_safe']==Fraction(1,10)
              and constants['child_sup_lipschitz']==Fraction(20,21)
              and value==Fraction(23,224) and result['gap_lower']==Fraction(19,300), 'Exact rational propagation identities')
        return {'zero_width_CE_error':C.frac(ce0),'q_safe':C.frac(constants['q_safe']),
            'L':C.frac(constants['child_sup_lipschitz']),'C0_error':C.frac(value),
            'gap_lower':C.frac(result['gap_lower']),'strict_improvement':result['strict_improvement_proved_under_bound_premises'],
            'all_common_domain_and_same_source_premises_still_required':True}
    unit('Q08_rational_error_budget', {'source':'synthetic rational identities, not an actual NDU endpoint'}, propagation)
    counts={k:0 for k in C.COUNTS};ops=0
    for item in results[:4]:
        value=item['value'];ops+=value['math_ops']
        for key in counts:counts[key]+=value['math_counts'][key]
    check(counts=={'exp_intervals':195,'exp_points':390,'log_intervals':4,'log_points':8,'ln2_series':4}
          and ops<=400000 and len(results)==8, 'Fixed pure qualification arithmetic closure')
    return {'schema':C.PROFILE+'.qualification','passed':True,'groups':results,
        'strict_math_counts':counts,'strict_math_ops':ops,'accepted_laws':5,
        'complete_draw_calls':10,'partition_edge_returns':394,'expected_rejections':6,
        'models':0,'targets':0,'codecs':0,'native':0,'system_random_calls':0,
        'GC_adapter_executed':False,'scope':'fixed arithmetic/source qualification only'}
