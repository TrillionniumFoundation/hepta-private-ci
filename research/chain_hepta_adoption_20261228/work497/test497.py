import unittest,runpy,random
from pathlib import Path
c=runpy.run_path(str(Path(__file__).with_name('codec497.py')))
class Checks(unittest.TestCase):
    def test_two_words(self):
        b=bytes(range(8))
        self.assertEqual(c['plane'](b),bytes([0,4,1,5,2,6,3,7]))
    def test_ends(self):
        a=bytes.fromhex('00000000ffffffff')
        b=bytes.fromhex('ffffffff00000000')
        self.assertEqual(c['combine'](a,b,4),bytes.fromhex('ffffffff01000000'))
    def test_all(self):
        r=random.Random(497)
        for n in (4,8,2048,4096):
            for i in range(16):
                a=r.randbytes(n)
                b=a if i==0 else (bytes(n) if i==1 else r.randbytes(n))
                for k,buf in enumerate(c['variants'](a,b)):
                    self.assertEqual(c['decode'](a,k,buf),b)
    def test_piece_index(self):
        a=bytes(100352)
        b=b'x'*100352
        rows=[(0,b[i:i+4096])for i in range(0,len(b),4096)]
        side=c['describe'](a,b,rows)
        parsed=c['parse'](side,a,c['digest'](b).hex())
        self.assertEqual([(k,len(x),c['digest'](x))for k,x in rows],parsed)
if __name__=='__main__':unittest.main()
