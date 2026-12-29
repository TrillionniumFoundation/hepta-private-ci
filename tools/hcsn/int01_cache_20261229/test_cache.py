"""Finite memory, generation barriers, and mutation checks for the paired experiment."""
from pathlib import Path
import copy
import os
import unittest

import verify_cache as v
from limits import namespace
from replay import stream


class Arena(unittest.TestCase):
    def setUp(self):
        self.api=namespace()
        self.cache=self.api['Cache'](30)
        self.cache.begin(1)
        _,self.raw=stream()
        self.key,self.value=self.raw[:320],self.raw[320:512]

    def test_exact_key(self):
        self.cache.record(self.key,self.value)
        for i in range(320):
            bad=bytearray(self.key)
            bad[i]^=1
            self.assertIsNone(self.cache.lookup(bytes(bad)))
        self.assertEqual(self.cache.lookup(self.key),self.value)

    def test_generation(self):
        self.cache.record(self.key,self.value)
        self.cache.begin(2)
        self.assertIsNone(self.cache.lookup(self.key))
        self.assertFalse(any(self.cache.arena))
        for bad in [1,2,3]:
            with self.assertRaises(RuntimeError):
                self.cache.begin(bad)

    def test_capacity(self):
        unique=list(dict.fromkeys(self.raw[i:i+512] for i in range(0,len(self.raw),512)))
        self.assertEqual(len(unique),60)
        for item in unique:
            self.cache.record(item[:320],item[320:])
        self.assertEqual(len(self.cache.arena),15360)
        for j,row in enumerate(unique):
            self.assertEqual(self.cache.lookup(row[:320]),None if j<30 else row[320:])

    def test_no_store_on_miss(self):
        # Count fail-closed attempts without providing any native answers.
        for tag in [b'D',b'R']:
            with self.assertRaisesRegex(RuntimeError,'native status'):
                self.api['lane'](lambda *args:3,self.cache,tag,self.key)
        self.assertIsNone(self.cache.lookup(self.key))

    def test_force_direct(self):
        self.cache.record(self.key,self.value)
        self.assertEqual(self.api['lane'](None,self.cache,b'R',self.key),(self.value,True))
        with self.assertRaisesRegex(RuntimeError,'native status'):
            self.api['lane'](lambda *args:3,self.cache,b'D',self.key)

    def test_fault_visibility(self):
        self.cache.record(self.key,self.value)
        self.cache.arena[335]^=1
        damaged=self.cache.lookup(self.key)
        self.assertEqual(damaged[16:],self.value[16:])
        self.assertNotEqual(damaged[:16],self.value[:16])


class Actual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo=Path(os.environ.get('HCSN_ROOT','.'))
        obs,_,_=v.actual(cls.repo,v.read(v.OUT/'TREE.json'))
        cls.pair=obs['native']['paired']

    def test_end_to_end(self):
        self.assertEqual(v.verify(self.repo),v.read(v.OUT/'CHECK.json'))

    def test_control_cannot_have_hits(self):
        bad=copy.deepcopy(self.pair)
        bad['control']['service']['hits']=1
        with self.assertRaisesRegex(ValueError,'logical workload'):
            v.endpoints(bad)

    def test_cannot_skip_native_decision(self):
        bad=copy.deepcopy(self.pair)
        bad['active']['service'].update(scalar_calls=472,hits=781)
        with self.assertRaisesRegex(ValueError,'logical workload'):
            v.endpoints(bad)

    def test_reported_arena(self):
        for field,wrong in [('arena_bytes',15359),('capacity',31),('max_entries',29),('epochs',[])]:
            bad=copy.deepcopy(self.pair)
            bad['active']['service'][field]=wrong
            with self.subTest(field=field),self.assertRaisesRegex(ValueError,'logical workload'):
                v.endpoints(bad)

    def test_order_counter(self):
        bad=copy.deepcopy(self.pair)
        bad['active']['served_first']=421
        with self.assertRaisesRegex(ValueError,'memory and order'):
            v.endpoints(bad)

    def test_round_trip_lower_bound(self):
        bad=copy.deepcopy(self.pair)
        bad['control']['round_trip_ns'][1]=0
        with self.assertRaisesRegex(ValueError,'phase timing'):
            v.endpoints(bad)


if __name__=='__main__':
    unittest.main()
