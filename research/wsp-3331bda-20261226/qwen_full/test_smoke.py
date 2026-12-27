"""Local structural tests. No public checkpoint required for this file."""
import unittest,json,tempfile
from driver import change,pack,sha,probes,digest,PIN,FILES,WEIGHT,ROOT,Path,np,store,REV,BUNDLE
from probe import END,THINK_END,paired,outcome,emit
DIR=Path(__file__).resolve().parent

def tensor(i):
    a=np.arange(i,100+i,dtype=np.uint16)
    ix=np.array([11,31,56])
    b=a.copy();b[ix]+=17
    return a,ix,b[ix].copy(),dict(base_sha256=sha(a.tobytes()),edited_sha256=sha(b.tobytes()))

class Decoder:
    def decode(self,x,**kw):return ''.join({22:'7',16:'1',77:' ',99:'extra'}.get(i,'?') for i in x)

class Inspect(unittest.TestCase):
    def test_smoke(self):
        r=json.loads((DIR/'smoke.json').read_bytes())
        z=r['loaded']
        self.assertEqual(z['code'],sha((DIR/'driver.py').read_bytes()))
        self.assertEqual(z['revision'],REV)
        self.assertEqual((z['weight'],z['bundle']),(FILES[WEIGHT][1],BUNDLE))
        self.assertEqual((z['trainable'],z['diagnostics']),(0,{}))
        self.assertEqual(z['tasks'],digest(probes()))
        self.assertEqual(z['tasks'],PIN)
        a=r['cases']
        self.assertEqual([t['k'] for t in a],['base','both','lower','upper','base'])
        self.assertEqual(a[0]['hash'],a[-1]['hash'])
        self.assertEqual(len(set(t['hash'] for t in a)),4)
        self.assertEqual(r['status'],'smoke verified')
    def test_forced_exit(self):
        t=[tensor(2),tensor(11)]
        for k,mask in [('base',[0,0]),('both',[1,1]),('lower',[1,0]),('upper',[0,1])]:
            with self.assertRaises(InterruptedError):
                with change(t,k) as actual:
                    self.assertEqual([v[-1][['base_sha256','edited_sha256'][flag]]
                              for v,flag in zip(t,mask)],actual)
                    raise InterruptedError()
            for v in t:self.assertEqual(sha(v[0].tobytes()),v[-1]['base_sha256'])
    def test_mid_failure(self):
        t=[tensor(1),tensor(8)]
        t[1][-1]['edited_sha256']='wrong'
        with self.assertRaises((AssertionError,RuntimeError,ValueError)):
            with change(t,'both'):self.fail()
        for v in t:self.assertEqual(sha(v[0].tobytes()),v[-1]['base_sha256'])
    def test_frozen(self):
        with tempfile.TemporaryDirectory() as dest:
            path=Path(dest)/'trial.json'
            c={'arm':'base'}
            self.assertEqual(emit_without_model(path,c),{'n':1})
            with self.assertRaises((AssertionError,RuntimeError,ValueError)):
                emit_without_model(path,{'arm':'upper'})
            path.write_text(path.read_text().replace('"n":1','"n":2'))
            with self.assertRaises((AssertionError,RuntimeError,ValueError)):
                emit_without_model(path,c)
    def test_scoring(self):
        t=Decoder()
        stop=END[-1]
        for z,on,correct in [([22,stop],False,1),([22,stop],True,0),([22],False,0),
                 ([THINK_END,77,22,stop],True,1),([22,99,stop],False,0),
                 ([THINK_END,16,stop],True,0),([THINK_END,22],True,0)]:
            self.assertEqual(outcome(z,128,on,t,'7')['correct'],correct)
        self.assertEqual(outcome([22,stop],1,False,t,'7')['correct'],0)
        self.assertEqual(paired([0,0,1,0,1],[0,1,0,1,1]),dict(gain=2,loss=1,both=1,neither=1))

def emit_without_model(p,c):
    if not p.exists():
        body=dict(context=c,result={'n':1})
        store(p,dict(body=body,digest=sha(pack(body))))
    return emit(p,c,lambda:None)

if __name__=='__main__':unittest.main()
