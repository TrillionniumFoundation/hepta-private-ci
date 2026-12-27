"""Checks for the grid loss, supported entries, deterministic data and report."""
from complete import *
import tempfile,unittest
class Maze(unittest.TestCase):
    def root(self):
        root=Path(os.environ.get('LOOP_MAZE_DIR','/tmp/loop-wsp-faa5fa4f'))
        if not (root/'test.csv').exists():self.skipTest('set LOOP_MAZE_DIR')
        probe.np=np;probe.BATCH=3
        return root
    def test_fit(self):
        root=self.root()
        bind(root)
        w,_,_=probe.read(root)
        s,meta=geometry_bp.train(w,'numpy')
        t=probe.edit(w,'common36')
        self.assertTrue(identical(s,t))
        for h in meta['heads']:
            self.assertLess(h['bound'],.75)
            self.assertLess(h['max_score_error'],1.e-7)
        self.assertEqual(len(load_data(root)),1000)
    def test_loss(self):
        w,_,_=probe.read(self.root())
        x=geometry_bp.structure(w)
        rng=np.random.default_rng(748111)
        for j in range(4):
            d=geometry_bp.problem(x,j)
            v=rng.normal(size=7)
            small=d['gram']@v-d['b']
            z=d['x']/d['scale']
            grad=np.sum(z*(((z*v)@d['y'].T-d['goal'])@d['y']),axis=0)
            np.testing.assert_allclose(small,grad,atol=1.e-6)
    def test_lock(self):
        with tempfile.TemporaryDirectory() as temp:
            f=Path(temp)/'batch'
            sample=dict(state=18)
            write(f,sample)
            self.assertEqual(read(f),sample)
            with self.assertRaises(FileExistsError):write(f,sample)
            f.write_text(f.read_text().replace('18','19'))
            with self.assertRaises(AssertionError):read(f)
    def test_testset_digests(self):
        rows=load_data(self.root())
        r=json.loads((HERE/'results.json').read_bytes())
        direct=r['runs']['direct']
        expected=[seal(''.join(y for _,y in rows[i:i+4]).encode()) for i in range(0,len(rows),4)]
        self.assertEqual(direct['answers'],seal(pack(expected)))
        steps=[2*y.count('o')+4 for _,y in rows]
        self.assertEqual(direct['steps_hash'],seal(pack(steps)))
        self.assertEqual(sum(steps),direct['steps'])
    def test_orthogonal(self):
        if not (HERE/'results.json').exists():self.skipTest('requires completed report')
        r=json.loads((HERE/'results.json').read_bytes())
        c=r['config']
        self.assertEqual(c['pins']['benchmark'],TEST)
        self.assertEqual(c['pins']['protocol'],probe.hashfile(HERE/'PROTOCOL.md'))
        self.assertEqual(c['pins']['execute'],probe.hashfile(HERE/'complete.py'))
        self.assertEqual(c['pins']['fit'],probe.hashfile(HERE/'geometry_bp.py'))
        self.assertEqual(c['pins']['probe'],probe.hashfile(Path(probe.__file__)))
        self.assertEqual(r['n'],1000)
        for k,p in r['runs'].items():
            if 'reuse' in p:
                self.assertEqual(c['model_hashes'][p['reuse']],c['model_hashes'][k])
                self.assertTrue(c['equal_bf16'])
                continue
            if k in MATRIX:self.assertEqual(p['geo']['prob_sha'],MATRIX[k])
            d=p['counts']
            self.assertEqual(d['fixed']+d['cap'],1000)
            self.assertLessEqual(d['shortest'],d['valid'])
            self.assertLessEqual(d['tie_rule'],d['shortest'])
            self.assertLessEqual(d['exact'],d['valid'])
if __name__=='__main__':unittest.main()
