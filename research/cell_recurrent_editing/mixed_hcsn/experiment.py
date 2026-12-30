"""Actual single-layer HCSN mixed-word validation; no training/adoption claim."""
import copy
from fractions import Fraction
import itertools
import json
from pathlib import Path
import unittest

import numpy as np
import torch
from upstream.config import HCSNConfig
from upstream.model import HCSNStem, affine_coefficients

OBSERVATIONS = {}
COUNTS = {"actual_torch_forwards": 0, "actual_torch_token_steps": 0,
          "reference_token_steps": 0, "exact_state_images": 0}
PARITY_ATOL = 2e-13
WORDS_MAX_LENGTH = 7
LONG_WORDS = 16
LONG_LENGTH = 256
SEED = 2026123015


def fixture(symmetric):
    cfg = HCSNConfig(width=2, layers=1, input_dim=2, rms_eps=7/16,
                     dt_min=.05, dt_max=1., residual_scale=1.,
                     heads={"score": {"kind": "mse", "dim": 1}})
    m = HCSNStem(cfg, dtype=torch.float64)
    with torch.no_grad():
        for p in m.parameters():
            p.zero_()
        m.input_projection.weight.copy_(torch.eye(2, dtype=torch.float64))
        b = m.blocks[0]
        b.drive.weight.fill_(.5)
        b.time.weight.copy_(torch.tensor([[-.5, -.5],
                            [-.5, -.5] if symmetric else [.5, .5]], dtype=torch.float64))
        b.time.bias.copy_(torch.tensor([.75, .75 if symmetric else -.75], dtype=torch.float64))
        b.out.weight.copy_(torch.eye(2, dtype=torch.float64))
        m.heads["score"].weight.copy_(torch.tensor([[.125, -.0625]], dtype=torch.float64))
        m.heads["score"].bias.fill_(.015625)
    m.eval()
    alphabet = np.asarray([[0., 0.], [.75, .75]], dtype=np.float64)
    maps = compile_maps(m, alphabet)
    q = maps[0]["coefficients"]
    ready = q["equilibrium"][0]
    steady = (3*q["call"][0]+9*q["put"][0]+4*ready*q["hit"][0])/16
    initial = np.asarray([steady, steady, ready, ready, 1.])
    return m, alphabet, maps, initial


def compile_maps(m, alphabet):
    if m.config.layers != 1:
        raise ValueError("only one frozen HCSN block is supported")
    result = []
    b = m.blocks[0]
    with torch.no_grad():
        for raw in alphabet:
            embedded = m.input_projection(torch.tensor(raw, dtype=torch.float64))
            normalized = b.normalize(embedded)
            q = affine_coefficients(b.drive(normalized), b.time(normalized),
                                    m.config.dt_min, m.config.dt_max)
            coeff = {key: value.numpy().copy() for key, value in q.items()}
            A = np.eye(5)
            A[:2, :2] = np.diag(coeff["db"])
            A[:2, 2:4] = np.diag(coeff["g"])
            A[:2, 4] = coeff["rb"]
            A[2:4, 2:4] = np.diag(coeff["da"])
            A[2:4, 4] = coeff["ra"]
            gate = torch.sigmoid(b.gate(normalized)).numpy()
            M = 6*b.residual_scale*b.out.weight.numpy() @ np.diag(gate)
            C = np.zeros((3, 5))
            C[:2, :2] = M
            C[:2, 4] = (embedded.numpy()+b.residual_scale*b.out.bias.numpy()
                         -.375*M @ np.ones(2))
            C[2, 4] = 1.
            result.append({"A": A, "C": C, "coefficients": coeff})
    return result


def actual(m, inputs, initial):
    inputs = np.asarray(inputs, dtype=np.float64)
    if inputs.ndim == 2:
        inputs = inputs[None]
    batch, length, _ = inputs.shape
    state = [(torch.tensor(np.tile(initial[:2], (batch, 1)), dtype=torch.float64),
              torch.tensor(np.tile(initial[2:4], (batch, 1)), dtype=torch.float64))]
    with torch.no_grad():
        r = m(torch.tensor(inputs, dtype=torch.float64), state=state, return_edit_cache=True)
    COUNTS["actual_torch_forwards"] += 1
    COUNTS["actual_torch_token_steps"] += batch*length
    return r


def reference(maps, words, initial):
    states, hidden = [], []
    for word in words:
        state = initial.copy()
        one_states, one_hidden = [], []
        for symbol in word:
            state = maps[symbol]["A"] @ state
            feature = maps[symbol]["C"] @ state
            one_states.append(state[:4].copy())
            one_hidden.append(feature[:2].copy())
            COUNTS["reference_token_steps"] += 1
        states.append(one_states)
        hidden.append(one_hidden)
    return np.asarray(states), np.asarray(hidden)


def exact_spaces(maps, initial):
    # This layer treats the captured binary64 matrix entries as exact rationals.
    # It is not the rounded Torch recurrence or an exact transcendental model.
    def rational(array):
        if array.ndim == 1:
            return tuple(Fraction(float(v)) for v in array)
        return tuple(rational(row) for row in array)

    def product(matrix, vector):
        return tuple(sum((a*b for a, b in zip(row, vector)), Fraction(0)) for row in matrix)

    def insert(vector, pivots):
        work = list(vector)
        for pivot, row in sorted(pivots.items()):
            factor = work[pivot]
            work = [a-factor*b for a, b in zip(work, row)]
        pivot = next((i for i, value in enumerate(work) if value), None)
        if pivot is None:
            return False
        scale = work[pivot]
        pivots[pivot] = tuple(value/scale for value in work)
        return True

    As = [rational(item["A"]) for item in maps]
    Cs = [rational(item["C"]) for item in maps]
    vectors, pivots = [rational(initial)], {}
    insert(vectors[0], pivots)
    index = 0
    while index < len(vectors):
        for A in As:
            image = product(A, vectors[index])
            COUNTS["exact_state_images"] += 1
            if insert(image, pivots):
                vectors.append(image)
        index += 1
        if len(vectors) > 5:
            raise AssertionError("dimension bound")
    features = [product(C, product(A, v)) for A, C in zip(As, Cs) for v in vectors]
    feature_pivots = {}
    for feature in features:
        insert(feature, feature_pivots)
    return {"state_rank": len(vectors), "feature_rank": len(feature_pivots),
            "head_edit_dimensions": 3-len(feature_pivots),
            "max_rational_bits": max(max(v.numerator.bit_length(), v.denominator.bit_length())
                                      for row in vectors+features for v in row),
            "features": features}


class MixedInputTests(unittest.TestCase):
    def test_actual_affine_state_and_post_token_feature_parity(self):
        measurements = []
        for symmetric in (False, True):
            m, alphabet, maps, initial = fixture(symmetric)
            largest = {"state": 0., "hidden": 0., "head": 0.}
            batches = [np.asarray(list(itertools.product(range(2), repeat=n)))
                       for n in range(1, WORDS_MAX_LENGTH+1)]
            batches.append(np.random.default_rng(SEED).integers(0, 2, (LONG_WORDS, LONG_LENGTH)))
            for words in batches:
                r = actual(m, alphabet[words], initial)
                states, hidden = reference(maps, words, initial)
                cache = r["cache"]["blocks"][0]
                got_state = np.concatenate((cache["b"].numpy(), cache["ready"].numpy()), axis=-1)
                head = hidden @ m.heads["score"].weight.detach().numpy().T+m.heads["score"].bias.detach().numpy()
                for name, got, want in (("state", got_state, states),
                        ("hidden", r["hidden"].numpy(), hidden), ("head", r["heads"]["score"].numpy(), head)):
                    largest[name] = max(largest[name], float(np.max(np.abs(got-want))))
                    np.testing.assert_allclose(got, want, rtol=0, atol=PARITY_ATOL)
            measurements.append({"symmetric": symmetric, "max_absolute_gaps": largest,
                                 "exhaustive_words": 254, "exhaustive_tokens": 1538,
                                 "long_words": LONG_WORDS, "long_length": LONG_LENGTH})
        OBSERVATIONS["actual_mixed_parity"] = measurements

    def test_constant_only_checks_miss_actual_mixed_word(self):
        m, alphabet, maps, initial = fixture(False)
        words = np.asarray([[0]*256, [1]*256])
        r = actual(m, alphabet[words], initial)
        shifts = r["hidden"].numpy() @ np.asarray([1., -1.])
        constant_gap = float(np.max(np.abs(shifts)))
        mixed = actual(m, alphabet[np.asarray([1, 0])], initial)
        mixed_shifts = (mixed["hidden"].numpy() @ np.asarray([1., -1.])).ravel()
        self.assertLess(constant_gap, 1e-12)
        self.assertGreater(abs(mixed_shifts[-1]), .01)
        OBSERVATIONS["constant_only_false_assurance"] = {
            "constant_tokens_per_symbol": 256, "constant_max_abs_head_shift": constant_gap,
            "mixed_word": [1, 0], "mixed_head_shifts": mixed_shifts.tolist(),
            "claim": "finite tolerance pass for constant words does not protect switching"}

    def test_common_feature_capacity_is_exhausted(self):
        _, _, maps, initial = fixture(False)
        spaces = exact_spaces(maps, initial)
        self.assertEqual(spaces["feature_rank"], 3)
        self.assertEqual(spaces["head_edit_dimensions"], 0)
        OBSERVATIONS["capacity_exhaustion"] = {k: v for k, v in spaces.items() if k != "features"}

    def test_nonzero_edit_protects_mixed_words_and_changes_external_input(self):
        m, alphabet, maps, initial = fixture(True)
        spaces = exact_spaces(maps, initial)
        delta = (Fraction(1, 32), Fraction(-1, 32), Fraction(0))
        self.assertEqual(spaces["feature_rank"], 2)
        self.assertTrue(all(sum(a*b for a, b in zip(delta, z)) == 0 for z in spaces["features"]))
        candidate = copy.deepcopy(m)
        with torch.no_grad():
            candidate.heads["score"].weight.add_(torch.tensor([[1/32, -1/32]], dtype=torch.float64))
        max_gap = 0.
        batches = [np.asarray(list(itertools.product(range(2), repeat=n))) for n in range(1, 8)]
        batches.append(np.random.default_rng(SEED+1).integers(0, 2, (LONG_WORDS, LONG_LENGTH)))
        for words in batches:
            old = actual(m, alphabet[words], initial)
            new = actual(candidate, alphabet[words], initial)
            self.assertTrue(torch.equal(old["hidden"], new["hidden"]))
            gap = float(torch.max(torch.abs(old["heads"]["score"]-new["heads"]["score"])))
            max_gap = max(max_gap, gap)
            self.assertLess(gap, 2e-13)
        outside = np.asarray([[.5, -.5]])
        old = actual(m, outside, initial)
        new = actual(candidate, outside, initial)
        shift = float((new["heads"]["score"]-old["heads"]["score"]).item())
        self.assertAlmostEqual(shift, 1/32, delta=2e-13)
        OBSERVATIONS["nonzero_protected_edit"] = {
            "feature_rank": spaces["feature_rank"], "head_edit_dimensions": spaces["head_edit_dimensions"],
            "delta_weight": [1/32, -1/32], "delta_bias": 0.,
            "max_finite_protected_gap": max_gap, "outside_input": outside.tolist(),
            "outside_head_shift": shift, "expected_outside_shift": 1/32,
            "exact_binary64_coefficient_layer_annihilation": True}

    def test_serialized_complete_state_continuation(self):
        m, alphabet, _, initial = fixture(False)
        words = np.random.default_rng(SEED+2).integers(0, 2, 128)
        full = actual(m, alphabet[words], initial)
        prefix = actual(m, alphabet[words[:37]], initial)
        b, ready = prefix["state"][0]
        encoded = json.dumps({"boundary": [float(v).hex() for v in b.ravel()],
                              "readiness": [float(v).hex() for v in ready.ravel()]})
        restored = json.loads(encoded)
        resumed_initial = np.asarray([float.fromhex(v) for v in restored["boundary"]+restored["readiness"]]+[1.])
        tail = actual(m, alphabet[words[37:]], resumed_initial)
        self.assertTrue(torch.equal(full["hidden"][:, 37:], tail["hidden"]))
        self.assertTrue(all(torch.equal(a, b) for a, b in zip(full["state"][0], tail["state"][0])))
        OBSERVATIONS["complete_state_serialization"] = {"split_after": 37, "tokens": 128,
            "serialized_bytes": len(encoded.encode()), "bitwise_equal": True,
            "separate_process_or_production_checkpoint": False}

    def test_wrong_output_index_and_shared_symbol_map_are_detected(self):
        m, alphabet, maps, initial = fixture(False)
        r = actual(m, alphabet[np.asarray([1])], initial)
        true = r["hidden"].numpy()[0, 0]
        stale = (maps[1]["C"] @ initial)[:2]
        wrong_symbol = (maps[0]["C"] @ maps[1]["A"] @ initial)[:2]
        stale_gap, symbol_gap = float(np.max(np.abs(true-stale))), float(np.max(np.abs(true-wrong_symbol)))
        self.assertGreater(stale_gap, .01)
        self.assertGreater(symbol_gap, .5)
        OBSERVATIONS["negative_controls"] = {"pre_update_feature_gap": stale_gap,
                                                "wrong_symbol_feature_gap": symbol_gap}


def export_fixtures():
    result = {}
    for symmetric in (False, True):
        m, alphabet, maps, initial = fixture(symmetric)
        result[str(symmetric)] = {
            "alphabet": alphabet.tolist(), "initial_hex": [float(v).hex() for v in initial],
            "parameters_hex": {name: {"shape": list(p.shape), "values": [float(v).hex() for v in p.detach().ravel()]}
                               for name, p in m.named_parameters()},
            "maps_hex": [{name: [[float(v).hex() for v in row] for row in item[name]]
                          for name in ("A", "C")} for item in maps]}
    return result
