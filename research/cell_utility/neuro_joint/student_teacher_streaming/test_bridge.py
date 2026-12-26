from types import SimpleNamespace
from unittest import TestCase
from . import bridge as s
from ..student_teacher_survey.test_device import mock


class Live(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context=s.compiled()
        dll,_=cls.context.__enter__()
        cls.model=SimpleNamespace(packet=mock(),k=535,dll=dll,
                                  controls={i:s.old.prior.policy(i) for i in (0,75,90)})

    @classmethod
    def tearDownClass(cls):
        cls.context.__exit__(None,None,None)

    def test_bad_order(self):
        with s.allocate(self.model,0,1) as context:
            data=s.np.zeros(1,dtype=s.np.uint8)
            call=self.model.dll.ask_session
            self.assertEqual(call(context,0,1,data),1)
            self.assertEqual(call(context,0,1,data),0)
            self.assertEqual(call(context,1,1,data),0)

    def test_missing(self):
        calls=[]
        def missing(ids):
            calls.extend(ids.tolist())
            x=s.np.zeros((len(ids),48),dtype=s.np.uint16)
            y=s.np.zeros((len(ids),48),dtype=s.np.uint8)
            return x,y
        sent,arrive,use=s.stream(self.model,75,2,missing)
        self.assertFalse(arrive.any() or use.any())
        self.assertEqual(calls,[0,64])
        self.assertEqual(int(sent.sum()),2)

    def test_zero(self):
        def read(ids):
            r=s.np.zeros((len(ids),48),dtype=s.np.uint16)
            return r,s.np.full_like(r,3,dtype=s.np.uint8)
        for tag in (0,75,90):
            for w in (None,0,5):
                x=s.stream(self.model,tag,3,read,withdraw=w)
                y=s.old.stream(self.model,tag,3,read,withdraw=w)
                self.assertTrue(all(s.np.array_equal(u,v) for u,v in zip(x,y,strict=True)))
