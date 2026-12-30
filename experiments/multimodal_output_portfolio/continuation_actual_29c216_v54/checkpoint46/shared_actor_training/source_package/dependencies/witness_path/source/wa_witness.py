"""One fixed actor pair evaluated on complete own children, plus a full-class upper."""
from fractions import Fraction as F
import wa_contract as C
from wa_io import need, fields, parse, pin, raw_json, SOURCE_ROOT
from wa_graph import rat, wire, iv, ivwire, graph_check, visible, features, feature_bytes
from wa_chain import stage
from wa_risk import Work


def make_witness(data, store, check):
    fields(data, ('schema', 'extract_result', 'extract_receipt', 'actor_result', 'actor_receipt'), 'Finite witness input')
    need(data['schema'] == C.PROFILE + '.witness-input', 'Independent new risk-witness identity')
    er, ex = stage(data['extract_result'], data['extract_receipt'], 'extract', check)
    ar, ac = stage(data['actor_result'], data['actor_receipt'], 'actor', check)
    graph = parse(ex['GRAPH.json']); teacher = parse(ex['TEACHER.original_projection.json'])
    view = parse(ex['VISIBLE_GRAPH.json']); actor = parse(ac['ACTOR_RECORDS.json']); am = parse(ac['ACTOR_MANIFEST.json'])
    need(er['graph'] == pin(ex['GRAPH.json']) and er['teacher'] == pin(ex['TEACHER.original_projection.json'])
         and er['visible_graph'] == pin(ex['VISIBLE_GRAPH.json'])
         and graph['original_teacher'] == er['teacher'] and graph['visible_graph'] == er['visible_graph'],
         'Exact original scalar graph, visible projection and teacher are separate')
    need(graph['schema'] == C.PROFILE + '.extracted-graph' and graph['parent_source_manifest_sha256'] == C.PARENT_MF
         and graph['fixed_request_mu'] == [wire(F(1, 2)), wire(F(1, 2))]
         and graph['original_acceptance_and_owner_unchanged'] is True, 'Same fixed graph and external measure')
    checked = graph_check(graph['rows'])
    need(view['rows'] == visible(graph['rows']) and actor['visible_graph'] == er['visible_graph']
         and ar['visible_graph'] == er['visible_graph'] and actor['extract_result'] == pin(ex['RESULT.json'])
         and ac['VISIBLE_GRAPH.original.json'] == ex['VISIBLE_GRAPH.json'], 'Actor opened only the exact reward-free projection')
    need(ar['actor_records'] == pin(ac['ACTOR_RECORDS.json']) and ar['actor_manifest'] == pin(ac['ACTOR_MANIFEST.json'])
         and actor['actor_manifest'] == ar['actor_manifest'] and am['visible_graph'] == er['visible_graph']
         and am['case'] == actor['case'] == ar['case'] and am['actor_uses_targets_hard_rewards_laws_or_future_children'] is False,
         'Exact shared actor source, parameters and actual saved predictions')
    work = Work(check); gate_rows = []; roots = {t: [] for t in C.TABLES}; action_trace = []
    need(len(actor['rows']) == len(teacher['rows']) == 2, 'Both actor and original teacher rows')
    for i, (nodes, acts, fees, order) in enumerate(checked):
        ar_nodes = actor['rows'][i]['nodes']; teacher_nodes = {n['key']: n for n in teacher['rows'][i]['nodes']}
        need(actor['rows'][i]['index'] == teacher['rows'][i]['index'] == i
             and set(ar_nodes) == set(teacher_nodes) == set(nodes), 'All actual nodes, not only selected reaches')
        vnodes = {n['key']: n for n in view['rows'][i]['nodes']}
        tables = {t: {} for t in C.TABLES}; qtables = {}; out_nodes = {}
        for key in order:
            check(); n = nodes[key]; aa = acts[key]; prediction = ar_nodes[key]
            need(prediction['identity'] == n['identity'] and prediction['legal_actions'] == list(aa)
                 and teacher_nodes[key]['identity'] == n['identity'], 'Same current node in all three paths')
            nontrivial = len(aa) > 1
            wanted_feature = feature_bytes(features(vnodes[key])).hex() if nontrivial else None
            need(prediction['visible_feature_hex'] == wanted_feature, 'Exact current-resource actor feature bytes')
            d = C.P if n['remaining_flows'] else F(0); e = F(0) if n['entry_paid'] else C.P
            gate_node = {k: v for k, v in n.items() if k != 'physical_ticks'}; gate_node['tables'] = {}
            for t in C.TABLES:
                q = {}; proofs = {}
                for a in aa:
                    if a == 'stop':
                        x = rat(n['hard']) - fees['emit']; q[a] = work.outward(x, x)
                    elif a == 'reset':
                        child = tables[t][n['children'][a][0]]
                        q[a] = work.outward(child[0] - C.P, child[1] - C.P)
                    else:
                        kids = [tables[t][k] for k in n['children'][a]]
                        r, proof = work.enclosure(tuple(rat(x) for x in n['p']), kids, F(1, 4), F(1, 2))
                        q[a] = work.outward(C.GAMMA * (r[0] - fees['flow']) - e,
                                             C.GAMMA * (r[1] - fees['flow']) - e)
                        proofs[a] = proof
                if t == 'optimal':
                    value = work.box(work.outward(max(x[0] for x in q.values()) - d,
                                                  max(x[1] for x in q.values()) - d))
                    record = {'value': ivwire(value), 'risk': proofs}
                    need(record['value'] == teacher_nodes[key]['optimal_envelope']['value'],
                         'All-options recomputation matches the exact saved dynamic envelope')
                else:
                    pred = prediction['policies'][t]; choice = pred['choice']
                    need(choice in aa, 'New own policy uses a feasible current action')
                    value = work.box(work.outward(q[choice][0] - d, q[choice][1] - d))
                    record = {'choice': choice, 'value': ivwire(value), 'risk': proofs}
                tables[t][key] = value; gate_node['tables'][t] = record
                action_trace.append({'row': i, 'key': key, 'table': t,
                    'before_decision_Q': {a: ivwire(x) for a, x in q.items()},
                    'decision': wire(d), 'entry': wire(e), 'children_table': t})
            gate_node['visible_feature_hex'] = wanted_feature
            gate_node['critic_Q'] = prediction['policies']['proposal']['scores'] if nontrivial else None
            out_nodes[key] = gate_node
        gate_rows.append({'index': i, 'fees': graph['rows'][i]['fees'],
                          'nodes': [out_nodes[n['key']] for n in graph['rows'][i]['nodes']]})
        for t in C.TABLES:
            r = tables[t]['root']; roots[t].append(work.box(work.outward(r[0] - fees['root'], r[1] - fees['root'])))
    initial = {}
    for t in C.TABLES:
        v, proof = work.enclosure((F(1, 2), F(1, 2)), roots[t], F(1, 2), F(1, 4))
        initial[t] = {'risk': proof, 'value': ivwire(v)}
    old = teacher['all_original_comparisons']['dynamic']['value']['measures']['mu']['optimal_envelope']['value']
    need(initial['optimal']['value'] == old, 'Same original full-class initial bound; not own-policy upper')
    prereq = {}
    for k, wanted in er['gate_originals'].items():
        raw = ex['evidence/' + k + '.json']; need(pin(raw) == wanted, 'Exact original gate prerequisite')
        store.write('evidence/' + k + '.json', raw)
        prereq[k] = {'path': 'evidence/' + k + '.json', **pin(raw)}
    for k, filename in (('visible_feature_contract', 'VISIBLE_FEATURE_CONTRACT.json'),
                        ('actor_source_and_parameter_manifest', 'ACTOR_MANIFEST.json'),
                        ('actor_inference_saved_records', 'ACTOR_RECORDS.json')):
        raw = ac[filename]; store.write('evidence/' + k + '.json', raw)
        prereq[k] = {'path': 'evidence/' + k + '.json', **pin(raw)}
    fields(prereq, C.PREREQUISITES, 'All eight complete gate input originals')
    gate = {'schema': 'ndu.shared-actor.saved-interval-gate.input.v1', 'source_manifest_sha256': C.PARENT_MF,
            'prerequisites': prereq, 'rows': gate_rows, 'initial': initial}
    store.obj('GATE_INPUT.json', gate); store.obj('ALL_ACTION_Q.json', {'records': action_trace})
    store.write('GRAPH.original.json', ex['GRAPH.json']); store.write('VISIBLE_GRAPH.original.json', ex['VISIBLE_GRAPH.json'])
    store.write('TEACHER.original_projection.json', ex['TEACHER.original_projection.json'])
    store.obj('COUNTS.json', work.counts())
    return {'schema': C.PROFILE + '.witness-result', 'passed': True, 'case': actor['case'],
        'parent_source_manifest_sha256': C.PARENT_MF, 'gate_input': store.files['GATE_INPUT.json'],
        'all_action_Q': store.files['ALL_ACTION_Q.json'], 'graph': er['graph'],
        'actor_records': ar['actor_records'], 'actor_manifest': ar['actor_manifest'],
        'counts': work.counts(), 'all_options_bound_matches_original_teacher': True,
        'baseline_and_proposal_always_use_own_children': True,
        'independent_gate_source_sha256': C.GATE_SHA, 'independent_gate_actual': None,
        'original_DS_acceptance_owner_and_normal_changed': False,
        'trained_actor_online_integration_or_generalization_claimed': False}

