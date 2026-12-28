import tempfile
from pathlib import Path
import unittest

import numpy as np

from clinc_panel import normalized,order,select
from clinc_encode import reduce,save
from massive_data import unpack


class Selection(unittest.TestCase):
    def test_training_and_menu_offset_disjoint(self):
        labels=list(range(150))*100
        a,b=select(labels)
        self.assertEqual((len(set(a)),len(set(b)),len(set(a)&set(b))),(1800,48,0))
        self.assertEqual(a,sorted(a,key=order))
        self.assertTrue(all(sum(labels[i]==k for i in a)==12 for k in range(150)))
        used=set(a)
        self.assertEqual(b,sorted(set(range(15000))-used,key=order)[:48])
        labels[0]=1
        with self.assertRaisesRegex(ValueError,"strata"):
            select(labels)

    def test_projection_does_not_use_later_rows(self):
        samples=np.random.default_rng(630).normal(size=(110,75))
        first,u=reduce(samples,80)
        samples[-12:]*=-1
        second,v=reduce(samples,80)
        self.assertEqual(u,v)
        np.testing.assert_array_equal(first[:-12],second[:-12])
        self.assertFalse(np.array_equal(first[-12:],second[-12:]))
        with self.assertRaisesRegex(ValueError,"norm"):
            reduce(np.zeros_like(samples),80)

    def test_coordinate_packet_and_metadata(self):
        z=np.random.default_rng(19).integers(-124,125,(2000,63),dtype=np.int8)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            info=save(root,"x",z)
            np.testing.assert_array_equal(z,unpack(root,"x",info,z.shape,"i1",True))
            (root/"x_00.json").unlink()
            with self.assertRaises(FileNotFoundError):
                unpack(root,"x",info,z.shape,"i1",True)
        self.assertEqual(normalized("   A \n ６ "),"a 6")


if __name__=="__main__":
    unittest.main()
