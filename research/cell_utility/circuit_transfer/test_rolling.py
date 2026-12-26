import json
import os
from pathlib import Path
import unittest

import numpy as np
import rolling_run as z
from rolling_run import r,Q,D,METHODS,f

HERE = Path(__file__).resolve().parent


class Rolling(unittest.TestCase):
    def test_shifts_and_missing_labels(self):
        names = ["new_"+str(i) for i in range(100)]
        old_name,override = next((a,b) for a in names for b in names if b<a and
                                 f.e.bin_name(a)==f.e.bin_name(b))
        old,new = f.repair([old_name]),f.repair([old_name,override])
        take = r.remap(old,new)
        self.assertEqual(len(set(take)),D)
        for offset in (65,129):
            self.assertEqual(take[offset+new[old_name]],offset+old[old_name])
        w = np.zeros((D,1),np.int64)
        w[65+old[old_name],0] = 81
        nxt = r.expand((old_name,),(override,old_name),w,take)
        self.assertFalse(nxt[:,0].any())
        self.assertEqual(nxt[65+new[old_name],1],81)
        self.assertFalse(np.array_equal(w[:,0],nxt[:,1]))
        with self.assertRaises(ValueError):
            r.remap(new,old)
        with self.assertRaises(ValueError):
            r.expand((old_name,),(override,),w,take)

    def test_recursive_identity(self):
        rng = np.random.default_rng(104)
        x = rng.integers(0,2,(60,16)).astype(float)
        y = np.eye(5)[rng.integers(0,5,60)]
        w = np.zeros((16,5))
        p = np.eye(16)/4
        start = 0
        for stop in (1,2,7,13,60):
            p,w = r.recursive(p,w,x[start:stop],y[start:stop])
            a = x[:stop].T@x[:stop]+4*np.eye(16)
            h = x[:stop].T@y[:stop]
            np.testing.assert_allclose(w,np.linalg.solve(a,h),atol=1e-12)
            np.testing.assert_allclose(p@a,np.eye(16),atol=1e-12)
            start = stop

    def test_certificate(self):
        a = 4*np.eye(3,dtype=np.int64)
        h = np.zeros((3,2),np.int64)
        q = h.copy()
        q[0,0] = -Q//256
        self.assertEqual(r.certified(a,h,q),(True,(Q//64)**2))
        q[2,1] = 1
        self.assertFalse(r.certified(a,h,q)[0])
        q[0,0] = -8*Q-1
        self.assertFalse(r.certified(a,h,q)[0])
        with self.assertRaises(ValueError):
            r.certified(a,h,q.astype(float))

    def test_sequence(self):
        cell = r.Online("direct")
        with self.assertRaises(ValueError):
            cell.update(1,[])
        self.assertEqual(cell.clock,0)

    def test_repeat_state(self):
        raw = json.loads((HERE/"rolling_time.json").read_bytes())
        self.assertEqual(raw["threads"],[1,1])
        self.assertEqual(len(raw["streams"]),6)
        for item in raw["streams"]:
            direct = item["methods"]["direct"]
            self.assertLess(item["grad_max"],1e-8)
            self.assertEqual(direct["results"],item["methods"]["recursive"]["results"])
            for entry in item["methods"].values():
                self.assertEqual(entry["results"]["episodes"],128)
                self.assertLessEqual(entry["results"]["residual"],(Q//64)**2)
                self.assertEqual(len(entry["ns"]),4)
                for clock in entry["ns"]:
                    self.assertEqual(clock["cpu"],clock["build"]+clock["solve"]+clock["predict"])

    @unittest.skipUnless(os.getenv("TELE") and os.getenv("MODES72"),"requires public archives")
    def test_once(self):
        reference = json.loads((HERE/"rolling_time.json").read_bytes())["streams"]
        for expected,(topic,target,stream) in zip(reference,z.streams(Path(os.environ["TELE"]),
                                                          Path(os.environ["MODES72"])),strict=True):
            truth,_ = z.reference(topic,target,stream)
            for method in METHODS:
                report = z.profile(method,stream,truth)
                self.assertEqual({k:v for k,v in report.items() if k not in z.CLOCKS},
                                 expected["methods"][method]["results"])
            # A cold restoration is allowed to use externally retained public demonstration files.
            restored = r.Online("recursive")
            for i,rows in enumerate(stream[:32]):
                restored.update(i,rows)
            np.testing.assert_array_equal(restored.q,truth[31][-1])
            self.assertEqual(restored.suggest(stream[32]),truth[32][0])


if __name__=="__main__":
    unittest.main()
