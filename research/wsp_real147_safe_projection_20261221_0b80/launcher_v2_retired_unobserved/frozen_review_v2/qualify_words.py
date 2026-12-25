"""Check all real sparse rows against exact differences of emitted F64 words."""
from fractions import Fraction
import math
import struct
from dyadic_exact import ZERO, ONE, MUTABLE, exact_delta, text, sparse_value
from export_inputs import need, pin

ALPHAS = (1., 1.-2.**-40, .5, 0.)


def finite_body(parent, point, alpha):
    need(len(parent) == 1568 and len(point) == 147, 'complete parent/proposal body')
    if alpha == 0:
        return parent
    body = bytearray(parent)
    for coordinate, index in enumerate(MUTABLE):
        origin = struct.unpack('<d', parent[8*index:8*index+8])[0]
        scaled = alpha*point[coordinate]
        changed = origin+scaled
        need(math.isfinite(changed), 'finite emitted parameter word')
        body[8*index:8*index+8] = struct.pack('<d', changed)
    return bytes(body)


def prepare_candidates(parent, reference, proposal, arithmetic):
    point = [float.fromhex(x) for x in proposal['point']]
    need(len(point) == 147 and all(math.isfinite(x) for x in point), '147 finite proposal words')
    target = exact_delta(parent, reference, arithmetic)
    axis, unique = [], {}
    for index, alpha in enumerate(ALPHAS):
        raw = finite_body(parent, point, alpha)
        identity = pin(raw)
        key = identity['sha256']
        axis.append(dict(axis_index=index, alpha_hex=alpha.hex(), body=identity))
        if key not in unique:
            unique[key] = dict(body=raw, identity=identity, axis_indices=[],
                               delta=exact_delta(parent, raw, arithmetic))
        unique[key]['axis_indices'].append(index)
    return target, axis, unique


def dual_lower_bound(target, proposal, selected, arithmetic):
    indices = proposal['active_indices']
    multipliers = proposal['multipliers']
    need(len(indices) == len(multipliers) <= 147 and len(set(indices)) == len(indices),
         'dual active axis')
    aggregate, weighted_b = [ZERO]*147, ZERO
    rows = []
    for index, multiplier in zip(indices, multipliers):
        value = float.fromhex(multiplier)
        need(math.isfinite(value) and value >= 0, 'nonnegative finite original dual')
        lam = arithmetic.floating(value)
        original = selected[index]
        row = original['row']
        raw = original['hidden48']
        feature = [arithmetic.word(raw[j:j+8]) for j in range(0, 384, 8)]+[ONE]
        bound = arithmetic.bound(row['bound'])
        weighted_b = arithmetic.add(weighted_b, arithmetic.mul(lam, bound))
        for block, sign in row['blocks']:
            need(type(block) is int and 0 <= block < 3 and sign in (-1, 1), 'dual block axis')
            signed = (sign*lam[0], lam[1])
            for j, h in enumerate(feature):
                coordinate = block*49+j
                aggregate[coordinate] = arithmetic.add(aggregate[coordinate], arithmetic.mul(signed, h))
        rows.append(dict(index=index, multiplier_hex=multiplier, case_id=original['case_id'],
                         state=row['state'], anchor=row['anchor'], unsafe_action=row['unsafe_action']))
    lower = arithmetic.sub(arithmetic.sub(weighted_b, arithmetic.dot(aggregate, target)),
                           arithmetic.mul((1, -1), arithmetic.norm_squared(aggregate)))
    return lower, dict(dual_nonnegative=True, active_rows=rows, dual_lower_bound=text(lower),
                       weighted_bound_sum=text(weighted_b),
                       aggregate147=[text(x) for x in aggregate])


def qualify_all(inputs, proposal, arithmetic):
    target, axis, candidates = prepare_candidates(inputs.parent, inputs.reference, proposal, arithmetic)
    selected = inputs.selected_rows(proposal['active_indices'])
    lower, dual_record = dual_lower_bound(target, proposal, selected, arithmetic)
    radius = arithmetic.bound(inputs.parameters['rho_squared_exact'])
    need(arithmetic.compare(radius, ZERO) >= 0 and
         arithmetic.compare(arithmetic.norm_squared(target), radius) <= 0, 'original exact reference radius')
    for candidate in candidates.values():
        delta = candidate['delta']
        difference = [arithmetic.sub(x, d) for x, d in zip(delta, target)]
        objective = arithmetic.mul((1, -1), arithmetic.norm_squared(difference))
        norm = arithmetic.norm_squared(delta)
        candidate.update(objective=objective, norm=norm, violations=0, rows=0,
                         minimum_slack=None, first_violations=[], case_rows=[],
                         response_sets=0, block_dots=0, parent_bytes=candidate['body'] == inputs.parent,
                         radius_passed=arithmetic.compare(norm, radius) <= 0)
    total_rows, total_states = 0, 0
    for ordinal in range(177):
        case, hidden, _, _ = inputs.case(ordinal)
        rows = case['safe_halfspaces']
        per_candidate = {key: dict(rows=0, violations=0) for key in candidates}
        cursor = 0
        for state in range(case['states']):
            beginning = cursor
            while cursor < len(rows) and rows[cursor]['state'] == state:
                cursor += 1
            if beginning == cursor:
                continue
            state_rows = rows[beginning:cursor]
            used_blocks = sorted({block for row in state_rows for block, _ in row['blocks']})
            if used_blocks:
                raw = hidden[state*384:(state+1)*384]
                feature = [arithmetic.word(raw[j:j+8]) for j in range(0, 384, 8)]+[ONE]
            bounds = [(row, arithmetic.bound(row['bound'])) for row in state_rows]
            for key, candidate in candidates.items():
                if candidate['parent_bytes']:
                    response = [ZERO, ZERO, ZERO]
                else:
                    response = [ZERO, ZERO, ZERO]
                    for k in used_blocks:
                        response[k] = arithmetic.dot(feature, candidate['delta'][49*k:49*(k+1)])
                    candidate['response_sets'] += bool(used_blocks)
                    candidate['block_dots'] += len(used_blocks)
                for row, bound in bounds:
                    slack = arithmetic.sub(sparse_value(response, row['blocks'], arithmetic), bound)
                    need(arithmetic.compare(bound, ZERO) <= 0, 'each original row parent feasible')
                    candidate['rows'] += 1
                    per_candidate[key]['rows'] += 1
                    if candidate['minimum_slack'] is None or arithmetic.compare(slack, candidate['minimum_slack']) < 0:
                        candidate['minimum_slack'] = slack
                    if slack[0] < 0:
                        candidate['violations'] += 1
                        per_candidate[key]['violations'] += 1
                        if len(candidate['first_violations']) < 16:
                            candidate['first_violations'].append(dict(case_id=case['case_id'], state=state,
                                anchor=row['anchor'], unsafe_action=row['unsafe_action'], exact_slack=text(slack)))
            if state % 128 == 0:
                arithmetic.budget()
        need(cursor == len(rows), 'all ordered case rows consumed')
        for key, candidate in candidates.items():
            candidate['case_rows'].append(dict(case_id=case['case_id'], ordinal=ordinal,
                                               **per_candidate[key]))
        total_rows += len(rows)
        total_states += case['states']
    need(total_states == 76984 and total_rows == inputs.result['counts']['constraint_rows'],
         'all full development rows checked')
    output = []
    for key, candidate in candidates.items():
        need(candidate['rows'] == total_rows, 'complete candidate row check')
        feasible = candidate['violations'] == 0
        gap = arithmetic.sub(candidate['objective'], lower)
        if feasible:
            need(arithmetic.compare(gap, ZERO) >= 0, 'exact weak duality')
        output.append(dict(body=candidate['identity'], axis_indices=candidate['axis_indices'],
                           parent_bytes=candidate['parent_bytes'], all_rows_checked=candidate['rows'],
                           exact_linear_feasible=feasible, violated_rows=candidate['violations'],
                           minimum_slack=text(candidate['minimum_slack'] or ZERO),
                           first_violations=candidate['first_violations'],
                           exact_delta_norm_squared=text(candidate['norm']),
                           edit_radius_squared=text(radius), radius_passed=candidate['radius_passed'],
                           exact_objective=text(candidate['objective']), exact_dual_lower_bound=text(lower),
                           exact_gap=text(gap), state_response_sets=candidate['response_sets'],
                           exact_49_coordinate_block_dots=candidate['block_dots'],
                           eligible_for_actual_head=feasible and candidate['radius_passed'],
                           actual_F64_head_checked=False, protected_Belief_words_byte_identical=49,
                           case_rows=candidate['case_rows']))
    eligible = [record for record in output if record['eligible_for_actual_head']]
    eligible.sort(key=lambda record: (Fraction(record['exact_objective']), min(record['axis_indices'])))
    need(any(record['parent_bytes'] for record in eligible), 'unchanged parent fallback qualified')
    return dict(schema='hepta.real147.exact-word-projection-check.v1', axis=axis, candidates=output,
                order_for_actual_head=[record['body']['sha256'] for record in eligible],
                total_states=total_states, total_rows=total_rows, dual=dual_record,
                exact_arithmetic=arithmetic.summary(), actual_F64_head_checked=False), candidates
