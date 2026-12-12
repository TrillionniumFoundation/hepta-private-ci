"""Read-only structural inventory: no Fraction arithmetic, matrix or solver.

Equality of already canonical exact-rational records identifies fixed values.
Graph incidence identifies whether an action affine expression is constant.
This is execution-preparation metadata, not a model/DP/LP experiment.
"""
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import resource
import time
import zipfile

START = time.monotonic()
ROOT = Path('/tmp/wsp-20a6-neuron/shared_value_lp_v1/preparation')
BASE = Path('/tmp/wsp-20a6-neuron/necessary_floor_outer_v1/PROTOCOL_APPROVED.json')
UPPER = Path('/tmp/wsp-20a6-neuron/restricted_upper_wait_v1/actual_v1/RESTRICTED_UPPER_PRIVATE.json.gz')
EXPECTED_UPPER = 'b25673cb0678b4d6332ad77ce957e68efc02f00ece28436a942f2a52f515a203'


def pin(path):
    raw = Path(path).read_bytes()
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(spec):
    assert pin(spec['path']) == spec
    return Path(spec['path']).read_bytes()


def main():
    base = json.loads(BASE.read_bytes())
    assert pin(BASE)['sha256'] == '5aa27b9087598f18e29a4cf2aca51b63cb86429dc9f08a544660078350911919'
    assert pin(UPPER)['sha256'] == EXPECTED_UPPER
    upper = json.loads(gzip.decompress(UPPER.read_bytes()))['worlds']
    current = json.loads(read(base['current_values']))['worlds']
    counts = Counter()
    records = []
    inputs = [pin(BASE), pin(UPPER), base['current_values']]
    for filename, w, prior in zip(base['archive_order'], upper, current):
        path = Path(base['original_directory']) / filename
        ap = pin(path)
        assert ap['bytes'] == prior['archive']['bytes'] and ap['sha256'] == prior['archive']['sha256']
        inputs.append(ap)
        with zipfile.ZipFile(path) as archive:
            graph = json.loads(archive.read('GRAPH.json'))
        n = len(graph['masks'])
        assert w['world'] == prior['id'] and len(w['upper']) == len(w['floor']) == n
        fixed = [lo == hi for lo, hi in zip(w['floor'], w['upper'])]
        c = Counter(states=n, fixed_value_states=sum(fixed), free_value_variables=n-sum(fixed))
        for state, actions in enumerate(w['refined_necessary_actions']):
            cover = prior['fixed_b_covers'][state]
            assert actions and set(actions) <= set(cover)
            c['original_cover_actions'] += len(cover)
            c['refined_actions'] += len(actions)
            variable_children = {}
            for action in actions:
                edges = [] if action in (0, 4, 5) else graph['edges'][state][action-1]
                assert all(p >= 0 for p, child, fee in edges)
                children = {child for p, child, fee in edges if p != 0 and not fixed[child]}
                variable_children[action] = len(children)
                c['refined_edge_entries'] += len(edges)
                c['refined_nonzero_free_child_incidence'] += len(children)
            if len(actions) == 1:
                c['singleton_states'] += 1
                c['singleton_score_rows'] += len(cover)-1
                k = variable_children[actions[0]] + int(not fixed[state])
                if k:
                    c['singleton_bellman_rows_before_exact_cancellation'] += 2
                    c['singleton_bellman_nnz_before_exact_cancellation'] += 2*k
                else:
                    c['singleton_constant_equations_to_verify'] += 1
            else:
                c['ambiguous_states'] += 1
                c['selector_variables'] += len(actions)
                c['selector_rows'] += 2
                c['selector_nnz'] += 2*len(actions)
                c['ambiguous_score_rows'] += len(actions)*(len(cover)-1)
                c['ambiguous_bellman_rows_upper_bound'] += 2
                c['ambiguous_bellman_nnz_upper_bound'] += 2*(len(actions)+int(not fixed[state]))
                for action in actions:
                    k = variable_children[action]
                    if k:
                        c['nonconstant_action_product_variables'] += 1
                        c['McCormick_rows'] += 4
                        c['McCormick_nnz_upper_bound'] += 8 + 2*k
                    else:
                        c['constant_action_products_eliminated'] += 1
        counts.update(c)
        records.append({'world': w['world'], **dict(c)})
    variables = 147 + counts['free_value_variables'] + counts['selector_variables'] + counts['nonconstant_action_product_variables'] + 147
    rows = sum(counts[k] for k in ['singleton_score_rows', 'ambiguous_score_rows', 'singleton_bellman_rows_before_exact_cancellation', 'selector_rows', 'ambiguous_bellman_rows_upper_bound', 'McCormick_rows']) + 295
    nonzeros = sum(counts[k] for k in ['singleton_bellman_nnz_before_exact_cancellation','selector_nnz','ambiguous_bellman_nnz_upper_bound','McCormick_nnz_upper_bound']) + 98*counts['singleton_score_rows'] + 99*counts['ambiguous_score_rows'] + 735
    usage = resource.getrusage(resource.RUSAGE_SELF)
    result = {'status': 'READ_ONLY_PREPARATION_STRUCTURE_COUNTS_NO_MATRIX_OR_SCIENCE_EXECUTION',
              'source': pin(__file__), 'inputs': inputs, 'worlds': records, 'counts': dict(counts),
              'planned_variables_with_L1_auxiliaries': variables,
              'row_upper_bound_with_L1_but_without_optional_direction_cuts': rows,
              'coefficient_nnz_upper_bound_without_elastic_column_or_optional_direction_cuts': nonzeros,
              'finite_elastic_column_adds_at_most_rows_nnz': True,
              'no_numerical_model_matrix_DP_solver_or_dual': True,
              'cost': {'whole_process_CPU_seconds_before_result_write': usage.ru_utime+usage.ru_stime,
                       'wall_seconds_after_imports_before_result_write': time.monotonic()-START}}
    with (ROOT/'STRUCTURE_COUNTS.json').open('x') as stream:
        json.dump(result, stream, sort_keys=True, separators=(',', ':'))
        stream.write('\n')
    print(json.dumps({k:result[k] for k in ('status','counts','planned_variables_with_L1_auxiliaries','row_upper_bound_with_L1_but_without_optional_direction_cuts','coefficient_nnz_upper_bound_without_elastic_column_or_optional_direction_cuts','cost')},sort_keys=True))


if __name__ == '__main__':
    main()
