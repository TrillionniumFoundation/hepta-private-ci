import os
import json
from pathlib import Path
import unittest

import order_prompt as p

ARGS = [os.environ.get(k) for k in ("ORDER_ARCHIVE","ORDER_TELE")]
R = json.loads(Path(__file__).with_name("order_prompt.json").read_bytes())


class Prompt(unittest.TestCase):
    def test_time(self):
        q = dict(trial=1,messages=[dict(role="user",content="first entry"),
                  dict(role="assistant",tool_calls=[dict(name="read")]),
                  dict(role="user",content="second"),dict(role="assistant",tool_calls=[dict(name="read")])])
        rec = p.local(q,"k",2,["first","second"])
        self.assertEqual(rec.words,{"first","entry"})
        self.assertEqual(rec.previous,(1,2))
        self.assertEqual(rec.target,("read","read"))
        q["messages"].pop(0)
        self.assertEqual(p.local(q,"k",2,["first","second"]).words,set())
        q["messages"].insert(0,dict(role="user",tool_calls=[dict(name="read")],content="first"))
        self.assertEqual(p.local(q,"k",2,["first","second"]).cues,0)

    def test_counts(self):
        self.assertEqual(p.aggregate(R["folds"]),R["summary"])
        r = R["summary"]["combined"]
        self.assertFalse(R["live"])
        self.assertEqual(r["unseen"],573)
        self.assertEqual(r["ceiling"],[277,434,695])
        self.assertEqual(r["scores"]["pair"][1:4],[8,10,687])
        self.assertEqual(r["scores"]["given_pair"][1],354)

    @unittest.skipUnless(all(ARGS),"simulations")
    def test_replay(self):
        self.assertEqual(p.report(*map(Path,ARGS)),R)


if __name__=="__main__":
    unittest.main()
