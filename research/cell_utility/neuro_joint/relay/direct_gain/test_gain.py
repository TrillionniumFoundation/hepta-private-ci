from fractions import Fraction as F
from unittest import TestCase

import numpy as np

from ..direct_outcome.fit import DIM,exact
from .model import aligned,decisions,forecasts,signed
from .score import classify,first_text,resample,stratified


class GainTests(TestCase):
    def test_signed_normal_equations(self):
        rng = np.random.default_rng(71)
        for n in (1,32,64):
            x = rng.integers(0,2,(n,DIM))
            y,z = rng.integers(0,2,(2,n))
            a,b = exact(x,y),exact(x,z)
            v,d = signed(x,y,z,a,b)
            self.assertEqual([F(q,d) for q in v],
                             [F(p,b[1])-F(q,a[1]) for p,q in zip(b[0],a[0],strict=True)])

    def test_failure_does_not_imply_advantage(self):
        def model(low,gain):
            return [[gain]+[0]*(DIM-1)+[low],10]
        origin = model(4,2)
        other = model(3,6)
        direct = model(-1,4)
        models = {key:dict(y=origin,z=other,difference=direct,constant=[1,10]) for key in ("mix","mix16")}
        samples = [dict(bits=bytes([i%2,0,0])) for i in range(4)]
        v = forecasts(samples,models)
        chosen = decisions(v,models,10)
        self.assertEqual(chosen["mix"].tolist(),[[0,1,0,1]])
        self.assertEqual(chosen["mix_risk"].tolist(),[[1,0,1,0]])
        self.assertEqual(chosen["constant"].sum(),0)

    def test_clip_and_missing(self):
        s = [(F(3,10),F(1,10),F(0)),None]*2
        v = decisions({"mix":s,"mix16":s},{"mix":{"constant":[5,10]}},10)
        self.assertEqual(v["mix"].sum(),2)
        self.assertEqual(v["mix_clipped"].sum(),0)
        self.assertEqual(v["always"].sum(),2)

    def test_prompt_groups(self):
        def ep(text):
            return dict(messages=[dict(role="user",content=text),object()])
        a,b = bytes(3),bytes([1,0,0])
        one = first_text(ep("abc"),a,approved=True)
        two = first_text(ep("xyz"),a,approved=True)
        three = first_text(ep("cancel"),b,approved=True)
        self.assertEqual([classify(one,t,a,x) for t,x in ((one,a),(two,a),(three,b),(None,None))],[0,1,2,3])
        with self.assertRaises(ValueError):
            first_text(None,None)
        with self.assertRaises(ValueError):
            aligned([dict(task=0,trial=1)],[dict(task=0,trial=2)])

    def test_cost_and_tasks(self):
        y = np.zeros((2,4),int)
        z = np.ones_like(y)
        marks = np.array([[0,1,1,1],[0,2,2,2]])
        g = np.array([[1,0,1,1],[0,1,1,1]])
        split = stratified(marks,g,y,z,10)
        self.assertEqual(split["identical"]["conditional"],.45)
        self.assertAlmostEqual(sum(v["contribution"] for v in split.values()),.675)
        rows = resample(dict(mix=90*g,local=y,mix16_risk=y,constant=y))
        self.assertEqual(rows["local"]["delta"],.675)

    def test_synthetic_panel(self):
        from unittest.mock import patch
        from ..direct_outcome.run import fit as old_fit
        from ..direct_outcome.score import panel as old_panel
        from .model import fit
        from .score import panel
        def source(i):
            return [dict(task=k//4,trial=k%4,bits=bytes([k%2,i,0]),success=(k+i)%2,turns=8,before=1)
                    for k in range(64)]
        a,b = (source(0),source(2)),(source(1),source(3))
        trained,known,_ = old_fit(a)
        new,_ = fit(a,b,trained)
        old = old_panel(a[0],b[0],trained,known)
        with patch(panel.__module__+".audit",return_value=np.full((2,16,4),2,int)):
            result = panel(None,"synthetic","a","b",a[0],b[0],new["models"],old)
        self.assertEqual(result["prompts"]["same"]["different_bits"]["trials"],64)
        self.assertEqual(result["outcomes"][10]["same"]["mix"]["count"],32)
