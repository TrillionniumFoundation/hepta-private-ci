from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from .ledger import db,initialize,deliver,state
from .run import DIRECTIONS,EDGE,SUCCESS,HERE
from ..run import read


class ReceiptTests(TestCase):
    def test_replay(self):
        x,y = bytes(32),b"1"+bytes(31)
        forward = dict(version=0,before=x.hex(),after=y.hex(),origin="one")
        reverse = dict(version=1,before=y.hex(),after=x.hex(),origin="two")
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"test.db"
            initialize(path,x)
            with closing(db(path)) as c:
                self.assertEqual(deliver(c,"b",reverse),["stale",None])
                self.assertEqual(deliver(c,"a",forward),["applied",1])
                self.assertEqual(deliver(c,"a",reverse),["conflict",None])
                self.assertEqual(deliver(c,"b",reverse),["applied",2])
                self.assertEqual(deliver(c,"a",forward),["duplicate",1])
                self.assertEqual(deliver(c,"c",forward),["stale",None])
                self.assertEqual(deliver(c,"a",dict(forward,origin="other")),["conflict",None])
                for patch in (dict(version=True),dict(after=x.hex()),dict(origin=""),
                              dict(after=bytes(31).hex()+"01"),dict(before="")):
                    with self.assertRaises(ValueError):
                        deliver(c,"e",dict(forward,**patch))
            self.assertEqual(state(path),(2,x,[(forward,1),(reverse,2)]))

    def test_coverage(self):
        r = read(HERE,"results.json")
        self.assertEqual(set(r["cases"]),set(SUCCESS+EDGE))
        prior = read(HERE.parent/"restart","results.json")
        for k,entry in r["cases"].items():
            before = prior[k]["terminal"]
            self.assertEqual((entry["version"],entry["waiting"]),(before["completed"],before["pending"]))
            self.assertEqual(sum(entry["seen"].values()),2*entry["version"])
        for i,k in enumerate(DIRECTIONS):
            self.assertEqual(r["race"]["shared"][k],dict(applied=1,duplicate=7))
            self.assertEqual(r["race"]["distinct"][k],dict(applied=1,stale=7))
            for moment,x in r["interrupt"][k].items():
                committed = moment=="committed"
                self.assertEqual(x,dict(reopened=i+int(committed),final=i+1,
                                       reply="duplicate" if committed else "applied"))
        self.assertEqual(sum(r["exhaustive"]["traces"].values()),6**4)
        self.assertEqual(sum(r["exhaustive"]["prefixes"].values()),4*6**4)
        self.assertEqual(r["live_models"]+r["settlements"]+r["publications"],0)

    def test_native_prefix(self):
        direct = read(HERE,"results.json")["cases"]
        native = read(HERE,"chain.json")
        self.assertEqual(set(direct),set(native["cases"]))
        self.assertIs(native["authority"],False)
        self.assertEqual(native["payments"],0)
        for k,v in native["cases"].items():
            n = direct[k]["version"]
            self.assertEqual(v,dict(steps=n,duplicates=n,pending=direct[k]["waiting"],history_bytes=672*n))
        self.assertEqual(sum(v["steps"] for v in native["cases"].values()),12)
