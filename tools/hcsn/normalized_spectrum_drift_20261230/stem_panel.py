"""Full existing leased Stem replays; no state relabeling or adoption."""

import hashlib
import math

import numpy as np

from .bounds import bank_drift
from ..leased_stem_20261230.model import Stem


def full_stem_panel():
    original = Stem.direct()
    weights = original.memory_weights*np.linspace(.8, 1.2, len(original.rates))
    weights /= weights.sum()
    edited_core = {k: v.copy() for k, v in original.core.items()}
    edited_core['input_projection.weight'][:, :4] *= np.float32(1.1)
    edited_core['blocks.0.drive.bias'] += np.float32(.2)
    profiles = [('rate', original.core, original.rates*1.3, original.memory_weights),
                ('weight', original.core, original.rates, weights),
                ('rate_weight', original.core, original.rates*1.3, weights),
                ('core_rate', edited_core, original.rates*1.3, original.memory_weights)]
    candidates = {name: Stem(original.config, core, original.readout, rates, mix,
                            parent=original.identity) for name, core, rates, mix in profiles}
    records, rows, accepted_calls, refusals = [], [], 0, 0
    for seed in range(4):
        rng = np.random.default_rng(2026123100+seed)
        inputs = rng.uniform(-1., 1., (64, 32))
        durations = rng.choice([0., .001, .25, 1., 1000.], size=64)
        input_hash = hashlib.sha256(inputs.astype('<f8').tobytes()+durations.astype('<f8').tobytes()).hexdigest()
        state, baseline = original.initial(), []
        for x, dt in zip(inputs, durations):
            output, state, feature = original.step(x, state, elapsed=dt)
            accepted_calls += 1
            baseline.append((output, state, feature))
        for name, candidate in candidates.items():
            state = candidate.initial()
            transfer = np.zeros_like(state.memory)
            maximum_excess, maximum_error, hidden_equal = 0., 0., True
            try:
                candidate.step(inputs[0], original.initial(), elapsed=0)
            except ValueError:
                refusals += 1
            else:
                raise AssertionError('changed core accepted an old-version State')
            for n, (x, dt, (old_output, old_state, old_feature)) in enumerate(zip(inputs, durations, baseline)):
                output, state, feature = candidate.step(x, state, elapsed=dt)
                accepted_calls += 1
                total = math.fsum(durations[:n+1])
                drive_delta = abs(state.boundary[-1, :4]-old_state.boundary[-1, :4])
                transfer = (np.exp(-candidate.rates*dt)*transfer
                            - np.expm1(-candidate.rates*dt)*drive_delta[:, None])
                components = bank_drift(original.rates, candidate.rates,
                                        original.memory_weights, candidate.memory_weights,
                                        total, initial=.5)
                if name == 'core_rate':
                    bound = (components['weight_drift'] +
                             (np.asarray(components['mode_drift'])[None, :]+transfer) @ candidate.memory_weights)
                else:
                    bound = np.full(4, components['readout_drift'])
                    hidden_equal &= (np.array_equal(state.boundary, old_state.boundary)
                                     and np.array_equal(state.ready, old_state.ready)
                                     and np.array_equal(feature[:original.config.width], old_feature[:original.config.width]))
                bound = np.minimum(bound, max(original.memory_weights.sum(), candidate.memory_weights.sum()))
                readout_delta = abs(state.memory @ candidate.memory_weights-old_state.memory @ original.memory_weights)
                feature_delta = abs(feature[original.config.width:original.config.width+4]-old_feature[original.config.width:original.config.width+4])
                excess = max(float(np.max(readout_delta-bound)), float(np.max(feature_delta-2*bound)))
                output_bound = 2*abs(original.readout[:, original.config.width:original.config.width+4]).astype(float) @ bound
                if name != 'core_rate':
                    excess = max(excess, float(np.max(abs(output-old_output)-output_bound)))
                maximum_excess = max(maximum_excess, excess)
                maximum_error = max(maximum_error, float(np.max(readout_delta)))
                rows.append(dict(seed=seed, profile=name, event=n, total_time=total,
                                 memory_readout_delta=readout_delta.tolist(), bound=bound.tolist(),
                                 driver_delta=drive_delta.tolist(), excess=excess))
            records.append(dict(seed=seed, profile=name, events=64, original=original.identity,
                                candidate=candidate.identity, core=candidate.core_id,
                                input_sha256=input_hash,
                                maximum_memory_readout_delta=maximum_error,
                                maximum_bound_excess=maximum_excess,
                                unchanged_renewal_hidden=hidden_equal if name != 'core_rate' else None,
                                passed=maximum_excess <= 2e-12 and (hidden_equal or name == 'core_rate')))
    return dict(records=records, events=rows, accepted_forward_calls=accepted_calls,
                wrong_core_refusals=refusals, original=original.identity,
                runtime=original.runtime, modes=len(original.rates))
