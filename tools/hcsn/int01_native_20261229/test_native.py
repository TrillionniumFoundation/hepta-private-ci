"""Mutation tests on host evidence and independent checks for the native transport."""
from pathlib import Path
import base64
import ctypes as ct
import copy
import io
import os
import tempfile
import unittest
import zlib

import verify_native as v
import service


def pack(b):
    return base64.b64encode(zlib.compress(b)).decode()


class Worker(unittest.TestCase):
    def test_status_required(self):
        src=bytes(16)+bytes(8)+(1).to_bytes(8,'big')*2
        with self.assertRaisesRegex(RuntimeError,'native status'):
            service.step(lambda *args: 1,src)

    def test_reject_modification(self):
        src=bytes(16)+bytes(8)+(1).to_bytes(8,'big')*2
        def modify(x,m,y,n):
            # Modify only the valid input buffer. The wrapper checks its immutability.
            ct.c_ubyte.from_address(x).value=3
            return 0
        with self.assertRaisesRegex(RuntimeError,'guard'):
            service.step(modify,src)

    def test_gated_before_native(self):
        called=[]
        for s in (bytes(40),bytes(39),bytes(41)):
            with self.assertRaises(RuntimeError):
                service.step(lambda *a:called.append(1),s)
        self.assertEqual(called,[])

    def test_wrong_artifact(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'identity'
            path.write_bytes(b'other')
            dst=io.BytesIO()
            with self.assertRaisesRegex(RuntimeError,'identity'):
                service.run(path,io.BytesIO(),dst)
            self.assertEqual(dst.getvalue(),b'')

    def test_integer_sign(self):
        self.assertTrue(v.quotient(-9,4,-2))
        self.assertFalse(v.quotient(-9,4,-3))
        self.assertTrue(v.quotient(-1,4,0))
        self.assertFalse(v.quotient(0,4,1))


class Observations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo=Path(os.environ.get('HCSN_ROOT','.'))
        cls.obs,cls.plan,_=v.observed(cls.repo,'SMALL')
        cls.schedule=cls.obs['native']
        cls.ref=v.reference('SMALL',cls.plan,cls.obs)
        cls.seq=v.unwrap(cls.schedule['schedule'],125000)
        rows,updates=v.decode(cls.obs,cls.ref,16)
        cls.abi=list(v.abi_rows('0.1B',updates,steps=16))

    def test_rebuild(self):
        self.assertEqual(v.verify(self.repo),v.read(v.OUT/'CHECK.json'))

    def test_chronology(self):
        bad=bytearray(self.seq)
        bad[0]&=127
        with self.assertRaisesRegex(ValueError,'before decision'):
            v.audit_schedule({**self.schedule,'schedule':pack(bad)},self.abi)
        bad[0]=129
        with self.assertRaisesRegex(ValueError,'decision order'):
            v.audit_schedule({**self.schedule,'schedule':pack(bad)},self.abi)

    def test_duplicate_decision(self):
        bad=bytearray(self.seq)
        pos=next(i for i,x in enumerate(bad) if x<128)
        bad[pos]|=128
        with self.assertRaisesRegex(ValueError,'decision order'):
            v.audit_schedule({**self.schedule,'schedule':pack(bad)},self.abi)

    def test_disconnected_transcript(self):
        for k in ('artifact','export','ordered_decisions','service','library_source','transcript','calls'):
            with self.subTest(k=k),self.assertRaises(ValueError):
                v.audit_schedule({**self.schedule,k:'0'*64},self.abi)

    def test_not_just_final_projection(self):
        bad=copy.deepcopy(self.abi)
        raw=bytearray.fromhex(bad[0]['output_hex'])
        raw[15]^=1
        bad[0]['output_hex']=raw.hex()
        with self.assertRaisesRegex(ValueError,'ordered decisions'):
            v.audit_schedule(self.schedule,bad)

    def test_reject_native_state_mutation(self):
        raw=v.unwrap(self.obs['trace_b64z'],64*312)
        for offset in (24,88+15,216+7,280):
            bad=bytearray(raw)
            bad[312*4+offset]^=1
            with self.subTest(byte=offset),self.assertRaises(ValueError):
                v.decode({**self.obs,'trace_b64z':pack(bad)},self.ref,16)

    def test_wrong_forward(self):
        with self.assertRaisesRegex(ValueError,'independent physical'):
            v.reference('SMALL',self.plan,{**self.obs,'event_root':'0'*64})

    def test_compact_transport(self):
        for payload in (zlib.compress(self.seq)+b'other',zlib.compress(self.seq)[:-2]):
            with self.assertRaises(ValueError):
                v.unwrap(base64.b64encode(payload).decode(),125000)


if __name__=='__main__':
    unittest.main()
