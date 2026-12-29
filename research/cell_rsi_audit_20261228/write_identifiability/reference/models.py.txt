"""Fixed learning recipe, explicit state mechanisms and source-bound controls."""

import time
import numpy as np


def queries(x, lengths):
    return x[np.arange(len(x)), lengths - 1, 1:3]


def oracle_gate(x, contract):
    centers = np.asarray([contract['hold_code'], contract['write_code'],
                          contract['query_code']], dtype=np.float32)
    distance = ((x[:, :, None, 3:6] - centers) ** 2).sum(axis=-1)
    return np.argmin(distance, axis=-1) == 1


def gate_probabilities(x, gate):
    logits = x[:, :, 3:6] @ np.asarray(gate['weight'], dtype=np.float32)
    logits = logits + np.float32(gate['bias'])
    return 1 / (1 + np.exp(-logits)), logits


def train_gate(x, lengths, target, settings):
    import torch
    torch.set_num_threads(1)
    torch.manual_seed(settings['torch_seed'])
    tx, tl, ty = torch.from_numpy(x), torch.from_numpy(lengths), torch.from_numpy(target)
    weight = torch.nn.Parameter(torch.zeros(3))
    bias = torch.nn.Parameter(torch.zeros(()))
    read_weight = torch.nn.Parameter(torch.ones(2))
    read_bias = torch.nn.Parameter(torch.zeros(()))
    optimizer = torch.optim.Adam([weight, bias, read_weight, read_bias],
                                 lr=settings['learning_rate'])
    query = tx[torch.arange(len(tx)), tl - 1, 1:3]
    history = []
    started = time.perf_counter()
    for step in range(settings['steps']):
        optimizer.zero_grad()
        gates = torch.sigmoid(tx[:, :, 3:6] @ weight + bias)
        state = torch.zeros((len(tx), 2))
        for t in range(tx.shape[1]):
            assignment = gates[:, t:t + 1] * tx[:, t, 1:3] * (t < tl)[:, None]
            state = (1 - assignment) * state + assignment * tx[:, t, 0:1]
        prediction = ((state * query) * read_weight).sum(dim=1) + read_bias
        loss = ((prediction - ty) ** 2).mean()
        loss.backward()
        optimizer.step()
        if step == 0 or (step + 1) % 25 == 0:
            history.append(dict(step=step + 1, training_mse=float(loss.detach())))
    return dict(weight=weight.detach().numpy().tolist(), bias=float(bias.detach()),
                read_weight=read_weight.detach().numpy().tolist(), read_bias=float(read_bias.detach()),
                trainable_scalars=7, parameter_bytes=28, steps=settings['steps'],
                elapsed_seconds=time.perf_counter() - started, losses=history,
                initialization='gate weights/bias zero; read weights one; read bias zero',
                torch_version=torch.__version__)


def mechanism_states(x, lengths, learned_gate, contract):
    """Batched inference scan; true event kinds/targets are not arguments."""
    count, steps = x.shape[:2]
    probabilities, logits = gate_probabilities(x, learned_gate)
    hard, oracle = probabilities >= .5, oracle_gate(x, contract)
    payload = np.rint(x[:, :, 0] * 4096).astype(np.int32)
    address = np.argmax(x[:, :, 1:3], axis=-1)
    soft = np.zeros((count, 2), dtype=np.float32)
    learned = np.zeros((count, 2), dtype=np.int32)
    exact = np.zeros_like(learned)
    learned_valid, exact_valid = np.zeros_like(learned, dtype=bool), np.zeros_like(learned, dtype=bool)
    sums, numbers = np.zeros_like(learned, dtype=np.int64), np.zeros_like(learned, dtype=np.int64)
    temporal = np.zeros_like(learned, dtype=np.int64)
    held_payload_changes = 0
    row = np.arange(count)
    for t in range(steps):
        active = t < lengths
        assignment = probabilities[:, t:t + 1] * x[:, t, 1:3] * active[:, None]
        soft = (1 - assignment) * soft + assignment * x[:, t, 0:1]
        chosen = active & hard[:, t]
        before = learned.copy()
        learned[row[chosen], address[chosen, t]] = payload[chosen, t]
        learned_valid[row[chosen], address[chosen, t]] = True
        held_payload_changes += int(np.any(before[active & ~chosen] != learned[active & ~chosen], axis=1).sum())
        chosen_oracle = active & oracle[:, t]
        exact[row[chosen_oracle], address[chosen_oracle, t]] = payload[chosen_oracle, t]
        exact_valid[row[chosen_oracle], address[chosen_oracle, t]] = True
        sums[row[chosen_oracle], address[chosen_oracle, t]] += payload[chosen_oracle, t]
        numbers[row[chosen_oracle], address[chosen_oracle, t]] += 1
        # Exact source TemporalTrace arithmetic, tau=8 and unit time intervals.
        drive = (payload[:, t:t + 1].astype(np.int64) * 4096 * x[:, t, 1:3]).astype(np.int64)
        if t == 0:
            temporal[active] = drive[active]
        else:
            numerator = 8 * temporal + drive
            updated = np.where(numerator >= 0, numerator // 9, -((-numerator) // 9))
            temporal[active] = updated[active]
    window = np.zeros((count, 2), dtype=np.int32)
    window_valid = np.zeros_like(window, dtype=bool)
    for r, length in enumerate(lengths):
        for t in range(max(0, int(length) - 8), int(length)):
            if oracle[r, t]:
                window[r, address[r, t]], window_valid[r, address[r, t]] = payload[r, t], True
    return dict(soft=soft, hard=learned.astype(np.float64) / 4096,
                oracle=exact.astype(np.float64) / 4096,
                mean=(sums / np.maximum(numbers, 1)) / 4096,
                window=window.astype(np.float64) / 4096, window_valid=window_valid,
                hard_valid=learned_valid, oracle_valid=exact_valid,
                temporal=temporal.astype(np.float64) / (1 << 24),
                gates=hard, oracle_gates=oracle, probabilities=probabilities, logits=logits,
                held_payload_changes=held_payload_changes)


def read_features(state, query):
    return state * query


def grammar(z, query):
    return np.concatenate((z, z * query[:, :1], z * query[:, 1:2], query), axis=1)


def fit_head(features, target, ridge, scale_floor=1e-6):
    center = features.mean(axis=0)
    scale = np.maximum(features.std(axis=0), scale_floor)
    a = np.column_stack(((features - center) / scale, np.ones(len(features))))
    penalty = np.eye(a.shape[1]) * ridge * len(a)
    penalty[-1, -1] = 0
    weight = np.linalg.solve(a.T @ a + penalty, a.T @ target)
    return dict(center=center.tolist(), scale=scale.tolist(), weight=weight.tolist(),
                ridge_per_example=ridge, fitted_scalars=int(len(weight)),
                numerical_parameter_bytes=int((len(center) + len(scale) + len(weight)) * 8))


def predict_head(head, features):
    value = (features - np.asarray(head['center'])) / np.asarray(head['scale'])
    return np.column_stack((value, np.ones(len(value)))) @ np.asarray(head['weight'])


def source_stem_features(stem, x, lengths, chunk):
    final = np.empty((len(x), 64), dtype=np.float32)
    for length in np.unique(lengths):
        rows = np.flatnonzero(lengths == length)
        state = None
        for start in range(0, int(length), chunk):
            value = stem.forward(np.ascontiguousarray(x[rows, start:min(int(length), start + chunk)]), state)
            state = value['state']
        final[rows] = value['hidden'][:, -1]
    return final


def predictions(states, x, lengths, artifact, direct):
    q = queries(x, lengths)
    gate, heads = artifact['gate'], artifact['heads']
    learned_read = lambda state: ((state * q) * np.asarray(gate['read_weight'])).sum(axis=1) + gate['read_bias']
    return {
        'oracle_write_identity_read_classical_table': (states['oracle'] * q).sum(axis=1),
        'learned_soft_gate_soft_read': learned_read(states['soft']),
        'learned_hard_gate_same_soft_read': learned_read(states['hard']),
        'learned_hard_gate_refit_read': predict_head(heads['hard'], read_features(states['hard'], q)),
        'oracle_gate_refit_read': predict_head(heads['oracle'], read_features(states['oracle'], q)),
        'classical_window8': (states['window'] * q).sum(axis=1),
        'oracle_write_running_mean': (states['mean'] * q).sum(axis=1),
        'source_temporal_tau8_ridge': predict_head(heads['temporal'], grammar(states['temporal'], q)),
        'frozen_direct_stem_ridge': predict_head(heads['direct'], grammar(direct, q)),
        'query_only_ridge': predict_head(heads['query'], grammar(x[np.arange(len(x)), lengths - 1], q)),
    }


def scores(value, target):
    error = value - target
    return dict(mse=float(np.mean(error * error)), mae=float(np.mean(np.abs(error))),
                maximum_absolute_error=float(np.max(np.abs(error))),
                sign_accuracy=float(np.mean((value >= 0) == (target >= 0))),
                exact_target_matches=int(np.sum(value == target)))
