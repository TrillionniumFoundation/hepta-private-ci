import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import workflow_forecast as w


class Workflow(unittest.TestCase):
    def test_threshold(self):
        for p in (1/128,.49,.5,.51,127/128):
            for q in (1/128,.5,127/128):
                for n in (0,1,8,128):
                    val,proposal,base = w.cal(p,q,n)
                    self.assertEqual(base,q)
                    self.assertEqual(val>=.5,p>=.5)
                    self.assertEqual(val,p if (proposal>=.5)!=(p>=.5) else proposal)

    def test_panels(self):
        names = [w.identify(f) for f in w.items()]
        self.assertEqual(len(set(names)),14)
        self.assertEqual(sum(x==1 for x,k in names),7)

    def test_missing(self):
        with TemporaryDirectory() as folder,patch.object(w,"verify"):
            p=Path(folder)/"a"
            p.write_text('{"tasks":[{"id":0}],"simulations":[]}')
            with self.assertRaises(ValueError):
                w.parse_panel(Path(folder),{"name":"a"})

    def test_empty(self):
        self.assertIsNone(w.evaluate([[],[]],None))
        self.assertFalse(w.passed(None,"preserve"))

    def test_abstain(self):
        for y in (0,1):
            mock = (0,0,0,0,(0,0,0))
            c = w.Counts()
            c.add([(mock,y)]*20)
            row = w.evaluate([[(mock,1-y)]*4],[w.Counts(),c,c,c])
            self.assertEqual(row[1]["preserve"][0][2],0.)
            self.assertEqual(row[1]["preserve"][2],0)
            if not y:
                self.assertEqual(row[1]["preserve"][1],0)
                self.assertFalse(w.passed(row,"preserve"))

    def test_duplicate(self):
        with TemporaryDirectory() as folder,patch.object(w,"verify"):
            p=Path(folder)/"a"
            row = dict(task_id=0,trial=2,messages=[])
            p.write_text(json.dumps(dict(tasks=[{"id":0}],simulations=[row,row])))
            with self.assertRaises(ValueError):
                w.parse_panel(Path(folder),{"name":"a"})


if __name__=="__main__":
    unittest.main()
