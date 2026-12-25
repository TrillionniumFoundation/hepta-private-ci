"""Bind completed old actions, saved risk gates and exactly the same own support."""
from collections import Counter
from pathlib import Path
from gate_support import need, positive_row
from saved_io import read, unique, expanded, manifest, identity, pin, unwrap

ARMS = ('direct_q147', 'direct_belief49', 'direct_joint196',
        'pgd20', 'pgd100', 'pgd500', 'pgd2000')
PARENT = 'E6_BASELINE'


def bind(protocol, allowed, log, budget):
    raw = {name: read(ref, allowed, log, budget)
           for name, ref in protocol['metadata_inputs'].items()}
    meta = {name: unique(value) for name, value in raw.items()}
    ep, er = meta['export_protocol'], meta['export_result']
    need(ep['status'] == 'FROZEN_REVIEWED_ONCE' and er['complete'] is True and
         er['event'] == ep['event'] and er['cases'] == 177 and er['states'] == 76984 and
         tuple(er['arms']) == ARMS and er['saved_action_tables_exported'] == 1416 and
         er['original305_seal_bound'] is True and er['original_parameters_bound'] is True and
         er['original_parent_actions_identical_to_reward_risk_parent'] is True,
         'complete already-run saved-action export')
    job = unwrap(meta['export_start'])['job']
    status = unwrap(meta['export_status'])
    logs = unwrap(meta['export_log'])
    need(job['id'] == protocol['previous_export_job'] and job['idempotency_key'] == ep['event'] and
         job['request_digest'] == protocol['previous_export_request_digest'] and
         job['args'][-1] == pin(raw['export_protocol'])['sha256'] and
         job['cwd'] == str(Path(protocol['action_root']).parent), 'original exact export request')
    need(status['job_id'] == logs['job_id'] == job['id'] and status['state'] == 'succeeded' and
         status['exit_code'] == 0 and status['output_durable'] is True and
         status['output_complete'] is True and status['terminal_publication_confirmed'] is True and
         status['timed_out'] is False and status['cancelled'] is False,
         'same original durable successful export')
    for stream in ('stdout', 'stderr'):
        need(logs[stream]['offset'] == 0 and logs[stream]['eof'] is True and
             logs[stream]['next_offset'] == logs[stream]['size'] == status['log_bytes'][stream]['stored'] ==
             status['log_bytes'][stream]['seen'] and status['log_truncated'][stream] is False,
             'complete original predecessor logs')
        need(status['log_synced'][stream] is True and status['log_errors'][stream] is None and
             bytes.fromhex(logs[stream]['bytes_hex']) == logs[stream]['text'].encode() and
             len(bytes.fromhex(logs[stream]['bytes_hex'])) == logs[stream]['size'],
             'original complete synced stream bytes')
    need(logs['stderr']['size'] == 0 and unique(logs['stdout']['text'].encode())['event'] == ep['event'],
         'original successful export stdout')
    exports, risks, reward = (manifest(meta[name]) for name in
                              ('export_manifest', 'risk_manifest', 'reward_manifest'))
    for key, mapping, filename in (
            ('export_result', exports, 'RESULT.json'), ('export_case_index', exports, 'CASE_INDEX.json'),
            ('export_models', exports, 'MODEL_IDENTITIES.json'),
            ('risk_result', risks, 'RESULT.json'), ('risk_case_index', risks, 'CASE_INDEX.json'),
            ('risk_threshold', risks, 'GLOBAL_PARENT_THRESHOLD.json'),
            ('reward_case_index', reward, 'CASE_INDEX.json')):
        need(mapping[filename] == pin(raw[key]), 'metadata pinned by original manifest: ' + key)
    rp, rr = meta['risk_protocol'], meta['risk_result']
    need(rr['complete'] is True and rr['event'] == rp['event'] and
         rr['statistics']['states'] == 76984 and rr['statistics']['worlds'] == 177 and
         rr['new_Actor'] == rr['new_hidden_or_head_forwards'] == rr['independent_law_reads'] == 0,
         'complete previous nominal risk gate')
    for obj in (ep, er, rp, rr):
        need(identity(obj['metadata_inputs']['reward_manifest']) == pin(raw['reward_manifest']),
             'old actions, new risk and existing own support share exact reward manifest')
    threshold = meta['risk_threshold']
    need(threshold['parent_optimal_threshold_confirmed'] is True and threshold['tail_mass'] == '1/20' and
         threshold['uniform_world_weight'] == '1/177' and
         threshold['threshold'] == rr['common_parent_optimal_eta'], 'same fixed global parent threshold')
    models = meta['export_models']
    need(models['parent'] == ep['parent_model'] and set(models['arms']) == set(ARMS) and
         models['parameter_payloads_read'] is False and models['head_or_model_execution'] is False,
         'original seven sealed model identities')
    old_cases, risk_cases, own_cases = (meta[k] for k in
        ('export_case_index', 'risk_case_index', 'reward_case_index'))
    need(all(type(rows) is list and len(rows) == 177 for rows in (old_cases, risk_cases, own_cases)),
         'complete three existing177 axes')
    cases = []
    for ordinal, (case, risk, own) in enumerate(zip(old_cases, risk_cases, own_cases)):
        budget()
        prefix = f'development_{ordinal:03d}'
        need(case['ordinal'] == ordinal and case['output_name'] == prefix and
             case['group'] == 'development177' and type(case['states']) is int and
             0 < case['states'] <= 5461 and
             all(case[k] == risk[k] for k in ('ordinal', 'case_id', 'split', 'states')) and
             set(case['actions']) == set(case['original_action_assets']) == {PARENT, *ARMS},
             'same ordered case and action axes')
        need(own['name'] == prefix + '/OWN_SAFE_INPUTS.json.gz' and
             identity(own) == reward[own['name']], 'same saved own case metadata')
        gate_name = prefix + '_RISK_GATE.json.gz'
        need(case['risk_gate_reference'] == risk['output'] and risk['output']['name'] == gate_name and
             identity(risk['output']) == risks[gate_name], 'exact unopened saved gate')
        refs = {}
        for arm in (PARENT, *ARMS):
            row = case['actions'][arm]
            name = prefix + '_' + arm + '_ACTIONS.u8'
            need(row['name'] == name and identity(row) == exports[name] ==
                 identity(case['original_action_assets'][arm]) and row['bytes'] == case['states'],
                 'unchanged actual action bytes and original lineage')
            refs[arm] = dict(path=str(Path(protocol['action_root']) / name), **identity(row))
        need(identity(refs[PARENT]) == reward[prefix + '/PARENT_ACTIONS.u8'],
             'same parent actions used in original risk calculation')
        refs['own_support'] = dict(path=str(Path(protocol['reward_root']) / own['name']), **identity(own))
        refs['risk'] = dict(path=str(Path(protocol['risk_root']) / gate_name), **identity(risk['output']))
        for ref in refs.values():
            allowed.add(ref['path'])
        cases.append({k: case[k] for k in ('ordinal', 'output_name', 'case_id', 'group', 'split', 'states')} |
                     dict(refs=refs, original_actions=case['original_action_assets']))
    need(sum(c['states'] for c in cases) == 76984 and len({c['case_id'] for c in cases}) == 177 and
         Counter(c['split'] for c in cases) == dict(old=1, train=16, validation=16, iid=72, ood=72),
         'complete frozen177 axis and all five splits')
    return cases, rr, threshold['threshold'], models


def load_case(case, protocol, allowed, log, budget, counts):
    n = case['states']
    actions = {arm: read(case['refs'][arm], allowed, log, budget) for arm in (PARENT, *ARMS)}
    own = unique(expanded(read(case['refs']['own_support'], allowed, log, budget), counts))
    risk = unique(expanded(read(case['refs']['risk'], allowed, log, budget), counts))
    need(own['schema'] == 'hepta.reward147.own-parent-sparse-export.v1' and own['root'] == 0 and
         risk['schema'] == 'hepta.common-eta-all-state-risk-action-gate.v1' and
         all(own[k] == risk[k] == case[k] for k in ('ordinal', 'case_id', 'group', 'split', 'states')),
         'same exact saved own and risk world')
    need(identity(own['input_roles']['parent_actions']) == identity(case['refs'][PARENT]) and
         identity(risk['sources']['parent']) == identity(case['refs'][PARENT]) and
         risk['sources']['law'] == case['refs']['own_support'] and
         risk['global_eta'] == protocol['fixed_eta'] and risk['tail_mass'] == '1/20' and
         risk['research_kappa_order'] == ['0', '1/4', '1', '4'] and
         risk['advantage_tuple_order'] == ['exact_parent_mean_advantage', 'maximum_hinge_advantage',
                                          'prefix_cost_attaining_maximum'],
         'same parent, own graph and exact fixed risk scalar contract')
    masks, raw_edges = own['masks'], own['normalized_own_edges']
    need(type(masks) is list and type(raw_edges) is list and len(masks) == len(raw_edges) == n,
         'complete original support axes')
    edges = []
    for state, (mask, raw) in enumerate(zip(masks, raw_edges)):
        need(type(mask) is list and len(mask) == 6 and all(type(x) is bool for x in mask) and
             mask[0] and mask[4] and mask[5] and type(raw) is list and len(raw) == 6,
             'original six legal masks and support rows')
        need(all(len(a) == n and a[state] < 6 and mask[a[state]] for a in actions.values()),
             'all eight original saved actions legal')
        decoded = []
        for action, row in enumerate(raw):
            if not mask[action] or action in (0, 4, 5):
                need(row is None, 'noncontinuation action has no outgoing row')
                decoded.append(None)
                continue
            children, edge_count, zeros = positive_row(row, state, n)
            counts['normalized_rows'] += 1
            counts['normalized_edges'] += edge_count
            counts['zero_probability_edges'] += zeros
            need(counts['normalized_edges'] <= 83478 and counts['normalized_rows'] <= 58214,
                 'fixed original edge/row ceilings')
            decoded.append(children)
        edges.append(decoded)
    # Other own JSON fields were physically decoded as strings/containers but not used numerically.
    del own
    return actions, masks, edges, risk
