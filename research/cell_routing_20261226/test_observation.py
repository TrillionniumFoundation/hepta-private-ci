from collections import Counter, defaultdict
import json
import unittest

from observation import pack
from prefix import HERE


class Tests(unittest.TestCase):
    def test_no_input_in_table(self):
        a = defaultdict(lambda:defaultdict(Counter))
        for word in ("private-a","private-b"):
            a[word][(1,1)][1,0] += 0
            a[word][(0,2)][2,1] += 1
            a[word][(2,0)][2,1] += 1
        z = pack(a,Counter())
        self.assertEqual(z["effects"],[[2,((),((2,0,1),))]])
        self.assertEqual(z["stats"]["choices"],6)
        self.assertNotIn("private",json.dumps(z))

    def test_all_states(self):
        obj = json.loads((HERE/"observation_effects.json").read_bytes())
        for v in obj["views"].values():
            self.assertEqual(sum(m for m,_ in v["effects"]), v["stats"]["states"])
            total = [850,645]
            for m, actions in v["effects"]:
                self.assertIn([],actions)
                best = [max(sum(p[j] for p in b) for b in actions) for j in (1,2)]
                self.assertTrue(any(all(min(p[1:])>=0 for p in b)
                                    and [sum(p[j] for p in b) for j in (1,2)] == best
                                    for b in actions))
                for j,x in enumerate(best):
                    total[j] += m*x
            self.assertEqual(total,[v["stats"]["instance"],v["stats"]["instance_full"]])


if __name__ == "__main__":
    unittest.main()
