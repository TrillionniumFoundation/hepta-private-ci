"""Source-only design, not a qualified primitive or experiment entry point.

Only AST parsing is authorized for this package. A future caller must retain
and admit the full original graph, path table, source, row and fee identities.
"""
import math

ETA = 4.0
SPAN = 1.35
PARAMETERS = 115
BOX = 4.0
MAX_STEP = 1.0 / 16.0
ARMIJO = 1.0 / 4.0


def finite_vector(values, size):
    values = tuple(values)
    if len(values) != size or any(type(x) is not float or not math.isfinite(x)
                                  for x in values):
        raise ValueError("Complete finite binary64 vector required")
    return values


def softmax_words(logs):
    logs = tuple(logs)
    finite_vector(logs, len(logs))
    if not logs:
        raise ValueError("Empty support")
    origin = max(logs)
    terms = tuple(math.exp(x - origin) for x in logs)
    total = math.fsum(terms)
    out = tuple(x / total for x in terms)
    if not all(math.isfinite(x) and x > 0.0 for x in out):
        raise ArithmeticError("Positive support lost; do not clip")
    return out


def row_gradient(nodes, paths):
    """nodes use original features[22], sigmoid[5], prior[5].

    The 21 paths carry tag, steps ((node_path, action),...), log_probability
    and net_value. Do not reconstruct hard bytes, terminal values or fees.
    This is the real derivative formula evaluated in unqualified binary64.
    """
    if set(nodes) != {"", "0", "1", "2", "3"} or len(paths) != 21:
        raise ValueError("Complete H2 decision graph and path support")
    expected = {"S"} | {str(a)+"S" for a in range(4)} | {
        str(a)+str(b) for a in range(4) for b in range(4)}
    if {p['tag'] for p in paths} != expected:
        raise ValueError("Missing or duplicate path")
    logs = finite_vector((p['log_probability'] for p in paths),21)
    net = finite_vector((p['net_value'] for p in paths),21)
    alpha = softmax_words(logs)
    beta = softmax_words(tuple(l-ETA*v for l,v in zip(logs,net)))
    path_bars = tuple((a-b)/ETA for a,b in zip(alpha,beta))
    accum = {n: [[] for _ in range(5)] for n in nodes}
    for p,bar in zip(paths,path_bars):
        expected_steps = []
        prefix = ''
        for ch in p['tag']:
            action = 0 if ch == 'S' else int(ch)+1
            expected_steps.append((prefix,action))
            if ch != 'S':
                prefix += ch
        if tuple(p['steps']) != tuple(expected_steps):
            raise ValueError("Path order differs from the original tag")
        for n,a in expected_steps:
            accum[n][a].append(bar)
    contributions = [[] for _ in range(PARAMETERS)]
    all_bars = {}
    for name in ('','0','1','2','3'):
        node = nodes[name]
        features = finite_vector(node['features'],22)
        sig = finite_vector(node['sigmoid'],5)
        prior = finite_vector(node['prior'],5)
        if not all(0.0 < x < 1.0 for x in sig):
            raise ValueError("Open sigmoid domain required")
        if not all(0.0 < x <= 1.0 for x in prior):
            raise ValueError("Positive admitted original policy required")
        selected = tuple(math.fsum(v) for v in accum[name])
        total = math.fsum(selected)
        logit_bar = tuple(v-p*total for v,p in zip(selected,prior))
        affine_bar = tuple(ETA*SPAN*s*(1.0-s)*b for s,b in zip(sig,logit_bar))
        for a,bar in enumerate(affine_bar):
            for j,feature in enumerate(features):
                contributions[a*22+j].append(bar*feature)
            contributions[110+a].append(bar)
        all_bars[name] = {'selected_path_bars':selected,
                         'logit_bars':logit_bar,'affine_bars':affine_bar}
    gradient = finite_vector((math.fsum(v) for v in contributions),115)
    return {'gradient':gradient,'path_prior':alpha,'path_posterior':beta,
            'path_log_bars':path_bars,'node_bars':all_bars,
            'scope':'unqualified policy-only binary64 implementation'}


def context_gradient(row_gradients, original_hard_context_posterior):
    """Posterior is a NEW retained hard-context return, never an NDU one."""
    if len(row_gradients) != 48:
        raise ValueError("Frozen 48 training rows in the admitted order")
    gradients = tuple(finite_vector(v,115) for v in row_gradients)
    posterior = finite_vector(original_hard_context_posterior,48)
    if not all(0.0 < x <= 1.0 for x in posterior):
        raise ValueError("Positive admitted context posterior")
    return finite_vector((math.fsum(p*g[j] for p,g in zip(posterior,gradients))
                          for j in range(115)),115)


def feasible_direction(theta, ndu_gradient, hard_gradient):
    """Identity metric, common scaling, two fixed candidates, no box clipping.

    HOLD certifies only that this rule has no admitted direction. It is not
    a proof that all feasible improvements or all algorithms are exhausted.
    """
    theta = finite_vector(theta,115)
    g = finite_vector(ndu_gradient,115)
    h = finite_vector(hard_gradient,115)
    if any(abs(x) > BOX for x in theta):
        raise ValueError("Admitted current owner is outside its box")
    dot = lambda a,b: math.fsum(x*y for x,y in zip(a,b))
    hh, gh = dot(h,h),dot(g,h)
    if not math.isfinite(hh) or not math.isfinite(gh):
        return {'status':'HOLD_NONFINITE_INNER_PRODUCT'}
    if hh == 0.0 and any(x != 0.0 for x in h):
        return {'status':'HOLD_HARD_NORM_UNDERFLOW'}
    multiplier = max(0.0,-gh/hh) if hh > 0.0 else 0.0
    d = finite_vector((x+multiplier*y for x,y in zip(g,h)),115)
    block_norms = tuple(math.sqrt(dot(d[a:b],d[a:b])) for a,b in ((0,110),(110,115)))
    scale = max(1.0,*block_norms)
    if not math.isfinite(scale):
        return {'status':'HOLD_NONFINITE_DIRECTION_NORM'}
    d = tuple(x/scale for x in d)
    ndu_dot,hard_dot = dot(g,d),dot(h,d)
    if not math.isfinite(ndu_dot) or not math.isfinite(hard_dot):
        return {'status':'HOLD_NONFINITE_DIRECTIONAL_VALUE'}
    if ndu_dot <= 0.0 or hard_dot < 0.0:
        return {'status':'HOLD_NO_ADMITTED_COMMON_ASCENT',
                'ndu_dot':ndu_dot,'hard_dot':hard_dot}
    box_steps = [(BOX-x)/v if v > 0.0 else (-BOX-x)/v
                 for x,v in zip(theta,d) if v != 0.0]
    alpha = min(MAX_STEP,min(box_steps)/2.0)
    if not math.isfinite(alpha) or alpha <= 0.0 or alpha/2.0 == 0.0:
        return {'status':'HOLD_NO_POSITIVE_BOX_STEP'}
    owners = tuple(tuple(x+a*v for x,v in zip(theta,d)) for a in (alpha,alpha/2.0))
    if any(o == theta or any(not math.isfinite(x) or abs(x)>BOX for x in o) for o in owners):
        return {'status':'HOLD_OWNER_WORDS_INVALID_OR_UNCHANGED'}
    if owners[0] == owners[1]:
        return {'status':'HOLD_DUPLICATE_CANDIDATE_WORDS'}
    return {'status':'DIRECTION_PROPOSED_NOT_ACCEPTED','direction':d,
            'ndu_dot':ndu_dot,'hard_dot':hard_dot,'multiplier':multiplier,
            'common_scale':scale,'steps':(alpha,alpha/2.0),'owners':owners,
            'no_new_objective_evaluation':True}


BINDING_FIELDS = ('objective_source_sha256','hard_metric_source_sha256',
                  'preference_and_fee_sha256','terminal_fee_table_sha256',
                  'path_support_identity','normalization_profile',
                  'train_row_ids','owner_schema','arm','observation_profile')


def saved_value_gate(initial, current, trial, step, ndu_dot):
    """Numerical predicates only, after independent full artifact admission.

    Input NDU/hard values are complete original training batch returns.
    This does not validate their source execution, completeness or retention.
    It does not provide a directed real-CE interval certificate.
    """
    for key in BINDING_FIELDS:
        if not (initial[key] == current[key] == trial[key]):
            raise ValueError('Different objective, rows or frozen path table: '+key)
    finite_vector((initial['hard'],current['hard'],trial['hard'],
                   initial['ndu'],current['ndu'],trial['ndu'],step,ndu_dot),8)
    if current['hard'] < initial['hard'] or current['ndu'] < initial['ndu']:
        raise ValueError('Current owner is not the admitted feasible sequence')
    if not 0.0 < step <= MAX_STEP or ndu_dot <= 0.0:
        raise ValueError('A previously admitted positive direction and step')
    threshold = current['ndu'] + ARMIJO*step*ndu_dot
    if not math.isfinite(threshold):
        raise ArithmeticError('Nonfinite saved-value threshold')
    predicates = {'original_NDU_Armijo':trial['ndu'] >= threshold,
                  'initial_hard_floor':trial['hard'] >= initial['hard']}
    return {'numerical_predicates_pass':all(predicates.values()),
            'predicates':predicates,'ndu_threshold':threshold,
            'initial_hard_floor':initial['hard'],
            'scope':'saved binary64 metric only; source and retention are separate gates'}
