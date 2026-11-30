"""Three new deterministic array-control groups, no model/data/framework."""
import unittest
from unittest.mock import patch
import numpy as np
import head_programs as P

class ProgramControls(unittest.TestCase):
    work_records=[]
    def fixture(self):
        rotation=np.roll(np.eye(16,dtype="<f8"),1,axis=1)
        basis=np.tile(np.eye(16,dtype="<f4"),(128,1))
        original=np.stack([basis.copy() for _ in range(3)])
        cca=np.asarray([x.astype(np.float64)@rotation.T for x in original],dtype="<f4")
        heads=np.zeros((3,16,64),dtype="<f4")
        for j in range(3):heads[j,:,:16]=np.eye(16,dtype="<f4")*(2**j)
        heads[0,0,63]=-0.
        center=np.full((3,64),-.125,dtype="<f4");center[0,0]=-0.
        newcenter=np.full((3,64),.25,dtype="<f4");newcenter[2,63]=-0.
        ccheads=np.asarray([rotation@h.astype(np.float64)/(2**(j+1)) for j,h in enumerate(heads)],dtype="<f4")
        return [heads,center,ccheads,newcenter,original,cca],rotation
    def invoke(self,inputs):
        self.work={}
        try:return P.generate_programs(*inputs,work=self.work)
        finally:self.work_records.append(dict(self.work))
    def test_common_rotation_orientation_weight_scales_all_endpoints_and_KEEP_words(self):
        inputs,expected=self.fixture();before=[P.pin(x) for x in inputs]
        out=self.invoke(inputs)
        np.testing.assert_allclose(out["rotation"],expected,atol=1e-12,rtol=0)
        np.testing.assert_allclose(out["scales"],[2.,4.,8.],atol=1e-12,rtol=0)
        np.testing.assert_allclose(out["scaled_heads"],inputs[0],atol=1e-6,rtol=1e-6)
        self.assertEqual(len(out["candidates"]),30);self.assertEqual(out["keep_index"],6)
        self.assertEqual([c["index"] for c in out["candidates"]],list(range(30)))
        self.assertEqual(sum(c["is_keep"] for c in out["candidates"]),1)
        keep=out["candidates"][6];self.assertEqual(keep["name"],"KEEP")
        self.assertEqual(keep["heads"].tobytes(),inputs[0].tobytes())
        self.assertEqual(keep["center"].tobytes(),inputs[1].tobytes())
        self.assertTrue(np.signbit(keep["heads"][0,0,63]));self.assertTrue(np.signbit(keep["center"][0,0]))
        for c in out["candidates"]:
            self.assertEqual((c["alpha"],c["beta"]),(P.ALPHAS[c["index"]//6],P.BETAS[c["index"]%6]))
            if c["beta"]==0:self.assertEqual(c["heads"].tobytes(),inputs[0].tobytes())
            if c["beta"]==1:self.assertEqual(c["heads"].tobytes(),out["scaled_heads"].tobytes())
            if c["alpha"]==0:self.assertEqual(c["center"].tobytes(),inputs[1].tobytes())
            if c["alpha"]==1:self.assertEqual(c["center"].tobytes(),inputs[3].tobytes())
            self.assertFalse(c["heads"].flags.writeable);self.assertFalse(c["center"].flags.writeable)
        self.assertEqual([P.pin(x) for x in inputs],before)
        self.assertFalse(any(np.shares_memory(c["heads"],inputs[0]) or np.shares_memory(c["center"],inputs[1])
                             for c in out["candidates"]))
        self.assertEqual(out["selection_contract"]["tie_priority"],[6]+[i for i in range(30) if i!=6])
        for key,value in (("svd_calls_attempted",1),("svd_calls_completed",1),
                          ("correlation_products_completed",3),("rotation_products_completed",1),
                          ("aligned_head_products_completed",3),("orthogonality_products_completed",1),
                          ("weight_norms_completed",6),("candidates_materialized",30),
                          ("head_affine_arrays_completed",20),("center_affine_arrays_completed",18),
                          ("neural_forwards",0),("gradient_steps",0),("objective_evaluations",0)):
            self.assertEqual(out["work"][key],value)
        self.assertEqual(out["work"],self.work);self.assertGreaterEqual(self.work["body_cpu_seconds"],0)
    def test_ideal_common_rotation_eps_counterexample_for_scale_and_independent_rotations(self):
        q=np.roll(np.eye(16),1,axis=1);eps=2.**-20
        z=np.zeros((3,16));z[0,0]=1.;z[1,1]=eps/2
        def normalize(a):return a/np.maximum(np.linalg.norm(a,axis=1,keepdims=True),eps)
        # One common signed permutation preserves even zero/sub-epsilon rows.
        np.testing.assert_array_equal(normalize(z@q),normalize(z)@q)
        np.testing.assert_array_equal(normalize(z@q)@normalize(z@q).T,normalize(z)@normalize(z).T)
        nonzero=np.eye(16)[:2]
        np.testing.assert_array_equal(normalize(2*nonzero),normalize(nonzero))
        small=np.zeros((1,16));small[0,0]=.75*eps
        self.assertNotEqual(normalize(small)[0,0],normalize(2*small)[0,0])
        # Rotating only one view changes a genuine pair score.
        a=np.eye(16)[:1]
        self.assertNotEqual(float((a@a.T)[0,0]),float((a@(a@q).T)[0,0]))
    def test_bad_arrays_SVD_failure_and_F32_overflow_refuse_without_partial_selection(self):
        for kind in ("wrong_dtype","wrong_rows","nan","infinity","zero_old_head","SVD_failure","scaled_overflow"):
            with self.subTest(kind=kind):
                inputs,_=self.fixture()
                if kind=="wrong_dtype":inputs[0]=inputs[0].astype(np.float64)
                elif kind=="wrong_rows":inputs[4]=inputs[4][:,:2047]
                elif kind=="nan":inputs[3][0,0]=np.nan
                elif kind=="infinity":inputs[2][0,0,0]=np.inf
                elif kind=="zero_old_head":inputs[0][0].fill(0)
                elif kind=="scaled_overflow":
                    inputs[0].fill(np.finfo(np.float32).max)
                    inputs[2].fill(0);inputs[2][:,0,0]=1.
                before=[x.tobytes() for x in inputs]
                if kind=="SVD_failure":
                    with patch.object(P.np.linalg,"svd",side_effect=np.linalg.LinAlgError("fixed failure")):
                        with self.assertRaises(np.linalg.LinAlgError):self.invoke(inputs)
                    self.assertEqual(self.work["svd_calls_attempted"],1)
                    self.assertEqual(self.work["svd_calls_completed"],0)
                else:
                    with self.assertRaises((ValueError,FloatingPointError)):self.invoke(inputs)
                    if kind!="scaled_overflow":self.assertEqual(self.work["svd_calls_attempted"],0)
                self.assertEqual([x.tobytes() for x in inputs],before)
                self.assertFalse(self.work["complete"]);self.assertEqual(self.work["candidates_materialized"],0)
                self.assertFalse(self.work["candidate_selection_performed"])
                self.assertEqual(self.work["neural_forwards"],0)
                self.assertGreaterEqual(self.work["body_wall_seconds"],0)
if __name__=="__main__":unittest.main()
