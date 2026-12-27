"""Small synthetic correctness checks; never reads archived model data."""

import concurrent.futures
import json
from pathlib import Path
import socket
import struct
import tempfile
import time
import unittest
from unittest.mock import patch

import numpy as np

from math_core import MU, local_gradient, sha
import train
from wire import Channel, HEADER, MAGIC, scalars


class NumericalChecks(unittest.TestCase):
    def test_finite_teacher_mass_is_part_of_derivative(self):
        phi = np.array([[0.2, -0.4], [0.1, 0.7]])
        base = np.array([[0.3, -0.2, 0.8], [-0.1, 0.5, 0.2]])
        q = np.array([[0.2, 0.3, 0.4], [0.6, 0.2, 0.4]])
        weight = np.array([0.5, 0.25])
        matrix = np.array([[0.1, 0.2], [-0.3, 0.4], [0.2, 0.1]])
        block = {'phi': phi, 'weight_mass': weight * q.sum(axis=1),
                 'target': (q * weight[:, None]).T @ phi, 'constant': 0.0}
        z = base + phi @ matrix.T
        ex = np.exp(z - z.max(axis=1)[:, None])
        gradient, _ = local_gradient(block, matrix, ex, ex.sum(axis=1))
        def objective(b):
            logits = base + phi @ b.T
            logz = np.log(np.exp(logits).sum(axis=1))
            return MU * np.sum(b * b) / 2 + np.sum(weight * (q.sum(axis=1) * logz - np.sum(q * logits, axis=1)))
        numerical = np.empty_like(matrix)
        for index in np.ndindex(matrix.shape):
            delta = np.zeros_like(matrix)
            delta[index] = 1e-6
            numerical[index] = (objective(matrix + delta) - objective(matrix - delta)) / 2e-6
        np.testing.assert_allclose(gradient, numerical, rtol=0, atol=2e-10)
        wrong = MU * matrix + ((ex / ex.sum(axis=1)[:, None] - q) * weight[:, None]).T @ phi
        self.assertGreater(float(np.max(np.abs(wrong - gradient))), 0.005)

    def test_direct_two_peer_rounds_match_complete_gradient_descent(self):
        rng = np.random.default_rng(729)
        phi = rng.normal(size=(96, 3)) / 10
        blocks = [{'base': rng.normal(size=(96, 2)), 'phi': phi,
                   'weight_mass': np.full(96, 1 / 96), 'target': rng.normal(size=(2, 3)) / 20,
                   'constant': np.array(0.1)} for _ in (0, 1)]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ('central', 'peer0', 'peer1'):
                (root / name).mkdir()
            channels = socket.socketpair()
            with patch.multiple(train, STEPS=2, D=3, PARTS=((0, 2), (2, 4)),
                                CHECKPOINTS=(0, 1, 2), environment=lambda _: {'synthetic_test': True}):
                train.central(blocks, root / 'central')
                with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                    futures = [pool.submit(train.peer, blocks[i], channels[i], i, sha(b'synthetic'), root / f'peer{i}') for i in (0, 1)]
                    for future in futures:
                        future.result(timeout=10)
            expected = np.load(root / 'central' / 'checkpoints.npz')['B2']
            actual = np.concatenate([np.load(root / f'peer{i}' / 'checkpoints.npz')['B2'] for i in (0, 1)])
            np.testing.assert_allclose(actual, expected, rtol=0, atol=1e-14)
            summaries = [json.loads((root / f'peer{i}' / 'SUMMARY.json').read_text()) for i in (0, 1)]
            self.assertEqual(sum(v['sent_bytes'] for v in summaries), 2 * 4064 + 3744)
            self.assertEqual(sum(v['frames_sent'] for v in summaries), 22)

    def test_interrupted_commit_retains_failure_state(self):
        class InterruptedChannel(Channel):
            def exchange(self, phase, step, own_state, remote_state, payload):
                result = super().exchange(phase, step, own_state, remote_state, payload)
                if phase == 4 and self.peer == 0:
                    raise InterruptedError('synthetic interruption after commit exchange')
                return result
        phi = np.full((96, 3), 0.1)
        blocks = [{'base': np.zeros((96, 2)), 'phi': phi,
                   'weight_mass': np.full(96, 1 / 96), 'target': np.zeros((2, 3)),
                   'constant': np.array(0.0)} for _ in (0, 1)]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for i in (0, 1):
                (root / str(i)).mkdir()
            channels = socket.socketpair()
            with patch.multiple(train, STEPS=2, D=3, PARTS=((0, 2), (2, 4)), CHECKPOINTS=(0, 1, 2),
                                Channel=InterruptedChannel, environment=lambda _: {'synthetic_test': True}):
                with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                    futures = [pool.submit(train.peer, blocks[i], channels[i], i, sha(b'failure'), root / str(i)) for i in (0, 1)]
                    for future in futures:
                        with self.assertRaises((InterruptedError, EOFError, OSError)):
                            future.result(timeout=10)
            summary = json.loads((root / '0' / 'SUMMARY.json').read_text())
            self.assertFalse(summary['completed'])
            self.assertEqual(summary['phase'], 'COMMITTED')
            self.assertIsNotNone(summary['pending_state'])
            np.testing.assert_array_equal(np.load(root / '0' / 'last_state.npy'),
                                          np.load(root / '0' / 'pending_on_failure.npy'))


class WireChecks(unittest.TestCase):
    def test_wrong_round_and_short_frame_reject(self):
        for malformed in ('wrong_round', 'short_header', 'wrong_state', 'oversize'):
            left, right = socket.socketpair()
            try:
                run, state = sha(b'run'), sha(b'state')
                channel = Channel(left, 0, run)
                packet = HEADER.pack(MAGIC, 1, 1, 1, 1 if malformed == 'wrong_round' else 0,
                                     10**8 if malformed == 'oversize' else 768, run,
                                     sha(b'other') if malformed == 'wrong_state' else state)
                if malformed == 'short_header':
                    packet = packet[:15]
                right.sendall(packet)
                right.shutdown(socket.SHUT_WR)
                with self.assertRaises((ValueError, EOFError)):
                    channel.receive(1, 0, state, time.monotonic() + 1)
                self.assertFalse(channel.events[-1]['completed'])
                self.assertEqual(channel.events[-1]['bytes'], len(packet))
            finally:
                left.close()
                right.close()

    def test_invalid_diagnostic_scalar_reject(self):
        for pair in ((float('nan'), 1), (1, float('inf')), (1, -1)):
            with self.assertRaises(ValueError):
                scalars(struct.pack('<dd', *pair))


if __name__ == '__main__':
    unittest.main(verbosity=2)
