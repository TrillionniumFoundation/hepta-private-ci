"""Offline tests plus optional synthetic exchange in a fresh directory."""
import contextlib
from pathlib import Path
import runpy
import sys
import tempfile
import unittest

HERE=Path(__file__).resolve().parent
check=runpy.run_path(str(HERE/'verify488.py'))
PIPES='--pipes' in sys.argv
if PIPES:
    sys.argv.remove('--pipes')

class Offline(unittest.TestCase):
    def test_shape(self):
        dims=check['shapes']()
        self.assertEqual(len(dims),19)
        self.assertEqual(check['sha'](check['compact'](dims)),'7a632f60269e8c7c18bf9a0663177119c37d0a2799fe9d23e8f2f62577e3e10e')
        self.assertEqual(sum(check['SIZES']),100352)
    def test_configuration(self):
        f=lambda seed:check['sha'](check['expected_config'](seed))
        self.assertEqual(f(2931),'65eb100c8376b53974b854fe2fc9d66ce8d4edff1e3f9a1babbabdb77f879233')
        self.assertEqual(f(2963),'a9f3d86a2a6e2831c8348b523083cb72b1b72250a462e3fdcafcc4b8aa032156')
    def test_placement(self):
        # Three complements partition the 25 logical blocks.
        missing=[{i for i in range(25) if i%3==(j+1)%3} for j in range(3)]
        self.assertEqual(set.union(*missing),set(range(25)))
        self.assertEqual(sum(map(len,missing)),25)
        self.assertEqual(sum(sum(n for i,n in enumerate(check['SIZES']) if i not in q) for q in missing),200704)
    def test_actual(self):
        if not (HERE/'hot488.b64').exists() and not (HERE.parent/'recap488/hot488.b64').exists():
            self.skipTest('host result pending')
        report=check['run']()
        self.assertEqual(report['traffic']['totals']['get'],75)
        self.assertEqual(report['outputs']['verified_retained_reads'],2)

if PIPES:
    class Pipes(unittest.TestCase):
        def test_plain_bytes(self):
            provider=runpy.run_path(str(HERE/'hot488.py'))
            with tempfile.TemporaryDirectory(dir=HERE) as private:
                root=Path(private)
                original={v:bytes((i//4096+v)%256 for i in range(100352)) for v in (1,2)}
                copies=dict(original)
                versions=[]
                reads=[]
                with contextlib.ExitStack() as stack:
                    ps=[]
                    for j in range(3):
                        store=provider['Provider'](root,j)
                        ps.append(store)
                        stack.callback(store.close)
                    for k,v in enumerate((1,2,1)):
                        if k<2:
                            prior=None if k==0 else versions[0]['pin']
                            entry=provider['publish'](copies,v,prior,[],32*'21',32*'01',ps)
                            versions.append(entry)
                        if k==1:
                            ps[0].close()
                        buf,route=provider['fetch'](versions[v-1],ps)
                        self.assertEqual(buf,original[v])
                        reads.append(dict(route=route,version=v))
                totals=check['tally'](versions,reads,[s.stats for s in ps])['totals']
                self.assertEqual(totals['wire_B'],713164)
                self.assertEqual(totals['overhead_B'],10700)
                self.assertFalse(copies)
            self.assertFalse(root.exists())

if __name__=='__main__':
    unittest.main()
