import json
from pathlib import Path
import unittest


def flatten(x,stem=()):
    if isinstance(x,dict):
        for k,y in x.items():
            yield from flatten(y,stem+(k,))
    elif isinstance(x,list):
        for i,y in enumerate(x):
            yield from flatten(y,stem+(str(i),))
    else:
        yield stem,x


class Independent(unittest.TestCase):
    def test_agreement(self):
        rows=[dict(flatten(json.loads(Path(__file__).with_name(f).read_bytes())))
              for f in ("results.json","reproduction.json")]
        a,b=rows
        self.assertEqual(set(a),set(b))
        self.assertGreater(len(a),500)
        self.assertEqual(a["sdk",],"0.28.0")
        diff=[p for p in a if a[p]!=b[p]]
        self.assertEqual(len(diff),139)
        self.assertTrue(all(p[-1].endswith("_ns") for p in diff))
        completed=0
        for n in ("5","6"):
            for label in ("seven","manual","old","exact"):
                path=("dimensions",n,"runs",label)
                for key in (label,"hand","majority","frozen"):
                    completed+=b.get(path+(key,"done"),0)
        self.assertEqual(completed,40740)
