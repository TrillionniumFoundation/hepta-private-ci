"""Direct physical q capture, with preserved legacy readout controls."""
import numpy as np
from ..features import Engine
from ..revision3.features import ModeEngine, select_hidden, policy


class PhysicalEngine(ModeEngine):
    def step(self, model, state, x, dt, label):
        outputs, next_state, features = Engine.step(self, model, state, x, dt, label)
        name = label.rsplit(':', 1)[-1]
        bank = None
        if (self.capture is not None and name in self.capture and next_state.cursor - 1 in self.queries) or name == 'state_swap':
            bank = np.r_[next_state.memory.ravel(), features]
            bank[124:128] = next_state.memory @ model.memory_weights
        if self.capture is not None and name in self.capture and next_state.cursor - 1 in self.queries:
            self.capture[name].append(bank)
        if name == 'state_swap':
            self.swaps.append(bank)
        return outputs, next_state, features


def all_features(data, indices):
    original = data['features']
    result = {'legacy_stem': original['stem_full'], 'legacy_ema64': original['linear_ema64']}
    for source, suffix in (('stem_full', ''), ('stem_zero', '_zero'), ('stem_frozen', '_frozen'), ('state_swap', '_swapped')):
        if source not in original:
            continue
        bank = original[source + ':bank']
        physical_stem = original[source].copy()
        physical_stem[:, 64:68] = bank[:, 124:128]
        result['bounded_stem' + suffix] = physical_stem
        result['bounded_modes' + suffix] = np.c_[bank[:, :60], bank[:, 60+np.asarray(indices)], bank[:, -3:]]
        raw = 2 * (bank[:, :60].reshape(-1,4,15) - .5)
        difference = np.concatenate((raw[:, :, :1], np.diff(raw, axis=2)/2), axis=2).reshape(-1,60)
        result['legacy_diff' + suffix] = np.c_[difference, bank[:,60+np.asarray(indices)], bank[:,-3:]]
        if suffix == '':
            memory = np.zeros((len(bank),60)); memory[:, :4] = bank[:,124:128]
            result['bounded_compact'] = np.c_[memory,bank[:,60+np.asarray(indices)],bank[:,-3:]]
    for name in ('ema64','lag23','now'):
        result['bounded_'+name] = original['linear_'+name]
    if any(x.shape[1] != 71 or not np.isfinite(x).all() for x in result.values()):
        raise ValueError('finite named71 physical feature contract required')
    return result


def hidden_bounds(stem):
    """Real bound formula conditional on accepted b in [-1e-12,1+1e-12]."""
    bound = np.abs(stem.core['input_projection.weight'].astype(float)).sum(axis=1)
    bound += np.abs(stem.core['input_projection.bias'].astype(float))
    for layer in range(stem.config.layers):
        prefix = 'blocks.'+str(layer)+'.out.'
        bound += abs(stem.config.effective_residual_scale) * (
            (3.75+6e-12)*np.abs(stem.core[prefix+'weight'].astype(float)).sum(axis=1)
            + np.abs(stem.core[prefix+'bias'].astype(float)))
    return bound
