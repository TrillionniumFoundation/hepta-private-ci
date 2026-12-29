"""One fixed saved-world structural join; no event, PMF, threshold or model call."""
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
import adapter_io as aio
import adapter_join as join
from source_graph import need

NAMES = {'FIRST_WORLD.json.gz', 'FIRST_WORLD.fees.json', 'FIRST_WORLD.e6_actions.npy',
         'FIRST_WORLD.baseline.json', 'FIRST_WORLD.thresholds.jsonl.gz',
         'THRESHOLD_ROWS_MANIFEST.json'}


def run(data, original_binding, counts, state):
    need(type(data) is dict and set(data) == NAMES and type(counts) is Counter
         and not counts and type(state) is dict and not state, 'FRESH_FIXED_STRUCTURE_SCOPE')
    binding = aio.document(original_binding)
    need(binding['schema'] == 'hepta.event-adapter.first-world-structure-input.v2'
         and binding['world'] == '0000' and set(binding['files']) == NAMES,
         'FIXED_ORIGINAL_FIRST_FAILED_WORLD')
    for name, raw in data.items():
        need(type(raw) is bytes and aio.pin(raw) == binding['files'][name]['identity'],
             'ORIGINAL_MEMBER:' + name)
    state.update(phase='restore_one_saved_graph', graph_started=True, join_attempts=0,
                 join_returns=0, expected_refusals=0)
    graph = aio.graph_from_three(data['FIRST_WORLD.json.gz'], data['FIRST_WORLD.fees.json'],
                                 data['FIRST_WORLD.e6_actions.npy'], counts)
    need(graph['n'] == 554 and len(graph['keys']) == 569, 'FIXED_GRAPH_EXTENT')
    # Decode only the saved occupancy. Do not decode or evaluate root_joint_pmf.
    baseline = aio.document(data['FIRST_WORLD.baseline.json'])
    need(type(baseline) is dict and set(baseline) == {'world', 'physical_states',
         'augmented_states', 'root_joint_pmf', 'positive_occupancy'}
         and baseline['world'] == '0000' and type(baseline['physical_states']) is int
         and baseline['physical_states'] == 554 and type(baseline['augmented_states']) is int
         and baseline['augmented_states'] == 569, 'FIXED_SAVED_BASELINE_HEADER')
    mu, previous = [F()] * 569, -1
    need(type(baseline['positive_occupancy']) is list and len(baseline['positive_occupancy']) == 9,
         'NINE_SAVED_POSITIVE_OCCUPANCIES')
    for item in baseline['positive_occupancy']:
        need(type(item) is list and len(item) == 2 and type(item[0]) is int
             and previous < item[0] < 569, 'SAVED_OCCUPANCY_AXIS')
        mass = aio.rational_text(item[1])
        need(0 < mass <= 1, 'SAVED_POSITIVE_MASS')
        previous = item[0]
        mu[previous] = mass
    need(mu[0] == 1, 'SAVED_ROOT_MASS')
    counts['saved_positive_occupancy_words_decoded'] += 9
    manifest = aio.document(data['THRESHOLD_ROWS_MANIFEST.json'])
    row_binding = manifest['files']['rows/0000.jsonl.gz']
    need(row_binding == binding['threshold_row_manifest_entry'], 'ORIGINAL_THRESHOLD_ROW_MANIFEST')
    rows = aio.row_records(data['FIRST_WORLD.thresholds.jsonl.gz'], row_binding, counts)
    need(len(rows) == 9, 'NINE_ORIGINAL_THRESHOLD_ROWS')
    original_rows = aio.canonical(rows)
    state.update(phase='original_index_list_join', join_attempts=1)
    result = join.join_world(graph, tuple(mu), rows, '0000', 1026 << 52, counts)
    state['join_returns'] = 1
    need(result['positive_physical_rows'] == result['positive_augmented_nodes'] == 9
         and len(result['thresholds']) == len(result['terminals']) == 6
         and result['unproved'] == []
         and dict(result['by_tick']) == {0: 1, 1: 1, 2: 1, 3: 1, 4: 1, 5: 3, 6: 1},
         'COMPLETE_FIXED_FIRST_WORLD_JOIN')
    # A separate in-memory mutation must reject the original buggy bool-mask wire.
    bad = deepcopy(rows)
    bad[0]['legal'] = list(graph['masks'][bad[0]['physical_id']])
    state.update(phase='legacy_bool_wire_rejection', join_attempts=2)
    try:
        join.join_world(graph, tuple(mu), bad, '0000', 1026 << 52, counts)
    except ValueError as error:
        need(str(error) == 'EXACT_LEGAL_ACTION_INDEX_LIST', 'PRECISE_LEGACY_WIRE_REFUSAL')
        state['expected_refusals'] = 1
    else:
        raise ValueError('LEGACY_BOOL_WIRE_WAS_ACCEPTED')
    need(aio.canonical(rows) == original_rows, 'ORIGINAL_ROWS_NOT_MUTATED')
    need(all(aio.pin(raw) == binding['files'][name]['identity'] for name, raw in data.items()),
         'IMMUTABLE_ORIGINAL_INPUT_BYTES_AFTER')
    need(counts['complete_graphs_restored'] == counts['world_threshold_joins_completed'] == 1
         and counts['positive_physical_rows_joined'] == counts['positive_fee_aliases_joined'] == 9,
         'ONE_GRAPH_ONE_SUCCESSFUL_JOIN')
    state['phase'] = 'complete_pending_outer_after'
    return {'schema': 'hepta.event-adapter.first-world-structure-result.v2', 'passed': True,
            'world': '0000', 'physical_states': 554, 'augmented_states': 569,
            'original_rows': 9, 'continuation_assignments': 6, 'terminal_rows': 3,
            'join_attempts': 2, 'join_returns': 1, 'expected_refusals': 1,
            'work': dict(counts), 'original_data_mutated': False,
            'new_event_calls': 0, 'new_threshold_RN_calls': 0, 'new_model_calls': 0,
            'new_PMF_decode_or_forward_calls': 0, 'new_worlds': 0,
            'all_128_world_join_or_event_claimed': False, 'decision': None}
