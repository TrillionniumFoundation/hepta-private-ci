from itertools import combinations
from statistics import mean
from unittest import TestCase

import numpy as np

from .run import fit
from .score import panel,switching


class SwitchTests(TestCase):
    def test_same_budget(self):
        y = np.array([[1,1,0,1],[0,1,1,0]])
        replacement = np.array([[0,0,1,1],[1,0,0,1]])
        turns = np.full_like(y,6)
        for g in (np.ones_like(y),np.zeros_like(y),np.array([[1,0,1,1],[0,0,0,0]])):
            data = switching(g,y,replacement,turns,turns-4,turns+1)
            n = int(g.sum())
            values = []
            for subset in combinations(range(8),n):
                f = y.copy()
                for i in subset:
                    f.flat[i] = replacement.flat[i]
                values.append(float(f.mean()))
            self.assertAlmostEqual(data["uniform"],mean(values))
            self.assertEqual(data["launches"],8+n)
            self.assertEqual(data["net_assistant_turns"],3*n)
            self.assertEqual(data["saved"]-data["lost"],data["gain"]*8)

    def test_panel(self):
        def rows(arm):
            return [dict(task=i//4,trial=i%4,bits=bytes([i%2,arm,0]),success=i%2,turns=7,before=1)
                    for i in range(64)]
        fitted,known,_ = fit([rows(0),rows(1)])
        first,second = rows(0),rows(1)
        result = panel(first,second,fitted,known)
        self.assertEqual(result["switch"]["mix"]["same"]["count"],32)
        self.assertEqual(result["switch"]["mix"]["same"]["gain"],0)
        self.assertEqual(result["switch"]["mix"]["shift"]["gain"],.5)
        first[0]["bits"] = None
        self.assertEqual(panel(first,second,fitted,known)["counts"]["missing"],1)
