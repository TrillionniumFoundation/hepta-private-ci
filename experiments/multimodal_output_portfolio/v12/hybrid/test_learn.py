"""Independent numerical checks for the structured hybrid model and its audit."""

import base64
from types import SimpleNamespace
import unittest

import numpy as np
from scipy.special import logsumexp
import torch

import check
import learn


class HybridTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        cls.batch = learn.base.make('train')
        cls.fitted = learn.factors(cls.batch)

    def test_lookup_segment_values_extrapolation_and_backprop(self):
        # Arbitrary nonuniform slopes expose interpolation in the wrong axis.
        grid = torch.linspace(0, 2, learn.GRID + 1, dtype=torch.float64).square()
        values = torch.log1p(grid).float()
        net = SimpleNamespace(lookup=values[None, :])
        d = torch.tensor([0., .003, .05, .21, 1.3, 3.6, 4., 5.],
                         dtype=torch.float64, requires_grad=True)
        out = learn.lookup(net, 0, d)
        out.sum().backward()
        i = np.searchsorted(grid.numpy(), d.detach().numpy(), side='right') - 1
        i = np.minimum(i, learn.GRID-1)
        slopes = np.diff(values.numpy().astype(float)) / np.diff(grid.numpy())
        expected = values.numpy()[i] + slopes[i]*(d.detach().numpy() - grid.numpy()[i])
        np.testing.assert_allclose(out.detach().numpy(), expected, atol=1e-10)
        np.testing.assert_allclose(d.grad.numpy(), slopes[i], atol=1e-10)

    def test_mixture_table_matches_direct_density_on_grid(self):
        net = learn.Mixed('ordinary')
        learn.initialize(net, self.fitted)
        levels = np.array([0, 1, 19, 64, 389, 615, 1530, 2047, 2048])
        d = (2 * levels / learn.GRID)**2
        for m, (a, b) in enumerate(self.fitted[2]):
            sse = d * self.fitted[1][m].shape[1]
            expected = logsumexp(sse[:, None]*a + b, axis=1)
            np.testing.assert_allclose(net.lookup[m, levels].numpy(), expected, rtol=1e-6)

    def test_train_only_head_transfer_and_pairing(self):
        ids = self.batch[2].numpy()
        unseen = np.setdiff1d(np.arange(64), ids)
        self.assertEqual(len(unseen), 4)
        hashes = set()
        for mode in ('ordinary', 'hepta'):
            torch.manual_seed(11)
            net = learn.Mixed(mode)
            learn.initialize(net, self.fitted)
            hashes.add(check.digest(net.state_dict().values()))
            tokens, reference, _ = learn.base.dictionary('cpu')
            tables = net.heads()
            p = tables[0].reshape(64, 4, 8).clamp_min(0) + 1e-6
            emitted = [(p / p.sum(-1, keepdim=True)).reshape(64, -1), *tables[1:]]
            for m, y in enumerate(emitted):
                np.testing.assert_allclose(y.detach().numpy()[unseen],
                                           reference[m].numpy()[unseen], atol=8e-6)
        self.assertEqual(len(hashes), 1)

    def test_all_missing_has_no_mode_or_label_preference(self):
        for cls in (learn.Mixed, learn.base.Joint):
            net = cls('hepta')
            learn.initialize(net, self.fitted)
            xs = [torch.zeros_like(x[:3]) for x in self.batch[0]]
            for fixed in (True, False):
                scores = net(xs, net.heads(), fixed=fixed)
                torch.testing.assert_close(scores.softmax(1), torch.full_like(scores, 1/64))

    def test_settlement_rejects_wrong_request_even_at_same_joint_count(self):
        _, labels, _ = learn.base.dictionary('cpu')
        reference = [v.numpy().astype(float) for v in labels]
        ids = np.arange(8)
        logits = np.eye(64)[ids] * 20
        row = {'correct': [8]*4, 'head_roundtrip': [64]*4, 'joint': 8,
               'n': 8, 'errors': 'AA==', 'semantic': 8,
               'utility': 1., 'ce': 1., 'posterior_ce': 0.}
        check.settle(reference, logits, ids, reference, row)
        logits[0, 1] = 50
        row.update(correct=[7]*4, semantic=7, joint=7,
                   errors=base64.b64encode(bytes([1])).decode())
        with self.assertRaises(AssertionError):
            check.settle(reference, logits, ids, reference, row)

    def test_same_request_in_three_seeds_is_one_discrepancy(self):
        def entry(failed):
            mask = np.zeros(4096, dtype=np.uint8)
            mask[0] = failed
            row = dict(joint=4096-failed, n=4096, ce=.9, utility=.91,
                       errors=base64.b64encode(np.packbits(mask)).decode())
            return {k:row for k in check.SPLITS}

        rows = {(kind, mode, seed): entry(int(mode == 'ordinary'))
                for kind in ('profile', 'mixture')
                for mode in ('hepta', 'ordinary', 'unscaled') for seed in check.SEEDS}
        stats = check.summary(rows)['mixture']['confirm']
        self.assertEqual(stats['unique_requests_different'], 1)
        self.assertEqual(stats['mean_delta_joint_fraction'], 1/4096)


if __name__ == '__main__':
    unittest.main()
