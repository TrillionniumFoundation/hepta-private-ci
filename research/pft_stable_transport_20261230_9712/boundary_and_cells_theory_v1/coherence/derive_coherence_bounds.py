"""Finite exact algebra and frozen-data bounds; no graph/model import or execution."""
from decimal import Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import resource
import time

BASE = Path(__file__).resolve().parent
DESIGN = BASE.parent / "hcsn_async_cells_v1/fixture_root/tools/hcsn/feature_window_inverse_20261230_r2/DESIGN.json"
DESIGN_SHA = "1c80b68c78dfb54f61999145d2a0f0b5628d274101d30935ad8e0c5f316e8ff7"

def pair(x):
    return [str(x.numerator), str(x.denominator)]

def display(x):
    with localcontext() as context:
        context.prec = 55
        return str(Decimal(x.numerator) / Decimal(x.denominator))

def main():
    start, cpu = time.perf_counter(), time.process_time()
    source = Path(__file__).read_bytes()
    raw = DESIGN.read_bytes()
    assert len(raw) == 6214 and hashlib.sha256(raw).hexdigest() == DESIGN_SHA
    design = json.loads(raw)
    matrix = tuple(tuple(F(x) for x in row) for row in design['preconditioner'])
    assert len(matrix) == 7 and all(len(row) == 7 for row in matrix)
    assert sum(x != 0 for row in matrix for x in row) == 49
    norms = tuple(sum((abs(x) for x in row), F(0)) for row in matrix)
    norm = max(norms)
    epsilon, rounding = F(1, 10**14), F(1, 2**49)
    spare = epsilon - rounding
    assert spare > 0
    bound = spare / norm
    assert max(s * bound + rounding for s in norms) == epsilon
    # F1(z)=2z, F2(z)=z, A=(1,-1), y=0. Repeated initial history.
    # Different fragment inputs give this recurrence despite coherent T=0.
    incoherent = [F(1)]
    for k in range(16):
        older, now = incoherent[max(0, k-1)], incoherent[k]
        fragment_update = now - (2 * older - now)
        assert fragment_update == 2 * (now - older)
        incoherent.append(fragment_update)
    assert all(incoherent[k+4] == -4 * incoherent[k] for k in range(13))
    assert incoherent[16] == 256
    groups = {}
    for j, row in enumerate(design['observations']):
        groups.setdefault(row['asset'], []).append(j)
    assert groups == {'80': [0, 4, 5], '90': [1], '100': [2, 6], '150': [3]}
    assert DESIGN.read_bytes() == raw and Path(__file__).read_bytes() == source
    result = {
        'schema': 'hepta.pft.distributed-observation-coherence.exact-algebra.v1',
        'status': 'passed', 'source_sha256': hashlib.sha256(source).hexdigest(),
        'design': {'bytes': len(raw), 'sha256': DESIGN_SHA},
        'A_exact_nonzero_count': 49, 'asset_observation_partition': groups,
        'absolute_row_sums': [pair(x) for x in norms],
        'A_infinity_norm': pair(norm), 'A_infinity_norm_display_only': display(norm),
        'epsilon': pair(epsilon), 'nearest_grid_rounding_bound': pair(rounding),
        'remaining_observation_error_budget': pair(spare),
        'uniform_component_error_sufficient_bound': pair(bound),
        'uniform_component_error_display_only': display(bound),
        'bound_scope': 'sufficient equal component error allowance; not necessary or measured',
        'counterexample': {
            'dimension': 1, 'observations': 2, 'F': ['2z', 'z'], 'A': [1, -1],
            'target': [0, 0], 'coherent_map': 'T(z)=0', 'coherent_q': 0,
            'incoherent_rule': 'z[k+1]=2*(z[k]-z[max(0,k-1)])',
            'fairness_B': 1, 'fragment_staleness_tau': 1,
            'incoherent_values_divided_by_initial_delta': [pair(x) for x in incoherent],
            'coherent_values_divided_by_initial_delta': [pair(F(1))]+[pair(F(0))]*16,
            'four_step_identity': 'z[k+4]=-4*z[k]', 'four_step_checks': 13,
            'scope': 'exact linear counterexample, not HCSN or a physical network test'},
        'graph_imports': 0, 'graph_calls': 0, 'Hessian_calls': 0,
        'model_forwards': 0, 'optimizers': 0, 'cloud_calls': 0,
        'existing_qualification_reruns': 0, 'input_and_source_unchanged': True,
        'cost_before_final_write': {'wall_seconds': time.perf_counter()-start,
            'self_cpu_seconds': time.process_time()-cpu,
            'self_peak_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'scope': 'this finite standard-library algebra/read pass only'}}
    out = BASE / 'EXACT_COHERENCE_BOUNDS_V1.json'
    with out.open('x') as stream:
        json.dump(result, stream, sort_keys=True, indent=2)
        stream.write('\n')
    print(json.dumps({'status': 'passed', 'norm': display(norm), 'component_bound': display(bound),
                      'source_sha256': result['source_sha256'],
                      'output_sha256': hashlib.sha256(out.read_bytes()).hexdigest(),
                      'graph_calls': 0}, sort_keys=True))

if __name__ == '__main__':
    main()
