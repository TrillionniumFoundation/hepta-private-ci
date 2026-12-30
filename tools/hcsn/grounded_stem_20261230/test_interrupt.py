"""Offline synthetic checks, no mobile sample needed."""
import itertools
import unittest
import numpy as np

from . import interrupt_field as f, interrupt_policy as policy


def fake(text, label, offset=0):
    node=dict(class_name="Button",text=label,description="",hint="",bounds=[100+offset,200,200+offset,300],
              enabled=True,clickable=True,long_clickable=False,editable=False,children=[])
    return dict(instruction=text,nodes=[node],width=600,height=1200)


class TestInterrupt(unittest.TestCase):
    def test_known_extremes(self):
        model=f.model()
        for v in itertools.product((0,1), repeat=len(f.CAP)):
            row=tuple(a*b for a,b in zip(f.CAP,v,strict=True))
            self.assertEqual(f.score(model,row),np.dot(row,f.LAW))

    def test_projection(self):
        old=f.ax.open_model(f.SCALE)
        new=f.model()
        pts,retained=f.panel()
        x=np.stack([f.event(row) for row in pts]).astype(float)
        y=np.stack([f.a.event("android",row) for row in retained]).astype(float)
        self.assertTrue(np.array_equal(f.read(new,x)[0],np.asarray(pts)@f.LAW))
        self.assertTrue(np.array_equal(f.read(old,y)[0],f.read(new,y)[0]))
        self.assertFalse(f.read(old,x)[0].any())

    def test_shape(self):
        for bad in [(), (1,)*10, (1.,)*9, (True,)*9, (-1,)*9, (2,)*9, (101,)+(0,)*8]:
            with self.assertRaises(ValueError):
                f.event(bad)

    def test_reset(self):
        bank=policy.Stream()
        d=fake("Tap book","Book")
        a=bank.predict(d)
        self.assertEqual(a[0]["action_type"],"click")
        self.assertEqual(a[0],a[1])
        self.assertIsNone(bank.predict(fake("Tap tree","Book"))[0])
        self.assertEqual(bank.predict(fake("Tap tree","Book"))[0],policy.WAIT)
        bank.reset()
        self.assertIsNone(bank.predict(fake("Tap tree","Book"))[0])
        self.assertEqual(bank.predict(d),a)

    def test_repeatable(self):
        bank=policy.Stream()
        for i in range(17):
            out=bank.predict(fake("Scroll up","Book",i))
            self.assertEqual(out[0],dict(action_type="scroll",direction="down"))
            self.assertEqual(out[0],out[1])
            self.assertEqual(out[2],dict(action_type="scroll",direction="up"))
        self.assertEqual(bank.predict(fake("Scroll up to the top","Book"))[0]["direction"],"up")

    def test_before_after(self):
        bank=policy.Stream()
        self.assertEqual(bank.predict(fake("Open Paper app","Book"))[0]["action_type"],"open_app")
        out=bank.predict(fake("Open Paper app","Paper"))
        self.assertEqual(out[0],policy.WAIT)
        self.assertEqual(out[0],out[1])
        self.assertGreater(bank.theta.native_calls,0)
        self.assertEqual(bank.predict(fake("Tap Paper","Paper"))[0]["action_type"],"click")


if __name__=="__main__":
    unittest.main()
