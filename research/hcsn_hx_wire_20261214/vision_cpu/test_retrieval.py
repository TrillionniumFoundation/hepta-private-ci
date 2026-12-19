"""CPU checks with generated arrays only."""
import unittest
import edits
import retrieve as r
from retrieve import np, photo_data as ph, metrics


class RetrievalTests(unittest.TestCase):
    def test_permutation_utility(self):
        rng = np.random.default_rng(384)
        score = rng.integers(0,12,(14,70)).astype(float)
        tensor = r.utility(score)
        for _ in range(10):
            idx = rng.permutation(14)
            permuted = score.reshape(14,14,5)[:,idx,:].reshape(score.shape)
            np.testing.assert_allclose(tensor[np.arange(14),idx],metrics.by_image(permuted))
        ties = r.utility(score*0)
        np.testing.assert_allclose(ties.mean((0,1)),metrics.chance(14))

    def test_original_group_training(self):
        batches = list(r.batches(13))
        self.assertEqual(len(batches),r.EPOCHS*r.N//r.BATCH)
        for j in range(r.EPOCHS//5):
            block = batches[j*25:(j+1)*25]
            all_pairs = set()
            for i,k in block:
                self.assertEqual(len(set(i)),r.BATCH)
                all_pairs.update(zip(i,k))
            self.assertEqual(len(all_pairs), r.N*5)

    def test_unknown_and_padding(self):
        labels = {0:["Bird sits."]*5, 1:["Bird sings"]*5, 2:["Magpie sings"]*5}
        ids, table, bow, info = ph.text_features(labels,2)
        self.assertEqual(info["vocab"],2)
        self.assertEqual(ids[2,0,0],0)
        self.assertEqual(ids[2,0,2],-1)
        self.assertGreater(table[0].sum(),0)
        self.assertEqual(table[-1].sum(),0)
        self.assertEqual(bow[2].sum(),0)
        self.assertGreater(bow[1].sum(),0)

    def test_spatial_layout_and_independence(self):
        a = np.zeros((2,64,64,3),np.uint8)
        a[0,:16,:16,0]=255
        a[1,-16:,-16:,0]=255
        z = ph.image_features(a)
        self.assertEqual(z.shape,(2,16,26))
        self.assertEqual(z[0,0,0],1.)
        self.assertEqual(z[1,15,0],1.)
        np.testing.assert_array_equal(z[0,1:,0],0)
        np.testing.assert_array_equal(z[0],ph.image_features(a[:1])[0])
        self.assertTrue(np.isfinite(z).all())

    def test_ridge_normal_equation(self):
        rng=np.random.default_rng(713)
        a=rng.normal(size=(32,9))
        b=rng.normal(size=(32*5,14))
        ((w,bias),(_,center)),_=r.fit_heads(a,b,"raw_ridge")
        X=a-a.mean(0)
        Y=b.reshape(32,5,-1).mean(1)
        np.testing.assert_allclose(X.T@(X@w-Y+Y.mean(0))+.5*w,0,atol=1e-12)
        np.testing.assert_allclose(X@w,a@w+bias,atol=1e-12)
        np.testing.assert_allclose(Y.mean(0)+center,0,atol=1e-12)

    def test_edit_replay(self):
        rng = np.random.default_rng(171)
        x = np.c_[rng.normal(size=(30,19)), np.ones(30)]
        y = rng.normal(size=(30,8))
        z = rng.normal(size=(30,6))
        z[:,0] = x[:,0]
        w,p = edits.base(x[:12],y[:12])
        w1,p1 = edits.update(w,p,x[12:],y[12:],1)
        w2,p2 = edits.update(w1,p1,x[12:],y[12:],-1)
        w3,p3 = edits.base(x,y)
        for a,b in [(w2,w),(p2,p),(w3,w1),(p3,p1)]:
            np.testing.assert_allclose(a,b,atol=1e-12)
        fitted,gain = edits.extend(x,y,z,w3,p3)
        full = np.column_stack((z,x))
        np.testing.assert_allclose(fitted,edits.base(full,y)[0],atol=1e-12)
        self.assertGreaterEqual(gain,0)
        self.assertAlmostEqual(gain,edits.objective(x,y,w3)-edits.objective(full,y,fitted))

    def test_equal_weights(self):
        x = np.zeros((10,16,26))
        table=np.eye(437)
        sizes = [sum(p.size for net in r.views(x,None,table,41,mode)
                     for p in net.p.values()) for mode in r.BP]
        self.assertEqual(set(sizes),{8744})


if __name__ == "__main__":
    with r.pen.threadpool_limits(limits=1):
        unittest.main()
