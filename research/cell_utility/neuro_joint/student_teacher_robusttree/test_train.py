from unittest import TestCase

from . import train as t


class TestTraining(TestCase):
    def test_charge(self):
        slots=[1,2,3,4]*2
        batch=[(k,128) for k in slots]
        controls,report=t.select(batch,slots)
        self.assertTrue(all(report["predicted"][tag]=="0" for tag in report["predicted"]))

    def test_changes(self):
        class Sample:
            def evaluate(self,meta,raw):
                self_test.assertEqual(meta[2],0)
                return [0]*t.w.SIZE,t.w.bit(1)
        self_test=self
        data=t.changes({1:Sample()},[1]*72,(0,))
        self.assertEqual(len(data),216)
        self.assertEqual(data,[data[0]]*216)
