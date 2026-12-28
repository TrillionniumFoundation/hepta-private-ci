"""Policy-only exact-real path/context formula, evaluated in binary64.

This is not an exact derivative of the discontinuous binary64 program. The
hard terminal and per-path fee words are fixed with respect to policy theta.
"""
import math
import protocol as P
from records import Vector

def finite(values, n):
    values = tuple(values)
    if len(values) != n or any(type(x) is not float or not math.isfinite(x) for x in values):
        raise ValueError('Complete finite original binary64 vector')
    return values

def positive_softmax(logs):
    logs = finite(logs, len(logs))
    if not logs:
        raise ValueError('Nonempty support')
    maximum = max(logs)
    terms = tuple(math.exp(x-maximum) for x in logs)
    total = math.fsum(terms)
    result = tuple(x/total for x in terms)
    if any(not math.isfinite(x) or x <= 0.0 for x in result):
        raise ArithmeticError('Positive support lost; clipping is forbidden')
    return result

def row_gradient(graph, metrics):
    if graph['row_id'] != metrics['row_id'] or graph['arm'] != metrics['arm']:
        raise ValueError('Hard metrics must belong to this actual row forward')
    words = finite(graph['words'].values, 576)
    path_words = finite(metrics['path_words'].values, 84)
    paths = metrics['paths']
    by_path = {m[0]:m for m in graph['nodes']}
    expected_tags = {'S'} | {str(a)+'S' for a in range(4)} | {
        str(a)+str(b) for a in range(4) for b in range(4)}
    if len(paths) != 21 or {p[0] for p in paths} != expected_tags:
        raise ValueError('Complete ordered 21-path support required')
    logs = tuple(path_words[4*i+1] for i in range(21))
    net = tuple(path_words[4*i+2] for i in range(21))
    prior = positive_softmax(logs)
    posterior = positive_softmax(tuple(l-P.ETA*v for l,v in zip(logs,net)))
    path_bars = tuple((a-b)/P.ETA for a,b in zip(prior,posterior))
    accum = {n:[[] for _ in range(5)] for n in ('','0','1','2','3')}
    for info, bar in zip(paths, path_bars):
        prefix = ''
        for ch in info[0]:
            action = 0 if ch == 'S' else int(ch)+1
            accum[prefix][action].append(bar)
            if ch != 'S':
                prefix += ch
    additions = [[] for _ in range(115)]
    node_bars = {}
    for name in ('','0','1','2','3'):
        meta = by_path[name]
        if meta[1] not in (1,2) or meta[6] != 96:
            raise ValueError('Actual decision-node layout')
        off = meta[5]
        features = finite(words[off+6:off+28],22)
        sigmoid = finite(words[off+33:off+38],5)
        policy = finite(words[off+48:off+53],5)
        if any(not 0.0 < x < 1.0 for x in sigmoid) or any(not 0.0 < x <= 1.0 for x in policy):
            raise ValueError('Original open sigmoid and full policy support')
        selected = tuple(math.fsum(v) for v in accum[name])
        total = math.fsum(selected)
        logit_bar = tuple(b-p*total for b,p in zip(selected,policy))
        affine_bar = tuple(P.ETA*P.SPAN*s*(1.0-s)*b for s,b in zip(sigmoid,logit_bar))
        for action, bar in enumerate(affine_bar):
            for j, feature in enumerate(features):
                additions[action*22+j].append(bar*feature)
            additions[110+action].append(bar)
        node_bars[name] = {'selected_log_path_bars':Vector(selected),
                           'policy_logit_bars':Vector(logit_bar),
                           'affine_bars':Vector(affine_bar)}
    gradient = finite((math.fsum(v) for v in additions),115)
    return {'row_id':graph['row_id'],'arm':graph['arm'],
            'gradient':Vector(gradient),'path_prior':Vector(prior),
            'path_posterior':Vector(posterior),'path_log_bars':Vector(path_bars),
            'node_bars':node_bars,'all_five_decision_nodes_included':True,
            'denominator_log_mass_branch_retained':True,
            'scope':'policy-only real formula in binary64, not a directed enclosure'}
