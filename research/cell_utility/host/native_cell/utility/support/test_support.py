"""Synthetic checks for coverage, local ordering, uniform training volume and authorization."""
from collections import Counter
from contextlib import closing
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

from host import Controller
from host.adapter.receiver import Endpoint
from host.native_cell.owner import Native
from prefix import DOMAINS, Q
from ..reader import catalog
from .dataset import Approval, Rows, TEACHERS, ambiguity, episode, keys, windows
from .results import analyze
from .transfer import SEEDS, alias, fit, plans, ranked, select


class Cases(unittest.TestCase):
    def test_widths(self):
        u = dict(role="user")
        a = dict(role="assistant")
        c = dict(a,tool_calls=[dict(requestor="assistant")]*3)
        result = dict(role="tool",requestor="assistant")
        self.assertEqual(list(windows([u,c,result,result,result,a,u,c,a],Counter())),[(3,)])
        self.assertEqual(keys((2,))[0],keys((3,))[0])
        self.assertNotEqual(keys((2,))[1],keys((3,))[1])
        self.assertNotEqual(keys((1,3))[1],keys((2,3))[1])
        self.assertEqual(keys((5,))[1],keys((6,))[1])

    def test_local_and_conflict(self):
        r = Rows.pack(list(episode([(2,1,1,1),(),(2,)],1,0)))
        self.assertFalse(r.no[:5].any() or r.yes[:5].any())
        self.assertEqual([r.no[6],r.yes[6]],[1,1])
        self.assertEqual([r.no[7],r.yes[7]],[0,1])
        history = {(2,):Counter({0:5,1:2}), (3,):Counter({0:1,1:2})}
        a = ambiguity(history)
        self.assertEqual(a["five"]["minimum_errors"],4)
        self.assertEqual(a["all_widths"]["minimum_errors"],3)

    def test_matched(self):
        data, fits, tests = {}, {}, {}
        for d in DOMAINS:
            for t in TEACHERS:
                examples = [(2,1),(),(1,1),(1,)] if t == "gpt" else [(1,1),(),(1,1),(1,)]
                rows = Rows.pack(list(episode(examples*48,alias(d),0)))
                for h in (0,1):
                    for e in (0,1):
                        data[d,t,h,e] = rows
            tests[d] = {e:Rows.pack(list(episode([(2,),(3,1),()],alias(d),0))) for e in (0,1)}
        seed = SEEDS[0]
        order = ranked(data,seed)
        for d in DOMAINS:
            for h in (0,1):
                for e in (0,1):
                    group = {}
                    for k,plan in plans(d,h,e).items():
                        chosen = select(data,order,d,plan)
                        self.assertEqual(len(chosen[1]),120 if k=="half" else 240)
                        actual = np.isin(chosen[1],[2,4]).sum()
                        self.assertEqual(actual,dict(half=12,other_teachers=0).get(k,24))
                        group[k] = fit(d,chosen)
                    fits[seed,d,h,e] = group
        with patch("host.native_cell.utility.support.results.SEEDS",[seed]):
            out = analyze(fits,tests)["parallel"]["overall"]["models"]
        self.assertIsNone(out["other_teachers"]["coverage"]["abstain"]["accepted"])
        self.assertAlmostEqual(out["other_teachers"]["brier"]["abstain"],out["same"]["brier"]["local"])
        self.assertAlmostEqual(out["same"]["brier"]["five"],out["replace"]["brier"]["five"])
        self.assertEqual(out["other_teachers"]["brier"]["five"],(Q//2/Q)**2)

    @unittest.skipUnless(os.environ.get("HEPTA_CELL_BIN"), "local policy identity")
    def test_authority(self):
        with TemporaryDirectory() as tmp, closing(Controller(
                Path(tmp)/"db","airline",create=True)) as host:
            owner = Native(Endpoint(host,catalog("airline")),os.environ["HEPTA_CELL_BIN"])
            with self.assertRaises(ValueError):
                Approval(owner,feedback=True)
            with self.assertRaises(ValueError):
                Approval(owner,width=True)
            permit = Approval(owner,width=True,feedback=True)
            permit.check()
            permit.close()
            with self.assertRaises(PermissionError):
                permit.check()


if __name__ == "__main__":
    unittest.main()
