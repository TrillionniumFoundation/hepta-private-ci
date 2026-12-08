"""Outward interval classification of frozen models' stationary feedback.

This concerns the exact half-line stationary continuation of the six
selected QVI models, not transient FP32 states or the finite escape grid.
No model, training sample or test sample is modified.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import tarfile
import time

from mpmath import iv
import numpy as np

from stationary import stationary_derivative

HERE = Path(__file__).resolve().parent
iv.dps = 60


def exact_float(value):
    numerator, denominator = float(value).as_integer_ratio()
    return iv.mpf(numerator) / denominator


def enclosure(value):
    # Decimal strings retain the full outward interval; floats are only
    # human-readable summaries, never used for proof comparisons.
    return {'interval': str(value), 'lower_display': float(value.a), 'upper_display': float(value.b)}


V, D, R, Q = map(iv.mpf, ['.5', '.03125', '.5', '1'])
A, TAU, LOW, SPAN = map(iv.mpf, ['.2', '.1', '-.45', '.4'])
K = 2*R / (iv.sqrt(V*V + 4*D*R) + V)
DELTA = iv.exp(-R*TAU)
MISSING = 1-DELTA
SCALE = Q/(R*K)*(K*2 + iv.exp(-K*2)-1)


def derivative_fields(b):
    """Analytic b derivatives of both complete stationary observations."""
    g = A-b
    hit = iv.exp(-K*g)
    psi = 2*hit-hit*hit
    psi_b = 2*K*hit*(1-hit)
    denom = 1-DELTA*psi
    amplitude = MISSING/denom
    amplitude_b = MISSING*DELTA*psi_b/(denom*denom)
    occupation = (1-hit)/(D*K*K+V*K)
    occupation2 = (1-hit*hit)/(D*4*K*K+V*2*K)
    call_active = Q/(R*K)*(K*(g*g/(2*V)+D*g/(V*V))+occupation-g/V)
    call_active_b = -Q/(R*K)*(K*(g/V+D/(V*V))+hit/(D*K+V)-1/V)
    intervention = Q/R*(b+D*K/R)
    reset_call = Q/(R*K)*(K*g+hit-1)
    reset_value = intervention+reset_call
    call_age = reset_value*MISSING/R-intervention*TAU
    call_age_b = Q/R*(hit*MISSING/R-TAU)
    nc, nc_b = call_active+call_age, call_active_b+call_age_b
    inner = 2*occupation-occupation2+psi*MISSING/R
    inner_b = -2*hit/(D*K+V)+hit*hit/(D*2*K+V)+psi_b*MISSING/R
    nr, nr_b = amplitude*inner, amplitude_b*inner+amplitude*inner_b
    cycle = TAU+g/V
    mc_b = (nc_b*cycle+nc/V)/(SCALE*cycle*cycle)
    mr_b = (nr_b*cycle+nr/V)/(cycle*cycle)
    return mc_b, mr_b


def scalar_min(values):
    result = values[0].a
    for value in values[1:]:
        if value.a < result:
            result = value.a
    return result


def controller_derivative(b, gain_c, gain_r, self_link, *, edge=False):
    mc, mr = derivative_fields(b)
    if edge:
        # On an endpoint strip of width .001, x=b-LOW (or its upper
        # counterpart) satisfies 0<x<=.001. SPAN/(x*(SPAN-x)) >= 1/.001.
        inverse_logit = iv.mpf(1000)
    else:
        u = (b-LOW)/SPAN
        inverse_logit = 1/(SPAN*u*(1-u))
    return inverse_logit+gain_c*mc-gain_r*mr-2*self_link/SPAN


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--experiment-root', type=Path, default=HERE.parents[1]/'experiments')
    parser.add_argument('--segments', type=int, default=256)
    args = parser.parse_args()
    if args.segments < 16:
        raise ValueError('At least 16 fixed segments required')
    start = time.perf_counter()
    summary = json.loads((args.experiment_root/'primary_training/SUMMARY.json').read_text())
    chosen = [x for x in summary['models'] if x['arm'] in ('qvi', 'qvi_anchored')]
    assert len(chosen) == 6
    boundaries = [iv.mpf('-.449')+iv.mpf('.398')*i/args.segments for i in range(args.segments+1)]
    intervals = [iv.mpf([boundaries[i].a, boundaries[i+1].b]) for i in range(args.segments)]
    intervals += [iv.mpf(['-.45', '-.449']), iv.mpf(['-.051', '-.05'])]
    # Compute complete observation enclosures once for all stored parameters.
    fields = [derivative_fields(b) for b in intervals]
    logit_parts = [1/(SPAN*((b-LOW)/SPAN)*(1-(b-LOW)/SPAN)) for b in intervals[:-2]]
    logit_parts += [iv.mpf(1000), iv.mpf(1000)]
    # Independent complex-step stationary code checks the new differentiated
    # formulas at interior points; this numerical check is not the proof.
    max_point_error = 0.
    for b in np.linspace(-.449, -.051, 101):
        analytic = derivative_fields(exact_float(b))
        reference = stationary_derivative(b)
        max_point_error = max(max_point_error, max(abs((float(x.a)+float(x.b))/2-y) for x, y in zip(analytic, reference)))
    assert max_point_error < 2e-13
    rows = []
    for record in chosen:
        artifact = record['artifacts']['selected.npz']
        with tarfile.open(args.experiment_root/'primary_training'/artifact['archive']) as tar:
            data = tar.extractfile(artifact['member']).read()
        assert hashlib.sha256(data).hexdigest() == artifact['sha256']
        with np.load(io.BytesIO(data), allow_pickle=False) as state:
            prefix = 'core.' if record['arm'].endswith('_anchored') else ''
            raw = state[prefix+'raw_gains'].astype(np.float64)
            links = state[prefix+'links'][:8].astype(np.float64)
        gains = [[iv.log(1+iv.exp(exact_float(v))) for v in pair] for pair in raw]
        per_cell = []
        probe_b = np.linspace(-.4499, -.0501, 5001)
        probe_mc, probe_mr = stationary_derivative(probe_b)
        u = (probe_b+.45)/.4
        for index in range(8):
            gc, gr = gains[index]
            ell = exact_float(links[index])
            values = [logit+gc*fc-gr*fr-2*ell/SPAN
                      for logit, (fc, fr) in zip(logit_parts, fields)]
            no_self = [logit+gc*fc-gr*fr for logit, (fc, fr) in zip(logit_parts, fields)]
            lower, zero_link_lower = scalar_min(values), scalar_min(no_self)
            point_values = 1/(.4*u*(1-u))+float(gc.a)*probe_mc-float(gr.a)*probe_mr-5*links[index]
            witness = exact_float(probe_b[int(np.argmin(point_values))])
            witness_value = controller_derivative(witness, gc, gr, ell)
            per_cell.append({'cell': index, 'minimum_derivative_lower_bound': enclosure(lower),
                'strictly_increasing_over_whole_open_corridor': bool(lower > 0),
                'zero_self_link_minimum_derivative_lower_bound': enclosure(zero_link_lower),
                'zero_self_link_strictly_increasing': bool(zero_link_lower > 0),
                'negative_derivative_witness': bool(witness_value.b < 0),
                'witness_boundary': enclosure(witness), 'witness_derivative': enclosure(witness_value),
                'call_gain': enclosure(gc), 'risk_gain': enclosure(gr),
                'raw_gains_exact_float_hex': [float(x).hex() for x in raw[index]],
                'self_link_exact_float_hex': float(links[index]).hex()})
        rows.append({'model_id': record['model_id'], 'source_model_sha256': artifact['sha256'],
                     'source_archive': artifact['archive'], 'source_member': artifact['member'], 'cells': per_cell})
    anchored = [x for x in rows if x['model_id'].startswith('qvi_anchored_')]
    raw_rows = [x for x in rows if not x['model_id'].startswith('qvi_anchored_')]
    assert all(c['strictly_increasing_over_whole_open_corridor'] for x in anchored for c in x['cells'])
    assert all(c['zero_self_link_strictly_increasing'] for x in rows for c in x['cells'])
    result = {'schema': 'hcsn.frozen-trained-stationary-regime.v1', 'success': True,
        'arithmetic': 'mpmath outward intervals at 60 decimal digits; exact binary-float stored parameters and exact canonical decimal contract constants',
        'interior_segments': args.segments, 'endpoint_strip_width': '.001',
        'complete_stationary_derivative_point_check_max_error': max_point_error,
        'models': rows, 'anchored_monotone_cells': sum(c['strictly_increasing_over_whole_open_corridor'] for x in anchored for c in x['cells']),
        'raw_negative_derivative_witnesses': sum(c['negative_derivative_witness'] for x in raw_rows for c in x['cells']),
        'without_self_link_monotone_cells': sum(c['zero_self_link_strictly_increasing'] for x in rows for c in x['cells']),
        'scope': 'Stationary exact half-line continuation for all constant exogenous drives; not a transient stability theorem, finite-escape-grid invariant law, or direct observation of task trajectories.',
        'official_test_access': False, 'elapsed_seconds': time.perf_counter()-start,
        'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (HERE/'TRAINED_REGIME_RESULTS.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k:v for k,v in result.items() if k!='models'}, indent=2))


if __name__ == '__main__':
    main()
