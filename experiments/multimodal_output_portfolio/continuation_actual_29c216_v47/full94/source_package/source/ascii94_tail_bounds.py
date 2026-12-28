"""Bounded saved-word-real omission bounds; never a model/codec/CE evaluator.

This new library compares full94 with a declared fixed two-element conditional
support AT THE SAME owner/law/fees. It does not certify an old F64 CE program.
Callers must bind actual source/owner/payoff originals before using a return.
No caller, scientific execution or numeric qualification is included here.
"""
from fractions import Fraction
import re

PROFILE = 'ndu.full94.fixed-two-support.word-real-error-bounds.v1'
BITS = 192
SCALE = 1 << BITS
TAYLOR_DEGREE = 16
LOWER_SQUARES = 10
WORD_BITS = 1200
RATIONAL_BITS = 8192
MAX_WORK_INTEGER_BITS = 2048
ETA = Fraction(4)
KEYS = (('stop',),) + tuple(('paid', m, s) for m in range(4) for s in (-1, 1))


def _need(ok, message):
    if not ok:
        raise ValueError(message)


def _integer(value):
    _need(type(value) is int and value.bit_length() <= MAX_WORK_INTEGER_BITS,
          'Fixed work-integer bit envelope')
    return value


def _rational(value, *, input_value=False):
    limit = WORD_BITS if input_value else RATIONAL_BITS
    _need(type(value) is Fraction and max(abs(value.numerator).bit_length(),
          value.denominator.bit_length()) <= limit, 'Finite exact rational bit envelope')
    return value


def _ceil_div(n, d):
    _integer(n); _integer(d)
    _need(n >= 0 and d > 0, 'Nonnegative numerator and positive denominator')
    return _integer((n + d - 1) // d)


def _pin(value):
    _need(type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None,
          'Explicit actual retained-value identity')
    return value


def word_real(word):
    """Exact finite binary64 word interpretation using integer fields only."""
    _need(type(word) is str and re.fullmatch('[0-9a-f]{16}', word) is not None,
          'Canonical complete F64 word')
    bits = int(word, 16); exponent = (bits >> 52) & 2047; mantissa = bits & ((1 << 52)-1)
    _need(exponent != 2047, 'Finite F64 word only')
    if exponent:
        mantissa += 1 << 52
        power = exponent - 1023 - 52
    else:
        power = -1074
    numerator = -mantissa if bits >> 63 else mantissa
    value = Fraction(numerator << power, 1) if power >= 0 else Fraction(numerator, 1 << (-power))
    _rational(value, input_value=True)
    _need(abs(value) <= 256, 'Original declared bounded-logit word domain')
    return value


def _gap_grid(gap):
    _rational(gap, input_value=True)
    _need(0 <= gap <= 512, 'Nonnegative anchored logit gap')
    n = _integer(gap.numerator * SCALE)
    d = _integer(gap.denominator)
    return n // d, _ceil_div(n, d)


def _negative_exp_upper(gap_down):
    """ceil_Q(1 / floor-positive-Taylor(exp(gap_down/Q)))."""
    _need(type(gap_down) is int and 0 <= gap_down <= 512*SCALE, 'Fixed dyadic gap')
    term = SCALE; total = SCALE; terms = [term]
    for k in range(1, TAYLOR_DEGREE + 1):
        term = _integer(term * gap_down) // (SCALE*k)
        total = _integer(total + term); terms.append(term)
    upper = min(SCALE, _ceil_div(SCALE*SCALE, total))
    return upper, tuple(terms)


def _negative_exp_lower(gap_up):
    """floor_Q((1-gap_up/(1024Q))**1024), with every square downward."""
    _need(type(gap_up) is int and 0 <= gap_up <= 512*SCALE, 'Fixed dyadic gap')
    base = SCALE - _ceil_div(gap_up, 1024)
    powers = [base]
    for _ in range(LOWER_SQUARES):
        base = _integer(base*base) // SCALE; powers.append(base)
    # 1-x <= exp(-x) is a second independent lower bound.
    lower = max(0, SCALE-gap_up, base)
    return lower, tuple(powers)


def tail_bound(logit_words, support):
    """Actual saved words -> a rigorous upper bound on omitted prior mass.

No ranking selects support here. An arbitrary predeclared pair is accepted;
after an update it need not remain the highest pair. All 94 logit words enter.
"""
    _need(type(logit_words) is tuple and len(logit_words) == 94, 'All 94 original logit words')
    _need(type(support) is tuple and len(support) == 2 and len(set(support)) == 2
          and all(type(c) is int and 33 <= c <= 126 for c in support), 'Two fixed ASCII support codes')
    values = tuple(word_real(w) for w in logit_words)
    anchor = max(values); inside = {c-33 for c in support}
    rows = []; outside_upper = 0; inside_lower = 0
    for i, value in enumerate(values):
        down, up = _gap_grid(anchor-value)
        upper, terms = _negative_exp_upper(down)
        if i in inside:
            lower, powers = _negative_exp_lower(up)
            inside_lower += lower
        else:
            lower, powers = None, ()
            outside_upper += upper
        rows.append({'ascii':33+i, 'word':logit_words[i], 'inside':i in inside,
            'gap_down_Q192':down, 'gap_up_Q192':up, 'positive_Taylor_terms_down_Q192':terms,
            'negative_exp_upper_Q192':upper, 'power_lower_sequence_Q192':powers,
            'negative_exp_lower_Q192':lower})
    _need(outside_upper > 0, 'Positive conservative omitted mass bound')
    tau = min(SCALE, _ceil_div(outside_upper*SCALE, outside_upper+inside_lower))
    return {'profile':PROFILE, 'logit_words':logit_words, 'support':support,
        'anchor_word_index':values.index(anchor), 'rows':tuple(rows),
        'outside_exp_upper_Q192':outside_upper, 'inside_exp_lower_Q192':inside_lower,
        'tau_upper_Q192':tau, 'tau_upper':Fraction(tau,SCALE),
        'precision_bits':BITS, 'positive_Taylor_degree':TAYLOR_DEGREE,
        'lower_squarings':2*LOWER_SQUARES, 'transcendental_library_calls':0,
        'semantic':'exact real softmax of the supplied finite F64 words; fixed support'}


def _terminal_error(tau, payoffs):
    _need(type(payoffs) is tuple and len(payoffs) == 94, 'Complete exact hard payoff table')
    for value in payoffs:
        _rational(value, input_value=True)
        _need(0 <= value <= 1, 'Common gross terminal payoff box')
    oscillation = max(payoffs)-min(payoffs)
    # e^4 < 55, proved in UNIFORM_ERROR_PROPAGATION_ZH.md, so
    # log(1+tau*(exp(4*r)-1))/4 <= 27*r*tau/2 for 0<=r<=1.
    error = _rational(min(oscillation, Fraction(27,2)*oscillation*tau))
    return {'oscillation':oscillation, 'absolute_error_upper':error,
        'constant_payoff_identity_used':oscillation == 0,
        'bound_kind':'same-owner normalized full94 versus conditional fixed-two CE; eta=4'}


def c0_uniform_bound(parameters):
    """Common [0,1]^2 bound, exact raw-weight normalization, fixed equal fee."""
    required = {'source_identity','rho','kappa','A','raw_weights','increment_span','common_terminal_fee'}
    _need(type(parameters) is dict and set(parameters) == required, 'Complete fixed C0 parameters')
    _pin(parameters['source_identity'])
    rho, kappa, A, d, fee = (_rational(parameters[k],input_value=True)
        for k in ('rho','kappa','A','increment_span','common_terminal_fee'))
    weights = parameters['raw_weights']
    _need(type(weights) is tuple and len(weights) == 2, 'Two original raw event weights')
    q, p = (_rational(v,input_value=True) for v in weights)
    a = _rational(1+rho)
    _need(a > 0 and kappa >= 0 and d > 0 and q > 0 and p > 0 and fee >= 0,
          'Fixed globally invertible cubic, positive law/span and common fee')
    total = _rational(q+p); wm = _rational(q/total); wp = _rational(p/total)
    qbar = _rational(min(2*abs(A)/(d*d), 4*abs(A)/(5*d)))
    L = _rational((1+2*max(Fraction(0),qbar-min(wm,wp)))/a)
    return {'parameters':dict(parameters), 'a':a, 'normalized_weights':(wm,wp),
        'qbar_safe':qbar, 'L_infinity':L, 'whole_box_child_monotone_sufficient':qbar <= min(wm,wp),
        'domain':((Fraction(0),Fraction(1)),)*2,
        'fee_scope':'same common terminal fee in both branches and in both compared graphs',
        'a_semantic':'exact 1+rho_word, not the pre-rounded Python coefficient word',
        'IEEE_error_bound_claimed':False}


def fixed_n2_omission_bounds(rows, c0_parameters):
    """Full finite graph payoff-difference bound. Library; no normal launcher.

Requires actual complete same-owner table/law/source binding by the caller.
This does not independently prove that supplied hashes describe those values.
All transcripts are returned for durable external retention, without clipping
actual values. A failure is terminal; no precision/degree/matrix adaptation.
"""
    _need(type(rows) is tuple and len(rows) == 2 and type(c0_parameters) is tuple
          and len(c0_parameters) == 2, 'Exactly two declared N2 rows')
    node_returns=[]; c0_returns=[]; row_errors=[]
    for i, nodes in enumerate(rows):
        _need(type(nodes) is tuple and len(nodes) == 9 and type(c0_parameters[i]) is tuple
              and len(c0_parameters[i]) == 4, 'Complete Stop/eight children and four C0 contexts')
        local=[]
        for key, node in zip(KEYS,nodes):
            _need(type(node) is dict and set(node) == {'key','source_identity','logit_words','support','payoffs'}
                  and node['key'] == key, 'Exact ordered same-owner node record')
            _pin(node['source_identity'])
            table=node['payoffs']
            _need(type(table) is tuple and len(table) == 5, 'J and four complete gross payoff tables')
            tail=tail_bound(node['logit_words'],node['support'])
            columns=tuple(_terminal_error(tail['tau_upper'],v) for v in table)
            item={'row':i,'key':key,'source_identity':node['source_identity'],
                  'tail':tail,'columns':columns}
            node_returns.append(item); local.append(columns)
        branches=[local[0][0]['absolute_error_upper']]
        for m,parameters in enumerate(c0_parameters[i]):
            bound=c0_uniform_bound(parameters); c0_returns.append({'row':i,'mode':m,**bound})
            child=max(local[1+2*m][0]['absolute_error_upper'],local[2+2*m][0]['absolute_error_upper'])
            branches.append(_rational(bound['L_infinity']*child))
        row_errors.append((max(branches),*(max(v[c]['absolute_error_upper'] for v in local) for c in range(1,5))))
    whole=tuple(max(row[c] for row in row_errors) for c in range(5))
    return {'profile':PROFILE,'node_returns':tuple(node_returns),'c0_returns':tuple(c0_returns),
        'row_bounds':tuple(row_errors),'whole_J_H_absolute_error_upper':whole,
        'fixed_counts':{'nodes':18,'F64_words':1692,'payoff_values':8460,
          'positive_Taylor_steps':27072,'lower_squares':360,'C0_uniform_bounds':8},
        'outer_law_coefficients_and_all_fees_required_equal':True,
        'outer_J':'same fixed raw-log CE law; not normalized-J substitution',
        'IEEE_or_numerical_CE_error_included':False,'actual_source_binding_checked_here':False,
        'new_model_or_target_calls':0,'candidate_acceptance_implied':False}
