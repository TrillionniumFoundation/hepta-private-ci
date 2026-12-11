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
SCHEMA = 'hepta.weight.native-strict-plan-transaction.v1'
QPROFILE = 'original-trunk.fixed-B49.q147.v1'
OBJECTIVE = 'hepta.renewal.six-tick.stored-f64-dyadic-additive-no-renormalization.v1'
NATIVE_SOURCE = 'ed3bd926b79ef3ecc05db0921d14f32c2e613c73e77bd0f40904263658c7789f'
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


def check_summary(summary, request, report, wire, original, h):
    gate = request['gate']
    goal_bytes = h.canonical(report['goal'])
    sources = [{'name':name,'bytes':len(raw),'sha256':h.sha(raw)} for name,raw in [
        ('compiled_graph_wire',bytes.fromhex(gate['graph_wire_hex'])),
        ('feature_x85',bytes.fromhex(gate['feature_f64_le_hex']))]]
    sources.extend([{'name':'native_hidden_h49','bytes':report['goal']['states']*49*8,
                     'sha256':report['goal']['native_hidden_f64_le_sha256']},
                    {'name':'native_strict_goal','bytes':len(goal_bytes),'sha256':h.sha(goal_bytes)}])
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
           report['objective_profile'] == OBJECTIVE, 'strict registered profiles')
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
        'independent_rhs_index_comparisons','hidden_forward_calls','new_exp_calls','new_qr_calls']}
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
    row_binding = compose_binding = ''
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
            check_summary(report['generated_summary'],request,report,wire,original,h)
    else:
        h.need(report['compiled_halfspaces'] is None, 'unavailable goal did not invent rows')
    composed = report['composed']
    after = None
    if composed is not None:
        h.need(goal['available'] and report['compiled_halfspaces']['available'], 'planner only receives full bounded rows')
        plan = composed['planning']
        compose_binding = composed['composition_binding_sha256']
        outcome['native_QR_invocations'] = composed['optimizer_invocations']
        outcome['native_full_transaction_invocations'] = composed['full_transaction_invocations']
        h.need(outcome['native_QR_invocations']==1 and plan['private_parameters_restored'] is True, 'single private bounded planner')
        h.need(plan['problem_sha256']==h.sha(wire) and plan['summary_binding_sha256']==report['generated_summary']['summary_binding_sha256'],
               'planner consumes exactly the generated problem')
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
                outcome['exact_halfspaces']=h.check_halfspaces(wire,plan,original,proposed,work)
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
        h.need(report['status']=='STRICT_GOAL_UNAVAILABLE_PARENT_RETAINED' and report['generated_summary'] is None,
               'unavailable sufficient family does not plan')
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
           report['gate_request_binding_sha256'],report['goal_evidence_sha256'],row_binding,compose_binding,
           report['final_sha256'],report['status'],'accepted=true' if report['accepted'] else 'accepted=false']
    h.need(report['strict_composition_binding_sha256']==h.framed('hepta.weight.native-strict-plan-transaction-binding.v1',[x.encode() for x in parts]),
           'full strict stage and result binding')
    with (output/(directory.name+'.VALUES.private.json')).open('xb') as f:
        f.write(h.canonical({'parent':[h.scalar(v) for v in before],
                            'candidate':None if after is None else [h.scalar(v) for v in after]})+b'\n')
    return outcome
