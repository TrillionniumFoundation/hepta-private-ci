from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from .build import build
from .kernel import verify,audit,expected


class Replay(TestCase):
    def test_fixed_program(self):
        with TemporaryDirectory() as folder:
            _,calls,_,_ = build(Path(folder))
            self.assertEqual(verify(calls),dict(valid=682,shape=3,invalid=11))
            data = [1,2,1]+[0]*129
            for c,phase in ((4,0),(4,4),(6,0),(6,4)):
                rows = [[v,*line] for v,line in zip(data,expected(c,phase,data),strict=True)]
                audit(calls,c,phase,rows,False,{})
                rows[11][1] ^= 1
                with self.assertRaises(ValueError):
                    audit(calls,c,phase,rows,True,{})
