from pathlib import Path
import os
import json
from tempfile import TemporaryDirectory
import unittest
import limit_word_run as w
import test_limit_native as original


@unittest.skipUnless(os.getenv("CC_HIA") and os.getenv("HIA"),"HIA toolchain")
class FixedWidth(original.NativeLimit):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.d = Path(cls.tmp.name)
        cls.args = Path(os.environ["HIA"]),Path(os.environ["CC_HIA"])
        cls.pair,cls.meta = w.fast(*cls.args,cls.d)
        cls.ask,cls.post = cls.pair

    def test_real(self):
        log = json.loads((w.HERE/"limit_word.json").read_bytes())
        self.assertEqual(log["compiled"],self.meta)
        if os.getenv("MATRIX"):
            pair,_ = w.build(*self.args,self.d)
            lib,_ = w.compile_session(self.d)
            _,traces = w.gather(pair,os.environ["MATRIX"])
            self.assertEqual(w.compare(lib,pair,self.pair,traces),log["checks"])
