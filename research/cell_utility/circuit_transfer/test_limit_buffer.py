from pathlib import Path
import os
from tempfile import TemporaryDirectory
import json
import unittest
import limit_buffer as b


@unittest.skipUnless(os.getenv("CC_HIA") and os.getenv("HIA"),"HIA toolchain")
class Buffer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.d = Path(cls.tmp.name)
        cls.pair,_ = b.build(Path(os.environ["HIA"]),Path(os.environ["CC_HIA"]),cls.d)
        cls.lib,cls.meta = b.compile_session(cls.d)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_contract(self):
        x = b.Buffered(self.lib,self.pair,[[1,[92]*10]]*50,500)
        self.assertEqual(x.request(0,1),1)
        before = x.state()
        self.assertRaises(ValueError,x.request,0,1)
        for t in ((0,1,0,1),(2,1,0,1),(1,2,1,4),(1,1,2,1),(1,1,1,33)):
            self.assertNotEqual(self.lib.feedback(x.storage,*t),0)
            self.assertEqual(x.state(),before)
        x.reply(1,1,1,20)
        done = x.state()
        self.assertEqual(done[3],12016+4*180-8)
        self.assertRaises(ValueError,x.reply,1,1,1,20)
        self.assertEqual(x.state(),done)
        self.assertEqual(x.request(0,1),2)
        self.assertRaises(ValueError,x.reply,1,2,1,20)
        x.reply(2,2,0,32)
        self.assertEqual(x.state()[24:],[32]+[0]*24)

    @unittest.skipUnless(os.getenv("MATRIX"),"public outcomes")
    def test_all(self):
        log = json.loads((b.HERE/"limit_buffer.json").read_bytes())
        self.assertEqual(log["bridge"],self.meta)
        _,traces = b.gather(self.pair,os.environ["MATRIX"])
        self.assertEqual(b.compare(self.lib,self.pair,traces),log["checks"])
