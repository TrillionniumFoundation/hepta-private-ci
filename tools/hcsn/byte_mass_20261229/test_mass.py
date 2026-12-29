"""Conservation, direct dense probability and pre-observation agreement checks."""
import unittest,tempfile,json
from fractions import Fraction as F
from pathlib import Path
from .experts import Experts,NAMES
from .bank import Cell,Bank,DOC,Q,RANGE,lower,np,ARMS,struct,C,verify_files

def exact(x):
    return int(x+F(1,2))


class Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.bank=Bank(Path(cls.directory.name))

    def test_proof(self):
        bound=lower()
        a=F(bound['numerator'],bound['denominator'])
        self.assertTrue(450<a<451)
        self.assertGreaterEqual(bound['prior_lower'],256)
        self.assertLess(384*RANGE+192,2**61)
        self.assertLessEqual(RANGE*1024,2**62)

    def test_split(self):
        buf=C.create_string_buffer(64)
        for word in [0,1,Q//2-1,Q//2,Q//2+1,2*Q//3]:
            v=[word]*7
            source=struct.pack('<7Q',*v)
            self.assertEqual(self.bank.emit(source,56,buf,64),0)
            weights=struct.unpack('<8Q',buf.raw)
            n=RANGE
            for i,z in enumerate(v):
                w=exact(F(z*n,Q))
                self.assertEqual(weights[i],w)
                n-=w
            self.assertEqual(weights[-1],n)
            self.assertEqual(sum(weights),RANGE)
        for word in (Q-1,Q):
            source=struct.pack('<7Q',*([word]*7))
            self.assertNotEqual(self.bank.emit(source,56,buf,64),0)

    def test_lengths(self):
        buf=C.create_string_buffer(64)
        src=bytes(56)
        for m,n in [(55,64),(56,63),(0,0)]:
            self.assertNotEqual(self.bank.emit(src,m,buf,n),0)
        for p,q,r,tag in [(63,16448,2056,2),(64,16447,2056,1),(64,16448,2055,0),(64,16448,2056,3)]:
            a,b,c=bytes(p),bytes(q),C.create_string_buffer(r)
            self.assertNotEqual(self.bank.dense(a,p,b,q,c,r,tag),0)

    def test_mass(self):
        for data in [b'a',bytes([129,130]),bytes([194]),bytes([244,142]),b'abcabc',
                     bytes(range(256)),b'x'*384,b'abcxabcq'*48,'丁甲乙丁甲乙'.encode()]:
            c=Cell(self.bank.model)
            for x in data:c.consume(x)
            issued=c.issue()
            tag,rows,_=issued
            w=self.bank.weights(issued)
            weights=struct.unpack('<8Q',w)
            self.assertEqual(sum(weights),RANGE)
            self.assertGreaterEqual(weights[-1],451)
            counts=np.zeros((256,8),dtype='<u8')
            counts[:,7]=1
            for k,(row,n,_) in enumerate(rows):
                for y,count in row.items():counts[y,6-k]=count
            totals=np.maximum(counts.sum(0),1)
            table=np.vstack([totals,counts.cumsum(axis=0)])
            out=np.zeros(257,dtype='<u8')
            v=self.bank.dense(w,64,table.ctypes.data,table.nbytes,out.ctypes.data,out.nbytes,
                              2 if tag==-1 else tag)
            self.assertEqual(v,0)
            self.assertTrue((out>0).all())
            self.assertEqual(sum(map(int,out[:-1])),int(out[-1]))
            expected=[]
            for j in range(256):
                m=0
                for k,weight in enumerate(weights):
                    z=int(table[j+1,k])
                    l=z-int(counts[j,k])
                    m+=exact(F(z*weight,int(totals[k])))-exact(F(l*weight,int(totals[k])))
                expected.append(m*(1024 if tag<0 or tag==int(128<=j<192) else 1))
            self.assertEqual(expected,out[:-1].tolist())

    def test_experts(self):
        for data in [bytes([160,200,33,33]),bytes(range(256)),b'*'*384,
                     (b'abcxabq'+bytes([130])*8)*10]:
            c=Cell(self.bank.model)
            d=Experts()
            for x in data:
                c.consume(x)
                d.consume(x)
            old=c.issue()
            issued=d.issue()
            p=np.asarray(issued.dense())
            y=np.exp(-np.asarray([c.score(old,v) for v in range(256)]))[:,[ARMS.index(k) for k in NAMES]].T
            np.testing.assert_allclose(p,y,rtol=8e-14,atol=1e-15)
            np.testing.assert_allclose(p.sum(1),np.ones(4),atol=2.e-13,rtol=0)
            if d.t<384:
                d.consume(255)
                np.testing.assert_array_equal(issued.dense(),p)
            else:
                with self.assertRaises(ValueError):d.consume(9)
            with self.assertRaises(TypeError):issued.rows[0][0][0]=0

    def test_original(self):
        verify_files()


if __name__=='__main__':
    unittest.main()
