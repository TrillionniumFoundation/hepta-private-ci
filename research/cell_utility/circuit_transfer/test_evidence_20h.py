import copy
import json
from pathlib import Path
import unittest

from history_20h import history

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


class Evidence(unittest.TestCase):
    def test_history(self):
        data = read("commits_20h")
        v = history(data)
        self.assertEqual(v,read("history_20h"))
        self.assertEqual(sum(v["counts"]),463)
        self.assertEqual(v["counts"],[387,76])
        self.assertEqual(sum(v["counts_utc"].values()),463)
        broken = copy.deepcopy(data)
        broken[0]["commits"].append(data[0]["commits"][-1])
        with self.assertRaises(ValueError):
            history(broken)

    def test_replay_chain(self):
        self.assertEqual([r["heads"] for r in read("scan133")],[5910,434])
        p = read("order_prompt")["summary"]["combined"]
        self.assertEqual(p["scores"]["given_pair"][1],354)
        self.assertEqual(p["scores"]["pair"][1],8)
        a = read("order_feedback")["summary"]
        b = read("order_memory")["summary"]
        c = read("order_neighbor")["totals"]
        for k,t in (("new","first"),("repeat","repeat"),("total","all")):
            n,base = a[k]["path/all"][:2]
            m = b[k]["2/3"]
            self.assertEqual(m[:2],[n,base])
            self.assertEqual([n,m[6]],c["summary"][t]["local"][:2])
        self.assertEqual(c["summary"]["all"]["edge"][1],121)
        self.assertEqual(c["summary"]["all"]["pool"][1],79)
        self.assertEqual(c["summary"]["unseen"]["local"][:2],[213,3])
        self.assertEqual(c["offline"],[135,141,1641])


if __name__=="__main__":
    unittest.main()
