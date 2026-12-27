import copy
import os
from pathlib import Path
import unittest
from tempfile import TemporaryDirectory
import json
import numpy as np
import menu as m


class MenuChecks(unittest.TestCase):
    def test_backprop(self):
        gen = np.random.default_rng(16)
        x,t = gen.normal(size=(4,2)),np.eye(3)[[1,2,0,2]]
        params = [gen.normal(size=s) for s in ((2,3),3,(3,3),3)]
        _,g = m.lossgrad(params,x,t)
        for p,d in zip(params,g,strict=True):
            for at in np.ndindex(p.shape):
                w = p[at]
                p[at] = w+1e-5
                up = m.lossgrad(params,x,t)[0]
                p[at] = w-1e-5
                down = m.lossgrad(params,x,t)[0]
                p[at] = w
                self.assertAlmostEqual((up-down)/2e-5,d[at],places=6)

    def test_direct(self):
        u = np.eye(3)[[0,1,2,1]]
        y = np.array([0,1,0,1])
        w = m.coefficients(u,y,2,np.array([True,True,False,True]))
        np.testing.assert_allclose(w,[[0.2,0],[0,1/3],[0,0]])
        np.testing.assert_array_equal(m.compose(np.eye(2),np.array([[0.,0.,998.],[900.,1.,2.]]),
                                                 np.array([0,0,1])),[0,2])

    def test_summary(self):
        d = json.loads((m.HOME/"menu.json").read_bytes())
        self.assertEqual(d["counts"]["union"],[108,55,16,24])
        rows = d["scores"]["new"]["rows"]
        self.assertEqual(rows["union_whole"]["changed"],[61,24])
        self.assertEqual(rows["union_whole"]["by_id"],[30,13,189])
        self.assertEqual(rows["union"]["correct"],248)
        self.assertEqual(rows["union"]["domain"],534)
        self.assertTrue(d["eligible"] and d["takeover"] and not d["production"])
        for v in rows.values():
            self.assertEqual(sum(v["each"]),v["correct"])
            self.assertEqual(sum(v["by_id"]),232)
            self.assertEqual(248-v["correct"],v["changed"][0]-v["changed"][1])

    @unittest.skipUnless(os.getenv("MENU183"),"upstream derived arrays")
    def test_input(self):
        src = Path(os.environ["MENU183"])
        data = m.documents(src)
        copy1 = copy.deepcopy(data)
        copy1["massive_m_action_00"][0] += 1
        self.assertRaises(ValueError,m.unpack,copy1,"m","action")
        copy1["massive_panel"]["ids"]["test"][0] = copy1["massive_panel"]["ids"]["train"][0]
        self.assertRaises(ValueError,m.layout,copy1["massive_panel"])
        ids,lang,y = m.layout(data["massive_panel"])
        owners = np.array(data["massive_panel"]["owners"])
        menu = [np.flatnonzero(owners==j) for j in range(18)]
        x,r = m.teacher(data,"m",menu)
        _,q = m.teacher(data,"s",menu)
        original = {"m":r[1],"s":q[1]}
        result = m.predict(x,original,owners,y[:m.N],lang,ids)
        for v in original.values():
            v[m.N:] = (v[m.N:]+17)%60
        test = m.predict(x,original,owners,y[:m.N],lang,ids)
        for k in result[0]:
            if k not in original:
                np.testing.assert_array_equal(result[0][k],test[0][k])

    @unittest.skipUnless(os.getenv("MENU183"),"upstream derived arrays")
    def test_repeat(self):
        src = Path(os.environ["MENU183"])
        with TemporaryDirectory() as tmp:
            out = Path(tmp)/"actions"
            record = m.report(src,out)
            self.assertEqual(m.sha256(out.read_bytes()).hexdigest(),record["receipt"])
            self.assertEqual(m.encode(record)+b"\n",(m.HOME/"menu.json").read_bytes())
            self.assertRaises(FileExistsError,m.report,src,out)
