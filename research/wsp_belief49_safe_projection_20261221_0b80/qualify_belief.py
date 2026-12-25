"""Independent exact checks of all emitted Belief49 parameter words and rows."""
from fractions import Fraction
import math
from body_words import ALPHAS, delta, emit
from dyadic_exact import ZERO, ONE, text
from export_inputs import need, pin


def candidates_from_proposal(source, proposal, arithmetic):
    point = [float.fromhex(x) for x in proposal['point']]
    need(len(point) == 49 and all(math.isfinite(x) for x in point), '49 finite proposal words')
    target = delta(source.parent, source.reference, arithmetic)
    axis, candidates = [], {}
    for index, alpha in enumerate(ALPHAS):
        raw = emit(source.parent, point, alpha)
        identity = pin(raw)
        key = identity['sha256']
        axis.append(dict(axis_index=index, alpha_hex=alpha.hex(), body=identity))
        if key not in candidates:
            candidates[key] = dict(body=raw, identity=identity, axis_indices=[],
                                   delta=delta(source.parent, raw, arithmetic))
        candidates[key]['axis_indices'].append(index)
    return target, axis, candidates


def exact_dual(target, proposal, selected, arithmetic):
    indices, multipliers = proposal['active_indices'], proposal['multipliers']
    need(len(indices) == len(multipliers) <= 49 and len(set(indices)) == len(indices), 'dual49 axis')
    aggregate, weighted_b, records = [ZERO]*49, ZERO, []
    for index, multiplier in zip(indices, multipliers):
        value = float.fromhex(multiplier)
        need(math.isfinite(value) and value >= 0, 'finite nonnegative original dual')
        lam, original = arithmetic.floating(value), selected[index]
        row, raw = original['row'], original['hidden48']
        sign = row['sign']
        need(type(sign) is int and sign in (-1, 1), 'dual signed feature')
        feature = [arithmetic.word(raw[j:j+8]) for j in range(0, 384, 8)]+[ONE]
        bound = arithmetic.bound(row['bound'])
        weighted_b = arithmetic.add(weighted_b, arithmetic.mul(lam, bound))
        signed = (sign*lam[0], lam[1])
        for j, h in enumerate(feature):
            aggregate[j] = arithmetic.add(aggregate[j], arithmetic.mul(signed, h))
        records.append(dict(index=index, multiplier_hex=multiplier, case_id=original['case_id'],
                            state=original['state'], sign=sign, bound=row['bound']))
    lower = arithmetic.sub(arithmetic.sub(weighted_b, arithmetic.dot(aggregate, target)),
                           arithmetic.mul((1, -1), arithmetic.norm_squared(aggregate)))
    return lower, dict(dual_nonnegative=True, active_rows=records, dual_lower_bound=text(lower),
                       weighted_bound_sum=text(weighted_b), aggregate49=[text(x) for x in aggregate])


def qualify(source, proposal, arithmetic):
    target, axis, candidates = candidates_from_proposal(source, proposal, arithmetic)
    lower, dual = exact_dual(target, proposal, source.selected_rows(proposal['active_indices']), arithmetic)
    radius = arithmetic.bound(source.parameters['rho_squared_exact'])
    need(arithmetic.compare(radius, ZERO) >= 0 and
         arithmetic.compare(arithmetic.norm_squared(target), radius) <= 0, 'original reference exact radius')
    for candidate in candidates.values():
        effective = candidate['delta']
        difference = [arithmetic.sub(x, d) for x, d in zip(effective, target)]
        norm = arithmetic.norm_squared(effective)
        candidate.update(objective=arithmetic.mul((1, -1), arithmetic.norm_squared(difference)),
            norm=norm, violations=0, rows=0, minimum_slack=None, first_violations=[], case_rows=[],
            state_dots=0, parent_bytes=candidate['body'] == source.parent,
            radius_passed=arithmetic.compare(norm, radius) <= 0)
    total_rows = total_states = 0
    for ordinal in range(177):
        case, hidden, _, _ = source.case(ordinal)
        records = source.geometry(ordinal)['records']
        per_candidate = {key: dict(rows=0, violations=0) for key in candidates}
        for record in records:
            state, rows = record['state'], record['rows']
            if not rows:
                continue
            raw = hidden[state*384:(state+1)*384]
            feature = [arithmetic.word(raw[j:j+8]) for j in range(0, 384, 8)]+[ONE]
            bounds = [(row['sign'], arithmetic.bound(row['bound'])) for row in rows]
            for key, candidate in candidates.items():
                response = ZERO if candidate['parent_bytes'] else arithmetic.dot(feature, candidate['delta'])
                candidate['state_dots'] += not candidate['parent_bytes']
                for sign, bound in bounds:
                    need(type(sign) is int and sign in (-1, 1) and arithmetic.compare(bound, ZERO) <= 0,
                         'every generated row parent feasible')
                    slack = arithmetic.sub((sign*response[0], response[1]), bound)
                    candidate['rows'] += 1
                    per_candidate[key]['rows'] += 1
                    if candidate['minimum_slack'] is None or arithmetic.compare(slack, candidate['minimum_slack']) < 0:
                        candidate['minimum_slack'] = slack
                    if slack[0] < 0:
                        candidate['violations'] += 1
                        per_candidate[key]['violations'] += 1
                        if len(candidate['first_violations']) < 16:
                            candidate['first_violations'].append(dict(case_id=case['case_id'], state=state,
                                sign=sign, exact_slack=text(slack)))
            total_rows += len(rows)
            if state % 128 == 0:
                arithmetic.budget()
        for key, candidate in candidates.items():
            candidate['case_rows'].append(dict(case_id=case['case_id'], ordinal=ordinal, **per_candidate[key]))
        total_states += case['states']
    need(total_states == 76984 and total_rows == source.derivation_counts['rows'], 'all interval rows/states checked')
    output = []
    for key, candidate in candidates.items():
        need(candidate['rows'] == total_rows, 'complete candidate interval check')
        feasible = candidate['violations'] == 0
        gap = arithmetic.sub(candidate['objective'], lower)
        if feasible:
            need(arithmetic.compare(gap, ZERO) >= 0, 'exact weak duality for frozen linear problem')
        output.append(dict(body=candidate['identity'], axis_indices=candidate['axis_indices'],
            parent_bytes=candidate['parent_bytes'], all_rows_checked=candidate['rows'],
            exact_linear_feasible=feasible, violated_rows=candidate['violations'],
            minimum_slack=text(candidate['minimum_slack'] or ZERO), first_violations=candidate['first_violations'],
            exact_delta_norm_squared=text(candidate['norm']), edit_radius_squared=text(radius),
            radius_passed=candidate['radius_passed'], exact_objective=text(candidate['objective']),
            exact_dual_lower_bound=text(lower), exact_gap=text(gap), exact49_dots=candidate['state_dots'],
            eligible_for_actual_head=feasible and candidate['radius_passed'], actual_F64_head_checked=False,
            protected_Continuation_words_byte_identical=147, case_rows=candidate['case_rows']))
    eligible = [record for record in output if record['eligible_for_actual_head']]
    eligible.sort(key=lambda record: (Fraction(record['exact_objective']), min(record['axis_indices'])))
    need(any(record['parent_bytes'] for record in eligible), 'unchanged parent fallback is qualified')
    return dict(schema='hepta.belief49.exact-word-projection.v1', axis=axis, candidates=output,
        order_for_actual_head=[record['body']['sha256'] for record in eligible],
        total_states=total_states, total_rows=total_rows, dual=dual,
        exact_arithmetic=arithmetic.summary(), actual_F64_head_checked=False), candidates
