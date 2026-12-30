"""Independent saved route/actor arithmetic joins; no isqrt, risk evaluator or DS import."""
from fractions import Fraction as F
import wa_contract as C
from wa_io import need, fields, parse, pin, raw_json, SOURCE_ROOT
from wa_graph import rat, wire, graph_check
from wa_chain import stage


def verify_route(data, store, check):
    fields(data, ('schema', 'extract_result', 'extract_receipt', 'actor_result', 'actor_receipt',
                  'witness_result', 'witness_receipt'), 'Full saved route input')
    need(data['schema'] == C.PROFILE + '.route-input', 'Independent source/data route namespace')
    er, ex = stage(data['extract_result'], data['extract_receipt'], 'extract', check)
    ar, ac = stage(data['actor_result'], data['actor_receipt'], 'actor', check)
    wr, wc = stage(data['witness_result'], data['witness_receipt'], 'witness', check)
    graph = parse(ex['GRAPH.json']); actor = parse(ac['ACTOR_RECORDS.json']); manifest = parse(ac['ACTOR_MANIFEST.json'])
    gate = parse(wc['GATE_INPUT.json']); view = parse(ex['VISIBLE_GRAPH.json']); counts = parse(wc['COUNTS.json'])
    for old, new in (('GRAPH.json', 'GRAPH.original.json'), ('VISIBLE_GRAPH.json', 'VISIBLE_GRAPH.original.json'),
                     ('TEACHER.original_projection.json', 'TEACHER.original_projection.json')):
        need(ex[old] == wc[new], 'Full extracted original bytes retained in witness')
    need(er['graph'] == wr['graph'] == pin(ex['GRAPH.json'])
         and ar['actor_records'] == wr['actor_records'] == pin(ac['ACTOR_RECORDS.json'])
         and ar['actor_manifest'] == wr['actor_manifest'] == pin(ac['ACTOR_MANIFEST.json'])
         and wr['gate_input'] == pin(wc['GATE_INPUT.json']), 'Exact output chain pins')
    params = parse((SOURCE_ROOT / 'data/ACTOR_CASES.json').read_bytes())
    case = wr['case']; need(case == ar['case'] == actor['case'] == manifest['case'] and case in params['cases'],
                            'Same prespecified actor case')
    need(manifest['used_parameters'] == params['cases'][case]
         and manifest['parameter_file'] == pin((SOURCE_ROOT / 'data/ACTOR_CASES.json').read_bytes())
         and manifest['visible_feature_contract'] == pin(ac['VISIBLE_FEATURE_CONTRACT.json'])
         and ac['VISIBLE_FEATURE_CONTRACT.json'] == (SOURCE_ROOT / 'data/VISIBLE_FEATURE_CONTRACT.json').read_bytes(),
         'Exact registered visible interface and shared weights')
    need(actor['visible_graph'] == er['visible_graph'] == pin(ex['VISIBLE_GRAPH.json'])
         and ac['VISIBLE_GRAPH.original.json'] == ex['VISIBLE_GRAPH.json']
         and actor['extract_result'] == pin(ex['RESULT.json'])
         and actor['actor_manifest'] == pin(ac['ACTOR_MANIFEST.json']), 'No substitute actor source state')
    need(gate['schema'] == 'ndu.shared-actor.saved-interval-gate.input.v1'
         and gate['source_manifest_sha256'] == C.PARENT_MF and len(gate['rows']) == 2,
         'The unmodified gate receives only this actual DS source')
    checked = graph_check(graph['rows']); flow_count = 0; actor_scores = 0; alias = {}; node_count = 0
    for i, (nodes, actions, fees, order) in enumerate(checked):
        g = gate['rows'][i]; need(g['index'] == i and g['fees'] == graph['rows'][i]['fees'], 'Exact row fees')
        nn = {n['key']: n for n in g['nodes']}; an = actor['rows'][i]['nodes']; vn = {n['key']: n for n in view['rows'][i]['nodes']}
        need(len(nn) == len(g['nodes']) and set(nn) == set(an) == set(vn) == set(nodes), 'Every actual node once')
        for key in order:
            check(); n = nodes[key]; item = nn[key]; rec = an[key]; aa = actions[key]; node_count += 1
            for field in n:
                if field != 'physical_ticks': need(item[field] == n[field], 'No replacement of saved graph field ' + field)
            need(rec['identity'] == n['identity'] and rec['legal_actions'] == list(aa), 'Same actor node and feasible mask')
            visible = {k: n[k] for k in ('key', 'identity', 'history', 'remaining_flows', 'remaining_resets',
                                         'cash', 'entry_paid', 'physical_ticks')}
            visible['legal_actions'] = list(aa); need(vn[key] == visible, 'Reward-free view is exact current metadata only')
            flow_count += sum(a.startswith('flow:') for a in aa)
            if len(aa) == 1:
                need(item['critic_Q'] is item['visible_feature_hex'] is rec['visible_feature_hex'] is None,
                     'Stop-only nodes have no invented prediction')
                for table in ('baseline', 'proposal'):
                    need(rec['policies'][table] == {'choice': 'stop', 'scores': None}
                         and item['tables'][table]['choice'] == 'stop', 'Trivial Stop-only policy')
                continue
            # Separately written reconstruction, not wa_actor/features invocation.
            h = n['history']; first_atom = h[0][2] if h and h[0][0] == 'flow' else None
            xs = [F(1), F(n['remaining_flows'], 2), F(n['remaining_resets']), 16 * rat(n['cash']),
                  F(1 if n['entry_paid'] else 0), F(n['physical_ticks'], 32),
                  F(1 if first_atom == 0 else 0), F(1 if first_atom == 15 else 0),
                  F(1 if h and h[-1] == ['reset'] else 0)]
            fb = raw_json({'schema': C.PROFILE + '.resource-features', 'names': list(C.FEATURES),
                           'values': [wire(x) for x in xs]})
            need(rec['visible_feature_hex'] == item['visible_feature_hex'] == fb.hex(),
                 'Exact current-only feature bytes, independent reconstruction')
            for table in ('baseline', 'proposal'):
                ws = params['cases'][case][table]
                scores = {a: sum((F(ws[a][j]) * xs[j] for j in range(9)), F(0)) for a in aa}
                actor_scores += len(aa); need(actor_scores <= 80, 'At most eighty complete independent score checks')
                best = aa[0]
                for action in aa[1:]:
                    if scores[action] > scores[best]: best = action
                expected = {'choice': best, 'scores': {a: wire(x) for a, x in scores.items()}}
                need(rec['policies'][table] == expected and item['tables'][table]['choice'] == best,
                     'Independent all-action shared linear score and first-tie choice')
                signature = (table, fb, tuple(aa)); value = (best, tuple(scores[a] for a in aa))
                need(signature not in alias or alias[signature] == value, 'All observed aliases share one deterministic policy')
                alias[signature] = value
                if table == 'proposal': need(item['critic_Q'] == expected['scores'], 'Exact predictor scores enter original gate')
    need(node_count <= 422 and flow_count <= 26, 'Complete fixed finite graph counts')
    need(counts == {'risk_enclosures': 3 * flow_count + 3, 'risk_points': 6 * flow_count + 6,
        'isqrt_calls': 6 * flow_count + 6, 'centered_variance_terms': 96 * flow_count + 12,
        'new_model_native_codec_calls': 0, 'parameter_updates': 0}, 'Declared new scalar work, never reported as zero')
    fields(gate['prerequisites'], C.PREREQUISITES, 'Full gate evidence boundary')
    for label, wanted in er['gate_originals'].items():
        rel = 'evidence/' + label + '.json'
        need(wc[rel] == ex[rel] and pin(wc[rel]) == wanted
             and gate['prerequisites'][label] == {'path': rel, **wanted}, 'Unmodified actual original prerequisite')
    for label, f in (('visible_feature_contract', 'VISIBLE_FEATURE_CONTRACT.json'),
                     ('actor_source_and_parameter_manifest', 'ACTOR_MANIFEST.json'),
                     ('actor_inference_saved_records', 'ACTOR_RECORDS.json')):
        rel = 'evidence/' + label + '.json'
        need(wc[rel] == ac[f] and gate['prerequisites'][label] == {'path': rel, **pin(ac[f])},
             'Exact new actor evidence prerequisite')
    need(pin((SOURCE_ROOT / 'gate/VERIFY_ACTOR_INTERVALS.py').read_bytes())['sha256'] == C.GATE_SHA,
         'Original independent no-isqrt gate is byte-identical')
    return {'schema': C.PROFILE + '.route-result', 'passed': True, 'case': case,
        'whole_local_stage_bytes_and_source_closures_checked': True,
        'selected_graph_and_current_only_actor_to_gate_joined': True,
        'independent_actor_scores_checked': actor_scores, 'nodes': node_count,
        'new_risk_enclosures_isqrt_model_native_codec_calls_here': 0,
        'witness_risk_arithmetic_independently_qualified_here': False,
        'auxiliary_ALL_ACTION_Q_file_arithmetic_checked_here': False,
        'required_next_independent_gate': {'source_sha256': C.GATE_SHA, 'actual': None},
        'trained_actor_or_generalization_claimed': False,
        'physical_qualification_inherited_from_exact_original_reader': True}

