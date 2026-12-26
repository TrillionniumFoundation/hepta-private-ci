from unittest import TestCase
from subprocess import run

from . import tree as b

np=b.np


class Tree(TestCase):
    def test_messages(self):
        bits = np.random.default_rng(77).integers(0,2,size=(60,b.P),dtype=np.uint8)
        bits[:b.P] = np.eye(b.P,dtype=np.uint8)
        bits[-2] = 0
        bits[-1] = 1
        with b.compiled() as (exe,info):
            output,cost = b.exchange(exe,bits)
            self.assertTrue((output[-1]==47).all())
            self.assertTrue((output[-2]==0).all())
            self.assertTrue((output[:b.P]+bits[:b.P]==1).all())
            self.assertNotEqual(run([exe,"1"],input=bytes(47),capture_output=True).returncode,0)
            self.assertNotEqual(run([exe,"1"],input=bytes(47)+bytes([2]),capture_output=True).returncode,0)

    def test_billing(self):
        stats = b.traffic(1)
        self.assertEqual(stats["wire_bytes"],94)
        self.assertEqual(stats["host_bytes"],96)
        self.assertEqual(stats["depth"],5)
