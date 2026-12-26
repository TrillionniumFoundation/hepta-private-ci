"""Pure synthetic checks. No task archives or SDK required."""
import unittest
from unittest.mock import patch

import numpy as np

from ..support.dataset import Rows, episode
from ..support.transfer import alias, fit
from .measure import decompose, headline, predictions, risks
from .samples import Training


class Balance(unittest.TestCase):
    def setUp(self):
        self.groups = {}
        for h in (0,1):
            for e in (0,1):
                rows = []
                for t in range(h,32,2):
                    rows.extend(episode([(2,1),(3,2),(),(1,1),(),(1,),(1,2),(2,)]*2,alias("airline"),t))
                self.groups[h,e] = Rows.pack(rows)
        self.train = Training("airline",self.groups)

    def test_exact_and_resampled(self):
        for design in ("exact","reshuffle","redraw"):
            blocks,_ = self.train.blocks(design,873041)
            for h in (0,1):
                for e in (0,1):
                    chosen, sizes = self.train.choose(blocks,h,e,design)
                    if design == "exact":
                        self.assertEqual(sizes,[[8,8],[8,8],[16,16],[16,16]])
                    for _,state,_,_ in chosen.values():
                        self.assertEqual(len(state),96 if design == "exact" else 240)

    def test_old_budget_reconstruction(self):
        seed = 51027
        blocks,_ = self.train.blocks("original",seed)
        data,_ = self.train.choose(blocks,0,1,"original")
        self.train.verify_original(seed,0,1,[fit("airline",v) for v in data.values()])

    def test_identity(self):
        p = np.random.default_rng(81).uniform(size=(7,2,4,3,17))
        y = np.arange(17)%2
        draws,terms = decompose(p,y)
        np.testing.assert_allclose(draws.mean(axis=0),terms.sum(axis=0))
        result = headline(draws.mean(axis=-1),terms.mean(axis=-1))
        self.assertAlmostEqual(result["host"]["contrasts"]["swap_wide"]["gain"],
                               result["host"]["wider"]-result["host"]["both"])

    def test_compact_matches_observed_prefix(self):
        seed = 873041
        fits = {}
        blocks,_ = self.train.blocks("exact",seed)
        for h in (0,1):
            for e in (0,1):
                data,_ = self.train.choose(blocks,h,e,"exact")
                fits[seed,h,e] = [fit("airline",v) for v in data.values()]
        samples = {e:self.groups[0,e] for e in (0,1)}
        with patch("host.native_cell.utility.balance.measure.seeds",return_value=[seed]):
            pred = predictions(fits,samples[0],0,"exact")
            raw = fits[seed,0,0][0].predict(samples[0])[0]
            np.testing.assert_allclose(pred[0,0,0,0],raw[:,1]/(1<<24))
            view = risks(fits,samples,"exact")
        self.assertEqual(view["parallel"][0].shape,(1,4,3,16))


if __name__ == "__main__":
    unittest.main()
