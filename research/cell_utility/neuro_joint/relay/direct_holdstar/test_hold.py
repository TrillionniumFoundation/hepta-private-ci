from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase

from ..direct_cache.test_cache import RANDOM,fixture
from ..direct_history.wire import ACK
from ..direct_process.test_process import sample
from ..direct_rotate.schedule import SWITCH
from ..direct_schur.project import INSTALL,TERMS
from ..direct_single.build import compile_c
from ..transport.client import pair
from ..transport.frames import transmit
from .protocol import (ABS,DELTA,DOWN,HELD,UP,Channel,Prior,current,offer,restore_offer,restore_upload,upload)
from .reference import reference_paths


class Hold(TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as directory:
            cls.kernel,_,_ = compile_c(Path(directory)/"test.so")

    def test_upload(self):
        item = fixture(UP)
        base = Prior(1,RANDOM)
        for mode in ("raw","absolute","held","drop"):
            prev = current(base,mode,2,1)
            k,payload = upload(item.original(),1,2,mode,self.kernel,prev)
            got,flag = restore_upload(item.wrap(k,payload),1,2,mode,self.kernel)
            self.assertEqual(got,item.original())
            self.assertEqual(flag,mode=="held")
        _,payload = upload(item.original(),1,2,"held",self.kernel,base)
        with self.assertRaises(ValueError):
            restore_upload(item.wrap(HELD,payload),1,2,"absolute",self.kernel)
        with self.assertRaises(ValueError):
            restore_upload(item.wrap(HELD,payload[:-1]),1,2,"held",self.kernel)

    def test_direction(self):
        item = fixture(DOWN)
        prior = Prior(1,RANDOM)
        messages = offer(RANDOM,2,"held",self.kernel,prior,[True]*6+[False])
        op,value = messages[0]
        self.assertEqual((op,messages[-1][0]),(DELTA[DOWN],ABS[DOWN]))
        blob = item.wrap(op,value)
        self.assertEqual(restore_offer(blob,1,2,"held",self.kernel,prior,True),RANDOM)
        for base,declared in ((None,True),(Prior(0,RANDOM),True),(prior,False),(Prior(2,RANDOM),True)):
            with self.assertRaises(ValueError):
                restore_offer(blob,1,2,"held",self.kernel,base,declared)
        for damaged in (value[:-1],bytes([0])+value[1:]):
            with self.assertRaises(ValueError):
                restore_offer(item.wrap(op,damaged),1,2,"held",self.kernel,prior,True)

    def test_ack(self):
        a,b = pair()
        with a,b:
            channel = Channel(b,2,7,2,True)
            channel.mark(HELD,2,bytes(128))
            channel.mark(DELTA[DOWN],1,bytes(41))
            channel.mark(TERMS,1,bytes(27))
            channel.mark(INSTALL,1,bytes(23)+SWITCH.pack(4,90,85))
            transmit(a,7,2,ACK,2,1,b"\x01")
            with self.assertRaises(ValueError):
                channel.take()
            a.close()
            with self.assertRaises(EOFError):
                channel.take()
            with self.assertRaises(ValueError):
                channel.export()

    def test_reference(self):
        for first,choices in enumerate(reference_paths(sample())):
            for name,(steps,record) in choices.items():
                self.assertEqual([v.root for v in steps],[(first+i)%8 for i in range(4)])
                for i,v in enumerate(record["ledger"]):
                    flags = 0 if i==0 or name in ("raw","absolute") else 5 if name=="drop" and i%2 else 7
                    self.assertEqual(v[-2],flags)
                    self.assertIn(v[-1],(0,flags))
                    self.assertGreaterEqual(v[5],v[3])
