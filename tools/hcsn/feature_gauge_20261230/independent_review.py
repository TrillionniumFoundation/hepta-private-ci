"""Independent nondefault-chart audit; writes only this review's result file."""
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import time
import uuid

import numpy as np
import scipy


ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / 'tools/hcsn/feature_gauge_20261230/gauge.py'
FROZEN_SOURCE_SHA256 = {'tools/hcsn/feature_gauge_20261230/gauge.py': 'd17a6e4ae20c6322c7ca06a5df54145074c0aeb6ee1ed9368cfded6002463e8d', 'tools/hcsn/feature_gauge_20261230/verify.py': 'f17ee0adc35372079ab8fa333794370bd2fad749453bb8e35630d356492684e7', 'tools/hcsn/feature_gauge_20261230/README_ZH.md': 'c9f26d14ccad16a466de42d5d09846a7255240f1529ab6b9919b7903cd63a595', 'tools/hcsn/parameter_gauge_20261230/gauge.py': '8a0a4eb883512be0ac2c8809c186a1bd2b9d69bf8828cc99de55f51dfa0f76bb', 'tools/hcsn/parameter_flow_20261230/model.py': 'dad471364eb3a943b049916d43cc630b2933b9cc2f72ff62cb12c20244dd10f4', 'tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py': '1a7fb9480bca8fd127241b2488834bc682626f817469f8a69e07097f74adf4b6'}
spec = importlib.util.spec_from_file_location('independent_feature_gauge_review', SOURCE)
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)


def run():
    start = time.monotonic()
    execution_id = str(uuid.uuid4())
    started_at_utc = datetime.now(timezone.utc).isoformat()
    paths = [SOURCE, SOURCE.with_name('verify.py'), SOURCE.with_name('README_ZH.md'),
             G.SOURCE, G.TIME.FLOW_SOURCE, G.PF.SOURCE]
    fingerprint = lambda: {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    before = fingerprint()
    if before != FROZEN_SOURCE_SHA256:
        raise ValueError("Source identity differs from the frozen independent review; restore the recorded sources first")
    raw = np.array([[.082, .019, .238, .585, .285, .011, .95, 6.10, 60.7],
                    [.077, .022, .226, .610, .230, .012, 1.08, 6.55, 63.5]])
    inputs = np.array([-.30, .55, .12, -.42, .66, -.18])
    index = np.arange(len(inputs))
    target = np.column_stack((.42+.03*np.cos(index), .73-.015*np.sin(2*index),
                              .11+.02*np.sin(.4+index)))
    rows = []
    for m_ref, coupon_ref in ((.85, 6.90), (1.15, 5.80)):
        base_flow = G.PF.ParameterFlow(dt=.17)
        base_flow.initial = np.array([[.29, .74], [.36, .69]])
        reference_assets = base_flow.reference_assets.copy()
        adapter = G.FeatureFlow(m_ref=m_ref, coupon_ref=coupon_ref, flow=base_flow)
        eta, jac = adapter.chart.from_theta(raw, with_jacobian=True)
        canonical = adapter.chart.to_theta(eta)
        original = base_flow.loss(raw, inputs, target, gradient=True)
        actual = adapter.loss(eta, inputs, target, gradient=True)
        scale = G.PF.SCALES[G.SELECTED]/adapter.chart.scale
        analytic = actual['gradient']*scale
        finite_differences = []
        for step in (1e-4, 2.5e-5):
            numeric = np.zeros_like(eta)
            for position in np.ndindex(eta.shape):
                perturbation = np.zeros_like(eta)
                perturbation[position] = step*scale[position[-1]]
                numeric[position] = (adapter.loss(eta+perturbation, inputs, target)['loss']
                                     - adapter.loss(eta-perturbation, inputs, target)['loss'])/(2*step)
            error = abs(numeric-analytic)
            finite_differences.append({'step': step, 'max_abs_error': float(error.max()),
                                      'max_relative_error': float(np.max(error/np.maximum(abs(analytic), 1e-10)))})
        reconstruction = np.einsum('...ij,...i->...j', jac, actual['gradient'])
        normalization_error = 0.
        for layer in range(2):
            for parameter in range(9):
                perturbation = np.zeros_like(raw)
                perturbation[layer, parameter] = 3e-5*G.PF.SCALES[parameter]
                numeric = (adapter.chart.from_theta(raw+perturbation)[layer]
                           - adapter.chart.from_theta(raw-perturbation)[layer])/6e-5
                normalization_error = max(normalization_error, float(np.max(abs(
                    numeric-jac[layer, :, parameter]*G.PF.SCALES[parameter]))))
        time_null, coupon_null = [], []
        frozen_jac = jac.copy()
        for layer, row in enumerate(raw):
            values, financial_jac = G.HX.evaluate(row, .3, coordinate='log_distance')
            boundary = values[0]
            rate = row[0]+row[5]
            v_time = np.array([row[0], row[1], row[2]/2, 0., 0., row[5], -row[6], row[7], 0.])
            v_coupon = np.array([0., 0., 0., 1/(rate*boundary), (1-row[4])/row[7], 0., 0., 1., 1/rate])
            time_null.append(float(np.max(abs(jac[layer]@v_time))))
            coupon_null.append(float(np.max(abs(jac[layer]@v_coupon))))
            ratio = row[6]/m_ref
            shift = coupon_ref-row[7]*ratio
            frozen_jac[layer, 3] += shift/(rate*ratio*boundary**2)*financial_jac[0, :9]
        frozen_reconstruction = np.einsum('...ij,...i->...j', frozen_jac, actual['gradient'])
        wrong_gradient_error = float(np.max(abs((frozen_reconstruction-original['gradient'])*G.PF.SCALES)))
        prediction_error = float(np.max(abs(original['prediction']-actual['prediction'])))
        state_error = float(np.max(abs(original['state']-actual['state'])))
        reconstruction_error = float(np.max(abs(reconstruction-original['gradient'])))
        idempotence = float(np.max(abs(adapter.chart.from_theta(canonical)-eta)))
        checks = {
            'prediction_preserved': prediction_error < 3e-12,
            'carried_state_preserved': state_error < 3e-12,
            'all_14_scaled_gradients_nonzero': bool(np.min(abs(analytic)) > 1e-10),
            'full_loss_gradient_matches_independent_fd': all(x['max_relative_error'] < 3e-5 for x in finite_differences),
            'normalizer_jacobian_matches_independent_fd': normalization_error < 3e-8,
            'complete_raw_gradient_reconstructed': reconstruction_error < 3e-9,
            'both_gauge_directions_removed_by_encoder': max(time_null+coupon_null) < 3e-10,
            'fixed_reference_assets_preserved': bool(np.array_equal(reference_assets, base_flow.reference_assets)),
            'normalization_idempotent': idempotence < 3e-12,
            'freezing_boundary_derivative_is_detectably_wrong': wrong_gradient_error > 1e-8,
        }
        rows.append({'m_ref': m_ref, 'coupon_ref': coupon_ref, 'coordinates': eta.tolist(),
                     'canonical_parameters': canonical.tolist(), 'loss': float(actual['loss']),
                     'prediction_max_abs_error': prediction_error, 'state_max_abs_error': state_error,
                     'scaled_gradients': analytic.tolist(), 'finite_differences': finite_differences,
                     'normalizer_fd_max_abs_error': normalization_error,
                     'raw_gradient_reconstruction_max_abs_error': reconstruction_error,
                     'time_null_max_abs_errors': time_null, 'coupon_null_max_abs_errors': coupon_null,
                     'frozen_boundary_scaled_raw_gradient_max_abs_error': wrong_gradient_error,
                     'idempotence_max_abs_error': idempotence, 'checks': checks})
    rejections = []
    for name, chart in (('final_coupon_endpoint_outside_domain', G.FeatureChart(.85, .5)),
                        ('intermediate_time_endpoint_outside_domain', G.FeatureChart(.05, 6.9))):
        try:
            chart.from_theta(raw)
        except ValueError as error:
            rejections.append({'name': name, 'passed': True, 'error': str(error)})
        else:
            rejections.append({'name': name, 'passed': False})
    result = {'schema': 'hepta.hcsn.feature-gauge-independent-review.v1',
              'execution_id': execution_id, 'started_at_utc': started_at_utc,
              'frozen_source_commit': '95d0b96aa01d78d0d142867d5c96055a515f913b',
              'review_script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'scope': 'Two nondefault reference pairs, different raw parameters/input/target/initial state, independent full-loss finite differences.',
              'raw_parameters': raw.tolist(), 'inputs': inputs.tolist(), 'target': target.tolist(),
              'neural_dt': .17, 'initial_state': [[.29, .74], [.36, .69]], 'cases': rows,
              'rejections': rejections, 'source_sha256': before, 'sources_unchanged': before == fingerprint(),
              'environment': {'python': platform.python_version(), 'numpy': np.__version__, 'scipy': scipy.__version__},
              'elapsed_seconds': time.monotonic()-start}
    result['passed'] = (result['sources_unchanged'] and all(all(row['checks'].values()) for row in rows)
                        and all(x['passed'] for x in rejections))
    return result


if __name__ == '__main__':
    result = run()
    destination = Path(__file__).with_name('INDEPENDENT_REVIEW.json')
    destination.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps({'passed': result['passed'], 'source_sha256': result['source_sha256'],
                      'cases': [{k: row[k] for k in ('m_ref', 'coupon_ref', 'prediction_max_abs_error',
                                  'finite_differences', 'normalizer_fd_max_abs_error',
                                  'raw_gradient_reconstruction_max_abs_error',
                                  'frozen_boundary_scaled_raw_gradient_max_abs_error', 'checks')}
                                for row in result['cases']], 'rejections': result['rejections'],
                      'elapsed_seconds': result['elapsed_seconds']}, indent=2))
    raise SystemExit(0 if result['passed'] else 1)
