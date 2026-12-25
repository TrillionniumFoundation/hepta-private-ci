"""Independent exact checks of the graph-derived strict native operation.

This reference does no hidden/exp/QR computation. It checks the retained H and
fixed-B score bytes against the new native trace, recomputes source49 Q with the
frozen integer RNE reader, and uses Fraction for all policy/advantage/row checks.
It does not consult GRAPH.json's oracle qstar/optimal_values/posterior fields.
The two existing worlds are fixed before execution; no alternative target retry.
"""
from collections import deque
import copy
from fractions import Fraction as F
import importlib.util
import json
import math
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
GOAL_PROFILE = 'original-trunk.fixed-B49.native-safe-bfs-strict-source49.v1'
OPERATION = 'plan_strict_transact_neuron_charge244_q147'
SCHEMA = 'hepta.weight.native-strict-plan-transaction.v2'
NUMERICAL_PROFILE = 'original-trunk.fixed-B49.semantic-P.numerical-Pplus.rho-2m30.v1'
QPROFILE = 'original-trunk.fixed-B49.q147.v1'
OBJECTIVE = 'hepta.renewal.six-tick.stored-f64-dyadic-additive-no-renormalization.v1'
NATIVE_SOURCE = 'd66f75fc1f7f8e139fd1d21f14d9e84eca425f0186230326a94a40ebc6427e06'
GATE_KEYS = ['graph_wire_hex', 'graph_sha256', 'feature_f64_le_hex', 'feature_sha256',
             'state_ids', 'state_order_sha256', 'feature_binding_sha256',
             'minimum_gain_word', 'require_all_states_nondecreasing']
FALSE_FLAGS = ['production_eligible', 'source_modified', 'durable_receipt',
               'live_pointer_changed', 'semantic_law_verified', 'market_objective_verified',
               'NDU_general_verified', 'feature_origin_verified_here',
               'exact_nonconvex_global_optimality_verified',
               'arbitrary_mid_episode_policy_switching_authorized',
               'caller_teacher_or_goal_accepted', 'global_weight_family_infeasibility_verified']


def load_helpers(path, expected_sha):
    import hashlib
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha:
        raise ValueError('frozen prior pure-helper source differs')
    spec = importlib.util.spec_from_file_location('strict_prior_pure_helpers', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def masks(graph):
    return [sum(int(x) << a for a, x in enumerate(row)) for row in graph['masks']]


def readout(coefficients, hidden, saved_logits, saved_scores, legal, rn, h, work, parent):
    actions, terminals, trace = [], [], bytearray()
    counter = {}
    for i, row in enumerate(hidden):
        q = [rn.full_row_score(coefficients[j*49:(j+1)*49], row, counter) for j in range(3)]
        if parent:
            h.need(q == list(saved_logits[i][:3]), 'independent source49 original Q words')
        logits = q + [saved_logits[i][3]]
        scores = [saved_scores[i][0], *q, saved_scores[i][4], saved_scores[i][5]]
        actions.append(rn.first_index_argmax(scores, legal[i]))
        terminals.append(rn.first_index_argmax(scores, legal[i] & 0b110001))
        trace.extend(struct.pack('<10Q', *(logits + scores)))
    work['independent_readout_rne_mul'] += counter['exact_mul_calls']
    work['independent_readout_rne_add'] += counter['exact_add_calls']
    work['independent_q_score_rows'] += counter['full_rows_completed']
    return actions, terminals, h.framed('hepta.weight.frozen-hidden.logits4-scores6.f64-le.v1', [bytes(trace)])


def action_value(graph, state, action, baseline, work):
    work['independent_cover_action_rows'] += 1
    if action in (0, 4, 5):
        return F.from_float(float(graph['terminal'][state][action]))
    total = F(0)
    for probability, successor, fee in graph['edges'][state][action-1]:
        total += F.from_float(probability) * (baseline[successor] - F.from_float(fee))
        work['independent_cover_edge_terms'] += 1
    return total


def derive_goal(graph, policy, terminals, baseline, ids, h, work):
    n, legal = len(policy), masks(graph)
    cover = [(legal[i] & 0b001110) | (1 << terminals[i]) for i in range(n)]
    advantages, safe = [], []
    for state in range(n):
        row = [None] * 6
        mask = 0
        for action in range(6):
            if cover[state] & (1 << action):
                row[action] = action_value(graph, state, action, baseline, work) - baseline[state]
                if row[action] >= 0:
                    mask |= 1 << action
        h.need(row[policy[state]] == 0 and mask & (1 << policy[state]), 'KEEP Bellman safe witness')
        advantages.append(row)
        safe.append(mask)
    initial = graph['initial']
    queue, seen, predecessors = deque([initial]), {initial}, {}
    target, visited, examined = None, 0, 0
    while queue:
        state = queue.popleft()
        visited += 1
        for action, advantage in enumerate(advantages[state]):
            if advantage is not None and advantage > 0:
                target = {'state': state, 'state_id': ids[state], 'action': action,
                          'exact_advantage': h.scalar(advantage)}
                break
        if target is not None:
            break
        for action in (1, 2, 3):
            if safe[state] & (1 << action):
                for edge_index, (probability, successor, _) in enumerate(graph['edges'][state][action-1]):
                    examined += 1
                    if probability == 0 or successor in seen:
                        continue
                    h.need(probability > 0, 'nonnegative stored edge')
                    seen.add(successor)
                    predecessors[successor] = {'state': state, 'action': action,
                                               'edge_index': edge_index, 'successor': successor,
                                               'probability_word': format(h.word(probability), '016x')}
                    queue.append(successor)
    required, path, bound = [None] * n, [], None
    if target is not None:
        cursor = target['state']
        required[cursor] = target['action']
        bound = advantages[cursor][target['action']]
        while cursor != initial:
            h.need(len(path) < 6 and cursor in predecessors, 'bounded first-predecessor path')
            step = predecessors[cursor]
            h.need(required[step['state']] is None, 'acyclic required action path')
            required[step['state']] = step['action']
            path.append(step)
            bound *= h.exact(int(step['probability_word'], 16))
            cursor = step['state']
        path.reverse()
        h.need(bound > 0, 'strict positive stored root lower bound')
    work['independent_bfs_visited_states'] += visited
    work['independent_bfs_examined_edge_terms'] += examined
    work['independent_strict_bound_edge_products'] += len(path)
    expected = {'available': target is not None, 'initial_state_index': initial, 'states': n,
                'legal_action_masks': legal, 'baseline_actions': policy, 'terminal_winners': terminals,
                'cover_masks': cover, 'safe_masks': safe, 'required_actions': required,
                'ordinary_witnesses': policy, 'target': target, 'path': path,
                'strict_root_gain_lower_bound': None if bound is None else h.scalar(bound),
                'work': {'exact_policy_evaluations': 1, 'policy_selected_action_rows': n,
                         'policy_selected_edge_terms': sum(len(graph['edges'][i][a-1]) for i,a in enumerate(policy) if a in (1,2,3)),
                         'cover_action_rows': sum(mask.bit_count() for mask in cover),
                         'cover_edge_terms': sum(len(graph['edges'][i][a-1]) for i in range(n) for a in (1,2,3) if cover[i] & (1 << a)),
                         'bfs_visited_states': visited, 'bfs_examined_edge_terms': examined,
                         'strict_bound_edge_products': len(path)}}
    return expected, advantages, bound


def upward(value, h, work):
    """A different algorithm from the native ordered-word binary search.

    Start with Python's conversion, adjust once if below, then certify both
    neighboring exact dyadics. The certificate rejects a conversion more than
    one adjacent word away instead of trusting it as an unbounded oracle.
    """
    h.need(abs(value) <= 256, 'registered affine RHS domain')
    if value == 0:
        return 0, 0
    rounded = float(value)
    if F.from_float(rounded) < value:
        rounded = math.nextafter(rounded, math.inf)
    if value < 0 and rounded == 0:
        rounded = -0.0
    h.need(math.isfinite(rounded) and F.from_float(rounded) >= value,
           'independent upward RHS endpoint')
    h.need(F.from_float(math.nextafter(rounded, -math.inf)) < value,
           'independent upward RHS least-word certificate')
    work['independent_upward_neighbor_comparisons'] += 2
    word = h.word(rounded)
    endpoint = word & ((1 << 63)-1)
    lo, hi, steps = 0, h.word(256.0), 0
    while lo < hi:
        steps += 1
        if value > 0:
            mid = (lo + hi) // 2
            if mid >= endpoint:
                hi = mid
            else:
                lo = mid + 1
        else:
            mid = (lo + hi + 1) // 2
            if mid <= endpoint:
                lo = mid
            else:
                hi = mid - 1
    h.need(lo == endpoint, 'binary-search work reconstruction from certified endpoint')
    work['independent_rhs_index_comparisons'] += steps
    return word, steps


def derive_rows(goal, hidden, original, scores, parent_sha, goal_sha, h, work):
    unique, identities, memberships, lookup = [], [], [], {}
    products = comparisons = 0
    for state, locked in enumerate(goal['required_actions']):
        witness = goal['ordinary_witnesses'][state] if locked is None else locked
        for competitor in range(6):
            if competitor == witness or not goal['cover_masks'][state] & (1 << competitor):
                continue
            if locked is None and goal['safe_masks'][state] & (1 << competitor):
                continue
            words = [0] * 147
            for action, negative in [(witness, False), (competitor, True)]:
                if action in (1, 2, 3):
                    for column, w in enumerate(hidden[state]):
                        words[(action-1)*49 + column] = 0 if h.exact(w) == 0 else w ^ ((1 << 63) if negative else 0)
            gap = F(0)
            for coefficient, q0 in zip(words, original[:147]):
                if coefficient:
                    gap += h.exact(coefficient) * h.exact(q0)
                    products += 1
            if witness not in (1, 2, 3):
                gap += h.exact(scores[state][witness])
            if competitor not in (1, 2, 3):
                gap -= h.exact(scores[state][competitor])
            required = F(int(witness in (1,2,3)) + int(competitor in (1,2,3)), 1 << 40)
            if witness > competitor:
                required += F(1, 1 << 36)
            rhs = required-gap
            rounded, steps = upward(rhs, h, work)
            comparisons += steps
            raw = struct.pack('<148Q', rounded, *words)
            if raw not in lookup:
                index = len(unique)
                lookup[raw] = index
                unique.append(raw)
                identities.append({'row':index, 'rhs_word':format(rounded,'016x'),
                                   'exact_unrounded_rhs':h.scalar(rhs),
                                   'complete_row_bytes_sha256':h.sha(raw)})
            memberships.append({'state':state, 'witness':witness, 'competitor':competitor,
                                'branch':'ordinary_safe_witness' if locked is None else 'path_or_target',
                                'row':lookup[raw]})
    h.need(unique and len(memberships) <= 3*len(hidden), 'complete nonempty sufficient family')
    origin = all(h.exact(struct.unpack_from('<Q', raw)[0]) <= 0 for raw in unique)
    h.need(not origin, 'independent strict target excludes original Q147 words')
    wire = b'HNPLAN01' + struct.pack('<II', 147, len(unique)) + b''.join(unique)
    members_sha = h.sha(h.canonical(memberships))
    binding = h.framed('hepta.weight.native-strict-rows.v1', [GOAL_PROFILE.encode(),
                       parent_sha.encode(), goal_sha.encode(), h.sha(wire).encode(),
                       members_sha.encode(), struct.pack('<Q',len(unique)), struct.pack('<Q',len(memberships))])
    work['independent_row_derivation_products'] += products
    fields = {'available':len(unique)<=2048, 'dimensions':147, 'complete_unique_rows':len(unique),
              'complete_memberships':len(memberships), 'maximum_unique_rows':2048,
              'truncated_rows':0, 'truncated_memberships':0, 'memberships':memberships,
              'memberships_sha256':members_sha, 'unique_rows':identities,
              'complete_problem_sha256':h.sha(wire), 'row_binding_sha256':binding,
              'origin_satisfies_all_compiled_rows':False, 'exact_affine_products':products,
              'rhs_binary_search_comparisons':comparisons,
              'unavailable_reason':None if len(unique)<=2048 else 'complete unique halfspace count exceeds 2048; nothing was truncated'}
    return wire, fields


def derive_clearance(wire, report, h, work):
    """Independently reconstruct P+ and every certificate field; no QR or model.

    P is already independently reconstructed from the fixed goal/H/original Q.
    This method uses exact Fractions plus certified neighboring F64 words, not
    the native/owner integer implementation. It never demands exact P+ success.
    """
    h.need(wire[:8] == b'HNPLAN01', 'complete semantic wire magic')
    dim, count = struct.unpack_from('<II', wire, 8)
    h.need(dim == 147 and 1 <= count <= 2048 and len(wire) == 16+count*148*8,
           'complete semantic wire domain')
    rho, tau = F(1,1<<30), h.exact(0x3ddb7cdfd9d7bdbb)
    u, eta = F(1,1<<53), F(1,1<<1075)
    error = (5900+277+392)*u + 296*eta
    h.need(tau < F(1,1<<33) and error < F(1,1<<40) and
           rho-tau-error > F(895,1<<40), 'independent exact fixed clearance constants')
    rows, outside, comparisons = [], [], 0
    plus = bytearray(wire)
    for index in range(count):
        start, end = 16+index*148*8, 16+(index+1)*148*8
        raw = wire[start:end]
        words = struct.unpack('<148Q',raw)
        h.need(abs(h.exact(words[0])) <= 256 and
               all(abs(h.exact(x)) <= 1 for x in words[1:]) and
               sum(h.exact(x) != 0 for x in words[1:]) <= 98,
               'entire proved clearance RHS and two-H49 coefficient domain')
        exact_sum = h.exact(words[0])+rho
        next_word = numerical_sha = None
        if abs(exact_sum) > 256:
            outside.append(index)
        else:
            # Keep the P+ work separate from original semantic-row compilation.
            separate = {'independent_upward_neighbor_comparisons':0,
                        'independent_rhs_index_comparisons':0}
            next_word, steps = upward(exact_sum,h,separate)
            comparisons += steps
            work['independent_clearance_neighbor_comparisons'] += separate['independent_upward_neighbor_comparisons']
            work['independent_clearance_index_comparisons'] += separate['independent_rhs_index_comparisons']
            plus[start:start+8] = struct.pack('<Q',next_word)
            numerical_sha = h.sha(plus[start:end])
        work['independent_clearance_rows'] += 1
        rows.append({'row':index,'semantic_rhs_word':format(words[0],'016x'),
                     'exact_semantic_rhs_plus_clearance':h.scalar(exact_sum),
                     'numerical_rhs_word':None if next_word is None else format(next_word,'016x'),
                     'semantic_row_sha256':h.sha(raw),'numerical_row_sha256':numerical_sha})
    available = not outside
    plus = bytes(plus) if available else None
    numerical_sha = h.sha(plus) if available else None
    rows_sha = h.sha(h.canonical(rows))
    row_binding = report['compiled_halfspaces']['row_binding_sha256']
    relation = h.framed('hepta.weight.strict-numerical-clearance-binding.v1',[
        NUMERICAL_PROFILE.encode(),report['session_parent_sha256'].encode(),
        report['goal_evidence_sha256'].encode(),row_binding.encode(),h.sha(wire).encode(),
        (numerical_sha or '').encode(),struct.pack('<Q',count),
        struct.pack('<Q',0x3e10000000000000),struct.pack('<Q',0x3ddb7cdfd9d7bdbb),
        rows_sha.encode(),b'available=true' if available else b'available=false'])
    certificate = {
        'schema':'hepta.weight.strict-numerical-clearance.v1','numerical_profile':NUMERICAL_PROFILE,
        'available':available,'unavailable_rows':outside,
        'unavailable_reason':None if available else 'complete P+ RHS exceeds the original +/-256 domain; no clipping or alternative target',
        'original_anchor_sha256':report['session_parent_sha256'],
        'goal_evidence_sha256':report['goal_evidence_sha256'],
        'semantic_row_binding_sha256':row_binding,
        'semantic_problem_sha256':h.sha(wire),'numerical_problem_sha256':numerical_sha,
        'semantic_problem_wire_hex':None if available else wire.hex(),
        'semantic_problem_wire_location':'generated_summary.problem_wire_hex' if available else 'numerical_planning.semantic_problem_wire_hex',
        'numerical_problem_wire_hex':plus.hex() if available else None,
        'dimensions':147,'rows':count,'clearance_word':'3e10000000000000',
        'solver_feasibility_tolerance_word':'3ddb7cdfd9d7bdbb',
        'rhs_rule':'least finite F64 >= original upward semantic RHS + exact 2^-30',
        'coefficient_words_and_row_order_preserved':True,'truncated_rows':0,
        'semantic_variable':'exact actual stored Q147 minus original Q147',
        'numerical_variable':'finite solver proposal d before the existing RNE64 parameter add',
        'exact_stored_acceptance_problem':'semantic_P','numerical_solver_problem':'numerical_Pplus',
        'relation_rows':rows,'relation_rows_sha256':rows_sha,'relation_binding_sha256':relation,
        'work':{'rhs_binary_search_comparisons':comparisons,'complete_rows':count},
        'conditional_semantic_slack_lower_bound':{'coefficient_hex':'37f','exponent':-40},
        'lower_bound_requires_original_stored_radius_and_normal_finite_solver_return':True,
        'exact_Pplus_feasibility_verified':False,'optimizer_global_optimality_verified':False,
        'candidate_existence_proved':False,'global_weight_family_infeasibility_claimed':False,
        'acceptance_gate_relaxed':False,'alternative_target_retry_permitted':False}
    raw = h.canonical(certificate)
    digest = h.sha(raw)
    h.need(report['numerical_profile'] == NUMERICAL_PROFILE and
           report['numerical_planning'] == certificate and report['numerical_planning_sha256'] == digest,
           'complete independently reconstructed P/P+ relation and certificate')
    reference = None if not available else {
        'schema':'hepta.weight.strict-numerical-clearance-reference.v1','numerical_profile':NUMERICAL_PROFILE,
        'semantic_problem_sha256':h.sha(wire),'numerical_problem_sha256':numerical_sha,
        'clearance_certificate_sha256':digest,'clearance_certificate_bytes':len(raw),
        'relation_binding_sha256':relation,'clearance_word':'3e10000000000000',
        'exact_stored_acceptance_problem':'semantic_P','numerical_solver_problem':'numerical_Pplus'}
    return plus, reference, digest


def check_stored_semantic_halfspaces(wire, numerical_wire, plan, original, proposed, h, work):
    """One exact affine scan, original-P acceptance and diagnostic P+ slacks.

    P+ exact signs are reported but never used as a new acceptance requirement.
    """
    dim, count = struct.unpack_from('<II',wire,8)
    h.need(dim == 147 and len(wire) == len(numerical_wire) == 16+count*148*8,
           'two complete same-shape halfspace packets')
    delta = [h.exact(b)-h.exact(a) for a,b in zip(original[:147],proposed[:147])]
    slacks, plus_slacks = [], []
    for index in range(count):
        offset = 16+index*148*8
        words = struct.unpack_from('<148Q',wire,offset)
        next_words = struct.unpack_from('<148Q',numerical_wire,offset)
        h.need(words[1:] == next_words[1:], 'fixed all coefficient storage words')
        slack = -h.exact(words[0])
        for a,d in zip(words[1:],delta):
            slack += h.exact(a)*d
            work['independent_exact_affine_products'] += 1
        slacks.append(slack)
        plus_slacks.append(slack+h.exact(words[0])-h.exact(next_words[0]))
    negative = [i for i,x in enumerate(slacks) if x < 0]
    witness = min(range(count),key=lambda i:slacks[i])
    native = plan['stored_candidate_halfspaces']
    h.need(native['rows_verified'] == count and native['negative_rows'] == negative and
           native['negative_row_count'] == len(negative) and
           native['zero_row_count'] == sum(x == 0 for x in slacks) and native['minimum_row'] == witness and
           h.unscalar(native['minimum_slack']) == slacks[witness] and
           native['exact_stored_candidate_satisfies_supplied_halfspaces'] == (not negative),
           'entire actual stored semantic P acceptance')
    conditional = plan['solver']['numerical_kkt_met'] and plan['candidate_budget']['head_budget_pass']
    if conditional:
        point = [h.exact(int(x,16)) for x in plan['solver']['point_words']]
        h.need(len(point) == 147 and all(abs(a-b) < F(4,1<<53) for a,b in zip(point,delta)),
               'actual finite inverse-add storage bound')
        h.need(sum((x*x for x in point),F(0)) < 4, 'actual solver point norm below two')
        work['independent_clearance_point_norm_products'] += 147
        h.need(slacks[witness] > F(895,1<<40),
               'normal finite original-budget proposal must satisfy proved strict semantic clearance')
    return {'rows':count,'negative_rows':negative,'minimum_slack':h.scalar(slacks[witness]),
            'numerical_Pplus_negative_rows_diagnostic_only':[i for i,x in enumerate(plus_slacks) if x < 0],
            'numerical_Pplus_minimum_slack_diagnostic_only':h.scalar(min(plus_slacks)),
            'Pplus_exact_feasibility_required':False,
            'conditional_proved_semantic_margin_verified':conditional}


def check_summary(summary, request, report, wire, original, h):
    gate = request['gate']
    goal_bytes = h.canonical(report['goal'])
    sources = [{'name':name,'bytes':len(raw),'sha256':h.sha(raw)} for name,raw in [
        ('compiled_graph_wire',bytes.fromhex(gate['graph_wire_hex'])),
        ('feature_x85',bytes.fromhex(gate['feature_f64_le_hex']))]]
    sources.extend([{'name':'native_hidden_h49','bytes':report['goal']['states']*49*8,
                     'sha256':report['goal']['native_hidden_f64_le_sha256']},
                    {'name':'native_strict_goal','bytes':len(goal_bytes),'sha256':h.sha(goal_bytes)}])
    numerical = report['numerical_planning']
    plus = bytes.fromhex(numerical['numerical_problem_wire_hex'])
    certificate = h.canonical(numerical)
    sources.extend([{'name':'native_strict_numerical_problem','bytes':len(plus),'sha256':h.sha(plus)},
                    {'name':'native_strict_clearance_certificate','bytes':len(certificate),'sha256':h.sha(certificate)}])
    h.need(summary['sources'] == sources and bytes.fromhex(summary['problem_wire_hex']) == wire
           and summary['problem_sha256'] == h.sha(wire), 'complete internally generated summary')
    h.need(summary['fixed_b_words'] == [format(x,'016x') for x in original[147:]], 'entire fixed B49 words')
    parts = [struct.pack('<Q',len(sources))]
    for item in sources:
        parts.append(h.framed('hepta.weight.conditional-q147-source.v1',
                     [item['name'].encode(),struct.pack('<Q',item['bytes']),item['sha256'].encode()]).encode())
    source_sha = h.framed('hepta.weight.conditional-q147-sources.v1',parts)
    rows = struct.unpack_from('<I',wire,12)[0]
    binding = h.framed('hepta.weight.conditional-q147-summary.v1', [QPROFILE.encode(),
                       request['anchor']['sha256'].encode(), report['fixed_noneditable_model_semantics_sha256'].encode(),
                       h.sha(wire).encode(), h.sha(struct.pack('<49Q',*original[147:])).encode(),
                       source_sha.encode(),struct.pack('<Q',rows),struct.pack('<Q',147)])
    h.need(summary['summary_binding_sha256'] == binding, 'full original-trunk summary binding')


def verify_world(directory, report_raw, rn, h, output):
    request_raw = (directory/'REQUEST.private.json').read_bytes()
    request, report = h.parse(request_raw), h.verify_raw_payload(report_raw)
    h.need(report['request_sha256'] == h.sha(request_raw) and report['named_source_binding_sha256'] == NATIVE_SOURCE,
           'strict complete request and native source identity')
    h.need(report['named_source_binding_is_complete_execution_closure'] is False, 'source closure scope')
    h.need(report['schema'] == SCHEMA and report['operation'] == OPERATION and
           report['goal_profile'] == GOAL_PROFILE and report['planning_profile'] == QPROFILE and
           report['objective_profile'] == OBJECTIVE and report['numerical_profile'] == NUMERICAL_PROFILE, 'strict registered profiles')
    for flag in FALSE_FLAGS:
        h.need(report[flag] is False, 'unsupported strict claim: '+flag)
    for flag in ['original_parent_equals_norm_anchor','source49_and_all_state_profile_required',
                 'stored_candidate_halfspaces_mandatory']:
        h.need(report[flag] is True, 'missing strict contract: '+flag)
    parent_raw = bytes.fromhex(request['anchor']['bytes_hex'])
    parent = h.parse(parent_raw)
    original = h.head(parent)
    parent_sha = h.sha(parent_raw)
    h.need(parent_sha == request['anchor']['sha256'] == report['session_parent_sha256'] == report['anchor_checkpoint_sha256'],
           'same complete original parent and norm anchor')
    inspection = report['inspection']
    serialized = bytes.fromhex(inspection['serialized_checkpoint_hex'])
    h.need(h.sha(serialized)==inspection['serialized_checkpoint_sha256'] and h.typed(h.parse(serialized))==h.typed(parent),
           'complete typed model inspection')
    final_raw = bytes.fromhex(report['final_checkpoint_hex'])
    h.need(h.sha(final_raw)==report['final_sha256'], 'complete final checkpoint pin')
    domain = report['domain']
    norm = sum((h.exact(x)**2 for x in original[:147]),F(0))
    h.need(norm < 4 and h.unscalar(domain['original_q147_squared_norm'])==norm and
           h.unscalar(domain['stored_delta_squared_radius'])==norm/4, 'exact source49 norm admission')
    h.need(domain['opaque_backend_conformance_claimed'] is False and domain['rational_error_bound_verified'] is True,
           'numeric profile and finite-domain scope')
    # Check the uniform rational bridge independently without sqrt or floats.
    u, eta = F(1,1<<53), F(1,1<<1075)
    bridge = F(21)*98*u/(1-98*u)+98*eta/(1-98*u)+(21*u+49*eta)/(1-u)
    h.need(bridge < F(2101)*u+149*eta < F(2102)*u < F(1,1<<40), 'exact gamma98 bridge')
    gate_request = request['gate']
    encoded_gate = json.dumps({k:gate_request[k] for k in GATE_KEYS},separators=(',',':'),allow_nan=False).encode()
    h.need(report['gate_request_binding_sha256']==h.sha(encoded_gate), 'typed FullGate field-order serialization')
    h.need(gate_request['minimum_gain_word']=='0000000000000000' and gate_request['require_all_states_nondecreasing'] is True,
           'unchanged strict-zero complete-state gate')
    graph = h.parse((directory/'GRAPH.json').read_bytes())
    n = len(graph['states'])
    hidden_raw = (directory/'ORIGINAL_H.f64le').read_bytes()
    hidden = list(struct.iter_unpack('<49Q',hidden_raw))
    saved_logits = list(struct.iter_unpack('<4Q',(directory/'ORIGINAL_KEEP_logits.f64le').read_bytes()))
    saved_scores = list(struct.iter_unpack('<6Q',(directory/'ORIGINAL_KEEP_scores.f64le').read_bytes()))
    saved_actions = list(struct.unpack('<'+'q'*n,(directory/'ORIGINAL_KEEP_actions.i64le').read_bytes()))
    h.need(len(hidden)==len(saved_logits)==len(saved_scores)==n, 'all fixed source49 rows')
    h.need(all(abs(h.exact(w))<=1 for row in hidden for w in row) and all(row[48]==h.word(1.0) for row in hidden),
           'entire H domain and exact bias-one')
    goal = report['goal']
    h.need(goal['native_hidden_f64_le_sha256']==h.sha(hidden_raw), 'new native H matches exact original retained words')
    for key in ['graph_sha256','feature_sha256','state_order_sha256','feature_binding_sha256']:
        h.need(goal[key]==gate_request[key], 'goal original request identity: '+key)
    h.need(goal['fixed_b49_words_sha256']==h.sha(struct.pack('<49Q',*original[147:])), 'fixed B49 identity')
    work = {key:0 for key in ['independent_isa_rne_mul','independent_isa_rne_add','independent_exact_affine_products',
        'independent_exact_dp_calls','independent_exact_dp_states','independent_exact_dp_edge_terms',
        'independent_readout_rne_mul','independent_readout_rne_add','independent_q_score_rows',
        'independent_cover_action_rows','independent_cover_edge_terms','independent_bfs_visited_states',
        'independent_bfs_examined_edge_terms','independent_strict_bound_edge_products',
        'independent_row_derivation_products','independent_upward_neighbor_comparisons',
        'independent_rhs_index_comparisons','independent_clearance_rows',
        'independent_clearance_neighbor_comparisons','independent_clearance_index_comparisons',
        'independent_clearance_point_norm_products','hidden_forward_calls','new_exp_calls','new_qr_calls']}
    policy, terminals, trace = readout(original,hidden,saved_logits,saved_scores,masks(graph),rn,h,work,True)
    h.need(policy==saved_actions and trace==goal['native_parent_score_trace_sha256'], 'full original source49 action/score trace')
    h.need(goal['terminal_score_words_order_0_4_5']==[[format(row[a],'016x') for a in (0,4,5)] for row in saved_scores],
           'native fixed B-derived terminal scores')
    before = h.exact_dp(graph,policy,work)
    ids = gate_request['state_ids']
    h.need(h.value_trace(before,ids)==goal['native_parent_exact_values_trace_sha256'], 'complete independent KEEP values')
    expected_goal, advantages, lower = derive_goal(graph,policy,terminals,before,ids,h,work)
    for key,value in expected_goal.items():
        h.need(goal[key]==value, 'complete exact safe-goal field: '+key)
    h.need(h.sha(h.canonical(goal))==report['goal_evidence_sha256'], 'entire goal evidence serialization')
    outcome = {'world':directory.name,'status':report['status'],'accepted':report['accepted'],'work':work,
               'goal_available':goal['available'],'target':goal['target'],'path':goal['path'],
               'strict_root_gain_lower_bound':goal['strict_root_gain_lower_bound'],
               'parent_trace_verified':True,'all_safe_advantages_recomputed':True,
               'global_weight_family_no_go_claimed':False,'full_value_gate_exercised':False,
               'native_hidden_rows':n,'native_head_rows':n,'native_exact_DP_calls':1,
               'native_QR_invocations':0,'native_full_transaction_invocations':0,
               'actual_candidates_accepted':0,'no_fallback_target_or_world':True,
               'old_candidate_or_external_affine_rows_used':False}
    wire = None
    row_binding = numerical_certificate_sha = compose_binding = ''
    numerical_wire = numerical_reference = None
    if goal['available']:
        wire, expected_rows = derive_rows(goal,hidden,original,saved_scores,parent_sha,report['goal_evidence_sha256'],h,work)
        rows = report['compiled_halfspaces']
        for key,value in expected_rows.items():
            h.need(rows[key]==value, 'complete compiled row field: '+key)
        h.need(rows['global_infeasibility_claimed'] is False and rows['candidate_existence_proved'] is False,
               'sufficient row family is not global feasibility')
        row_binding = rows['row_binding_sha256']
        outcome.update(complete_unique_rows=rows['complete_unique_rows'],complete_memberships=rows['complete_memberships'],
                       compiled_rows_available=rows['available'],origin_excluded=True)
        with (output/(directory.name+'.COMPILED.private.hnplan')).open('xb') as f:
            f.write(wire)
        if rows['available']:
            numerical_wire, numerical_reference, numerical_certificate_sha = derive_clearance(wire,report,h,work)
            outcome['numerical_clearance_available'] = numerical_wire is not None
            outcome['semantic_problem_sha256'] = h.sha(wire)
            outcome['numerical_problem_sha256'] = None if numerical_wire is None else h.sha(numerical_wire)
            outcome['numerical_clearance_certificate_sha256'] = numerical_certificate_sha
            if numerical_wire is not None:
                check_summary(report['generated_summary'],request,report,wire,original,h)
                with (output/(directory.name+'.NUMERICAL_PPLUS.private.hnplan')).open('xb') as f:
                    f.write(numerical_wire)
            else:
                h.need(report['generated_summary'] is None, 'numerical domain refusal creates no summary')
        else:
            h.need(report['numerical_planning'] is None and report['numerical_planning_sha256'] is None,
                   'overlarge semantic family does not create numerical token')
    else:
        h.need(report['compiled_halfspaces'] is None and report['numerical_planning'] is None and
               report['numerical_planning_sha256'] is None, 'unavailable goal did not invent rows or numerical token')
    composed = report['composed']
    after = None
    if composed is not None:
        h.need(goal['available'] and report['compiled_halfspaces']['available'] and numerical_wire is not None,
               'planner only receives complete semantic rows plus admitted numerical token')
        plan = composed['planning']
        h.need(plan['numerical_planning'] == numerical_reference and
               plan['solver']['input_problem_sha256'] == h.sha(numerical_wire) and
               plan['solver']['input_problem_role'] == 'numerical_Pplus' and
               plan['solver']['exact_Pplus_feasibility_verified'] is False,
               'actual numerical solver input is P+; semantic stored acceptance remains P')
        compose_binding = composed['composition_binding_sha256']
        outcome['native_QR_invocations'] = composed['optimizer_invocations']
        outcome['native_full_transaction_invocations'] = composed['full_transaction_invocations']
        h.need(outcome['native_QR_invocations']==1 and plan['private_parameters_restored'] is True, 'single private bounded planner')
        h.need(plan['problem_sha256']==h.sha(wire) and plan['summary_binding_sha256']==report['generated_summary']['summary_binding_sha256'],
               'planner semantic acceptance binds exactly original P')
        h.need(composed['strict_stored_halfspaces_required'] is True, 'actual stored delta gate is mandatory')
        for key in ['accepted','status','final_sha256','final_checkpoint_hex',
                    'parent_retained_complete_bytes_verified','transaction_rollback_verified']:
            h.need(composed[key]==report[key], 'complete nested transition join: '+key)
        candidate = proposed = None
        if plan['candidate_budget'] is not None:
            program = [{'target':'readout','rect':[0,3,0,49],
                        'operation':{'opcode':'add','alpha_word':'3ff0000000000000',
                                     'delta_words':plan['solver']['point_words']}}]
            candidate, original2, proposed = h.apply_one_add(parent,program,rn,work)
            h.need(original2==original, 'same original reconstruction')
            distance = sum(((h.exact(b)-h.exact(a))**2 for a,b in zip(original[:147],proposed[:147])),F(0))
            budget = plan['candidate_budget']
            h.need(h.unscalar(budget['head_anchor_squared_distance'])==distance and
                   h.unscalar(budget['head_budget_squared'])==norm/4 and
                   budget['head_budget_pass']==(distance<=norm/4), 'actual stored Q radius, including refusal')
            h.need(budget['structure_budget_pass'] is True and h.unscalar(budget['structure_anchor_squared_distance'])==0 and
                   h.unscalar(budget['combined_anchor_squared_distance'])==distance, 'complete trunk protected cost')
            outcome['exact_budget']={'distance':h.scalar(distance),'radius_squared':h.scalar(norm/4),
                                     'head_budget_pass':distance<=norm/4}
            if plan['stored_candidate_halfspaces'] is not None:
                outcome['exact_halfspaces']=check_stored_semantic_halfspaces(wire,numerical_wire,plan,original,proposed,h,work)
            if plan['proposal_ready']:
                h.need(plan['program']==program and h.sha(h.canonical(program))==plan['program_sha256'],
                       'one exact Q147 program linked to solver stored words')
        if plan['proposal_ready']:
            h.need(candidate is not None and proposed is not None and plan['candidate_budget'] is not None,
                   'ready proposal requires independently materialized candidate')
            h.need(plan['candidate_budget']['head_budget_pass'] is True and distance<=norm/4,
                   'ready proposal must satisfy actual stored original-anchor Q radius')
        ready = plan['proposal_ready'] and plan['stored_candidate_halfspaces']['exact_stored_candidate_satisfies_supplied_halfspaces']
        h.need(composed['strict_stored_halfspaces_pass']==bool(plan['stored_candidate_halfspaces'] and
               plan['stored_candidate_halfspaces']['exact_stored_candidate_satisfies_supplied_halfspaces']), 'strict stored slack result')
        if ready:
            tx = composed['transaction']
            h.need(type(tx) is dict and type(tx['gate']) is dict, 'confirmed transaction full gate required for complete work accounting')
            gate = tx['gate']
            h.need(composed['candidate_identity_join_verified'] is True and
                   composed['planned_candidate_sha256']==plan['planned_candidate_sha256']==composed['actual_candidate_sha256']==tx['candidate_sha256'],
                   'complete planned/ISA candidate identity join')
            candidate_policy, candidate_terminals, candidate_trace = readout(proposed,hidden,saved_logits,saved_scores,masks(graph),rn,h,work,False)
            h.need(candidate_terminals==terminals and gate['parent_actions']==policy and gate['candidate_actions']==candidate_policy and
                   gate['parent_logit_score_trace_sha256']==trace and gate['candidate_logit_score_trace_sha256']==candidate_trace,
                   'complete candidate source49 actions and numeric traces')
            h.need(gate['parent_hidden_f64_le_sha256']==h.sha(hidden_raw)==gate['candidate_hidden_f64_le_sha256'] and
                   gate['candidate_hidden_reused_from_current_parent'] is True and
                   gate['hidden_forwards']==n and gate['head_forwards']==2*n and gate['exact_policy_evaluations']==2,
                   'same-call complete H reuse and exact native work')
            after = h.exact_dp(graph,candidate_policy,work)
            h.need(gate['parent_exact_values_trace_sha256']==h.value_trace(before,ids) and
                   gate['candidate_exact_values_trace_sha256']==h.value_trace(after,ids), 'all exact value vectors')
            gains=[b-a for a,b in zip(before,after)]
            negative=[i for i,v in enumerate(gains) if v<0]
            positive=sum(v>0 for v in gains);equal=sum(v==0 for v in gains)
            root=graph['initial'];expected_accept=gains[root]>0 and not negative
            h.need(gate['positive_states']==positive and gate['equal_states']==equal and
                   [x['state_index'] for x in gate['negative_states']]==negative, 'all-state strict floor classification')
            for item in gate['negative_states']:
                i=item['state_index'];h.need(item['state_id']==ids[i] and h.unscalar({k:item[k] for k in ['coefficient_hex','exponent']})==gains[i], 'negative exact witness')
            for key,v in [('parent_root_value',before[root]),('candidate_root_value',after[root]),('root_gain',gains[root])]:
                h.need(h.unscalar(gate[key])==v, 'exact root quantity: '+key)
            h.need(all(goal['safe_masks'][i] & (1<<a) and (goal['required_actions'][i] is None or goal['required_actions'][i]==a)
                       for i,a in enumerate(candidate_policy)), 'candidate remains in the sufficient strict action family')
            h.need(lower is not None and gains[root]>=lower>0, 'candidate attains the positive path-derived lower bound')
            h.need(gate['internally_compiled_strict_family_membership_verified'] is True and
                   gate['internally_compiled_strict_root_bound_verified'] is True, 'native strict family and lower-bound gate')
            h.need(gate['accepted']==tx['accepted']==report['accepted']==expected_accept and
                   gate['all_states_nondecreasing']==(not negative) and gate['strict_root_gain']==(gains[root]>0) and
                   gate['require_all_states_nondecreasing'] is True, 'exact complete decision')
            if expected_accept:
                h.need(h.typed(h.parse(final_raw))==h.typed(candidate) and report['final_sha256']==tx['candidate_sha256'],
                       'complete accepted candidate typed tree')
                h.need(report['transaction_rollback_verified'] is False and report['parent_retained_complete_bytes_verified'] is False,
                       'acceptance is not a rollback')
            else:
                h.need(final_raw==parent_raw and report['transaction_rollback_verified'] is True and
                       tx['rollback_complete_source_bytes_verified'] is True and tx['rollback_words_verified'] is True,
                       'confirmed complete-byte rejection rollback')
            outcome.update(full_value_gate_exercised=True,native_head_rows=2*n,native_exact_DP_calls=2,
                           root_gain=h.scalar(gains[root]),root_gain_f64=float(gains[root]),positive_states=positive,
                           equal_states=equal,negative_state_count=len(negative),actual_candidates_accepted=int(expected_accept),
                           action_changes=sum(a!=b for a,b in zip(policy,candidate_policy)),
                           candidate_sha256=tx['candidate_sha256'],final_sha256=report['final_sha256'],
                           full_final_bytes_restored_if_rejected=not expected_accept)
        else:
            h.need(composed['transaction'] is None and composed['full_transaction_invocations']==0,
                   'abstention does not invoke a candidate transaction')
            outcome.update(planning_abstention=plan['abstention'],strict_planning_refusal=composed['strict_planning_refusal'],
                           solver_point_all_zero=all(h.exact(int(w,16))==0 for w in plan['solver']['point_words']))
    else:
        numerical_unavailable = (goal['available'] and report['compiled_halfspaces']['available']
                                 and report['numerical_planning']['available'] is False)
        expected_status = ('NUMERICAL_CLEARANCE_UNAVAILABLE_PARENT_RETAINED' if numerical_unavailable
                           else 'STRICT_GOAL_UNAVAILABLE_PARENT_RETAINED')
        h.need(report['status'] == expected_status and report['generated_summary'] is None,
               'complete unavailable sufficient or numerical family does not plan')
    if not outcome['full_value_gate_exercised']:
        h.need(report['accepted'] is False and final_raw==parent_raw and
               report['parent_retained_complete_bytes_verified'] is True and report['transaction_rollback_verified'] is False,
               'abstention retains parent; no invented transaction rollback')
    native_work=report['work']
    for key,expected in [('native_hidden_rows',n),('native_full_head_rows_at_least',outcome['native_head_rows']),
                         ('native_exact_policy_evaluations_at_least',outcome['native_exact_DP_calls']),
                         ('optimizer_invocations',outcome['native_QR_invocations']),
                         ('full_transaction_invocations',outcome['native_full_transaction_invocations'])]:
        h.need(native_work[key]==expected, 'complete branch-specific native work: '+key)
    h.need(native_work['arithmetic_call_counts_complete'] is True and native_work['gradient_steps']==0 and native_work['new_worlds']==0,
           'no unknown arithmetic is recorded as zero')
    parts=[GOAL_PROFILE,OBJECTIVE,QPROFILE,parent_sha,report['fixed_noneditable_model_semantics_sha256'],
           report['gate_request_binding_sha256'],report['goal_evidence_sha256'],row_binding,numerical_certificate_sha,compose_binding,
           report['final_sha256'],report['status'],'accepted=true' if report['accepted'] else 'accepted=false']
    h.need(report['strict_composition_binding_sha256']==h.framed('hepta.weight.native-strict-plan-transaction-binding.v2',[x.encode() for x in parts]),
           'full strict stage and result binding')
    with (output/(directory.name+'.VALUES.private.json')).open('xb') as f:
        f.write(h.canonical({'parent':[h.scalar(v) for v in before],
                            'candidate':None if after is None else [h.scalar(v) for v in after]})+b'\n')
    return outcome
