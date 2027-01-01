"""Compare already-saved actions with already-saved gates and positive support."""
from collections import Counter
from gate_support import need, support, validate_rows, witness_path
from saved_inputs import ARMS, PARENT, bind, load_case


def count_on(mask, predicate):
    return sum(bool(flag) and predicate(i) for i, flag in enumerate(mask))


def inspect_case(case, actions, masks, edges, risk, counts, budget):
    n = case['states']
    parent = actions[PARENT]
    flags, stats = validate_rows(risk['rows'], masks, parent)
    for name in ('mean_safe', 'risk_safe', 'joint_safe', 'parent_anchors'):
        need(stats[name] == risk['statistics'][name], 'same saved case gate count: ' + name)
    need(stats['legal'] == risk['statistics']['legal_actions'] and
         stats['unsupported_rows'] == risk['statistics']['unreachable_states_parent_only'],
         'same saved case legal and unsupported counts')
    kappa_counts = {str(k): sum(bool(row[a] & (1 << bit)) for row in flags
                              for a in range(6))
                    for k, bit in (('0', 1), ('1/4', 4), ('1', 5), ('4', 6))}
    need(kappa_counts == risk['kappa_safe_action_counts'], 'all original kappa bits accounted')

    def bfs(policy, bad=None, all_actions=False):
        budget()
        result = support(edges, policy, bad, all_actions)
        counts['BFS_calls'] += 1
        counts['BFS_node_visits'] += result[3]['nodes']
        counts['BFS_edge_visits'] += result[3]['links']
        need(counts['BFS_node_visits'] + counts['BFS_edge_visits'] <= 10000000,
             'predeclared total positive-support traversal work')
        return result

    formal, _, _, _ = bfs(parent, all_actions=True)
    parent_support, _, _, _ = bfs(parent)
    need(sum(formal) == risk['statistics']['states_formally_reachable'],
         'same all-allowed formal support count as saved gate')
    need(all(not formal[i] or risk['rows'][i]['prefix'] is not None for i in range(n)),
         'every positive formal support state has the saved cost-interval gate')
    need(all(flags[i][parent[i]] == 127 for i in range(n)), 'every parent anchor unchanged')
    all_mask = bytes([1]) * n
    flag_output, support_output = bytearray(), bytearray(formal + parent_support)
    candidate_outputs, first_outputs = [], []
    summaries = {}
    for arm in ARMS:
        budget()
        chosen = actions[arm]
        selected = bytes(flags[i][chosen[i]] | (128 if chosen[i] == parent[i] else 0)
                         for i in range(n))
        bad = bytes(not bool(x & 8) for x in selected)
        candidate, _, _, _ = bfs(chosen)
        stopped, first, previous, _ = bfs(chosen, bad)
        need(all(not first[i] or candidate[i] for i in range(n)) and
             all(not candidate[i] or formal[i] for i in range(n)) and
             all(not stopped[i] or candidate[i] for i in range(n)), 'nested support axes')
        need((count_on(candidate, lambda i: bool(bad[i])) == 0) == (sum(first) == 0),
             'any reachable bad state has a first-bad positive path')
        flag_output.extend(selected)
        candidate_outputs.append(candidate)
        first_outputs.append(first)
        row = dict(worlds=1, states=n, changed_actions=sum(chosen[i] != parent[i] for i in range(n)),
                   formally_reachable=sum(formal), parent_reachable=sum(parent_support),
                   candidate_reachable=sum(candidate), first_bad_support=sum(first),
                   root_bad=int(bool(bad[0])),
                   unsupported_rows=sum(r['prefix'] is None for r in risk['rows']))
        for name, axis in (('all_state', all_mask), ('parent_reachable', parent_support),
                           ('candidate_reachable', candidate), ('first_bad', first)):
            row[name + '_unsafe'] = count_on(axis, lambda i: bool(bad[i]))
            row[name + '_negative_A'] = count_on(axis, lambda i: not bool(selected[i] & 2))
            row[name + '_positive_B'] = count_on(axis, lambda i: not bool(selected[i] & 4))
            row[name + '_both'] = count_on(axis, lambda i: not bool(selected[i] & 2) and
                                           not bool(selected[i] & 4))
            row[name + '_changed'] = count_on(axis, lambda i: not bool(selected[i] & 128))
        row['all_state_gate_worlds'] = int(row['all_state_unsafe'] == 0)
        row['candidate_support_gate_worlds'] = int(row['candidate_reachable_unsafe'] == 0)
        row['kappa_candidate_rejections'] = {
            k: count_on(candidate, lambda i, b=bit: not bool(selected[i] & (1 << b)))
            for k, bit in (('0', 1), ('1/4', 4), ('1', 5), ('4', 6))}
        possible = [i for i in range(n) if first[i]]
        example = None
        if possible:
            state = min(possible)
            path = witness_path(previous, state)
            need(all(not bad[i] for i in path[:-1]) and bad[state] and
                 all(b in edges[a][chosen[a]] for a, b in zip(path, path[1:])),
                 'stored exact first-bad root support witness')
            example = dict(state=state, candidate_action=chosen[state], parent_action=parent[state],
                first_bad_positive_support_path=path, prefix_cost_interval=risk['rows'][state]['prefix'],
                saved_A_B_maximizer=risk['rows'][state]['advantages'][chosen[state]],
                probability_or_occupancy_not_computed=True)
        row['first_bad_example'] = example
        summaries[arm] = row
    for block in candidate_outputs + first_outputs:
        support_output.extend(block)
    need(len(flag_output) == 7 * n and len(support_output) == 16 * n, 'complete private byte axes')
    return summaries, stats, kappa_counts, bytes(flag_output), bytes(support_output)


def run(protocol, allowed, writer, budget):
    log = []
    cases, previous, eta, models = bind(protocol, allowed, log, budget)
    need(eta == protocol['fixed_eta'], 'frozen common threshold unchanged')
    writer.json('MODEL_IDENTITIES.json', models)
    writer.json('ARRAY_SCHEMA.json', dict(
        FLAGS=dict(shape='[7, states]', arms=ARMS, dtype='uint8',
            bits={'0':'legal','1':'A>=0','2':'B<=0','3':'joint_safe',
                  '4':'A-5B>=0','5':'A-20B>=0','6':'A-80B>=0','7':'same_parent_action'}),
        SUPPORT=dict(shape='[16, states]', dtype='uint8 0/1',
            rows=['all_legal_positive_support','parent_positive_support'] +
                 ['candidate_' + a for a in ARMS] + ['first_bad_' + a for a in ARMS]),
        order='row-major; original state ordinals; no probability values'))
    counts = Counter(expanded_bytes=0, normalized_rows=0, normalized_edges=0, zero_probability_edges=0,
                     BFS_calls=0, BFS_node_visits=0, BFS_edge_visits=0, worlds=0, states=0)
    totals = {arm: Counter() for arm in ARMS}
    splits = {name: {arm: Counter() for arm in ARMS}
              for name in ('old', 'train', 'validation', 'iid', 'ood')}
    utilities = {arm: Counter() for arm in ARMS}
    scalar_stats, kappa_stats = Counter(), Counter()
    index = []
    for case in cases:
        budget()
        actions, masks, edges, risk = load_case(case, protocol, allowed, log, budget, counts)
        summary, stats, kappas, flags, support_bytes = inspect_case(
            case, actions, masks, edges, risk, counts, budget)
        scalar_stats.update(stats)
        kappa_stats.update(kappas)
        counts['worlds'] += 1
        counts['states'] += case['states']
        name = case['output_name']
        artifacts = [writer.bytes(name + '_FLAGS.u8', flags),
                     writer.bytes(name + '_SUPPORT.u8', support_bytes),
                     writer.json(name + '_SUMMARY.json', dict(
                         case={k: case[k] for k in ('ordinal','output_name','case_id','group','split','states')},
                         sources=case['refs'], arms=summary, saved_scalar_verification=stats))]
        index.append(dict(ordinal=case['ordinal'], case_id=case['case_id'], split=case['split'],
                          states=case['states'], outputs=artifacts))
        for arm, row in summary.items():
            plain = {key:value for key,value in row.items() if type(value) is int}
            totals[arm].update(plain)
            splits[case['split']][arm].update(plain)
            utilities[arm].update(row['kappa_candidate_rejections'])
    need(counts['worlds'] == 177 and counts['states'] == 76984 and counts['BFS_calls'] == 2832,
         'complete fixed177/7-arm traversal axis')
    need(counts['normalized_edges'] == 83478 and counts['normalized_rows'] == 58214 and
         counts['zero_probability_edges'] == 0, 'all original positive support rows verified')
    need(scalar_stats['legal'] == scalar_stats['scalar_pairs'] == 289166 and
         scalar_stats['parent_anchors'] == 76984 and scalar_stats['unsupported_rows'] == 0,
         'complete existing saved gate scalar axes')
    for key in ('mean_safe', 'risk_safe', 'joint_safe', 'parent_anchors'):
        need(scalar_stats[key] == previous['statistics'][key], 'same full saved scalar summary')
    need(dict(kappa_stats) == previous['research_kappa_safe_action_counts'], 'same complete utility gates')
    need(len(log) == protocol['input_accounting']['metadata_files'] + 1770 and
         sum(row['bytes'] for row in log) == protocol['input_accounting']['total_actual_read_bytes'],
         'all and only fixed metadata/action/own/gate bytes consumed')
    counts['actual_input_files_read'] = len(log)
    counts['actual_input_bytes_read'] = sum(row['bytes'] for row in log)
    writer.json('CASE_INDEX.json', index)
    writer.json('INPUT_READ_LOG.json', log)
    qualifications = {}
    for arm in ARMS:
        qualifies = totals[arm]['candidate_reachable_unsafe'] == 0
        qualifications[arm] = dict(
            all_state_joint_sufficient_gate=totals[arm]['all_state_unsafe'] == 0,
            candidate_support_joint_sufficient_gate=qualifies,
            own_uniform177_global_CVaR_and_mean_weak_nonregression_sufficient=qualifies,
            kappa_candidate_support_sufficient={k: utilities[arm][k] == 0
                                               for k in ('0', '1/4', '1', '4')},
            per_world_CVaR_guarantee=False, strict_improvement_established=False,
            rejection_is_not_a_measured_return_or_CVaR_regression=True,
            production_NDU=False)
    return dict(complete=True, all_worlds_previously_exposed=True, counts=dict(counts),
        saved_scalar_counts=dict(scalar_stats), common_eta=eta,
        tail_mass='1/20', uniform_world_weight='1/177', arms=ARMS,
        arm_statistics={a:dict(v) for a,v in totals.items()},
        split_statistics={s:{a:dict(v) for a,v in rows.items()} for s,rows in splits.items()},
        candidate_reachable_utility_rejections={a:dict(v) for a,v in utilities.items()},
        sufficient_qualifications=qualifications, metadata_inputs=protocol['metadata_inputs'],
        state_reachability='positive support only, no probability or occupancy propagation',
        parent_match='all 76984 saved parent actions and zero A/B anchors bound',
        new_model_or_head_forwards=0, new_argmax_decodes=0, new_value_or_distribution_DP=0,
        new_LP=0, new_gradient_steps=0, new_worlds=0, probability_propagations=0,
        independent_law_reads=0, new_weight_or_candidate_selections=0, production_NDU=False)
