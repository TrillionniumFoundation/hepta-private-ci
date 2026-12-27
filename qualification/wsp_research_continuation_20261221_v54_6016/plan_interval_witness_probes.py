"""SOURCE_ONLY plan construction; no file access, target imports or execution.

Complete artifact/provenance and numerical admission belong to a future runner.
This function's digest declarations do not supply such admission. It has not
been imported or called on either synthetic or real results in this stage.
"""
PARENT = '563ac58c18ffc34e9f5914ec3ad02fa324622e734f8fb55efc266d69ed748a86'
WORLD = 'f9f118b5931dd7f1e57854c8b02893d08b9fe9657cd6a95c60bc84fc6b67206f'
GEOMETRY = '5ee65e47f1c4182ad38052b3bec9ced1601a1e4d0a9cf8aab0ac37b48c0356ce'
MAX_RANK, STATES, FAMILIES, ACTIVE, MAX_QUERIES = 0xfefffffe, 319, 147, 95, 760

def need(ok, message):
    if not ok:
        raise ValueError(message)

def integer(x, lo, hi):
    need(type(x) is int and lo <= x <= hi, 'bounded integer, not bool')
    return x

def pair(x):
    need(type(x) is list and len(x) == 2, 'explicit rank interval')
    lo = integer(x[0], 0, MAX_RANK)
    return lo, integer(x[1], lo, MAX_RANK)

def build_witness_plan(geometry_rows, compiled):
    need(type(compiled) is dict and compiled.get('status') ==
         'CONDITIONAL_MATHEMATICAL_CORE_COMPLETE', 'completed core declaration')
    need((compiled.get('parent_sha256'), compiled.get('world_sha256'),
          compiled.get('geometry_sha256')) == (PARENT, WORLD, GEOMETRY),
         'same common parent, world and geometric family source')
    need(compiled.get('independent_families_only') is True and
         compiled.get('simultaneous_edit_claimed') is False and
         compiled.get('new_parameter_or_checkpoint_selected') is False and
         compiled.get('value_or_ndu_optimum_claimed') is False,
         'independent families, without candidate or optimum selection')
    results = compiled.get('all147_families')
    need(type(geometry_rows) is list and type(results) is list and
         len(geometry_rows) == len(results) == FAMILIES, 'complete147 axes')
    queries, summaries, active = {}, [], 0

    def require(coordinate, rank, allowed, selected_state, expected):
        lo, hi = pair(geometry_rows[coordinate]['original_rank_interval'])
        integer(rank, lo, hi)
        need(allowed in ('inner', 'outer') and type(expected) is bool, 'fixed predicate')
        if selected_state is None:
            need(expected is True, 'all-state positive endpoint gate')
        else:
            integer(selected_state, 0, STATES-1)
        key = coordinate, rank
        record = queries.setdefault(key, {'coordinate':coordinate, 'rank':rank,
            'all_319_native_state_rows_required':True, 'checks':[]})
        check = {'allowed_set':allowed, 'state':selected_state,
                 'scope':'all_states' if selected_state is None else 'one_state',
                 'expected_member':expected}
        for old in record['checks']:
            same = old['allowed_set'] == allowed and old['state'] == selected_state
            need(not same or old['expected_member'] == expected, 'no contradictory checks')
        if check not in record['checks']:
            record['checks'].append(check)
        need(len(queries) <= MAX_QUERIES, 'global query ceiling')

    for coordinate, (geometry, result) in enumerate(zip(geometry_rows, results)):
        need(type(geometry) is dict and type(result) is dict and
             geometry['coordinate'] == result['coordinate'] == coordinate,
             'original unpermuted family axis')
        domain = geometry['original_rank_interval']
        if domain is None:
            need(geometry['previous_geometric_empty'] is True and result['status'] ==
                 'PRIOR_GEOMETRIC_EMPTY_NO_NEW_INVERSION', 'preserved geometric empty')
            summaries.append({'coordinate':coordinate, 'kind':'prior_geometric_empty',
                              'query_count':0})
            continue
        need(geometry['previous_geometric_empty'] is False and result['status'] ==
             'ALL319_CONDITIONAL_CONSTRAINTS_COMPLETED', 'complete319 before planning')
        active += 1
        d0, d1 = pair(domain)
        for allowed in ('inner', 'outer'):
            report = result[allowed]
            empty = report['empty_states']
            need(type(empty) is list and empty == sorted(set(empty)), 'ordered empty witnesses')
            for s in empty:
                integer(s, 0, STATES-1)
            lo, hi = integer(report['lower'], d0, d1), integer(report['upper'], d0, d1)
            a, b = report['lower_witness'], report['upper_witness']
            need((lo == d0 and a is None) or (lo > d0 and type(a) is int), 'lower ownership')
            need((hi == d1 and b is None) or (hi < d1 and type(b) is int), 'upper ownership')
            for s in (a, b):
                if s is not None:
                    integer(s, 0, STATES-1)
            summary = {'coordinate':coordinate, 'allowed_set':allowed}
            if report['interval'] is not None:
                need(not empty and pair(report['interval']) == (lo, hi), 'nonempty aggregation')
                require(coordinate, lo, allowed, None, True)
                require(coordinate, hi, allowed, None, True)
                if lo > d0:
                    require(coordinate, lo-1, allowed, a, False)
                if hi < d1:
                    require(coordinate, hi+1, allowed, b, False)
                summary.update(kind='nonempty_membership_and_maximality', interval=[lo,hi],
                               lower_witness=a, upper_witness=b)
            elif empty:
                require(coordinate, d0, allowed, empty[0], False)
                require(coordinate, d1, allowed, empty[0], False)
                summary.update(kind='one_empty_halfline_state', state=empty[0])
            else:
                need(lo > hi and a is not None and b is not None and a != b and
                     d0 < lo <= d1 and d0 <= hi < d1, 'two conflicting nonempty half-lines')
                for rank, s, expected in ((lo-1,a,False),(lo,a,True),(hi,b,True),(hi+1,b,False)):
                    require(coordinate, rank, allowed, s, expected)
                summary.update(kind='two_conflicting_halfline_states', lower=lo, upper=hi,
                               lower_witness=a, upper_witness=b)
            own = [key for key, record in queries.items() if key[0] == coordinate and
                   any(c['allowed_set'] == allowed for c in record['checks'])]
            need(len(own) <= 4, 'four-query family/action-set ceiling')
            summary['query_count_before_cross_set_reuse'] = len(own)
            summaries.append(summary)
    need(active == ACTIVE, 'original95 active and52 empty geometry')
    ordered = [queries[key] for key in sorted(queries)]
    count = len(ordered)
    return {'schema':'hepta.wsp.native-aggregate-interval-witness-plan.v1',
        'source_only':True, 'execution_admitted':False, 'native_queries_performed':0,
        'parent_sha256':PARENT, 'world_sha256':WORLD, 'original_families_sha256':GEOMETRY,
        'full_artifact_provenance_not_established_by_this_function':True,
        'requires_fixed_two_action_single_switch_native_semantics':True,
        'requests':ordered, 'family_set_summaries':summaries,
        'planned_distinct_queries':count, 'maximum_distinct_queries':MAX_QUERIES,
        'planned_complete_state_rows':STATES*count, 'planned_three_row_q_dots':3*STATES*count,
        'planned_q_multiplications':144*STATES*count, 'planned_q_additions_including_bias':147*STATES*count,
        'planned_all_six_F64_score_bytes':48*STATES*count,
        'planned_host_argmax_comparison_upper_bound':5*STATES*count,
        'all_policy_switch_locations_validated_by_this_plan':False,
        'candidate_selected':False, 'global_ndu_optimum_claimed':False}
