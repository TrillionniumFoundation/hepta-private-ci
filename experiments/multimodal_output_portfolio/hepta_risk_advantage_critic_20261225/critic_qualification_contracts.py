"""Complete serialization and refusal before any physical call."""
from dataclasses import replace
from unittest.mock import patch
import numpy as np
import risk_critic as critic
import critic_inference
import critic_io as io
from frozen_dependencies import base, core, q, sha
from critic_qualification_execution import constant_selector


def check(teacher, folder, binding):
    p, observed, _, _, mean = base.fixture.fixture(teacher)
    selector = constant_selector(1)
    rejected = []

    def reject(name, call):
        try:
            call()
        except (ValueError, FloatingPointError, TypeError):
            rejected.append(name)
        else:
            raise AssertionError('Invalid contract accepted: '+name)

    with patch.object(q, 'initial_state', side_effect=AssertionError('Physical call before refusal')):
        bad = observed.copy()
        bad[:, core.MISSING] = .1
        reject('hidden_target_pixels', lambda: critic_inference.infer(p, mean, bad, selector,
                                                                     token_uniforms=np.zeros(3)))
        reject('upper_token_uniform', lambda: critic_inference.infer(p, mean, observed, selector,
                                                                    token_uniforms=np.ones(3)))
        reject('nonfinite_token_uniform', lambda: critic_inference.infer(p, mean, observed, selector,
                                     token_uniforms=np.array([0., np.nan, 0.])))
        for name, invalid in [('unknown_kind', replace(selector, kind='oracle')),
                              ('f32_coefficients', replace(selector, coefficient=selector.coefficient.astype(np.float32))),
                              ('zero_scale', replace(selector, scale=np.zeros(15))),
                              ('nonfinite_coefficients', replace(selector, coefficient=np.full((15, 6), np.inf)))]:
            reject(name, lambda invalid=invalid: critic_inference.infer(p, mean, observed, invalid,
                                                                        token_uniforms=np.zeros(3)))
    z = np.zeros((4, 15), dtype=np.float64)
    reject('target_extent', lambda: critic.fit(z, np.zeros((4, 7)), 'risk'))
    reject('target_range', lambda: critic.fit(z, np.full((4, 6), 2.), 'risk'))
    reject('unknown_target_kind', lambda: critic.fit(z, np.zeros((4, 6)), 'unknown'))
    reject('nonfinite_moment', lambda: critic.ce(np.array([np.inf])))
    reject('zero_moment', lambda: critic.ce(np.array([0.])))
    probability = np.full((4, 7, 10), .1)
    reject('unnormalized_law', lambda: critic.paired_targets(probability*2, probability))
    reject('invalid_reward', lambda: critic.paired_targets(probability, np.full_like(probability, 1.1)))
    record = io.save_model(folder/'serialization.npz', selector, binding)
    restored = io.load_model(folder/'serialization.npz', record)
    for name in ('mean', 'scale', 'coefficient', 'intercept'):
        if getattr(restored, name).tobytes() != getattr(selector, name).tobytes():
            raise AssertionError('Critic serialization changed a model word')
    reject('checkpoint_digest', lambda: io.load_model(folder/'serialization.npz',
                                                     {**record, 'sha256': '0'*64}))
    altered = {**record, 'metadata': {**record['metadata'], 'fit_rows': 99}}
    reject('checkpoint_binding', lambda: io.load_model(folder/'serialization.npz', altered))
    return {'refusals': rejected, 'prephysical_refusals': 7,
            'all_four_model_arrays_exact': True, 'serialization_sha256': sha(folder/'serialization.npz'),
            'synthetic_only': True}
