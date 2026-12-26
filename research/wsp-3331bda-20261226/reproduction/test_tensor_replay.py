import unittest,json
from tensor_replay import np,Path,BASE,direction,fp

class RealPatch(unittest.TestCase):
    def test_axis(self):
        rng=np.random.default_rng(26329)
        w=rng.normal(size=(32,7))
        u=rng.normal(size=32)
        u/=np.linalg.norm(u)
        r=direction(w,w-6*np.outer(u,u@w))
        self.assertAlmostEqual(r['alpha_estimate'],6)
        self.assertAlmostEqual(r['top_energy'],1)
        self.assertLess(r['alpha6_relative_residual'],1e-13)
        self.assertAlmostEqual(r['axis_cosine'],-1)
        self.assertAlmostEqual(r['axis_norm_ratio'],5)
        np.testing.assert_array_equal(fp(np.array([0,16256,49024],dtype='<u2')),[0,1,-1])
    def test_aggregate(self):
        p=Path(__file__).with_name('tensor_replay.json')
        data=json.loads(p.read_text())
        self.assertEqual(data['source'],BASE)
        self.assertTrue(data['weights_identical_after_restore'])
        self.assertFalse(data['generation'] or data['new_agent_search'])
        a=data['tensors']
        self.assertEqual(sum(v['support']['unique_bf16_writes'] for v in a.values()),130188)
        for record in a.values():
            self.assertTrue(record['reverted'])
            self.assertNotEqual(record['base'],record['edited'])
            self.assertEqual(record['span_bytes'],1024*3584*2)
            self.assertLess(abs(record['alpha_estimate']-6),.001)
            self.assertGreater(record['top_energy'],.99999)
            self.assertLess(record['alpha6_relative_residual'],.003)
            self.assertLess(record['axis_cosine'],-.9999999)

if __name__=='__main__':
    unittest.main()
