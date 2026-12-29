"""Mutation checks for detector identity, the cold read, and the independent byte reconstruction."""
import copy
import os
from pathlib import Path
import unittest
import verify_fault as v


class Transport(unittest.TestCase):
    def test_only_x_changes(self):
        for g in range(2):
            warm,bad,data=v.packets(g)
            delta=[i for i,(x,y) in enumerate(zip(warm,bad)) if x!=y]
            self.assertEqual(delta,[335])
            self.assertEqual(warm[335]^bad[335],1)
            self.assertEqual(warm[336:344],bad[336:344])
            self.assertEqual(data,v.read(v.OUT/'WIRE.json')['generations'][g])

    def test_projection_hides_both_signs(self):
        values=[]
        for g in range(2):
            data=v.packets(g)[2]
            x,y=int(data['old']),int(data['injected'])
            values.append(x)
            self.assertEqual(abs(x-y),1)
            self.assertEqual(abs(x)>>37,abs(y)>>37)
            self.assertEqual(abs(y)>>37,abs(data['projection']))
        self.assertTrue(values[0]<0<values[1])


class Actual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo=Path(os.environ.get('HCSN_ROOT','.'))
        cls.obs,plan,_=v.actual(cls.repo,v.read(v.OUT/'TREE.json'))
        ref=v.native.reference('SMALL',plan,cls.obs)
        cls.rows,_=v.native.decode(cls.obs,ref,16)
        cls.cases=v.decode(cls.obs)

    def test_readback(self):
        self.assertEqual(v.verify(self.repo),v.read(v.OUT/'CHECK.json'))

    def check_reject(self,bad,why):
        with self.assertRaisesRegex(ValueError,why):
            v.inspect_panels(self.obs,self.rows,bad)

    def test_external_checker_only(self):
        cases=copy.deepcopy(self.cases)
        cases[1]['runs'][1]['trial']['detectors']=[0,0,0,0]
        self.check_reject(cases,'first rejecting')

    def test_shadow_still_on(self):
        cases=copy.deepcopy(self.cases)
        cases[0]['runs'][1]['trial']['detectors']=[1,0,8,0]
        self.check_reject(cases,'first rejecting')

    def test_claimed_change_not_observed(self):
        cases=copy.deepcopy(self.cases)
        pair=cases[0]['runs'][1]['trial']['digest_pair']
        pair[1]=pair[0]
        self.check_reject(cases,'failing commit digest')

    def test_wrong_operation(self):
        cases=copy.deepcopy(self.cases)
        cases[1]['request_sequence']=224
        self.check_reject(cases,'query identity')

    def test_wrong_bit(self):
        cases=copy.deepcopy(self.cases)
        cases[0]['runs'][1]['trial']['receipt']=cases[1]['runs'][1]['trial']['receipt']
        self.check_reject(cases,'rejected same bit')

    def test_wrong_generation(self):
        cases=copy.deepcopy(self.cases)
        cases[0]['runs'][2]['latest']=cases[1]['runs'][2]['latest']
        self.check_reject(cases,'all current scopes')

    def test_witness_changed(self):
        cases=copy.deepcopy(self.cases)
        cases[0]['runs'][2]['disk']='b'*64
        self.check_reject(cases,'disk and warmup')

    def test_wrong_recovery(self):
        cases=copy.deepcopy(self.cases)
        cases[1]['runs'][2]['first']=cases[1]['runs'][2]['latest'][1]
        self.check_reject(cases,'cold recovery')


if __name__=='__main__':
    unittest.main()
