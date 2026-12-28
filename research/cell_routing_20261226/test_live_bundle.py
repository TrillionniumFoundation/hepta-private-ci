from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main

from live_bundle import pack,read,recover,replay,summarize
from live_rounds import ROOT,Student,fixed,resume

S="e473b7a710cf8e184593f6085684c29a4ca13b2fa69465efd05ce4079dacd27c"


class Bundle(TestCase):
    def test_session(self):
        p=ROOT/"live_session_s.json"
        self.assertEqual(sha256(p.read_bytes()).hexdigest(),S)
        summary=summarize(replay([p]))
        self.assertEqual(summary["batches"],178)
        self.assertEqual(summary["models"][0]["forwards"],[712,580,132])
        self.assertEqual(summary["models"][0]["status"],dict(complete=20,prefix=25,reject=667))
        self.assertEqual(summary["head"],"f4850acc2995e045506f4cd885df8f7d7f92692093b7669f15a857d4a2b72408")

    def test_handoff(self):
        before=read(ROOT/"live_session_s.json")
        with TemporaryDirectory() as d:
            dest=Path(d)/"evidence"
            state=replay([ROOT/"live_session_s.json"],dest)
            self.assertEqual(summarize(state),summarize(resume(dest)))
            self.assertEqual(pack(dest,"s"),before)
            with self.assertRaises(ValueError):
                pack(dest,"q")
            with self.assertRaises(ValueError):
                recover(state,before)

    def test_invalid(self):
        original=read(ROOT/"live_session_s.json")
        for k in range(6):
            r=deepcopy(original)
            if k==0:
                r["records"][0][0]=False
            elif k==1:
                r["records"][2][1][0][0]+=1
            elif k==2:
                r["records"].pop()
            elif k==3:
                r["records"][0][2][1][2]=-1
            elif k==4:
                r["records"][2][3][0]=5
            else:
                r["head"]="wrong"
            with self.assertRaises(ValueError):
                recover(Student(*fixed(ROOT,True)),r)


if __name__=="__main__":
    main()
