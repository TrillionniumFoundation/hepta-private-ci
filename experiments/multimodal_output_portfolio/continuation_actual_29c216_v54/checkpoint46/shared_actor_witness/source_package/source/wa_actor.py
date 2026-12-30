"""Small shared resource-state actor; its input has no reward, law or children."""
import wa_contract as C
from wa_io import need, fields, descriptor, parse, pin, raw_json, SOURCE_ROOT
from wa_graph import bounded, wire, features, feature_bytes
from fractions import Fraction as F


def infer_current(visible_node, weights):
    """Deployable scalar-source interface; current-mask correctness is external.

    This function has no file access and receives no reward, law, child value,
    row identifier or future observation. It is not a trained neural actor.
    """
    fields(weights, C.ACTIONS, 'One shared current-state actor parameter matrix')
    need(all(type(row) is list and len(row) == 9
         and all(type(w) is int and -64 <= w <= 64 for w in row) for row in weights.values()),
         'Bounded exact integer actor parameters')
    x = features(visible_node); aa = visible_node['legal_actions']
    need(type(aa) is list and aa and aa[0] == 'stop'
         and aa == [a for a in C.ACTIONS if a in aa], 'Original feasible-mask order')
    if len(aa) == 1: return {'choice': 'stop', 'scores': None}
    scores = {}
    for a in aa:
        scores[a] = bounded(sum((F(w) * z for w, z in zip(weights[a], x)), F(0)))
    chosen = max(aa, key=lambda a: scores[a])
    return {'choice': chosen, 'scores': {a: wire(v) for a, v in scores.items()}}


def make_actor(data, store, check):
    fields(data, ('schema', 'visible_graph', 'extract_result', 'extract_receipt', 'case'), 'Actor-only input contract')
    need(data['schema'] == C.PROFILE + '.actor-input', 'Independent actor source namespace')
    visible_raw = descriptor(data['visible_graph'], 16 << 20, check); view = parse(visible_raw)
    result_raw = descriptor(data['extract_result'], 16 << 20, check); prior = parse(result_raw)
    receipt = parse(descriptor(data['extract_receipt'], 2 << 20, check), allow_float=True)
    need(prior['schema'] == C.PROFILE + '.extract-result' and prior['passed'] is True
         and prior['visible_graph'] == pin(visible_raw) and receipt['passed'] is True
         and receipt['error'] is None and receipt['preservation_errors'] == []
         and receipt['result'] == pin(result_raw) and receipt['kind'] == 'extract', 'Successful exact saved extraction')
    fields(view, ('schema', 'parent_source_manifest_sha256', 'W_sha256', 'rows',
                  'hard_rewards_or_teacher_values_present', 'fixed_request_mu'), 'Only current visible graph data')
    need(view['schema'] == C.PROFILE + '.visible-graph' and view['parent_source_manifest_sha256'] == C.PARENT_MF
         and view['hard_rewards_or_teacher_values_present'] is False and type(view['rows']) is list
         and len(view['rows']) == 2, 'No teacher, p, target, hard score or future children opened')
    parameters_raw = (SOURCE_ROOT / 'data/ACTOR_CASES.json').read_bytes(); parameters = parse(parameters_raw)
    need(data['case'] in parameters['cases'], 'One prespecified finite case; no post-hoc action search')
    weights = parameters['cases'][data['case']]
    fields(weights, ('baseline', 'proposal'), 'Both shared parameter sets')
    for w in weights.values():
        fields(w, C.ACTIONS, 'Five action heads including Stop/reset')
        need(all(type(v) is list and len(v) == 9 and all(type(a) is int and -64 <= a <= 64 for a in v)
                 for v in w.values()), 'Exact bounded nine-feature integer parameters')
    contract_raw = (SOURCE_ROOT / 'data/VISIBLE_FEATURE_CONTRACT.json').read_bytes()
    store.write('VISIBLE_FEATURE_CONTRACT.json', contract_raw)
    store.write('VISIBLE_GRAPH.original.json', visible_raw)
    rows = []; count = dots = products = 0; aliases = {}
    for i, row in enumerate(view['rows']):
        fields(row, ('index', 'nodes'), 'Visible row fields')
        need(type(row['index']) is int and row['index'] == i and type(row['nodes']) is list
             and 1 <= len(row['nodes']) <= 211, 'Original complete visible rows')
        records = {}
        for node in row['nodes']:
            check(); count += 1; need(count <= 422, 'Bounded complete actor records')
            aa = node['legal_actions']
            need(type(aa) is list and aa and aa[0] == 'stop' and aa == [a for a in C.ACTIONS if a in aa]
                 and node['key'] not in records, 'Unique current record and frozen feasible action order')
            x = features(node); nontrivial = len(aa) > 1; fb = feature_bytes(x) if nontrivial else None
            policies = {}
            for label in ('baseline', 'proposal'):
                if nontrivial:
                    dots += len(aa); products += 9 * len(aa)
                    need(products <= 720, 'At most 80 nine-feature scores in one case')
                    prediction = infer_current(node, weights[label])
                    signature = raw_json(prediction)
                    alias = (label, fb, tuple(aa))
                    need(alias not in aliases or aliases[alias] == signature, 'One shared deterministic actor across all rows/histories')
                    aliases[alias] = signature
                    policies[label] = prediction
                else: policies[label] = {'choice': 'stop', 'scores': None}
            records[node['key']] = {'identity': node['identity'], 'legal_actions': aa,
                'visible_feature_hex': None if fb is None else fb.hex(), 'policies': policies}
        rows.append({'index': i, 'nodes': records})
    source_pin = pin((SOURCE_ROOT / 'SOURCE_MANIFEST.json').read_bytes())
    manifest = {'schema': C.PROFILE + '.actor-source-parameters', 'source_manifest': source_pin,
        'parent_source_manifest_sha256': C.PARENT_MF, 'case': data['case'],
        'parameter_file': pin(parameters_raw), 'used_parameters': weights,
        'visible_feature_contract': pin(contract_raw), 'visible_graph': pin(visible_raw),
        'same_parameters_for_all_rows_and_nodes': True, 'trained_parameters': False,
        'actor_uses_targets_hard_rewards_laws_or_future_children': False,
        'online_runtime_integration_or_generalization_qualified': False}
    actor = {'schema': C.PROFILE + '.actor-records', 'source_manifest': source_pin,
        'case': data['case'], 'parent_source_manifest_sha256': C.PARENT_MF,
        'visible_graph': pin(visible_raw), 'extract_result': pin(result_raw),
        'actor_manifest': pin(raw_json(manifest)), 'rows': rows,
        'counts': {'nodes': count, 'dot_products': dots, 'scalar_multiplications': products},
        'target_file_open_calls': 0, 'new_model_calls': 0, 'actor_gradient_calls': 0}
    store.obj('ACTOR_MANIFEST.json', manifest); store.obj('ACTOR_RECORDS.json', actor)
    return {'schema': C.PROFILE + '.actor-result', 'passed': True, 'case': data['case'],
        'actor_records': store.files['ACTOR_RECORDS.json'], 'actor_manifest': store.files['ACTOR_MANIFEST.json'],
        'visible_feature_contract': pin(contract_raw), 'visible_graph': pin(visible_raw),
        'counts': actor['counts'], 'reward_or_teacher_file_reads': 0,
        'online_integration_qualified': False, 'training_executed': False}

