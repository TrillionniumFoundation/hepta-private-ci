"""Conditional finite-graph bounds, not a physical or IEEE certificate.

The caller supplies the two frozen modules in DEPENDENCIES.json. This module
imports no candidate and implements no exp/log approximation. Public numeric
operands are exact fractions. The supplied finite comparison graph is not an
inferred physical model, policy, or sufficient-state abstraction.
"""
from fractions import Fraction as F

MAX_NODES = 64
MAX_CONTEXTS = 7
MAX_SUCCESSORS_PER_ACTION = 16
SEMANTICS = ('normalized', 'raw_log_words')


def _fraction(x, name, nonnegative=False):
    if type(x) is not F or (nonnegative and x < 0):
        raise ValueError(name + ' requires an exact admissible Fraction')
    return x


def _vector(xs, n, name, nonnegative=False):
    if type(xs) is not tuple or len(xs) != n:
        raise ValueError(name + ' requires an explicit finite tuple')
    for x in xs:
        _fraction(x, name, nonnegative)
    return xs


def _mode(mode):
    if type(mode) is not str or mode not in SEMANTICS:
        raise ValueError('Choose normalized or raw_log_words explicitly')


def _interval(api, lo, hi):
    return api.Interval(lo, hi)


def _sub(api, a, b):
    return _interval(api, a.lo - b.hi, a.hi - b.lo)


def _scale(api, a, k):
    return (_interval(api, k * a.lo, k * a.hi) if k >= 0 else
            _interval(api, k * a.hi, k * a.lo))


def _range(api, a, lo, hi):
    # Independently proved range only. Empty intersections are rejected.
    return _interval(api, max(a.lo, lo), min(a.hi, hi))


def _radius(anchor, enclosure):
    return max(abs(anchor - enclosure.lo), abs(anchor - enclosure.hi))


def _counts(*entries):
    names = ('action_ce_intervals', 'direct_logsumexp_enclosure',
             'logsumexp_inside_action_ce')
    return {name: sum(e[name] for e in entries) for name in names}


ZERO_COUNTS = dict(action_ce_intervals=0, direct_logsumexp_enclosure=0,
                   logsumexp_inside_action_ce=0)


def _lse_seven(values, api):
    """At most two leaves plus two endpoint parent calls to frozen LSE.

    Every call must pass span<=64. Interval endpoints are propagated using
    monotonicity; no midpoint substitutes an exact transcendental log sum.
    """
    if type(values) is not tuple or not 1 <= len(values) <= MAX_CONTEXTS:
        raise ValueError('Finite context count outside 1..7')
    for x in values:
        _fraction(x, 'LSE term')
    if len(values) <= 5:
        returned = api.logsumexp_enclosure(values)
        return dict(result=returned['result'], primitive_calls=1,
                    original_return=returned, kind='single_frozen_LSE')
    leaves = (api.logsumexp_enclosure(values[:5]),
              api.logsumexp_enclosure(values[5:]))
    lower = api.logsumexp_enclosure(tuple(x['result'].lo for x in leaves))
    upper = api.logsumexp_enclosure(tuple(x['result'].hi for x in leaves))
    return dict(result=_interval(api, lower['result'].lo, upper['result'].hi),
                primitive_calls=4, leaves=leaves, lower_parent=lower,
                upper_parent=upper, kind='monotone_two_leaf_composition')


def _wrap_action_return(returned, api):
    return dict(
        normalized_center=returned['normalized_ce'], raw_center=returned['raw_ce'],
        offset=returned['raw_log_mass_offset'],
        gamma=returned['policy_gap'], M=returned['posterior_error_envelope'],
        normalized_lower=returned['normalized_ce_at_lower_box'],
        normalized_upper=returned['normalized_ce_at_upper_box'],
        raw_lower=_scale(api, returned['calculation']['lower_box']['result'], F(-1, 4)),
        raw_upper=_scale(api, returned['calculation']['upper_box']['result'], F(-1, 4)),
        original_return=returned,
        counts=dict(action_ce_intervals=1, direct_logsumexp_enclosure=0,
                    logsumexp_inside_action_ce=4))


def _context_box(values, logs, errors, api):
    n = len(values)
    _vector(values, n, 'context values')
    _vector(logs, n, 'positive context log masses')
    _vector(errors, n, 'context errors', True)
    if not 1 <= n <= MAX_CONTEXTS:
        raise ValueError('Finite context count outside 1..7')
    if n <= 5:
        pad = 5 - n
        result = api.action_ce_intervals(
            values=values + (F(),) * pad,
            log_masses=logs + (None,) * pad,
            errors=errors + (F(),) * pad,
            allowed=(True,) * n + (False,) * pad)
        wrapped = _wrap_action_return(result, api)
        wrapped['context_gap_is_not_used'] = True
        return wrapped
    terms = dict(mass=logs,
                 center=tuple(l - 4*q for l, q in zip(logs, values)),
                 lower_box=tuple(l - 4*(q-e) for l, q, e in zip(logs, values, errors)),
                 upper_box=tuple(l - 4*(q+e) for l, q, e in zip(logs, values, errors)))
    calculation = {name: _lse_seven(xs, api) for name, xs in terms.items()}
    L, A, Am, Ap = (calculation[k]['result'] for k in
                    ('mass', 'center', 'lower_box', 'upper_box'))
    center = _range(api, _scale(api, _sub(api, L, A), F(1, 4)),
                    min(values), max(values))
    M = _range(api, _scale(api, _sub(api, Am, A), F(1, 4)),
               min(errors), max(errors))
    lows = tuple(q-e for q, e in zip(values, errors))
    highs = tuple(q+e for q, e in zip(values, errors))
    lower = _range(api, _scale(api, _sub(api, L, Am), F(1, 4)), min(lows), max(lows))
    upper = _range(api, _scale(api, _sub(api, L, Ap), F(1, 4)), min(highs), max(highs))
    return dict(normalized_center=center, raw_center=_scale(api, A, F(-1, 4)),
                offset=_scale(api, L, F(1, 4)), gamma=None, M=M,
                normalized_lower=lower, normalized_upper=upper,
                raw_lower=_scale(api, Am, F(-1, 4)),
                raw_upper=_scale(api, Ap, F(-1, 4)),
                original_return=None, calculation=calculation,
                context_gap_is_not_used=True,
                counts=dict(action_ce_intervals=0,
                            direct_logsumexp_enclosure=sum(v['primitive_calls'] for v in calculation.values()),
                            logsumexp_inside_action_ce=0))


def _fee_inputs(anchor, fee_estimate, fee_error, shared):
    _fraction(anchor, 'anchor')
    _fraction(fee_estimate, 'common post-CE fee', True)
    _fraction(fee_error, 'common fee uncertainty', True)
    if shared is not True:
        raise ValueError('This interface requires the same true common fee')


def _policy_ends(box, semantics):
    return ((box['raw_lower'], box['raw_upper']) if semantics == 'raw_log_words'
            else (box['normalized_lower'], box['normalized_upper']))


def _claim(semantics):
    return ('conditional normalized-policy regret upper bound' if semantics == 'normalized'
            else 'conditional normalized comparator minus raw-policy value upper bound; may be negative')


def control_node(*, anchor, values, log_masses, allowed,
                 action_error_star, action_error_policy,
                 common_fee_estimate, common_fee_error,
                 same_true_common_fee, policy_semantics, strict_api):
    """Fixed-policy action CE versus normalized full-menu maximum.

    Input action errors already include child propagation and any required
    inverse sensitivity, exactly once. They remain external premises.
    """
    _mode(policy_semantics)
    _fee_inputs(anchor, common_fee_estimate, common_fee_error, same_true_common_fee)
    _vector(action_error_star, 5, 'optimal action errors', True)
    _vector(action_error_policy, 5, 'policy action errors', True)
    original = strict_api.action_ce_intervals(values=values, log_masses=log_masses,
        errors=action_error_policy, allowed=allowed)
    box = _wrap_action_return(original, strict_api)
    active = tuple(i for i in range(5) if allowed[i])
    maximum = max(values[i] for i in active)
    star_lo = max(values[i] - action_error_star[i] for i in active)
    star_hi = max(values[i] + action_error_star[i] for i in active)
    star_interval = _interval(strict_api,
        star_lo-common_fee_estimate-common_fee_error,
        star_hi-common_fee_estimate+common_fee_error)
    plo, phi = _policy_ends(box, policy_semantics)
    policy_interval = _interval(strict_api,
        plo.lo-common_fee_estimate-common_fee_error,
        phi.hi-common_fee_estimate+common_fee_error)
    offset_hi = box['offset'].hi if policy_semantics == 'raw_log_words' else F()
    separated = (box['gamma'].hi + max(action_error_star[i] for i in active)
                 + box['M'].hi + offset_hi)
    boxed = star_hi - plo.lo
    error_star = _radius(anchor, star_interval)
    error_policy = _radius(anchor, policy_interval)
    direct = min(separated, boxed, error_star + error_policy)
    only_stop = allowed == (True, False, False, False, False)
    difference_lo = star_lo - phi.hi
    if policy_semantics == 'normalized':
        difference_lo = max(F(), difference_lo)
    if only_stop:
        if policy_semantics == 'normalized':
            difference_lo = direct = F()
        else:
            # Same true Stop, but only the raw side pays this local offset.
            difference_lo, direct = box['offset'].lo, box['offset'].hi
    difference = _interval(strict_api, difference_lo, direct)
    return dict(kind='control', anchor=anchor,
        optimal_value_enclosure=star_interval, policy_value_enclosure=policy_interval,
        optimal_value_error_upper=error_star, policy_value_error_upper=error_policy,
        current_anchor_residual_signed=anchor-(maximum-common_fee_estimate),
        gamma=box['gamma'], M_policy=box['M'], local_raw_offset=box['offset'],
        separated_direct_upper=separated, full_box_direct_upper=boxed,
        comparator_minus_policy_upper=direct,
        comparator_minus_policy_enclosure=difference,
        normalized_policy_regret_upper=direct if policy_semantics=='normalized' else None,
        current_common_fee_error_in_direct=F(),
        same_true_common_fee_is_a_declared_premise=True,
        only_stop_comparator=only_stop, policy_semantics=policy_semantics,
        claim=_claim(policy_semantics), strict_calculation=box,
        strict_api_counts=box['counts'], actual_certificate=False,
        physical_error_and_domain_premises_verified=False)


def context_node(*, anchor, values, log_masses, child_error_star, child_error_policy,
                 common_fee_estimate, common_fee_error, same_true_common_fee,
                 policy_semantics, strict_api):
    """Fixed normalized context law on the comparator side; no action max.

    Raw mode adds this node's mass offset. Nonuniform child errors contain
    descendant raw offsets, which are never moved into one root cash fee.
    """
    _mode(policy_semantics)
    _fee_inputs(anchor, common_fee_estimate, common_fee_error, same_true_common_fee)
    n = len(values)
    _vector(child_error_star, n, 'optimal context child errors', True)
    _vector(child_error_policy, n, 'policy context child errors', True)
    star_box = _context_box(values, log_masses, child_error_star, strict_api)
    policy_box = (star_box if child_error_policy == child_error_star else
                  _context_box(values, log_masses, child_error_policy, strict_api))
    star_interval = _interval(strict_api,
        star_box['normalized_lower'].lo-common_fee_estimate-common_fee_error,
        star_box['normalized_upper'].hi-common_fee_estimate+common_fee_error)
    plo, phi = _policy_ends(policy_box, policy_semantics)
    policy_interval = _interval(strict_api,
        plo.lo-common_fee_estimate-common_fee_error,
        phi.hi-common_fee_estimate+common_fee_error)
    offset_hi = policy_box['offset'].hi if policy_semantics == 'raw_log_words' else F()
    separated = star_box['M'].hi + policy_box['M'].hi + offset_hi
    boxed = star_box['normalized_upper'].hi - plo.lo
    error_star, error_policy = _radius(anchor, star_interval), _radius(anchor, policy_interval)
    direct = min(separated, boxed, error_star+error_policy)
    difference_lo = star_box['normalized_lower'].lo - phi.hi
    if policy_semantics == 'normalized':
        difference_lo = max(F(), difference_lo)
    difference = _interval(strict_api, difference_lo, direct)
    counts = (dict(star_box['counts']) if policy_box is star_box else
              _counts(star_box['counts'], policy_box['counts']))
    return dict(kind='context', anchor=anchor,
        optimal_value_enclosure=star_interval, policy_value_enclosure=policy_interval,
        optimal_value_error_upper=error_star, policy_value_error_upper=error_policy,
        M_star=star_box['M'], M_policy=policy_box['M'],
        local_raw_offset=policy_box['offset'], gamma_is_absent=True,
        separated_direct_upper=separated, full_box_direct_upper=boxed,
        comparator_minus_policy_upper=direct,
        comparator_minus_policy_enclosure=difference,
        normalized_policy_regret_upper=direct if policy_semantics=='normalized' else None,
        current_common_fee_error_in_direct=F(),
        same_true_common_fee_is_a_declared_premise=True,
        policy_semantics=policy_semantics, claim=_claim(policy_semantics),
        strict_star_calculation=star_box, strict_policy_calculation=policy_box,
        strict_api_counts=counts, actual_certificate=False,
        physical_error_and_domain_premises_verified=False)


class CompositionFailure(ValueError):
    """The caller must preserve as_record() before classifying a failure."""
    def __init__(self, index, node, completed, cause):
        super().__init__('finite composition failed at node index ' + str(index))
        self.record = dict(schema='ndu.multilayer-ce.failure.v1', index=index,
                           node_input=node, completed_nodes=dict(completed),
                           cause_type=type(cause).__name__, cause_message=str(cause),
                           execution_is_new_physical_science=False)

    def as_record(self):
        return self.record


def _node_keys(node, kind):
    common = {'kind', 'id', 'anchor'}
    if kind == 'terminal':
        expected = common | {'terminal_error'}
    elif kind == 'control':
        expected = common | {'values', 'log_masses', 'allowed', 'local_action_errors',
            'action_lipschitz', 'children', 'common_fee_estimate',
            'common_fee_error', 'same_true_common_fee'}
    elif kind == 'context':
        expected = common | {'log_masses', 'children', 'common_fee_estimate',
            'common_fee_error', 'same_true_common_fee'}
    else:
        raise ValueError('Only terminal, control and fixed-context nodes are admitted')
    if set(node) != expected:
        raise ValueError('Exact node schema required')


def _children(ids, completed, maximum):
    if type(ids) is not tuple or len(ids) > maximum:
        raise ValueError('Explicit bounded successor tuple required')
    if any(type(key) is not str or key not in completed for key in ids):
        raise ValueError('Every successor must be a previously completed node')
    return tuple(completed[key] for key in ids)


def compose_finite_graph(nodes, root_id, *, policy_semantics, strict_api, error_api):
    """Evaluate a supplied postorder DAG of conditional error certificates.

    This does not evaluate a physical transition or generate an error bound
    from training data. The graph must cover the true finite comparison
    problem externally. Dependency identity admission belongs to the caller.
    Run separately in normalized and raw modes; do not mix their child errors.
    """
    _mode(policy_semantics)
    if type(nodes) is not tuple or not 1 <= len(nodes) <= MAX_NODES:
        raise ValueError('A postorder tuple of one to 64 nodes is required')
    if type(root_id) is not str or not root_id:
        raise ValueError('Explicit root id required')
    completed, edges = {}, {}
    for index, node in enumerate(nodes):
        try:
            if type(node) is not dict:
                raise ValueError('Each node is an exact schema dictionary')
            kind, key = node.get('kind'), node.get('id')
            if type(key) is not str or not 1 <= len(key) <= 128 or key in completed:
                raise ValueError('Unique bounded node id required')
            _node_keys(node, kind)
            anchor = _fraction(node['anchor'], 'node anchor')
            if kind == 'terminal':
                error = _fraction(node['terminal_error'], 'terminal error', True)
                value = _interval(strict_api, anchor-error, anchor+error)
                result = dict(kind=kind, anchor=anchor,
                    optimal_value_enclosure=value, policy_value_enclosure=value,
                    optimal_value_error_upper=error, policy_value_error_upper=error,
                    comparator_minus_policy_upper=F(),
                    comparator_minus_policy_enclosure=_interval(strict_api, F(), F()),
                    normalized_policy_regret_upper=F() if policy_semantics=='normalized' else None,
                    policy_semantics=policy_semantics, claim=_claim(policy_semantics),
                    shared_true_terminal_is_a_premise=True,
                    strict_api_counts=dict(ZERO_COUNTS), actual_certificate=False,
                    physical_error_and_domain_premises_verified=False)
                edges[key] = ()
            elif kind == 'control':
                groups = node['children']
                if type(groups) is not tuple or len(groups) != 5:
                    raise ValueError('Five action-successor tuples required')
                allowed = node['allowed']
                if (type(allowed) is not tuple or len(allowed) != 5
                        or any(type(x) is not bool for x in allowed) or not allowed[0]):
                    raise ValueError('Five allowed flags including Stop required')
                if any(groups[i] != () for i in range(5) if not allowed[i]):
                    raise ValueError('Disabled actions have no declared successors')
                resolved = tuple(_children(g, completed, MAX_SUCCESSORS_PER_ACTION) for g in groups)
                star_children = tuple(tuple(x['optimal_value_error_upper'] for x in g) for g in resolved)
                policy_children = tuple(tuple(x['policy_value_error_upper'] for x in g) for g in resolved)
                estar = error_api.action_errors(node['local_action_errors'], node['action_lipschitz'],
                                                star_children, allowed=allowed)
                epolicy = error_api.action_errors(node['local_action_errors'], node['action_lipschitz'],
                                                  policy_children, allowed=allowed)
                result = control_node(anchor=anchor, values=node['values'],
                    log_masses=node['log_masses'], allowed=allowed,
                    action_error_star=estar, action_error_policy=epolicy,
                    common_fee_estimate=node['common_fee_estimate'],
                    common_fee_error=node['common_fee_error'],
                    same_true_common_fee=node['same_true_common_fee'],
                    policy_semantics=policy_semantics, strict_api=strict_api)
                result['action_error_star'] = estar
                result['action_error_policy'] = epolicy
                result['action_error_inputs'] = dict(local=node['local_action_errors'],
                    lipschitz=node['action_lipschitz'], star_children=star_children,
                    policy_children=policy_children)
                edges[key] = tuple(child for group in groups for child in group)
            else:
                resolved = _children(node['children'], completed, MAX_CONTEXTS)
                if not resolved:
                    raise ValueError('A context has at least one successor')
                result = context_node(anchor=anchor,
                    values=tuple(x['anchor'] for x in resolved), log_masses=node['log_masses'],
                    child_error_star=tuple(x['optimal_value_error_upper'] for x in resolved),
                    child_error_policy=tuple(x['policy_value_error_upper'] for x in resolved),
                    common_fee_estimate=node['common_fee_estimate'],
                    common_fee_error=node['common_fee_error'],
                    same_true_common_fee=node['same_true_common_fee'],
                    policy_semantics=policy_semantics, strict_api=strict_api)
                edges[key] = node['children']
            result['node_id'] = key
            result['input_node'] = node
            completed[key] = result
        except Exception as error:
            raise CompositionFailure(index, node, completed, error) from error
    if nodes[-1]['id'] != root_id:
        raise CompositionFailure(len(nodes), {'root_id': root_id}, completed,
                                 ValueError('The root must be the final node'))
    seen, pending = set(), [root_id]
    while pending:
        key = pending.pop()
        if key not in seen:
            seen.add(key)
            pending.extend(edges[key])
    if seen != set(completed):
        raise CompositionFailure(len(nodes), {'root_id': root_id}, completed,
                                 ValueError('Unused nodes are not admitted'))
    counts = _counts(*(v['strict_api_counts'] for v in completed.values()))
    return dict(schema='ndu.multilayer-ce.conditional-graph.v1',
        input_nodes=nodes, root_id=root_id, policy_semantics=policy_semantics,
        nodes=completed, root=completed[root_id], strict_api_counts=counts,
        frozen_action_error_calls=2*sum(n['kind']=='control' for n in nodes),
        node_count=len(nodes), dependency_identities_verified_here=False,
        physical_error_and_common_domain_verified_here=False,
        actual_regret_certificate=False, actual_model_or_target_calls=0,
        production_IEEE_error_included=False,
        normalized_and_raw_modes_are_distinct_reference_problems=True)
