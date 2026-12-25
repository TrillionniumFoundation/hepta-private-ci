"""Ordered action causality and frozen training-only checkpoints."""
from hashlib import sha256
import json
import unittest

import numpy as np

from . import fit,records


def story():
    def assistant(*names):
        return dict(role="assistant",tool_calls=[{"name":n} for n in names])
    return dict(task_id="demo",trial=0,reward_info={"reward":1},messages=[
        assistant(),dict(role="user",content="check status"),assistant("get_user_details","get_order_details"),
        dict(role="tool",requestor="assistant"),dict(role="tool",requestor="assistant"),assistant()])


class RecordTest(unittest.TestCase):
    def test_earlier_state_has_no_future_call(self):
        episode=story()
        x,a,y,n=records.aligned("retail","gpt",episode)
        self.assertEqual((len(y),len(y[0]),len(y[1]),n),(2,2,0,1))
        self.assertEqual([row[5] for row in x["features"]],[0,1])
        episode["messages"][2]["tool_calls"].reverse()
        z,b,w,_=records.aligned("retail","gpt",episode)
        self.assertEqual(w[0],y[0][::-1])
        self.assertEqual(z["features"][0],x["features"][0])
        self.assertEqual(a[0],b[0])
        self.assertNotEqual(z["features"][1],x["features"][1])

    def test_reset_and_unknown(self):
        ep=story()
        x,_,_,_=records.aligned("retail","gpt",ep)
        ep["messages"]=ep["messages"][1:]
        y,_,_,missed=records.aligned("retail","gpt",ep)
        self.assertEqual(missed,0)
        self.assertNotEqual(x["features"][0],y["features"][0])
        self.assertEqual(sum(y["features"][0][8:24]),0)
        ep["messages"][1]["tool_calls"][0]["name"]="unknown"
        with self.assertRaises(ValueError):
            records.aligned("retail","gpt",ep)

    def test_training_lock(self):
        path=fit.HERE/"lock.json"
        if not path.is_file():
            self.skipTest("not trained")
        payload=json.loads(path.read_bytes())
        for source,h in payload["sources"].items():
            self.assertEqual(sha256((fit.HERE/source).read_bytes()).hexdigest(),h)
        self.assertEqual(sum(v["archive"]["steps"] for v in payload["domains"].values()),7725)
        for values in payload["domains"].values():
            self.assertEqual(set(values["models"]),set(fit.ARMS))
            m=values["measure"]
            self.assertAlmostEqual(m["edit"]["target"],m["bp"]["target"],places=7)
            self.assertLess(max(m["bp"]["accepted"],0),51)
            self.assertEqual(len(m["edit"]["passes"]),5)
            for k in fit.GATES:
                params=values["models"][k]["scalars"]
                self.assertEqual(params,320+65*values["choices"])
                if m[k]["first"] is not None:
                    self.assertLessEqual(m[k]["first"]["loss"],m[k]["target"])
            self.assertEqual(values["models"]["pair"]["scalars"],129*values["choices"])
