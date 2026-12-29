"""Arithmetic edge cases and evidence mutation tests; no private series required."""
from copy import deepcopy
import json
import struct
import unittest

from packer import BASE,B,GRID,Q,OUT,exact,split,state_masses,np,LANES
from audit_words import audit


class WordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=json.loads((OUT/'RESULT.json').read_bytes())
        audit(cls.data)

    def test_binary32_unit_boundaries(self):
        self.assertEqual(exact(0),0)
        self.assertEqual(exact(GRID),0x3f800000)
        self.assertEqual(exact(-GRID),0xbf800000)
        self.assertEqual(exact(B),0x3f000000)
        self.assertEqual(exact(1),65<<23)
        for k in range(63):
            for sign in (-1,1):
                value=sign*(1<<k)
                expected=struct.unpack('<I',struct.pack('<f',value/GRID))[0]
                self.assertEqual(exact(value),expected)

    def test_half_even(self):
        for k in range(24,62):
            half=1<<(k-24)
            for n in (1<<23,(1<<23)+1,(1<<24)-1):
                left=n<<(k-23)
                target=left+half
                self.assertEqual(exact(target-1),exact(left))
                self.assertEqual(exact(target+1),exact(left+2*half))
                self.assertEqual(exact(target),exact(left+(n%2)*2*half))
                self.assertEqual(exact(-target),exact(target)|(1<<31))

    def test_bias_split(self):
        for x in (-B,-B+1,-1,0,1,B-1,B):
            a,b=split(x)
            self.assertEqual(a+b*BASE-(1<<64),x)

    def test_mass_floor_and_sign(self):
        a=np.zeros((3,LANES,8))
        a[1,:,1]=-.25
        a[2,:,2]=2.**-60
        weights,signs=state_masses(a)
        self.assertEqual(weights[2,0,2],1)
        np.testing.assert_array_equal(weights.sum(axis=-1),Q)
        np.testing.assert_array_equal(signs[0],0)
        self.assertEqual(signs[1,0,1],-1)
        a[1,:,3]=.1
        with self.assertRaisesRegex(ValueError,'cap'):state_masses(a)

    def test_hash_mutation(self):
        x=deepcopy(self.data)
        x['sizes']['0.5B']['hashes']['states']='0'*64
        with self.assertRaisesRegex(ValueError,'historical'):audit(x)

    def test_count_mutation(self):
        x=deepcopy(self.data)
        x['sizes']['0.1B']['packed_words']+=1
        with self.assertRaisesRegex(ValueError,'counts'):audit(x)

    def test_scope_mutation(self):
        x=deepcopy(self.data)
        x['production']=True
        with self.assertRaisesRegex(ValueError,'scope'):audit(x)

    def test_seed_integrity(self):
        from extract import validate
        evidence=json.loads((OUT/'EXPORT.json').read_bytes())
        seed=json.loads((OUT/'NEUTRAL.json').read_bytes())
        proof=json.loads((OUT/'SEED_CHECK.json').read_bytes())
        self.assertEqual(validate(seed,evidence),proof)
        original=seed['sizes']['0.5B']['payload_b64']
        seed['sizes']['0.5B']['payload_b64']=('A' if original[0]!='A' else 'B')+original[1:]
        with self.assertRaisesRegex(ValueError,'witness'):validate(seed,evidence)

    def test_export_link(self):
        rows=json.loads((OUT/'EXPORT.json').read_bytes())
        for key,v in rows.items():
            r=self.data['sizes'][key]
            self.assertEqual(v['hash_all'],r['hashes']['packed'])
            self.assertEqual(v['bytes'],4*(r['width']+1))
            self.assertEqual((v['origin'],v['lead'],v['feature'],v['arm']),(64,6,'cnt','physical'))


if __name__=='__main__':
    unittest.main()
