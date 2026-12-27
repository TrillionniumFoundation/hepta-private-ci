from itertools import product
import os
from pathlib import Path
from copy import deepcopy
import unittest
import review198 as r


class Sweep(unittest.TestCase):
    def test_release(self):
        a = r.get("review198")
        self.assertEqual([sum(z[k] for z in a["scan"]) for k in ("heads","moved","added","commits","paths","docs","bytes")],
                         [6348,14,1,227,2368,354,2323635])
        self.assertEqual(a["result"]["credit"]["t/direct"],[8,18,0,0])
        self.assertEqual(a["result"]["local"]["labels_msq/e"],[44,0,19,8])

    def test_reachable(self):
        # Explore the graph of joins and metered withdrawals without using the set-difference formula.
        scores = [0,16,-9,-2,-8,2,-2,8]
        table = r.accounting(scores)
        for initial,budget in product(range(8),range(4)):
            todo = [(initial,budget)]
            visited = set()
            while todo:
                state,left = todo.pop()
                if (state,left) in visited:
                    continue
                visited.add((state,left))
                for bit in (1,2,4):
                    if state&bit:
                        if left:
                            todo.append((state^bit,left-1))
                    else:
                        todo.append((state|bit,left))
            self.assertEqual(min(max(scores[q],0) for q,_ in visited),table["guaranteed"][budget][initial])

    def test_no_exit_guarantee(self):
        for gaps in product((-1,1),repeat=7):
            data = r.accounting([0]+list(gaps))
            self.assertEqual(data["guaranteed"][3],[0]*8)

    @unittest.skipUnless(os.getenv("SWEEP198"),"pinned public materials")
    def test_rebuild(self):
        root = Path(os.environ["SWEEP198"])
        rows = r.get("review198")
        self.assertEqual(r.audit(root),rows["scan"])
        data = r.sources(root)
        own = r.get("menu_retract_x86")
        self.assertEqual(r.reports(data,own),rows["result"])
        for path in [
            ("arrival_accounts.json","t","direct","new","guaranteed",1,7),
            ("peer_result.json","report","years","2023","timely"),
            ("mass_stream.json","decisions"),
        ]:
            obj = deepcopy(data)
            row = obj
            for key in path[:-1]:
                row = row[key]
            row[path[-1]] += 1
            with self.assertRaises(ValueError):
                r.reports(obj,own)
