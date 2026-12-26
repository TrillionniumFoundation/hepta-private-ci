from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from interval_frame import BOUNDS,FRAME
from interval_frame import native,pack,recode,restore,unpack
from prefix import HERE
from quadratic import moments


class Intervals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        lib = Path(cls.tmp.name)/"test.so"
        subprocess.run(["g++","-O2","-std=c++17","-shared","-fPIC",
                        str(HERE/"interval_restore.cc"),"-o",str(lib)],check=True)
        cls.api = native(lib)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_all_threshold_patterns(self):
        x = np.ones((7*4*5*4,65),np.uint8)
        levels = np.indices((7,4,5,4)).reshape(4,-1)
        for (i,j),n in zip(BOUNDS,levels,strict=True):
            x[:,i:j] = n[:,None]>np.arange(j-i)
        x[:,16:63] = 0
        x[::2,16] = 1
        y = (levels[1]>1).astype(np.uint8)
        z,flags = recode(x,"polarity")
        self.assertEqual(flags,1<<63)
        local = moments(self.api,z,y)
        restored = restore(self.api,local,flags,True)
        self.assertTrue(np.array_equal(restored,moments(self.api,x,y)))
        x[0,1] = 1
        with self.assertRaises(ValueError):
            recode(x,"interval")

    def test_header(self):
        x = np.zeros((5,65),np.uint8)
        x[:,-1] = 1
        h = moments(self.api,x,np.array([1,0,1,0,0],np.uint8))
        raw,_ = pack(h,"polarity",4,0)
        self.assertTrue(np.array_equal(unpack(raw,"polarity",4)[0],h))
        for i in [0,5,37,69,FRAME.size-1]:
            broken = raw[:i]+bytes([raw[i]^1])+raw[i+1:]
            with self.assertRaises(ValueError):
                unpack(broken,"polarity",4)
        for v in [raw+b"a",raw[:-1]]:
            with self.assertRaises(ValueError):
                unpack(v,"polarity",4)
        with self.assertRaises(ValueError):
            unpack(raw,"polarity",3)
        h[1] = 99
        with self.assertRaises(ValueError):
            restore(self.api,h)
