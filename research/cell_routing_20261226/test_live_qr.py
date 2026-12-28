import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from live_bundle import commit,replay
from live_round_check import check
from live_qr import ROOT,account,audit,body,inputs,solve


class Rectangular(unittest.TestCase):
    def test_public_predictions(self):
        records=inputs()
        self.assertEqual(body(audit(records))+b"\n",(ROOT/"live_qr.json").read_bytes())
        records["s"]["records"][10][1][0][0]^=1
        with self.assertRaisesRegex(ValueError,"predictions"):
            audit(records)

    def test_future_or_repeated_source(self):
        records=inputs()
        records["s"]["records"][0][2][0][0]=1771
        with self.assertRaisesRegex(ValueError,"coverage"):
            audit(records)
        current,edits=account(np.array([1,0]),np.ones(2,bool),2)
        self.assertEqual(edits.tolist(),[0,1])
        with self.assertRaisesRegex(ValueError,"repeated"):
            account(current,np.ones(2,bool),2)

    def test_no_unapproved_rows(self):
        x=np.eye(3)
        prior=np.array([[1.,0.],[0.,1.],[1.,1.]])
        mask=np.array([0,1,0])
        w=solve(x,np.array([-1,0,-1]),mask,prior,2.)
        self.assertTrue(np.allclose(w,[[1.,0.],[.2,.8],[1.,1.]]))
        x[2]*=100000
        self.assertTrue(np.allclose(w,solve(x,np.array([1,0,1]),mask,prior,2.)))

    def test_full_folder_with_original_durations(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)/"example"
            state=replay([ROOT/f"live_session_{k}.json" for k in "sqm"],directory)
            records=inputs()
            commit(directory/"complete.json",records["complete"])
            report=check(directory)
            self.assertEqual(state.head,report["round_head"])
            for obj in (report,records["check"]):
                for row in obj["sources"]:
                    self.assertTrue(0<=row.pop("dual")<1.e-10)
            self.assertEqual(json.loads(json.dumps(report)),records["check"])


if __name__=="__main__":
    unittest.main()
