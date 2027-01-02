"""Small independent checks, never load the real model or fit the old panels."""
import itertools
import json
import math
from pathlib import Path
import struct
import tempfile
import time
import unittest
import numpy as np
from constant_heat import Residual, construct, geometry, save_model, load_model
from head_io import decode_head, raw_sha
from replay_metrics import replay
from vendor_root_heat_cell import gaussian, margin_projection


class Checks(unittest.TestCase):
    def setUp(self):
        self.p = np.array([[-1., 0.], [0., -1.]])
        self.e = np.array([[1., 0.], [0., 1.]])
        self.head = np.array([[.2, -.1], [-.3, .7], [.5, .8], [-.8, -.4], [.6, -.9]], dtype=np.float32)
        self.targets = np.array([1, 3])

    def tiny_model(self):
        return construct(self.p, self.e, self.e@self.head.astype(float).T, self.targets)

    def test_scalar_gaussian_and_geometry(self):
        c, w, g, details = geometry(self.p, self.e, 1e12)
        reference = np.array([[math.exp(-math.fsum((float(a)-float(b))**2 for a,b in zip(x,y))/(2*w))
                               for y in c] for x in c])
        np.testing.assert_allclose(g, reference, atol=1e-15, rtol=0)
        pairs = [math.fsum((float(a)-float(b))**2 for a,b in zip(c[i],c[j])) for i in range(4) for j in range(i)]
        self.assertEqual(w, float(np.median(pairs)/2))
        self.assertEqual(details['unordered_pairs'], 6)

    def test_projection_exhaustive_active_sets(self):
        for z, y in [(np.array([2., -1., .3, 1.]), 1), (np.array([3., 0., -2., 1.]), 0),
                     (np.array([1., 1., 1., 1.]), 2)]:
            rivals = [j for j in range(len(z)) if j != y]
            candidates = []
            for bits in itertools.product([False, True], repeat=len(rivals)):
                active = [j for j, flag in zip(rivals, bits) if flag]
                t = (float(z[y])+sum(float(z[j])+1 for j in active))/(1+len(active))
                q = z.copy();q[y] = t
                for j in active:q[j] = t-1
                if all(q[y]-q[j] >= 1-1e-12 for j in rivals):
                    candidates.append((float(np.sum((q-z)**2)), q))
            expected = min(candidates, key=lambda pair:pair[0])[1]
            np.testing.assert_allclose(margin_projection(z, y, 1.), expected, atol=1e-15, rtol=0)

    def test_joint_solve_against_schur(self):
        model, desired, gram, rhs, details = self.tiny_model()
        p = len(self.p)
        projection = np.linalg.solve(gram[:p,:p], gram[:p,p:])
        schur = gram[p:,p:]-gram[p:,:p]@projection
        alpha = np.linalg.solve(schur, desired)
        independent = np.concatenate([-projection@alpha, alpha])
        np.testing.assert_allclose(model.coefficients, independent, atol=2e-14, rtol=0)
        protected, _ = model.evaluate(self.p)
        actual, _ = model.evaluate(self.e)
        np.testing.assert_allclose(protected, 0, atol=1e-14, rtol=0)
        np.testing.assert_allclose(actual, desired, atol=1e-14, rtol=0)
        logits = self.e@self.head.astype(float).T
        logits[:,model.columns] += actual
        for row,y in zip(logits,self.targets):self.assertGreaterEqual(row[y]-max(np.delete(row,y)), 1-1e-14)

    def test_duplicate_geometry_rejected(self):
        with self.assertRaises(ValueError):geometry(self.p, self.p[:1], 1e12)

    def test_actual_f32_and_f64_saved_bytes(self):
        model, *_ = self.tiny_model()
        binding = {'head_shape':[5,2], 'parent':'tiny-fixed-head'}
        with tempfile.TemporaryDirectory() as directory:
            for dtype in ('<f8','<f4'):
                out = Path(directory)/dtype[1:]
                save_model(model, out, dtype, binding, block_columns=2)
                saved, manifest = load_model(out,binding)
                self.assertEqual(saved.coefficients.dtype,np.dtype(dtype))
                np.testing.assert_array_equal(saved.coefficients,model.coefficients.astype(dtype))
                actual, detail = saved.evaluate(self.e, dtype)
                self.assertEqual(actual.dtype,np.dtype(dtype))
                with self.assertRaises(ValueError):load_model(out, {'head_shape':[5,2], 'parent':'other'})
                changed = out/'variance.npy'
                changed.write_bytes(changed.read_bytes()+b'X')
                with self.assertRaises(ValueError):load_model(out,binding)

    def test_safetensors_selected_head_dtypes(self):
        expected = np.array([[-1.5, .25], [0., 8.]], dtype='<f4')
        for dtype in ('F32','F16','BF16'):
            if dtype == 'BF16':raw = (expected.view('<u4') >> 16).astype('<u2').tobytes()
            else:raw = expected.astype('<f4' if dtype == 'F32' else '<f2').tobytes()
            header = json.dumps({'head':{'dtype':dtype,'shape':[2,2],'data_offsets':[0,len(raw)]}}).encode()
            blob = struct.pack('<Q',len(header))+header+raw
            actual, receipt = decode_head(blob,'head',[2,2],raw_sha(expected))
            np.testing.assert_array_equal(actual,expected)
            self.assertFalse(actual.flags.writeable)
            with self.assertRaises(ValueError):decode_head(blob,'head',[2,2],'0'*64)
            with self.assertRaises(ValueError):decode_head(blob,'head',[4,1],raw_sha(expected))
        with self.assertRaises(ValueError):decode_head(b'bad','head',[2,2],raw_sha(expected))

    def test_full_vocabulary_metrics_and_direction(self):
        model, *_ = self.tiny_model()
        x = np.array([[.4,-.2],[-.1,.7]], dtype=np.float32)
        y = np.array([0,4])
        for dtype in ('float64','float32'):
            report, rows = replay(x,y,None,self.head,model,dtype,time.perf_counter()+10)
            dt = np.dtype(dtype)
            parent = x.astype(dt)@self.head.astype(dt).T
            addition, _ = model.evaluate(x,dt)
            candidate = parent.copy();candidate[:,model.columns] += addition
            for i in range(2):
                a,b = parent[i].astype(float),candidate[i].astype(float)
                exp_a = [math.exp(float(v)-max(a)) for v in a]
                exp_b = [math.exp(float(v)-max(b)) for v in b]
                pa = np.array([v/math.fsum(exp_a) for v in exp_a])
                pb = np.array([v/math.fsum(exp_b) for v in exp_b])
                self.assertAlmostEqual(rows['candidate_nll'][i],-math.log(pb[y[i]]),places=13)
                self.assertAlmostEqual(rows['kl_parent_candidate'][i],math.fsum(float(p)*math.log(float(p/q)) for p,q in zip(pa,pb)),places=13)
                delta = b-a
                analytic = math.fsum(float(p*d) for p,d in zip(pa,delta))-delta[y[i]]
                self.assertAlmostEqual(rows['nll_directional_derivative_at_zero'][i],analytic,places=13)
                def scalar_loss(t):
                    z = a+t*delta;m = max(z)
                    return m+math.log(math.fsum(math.exp(float(v)-m) for v in z))-z[y[i]]
                numerical = (scalar_loss(1e-5)-scalar_loss(-1e-5))/(2e-5)
                self.assertAlmostEqual(analytic,numerical,places=8)
            self.assertEqual(report['vocabulary'],5)

    def test_protection_no_invented_labels_and_article_tail(self):
        model, *_ = self.tiny_model()
        report, arrays = replay(self.p,None,None,self.head,model,'float64',time.perf_counter()+10)
        self.assertNotIn('candidate_mean_nll',report)
        self.assertNotIn('labels',arrays)
        x = np.vstack([self.e, self.p, self.e/2, self.p/2])
        report, arrays = replay(x,np.arange(8)%5,np.repeat(np.arange(4),2),self.head,model,'float64',time.perf_counter()+10)
        means = [(arrays['candidate_nll'][2*i:2*i+2]-arrays['parent_nll'][2*i:2*i+2]).mean() for i in range(4)]
        self.assertAlmostEqual(report['worst_quarter_article_cvar_nll_change'],max(means),places=14)


if __name__ == '__main__':
    unittest.main(verbosity=2)
