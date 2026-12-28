"""Regression and gradient checks for the fitted joint kernel."""
import unittest
from test_pose import augmented,HERE
from direct_fit import (np,json,training,keys,gradient,CONTRASTS,PARAM,basis,
                        emission,scale,weights,learn,c,IDS)
from direct_opt import build,NAMES,compact
from capped import build as frozen
from residual import score_batch


class DirectTests(unittest.TestCase):
    def test_gradient(self):
        block=next(training(augmented(24,40)))
        names=keys(block[1])
        theta={key:.15 for key in names}
        value,d,h,r=gradient(block,theta,.16,.5)
        for name in names:
            eps=1.e-7
            lhs=gradient(block,{**theta,name:.15-eps},.16,.5)[0]
            rhs=gradient(block,{**theta,name:.15+eps},.16,.5)[0]
            self.assertAlmostEqual((rhs-lhs)/(2*eps),d[name],places=7)
        raw=[np.broadcast_to(np.eye(4)[IDS],(len(block[0][0]),len(IDS),4))]
        for center,field in zip(*block[:2],strict=True):
            raw.append((center+sum(v*theta[key] for key,v in field.items())).clip(0,1))
        direct=score_batch(raw,block[2],block[3])
        np.testing.assert_allclose(block[4]@direct,[h,r],atol=1.e-12,rtol=0.)

    def test_risk_decomposition(self):
        tr=augmented(24,40)
        te=augmented(3,127)
        policy=json.loads((HERE/"cap_lock.json").read_text())["laws"]["local_protect_ce"]
        supplied=basis(tr,te[1],*te[3])
        theta={k:.2 for k in keys(supplied[1])}
        data=build(tr,te,policy,{k:theta for k in CONTRASTS})
        ref=frozen(tr,te,PARAM)
        p=compact(policy)
        np.testing.assert_allclose(data[1][:,1,1],ref[1]@p@p,atol=1.e-12,rtol=0.)
        np.testing.assert_allclose(data[2][:,1],ref[2]@p,atol=1.e-12,rtol=0.)
        for j in range(2,len(NAMES)):
            scores=score_batch(emission(*supplied,theta),te[2],scale(tr))
            np.testing.assert_allclose(data[1][:,j,j],scores[:,0],atol=1.e-12,rtol=0.)
            np.testing.assert_allclose(data[2][:,j],scores[:,1],atol=1.e-12,rtol=0.)

    def test_output(self):
        report=json.loads((HERE/"direct_lock.json").read_text())
        for key,item in report["models"].items():
            self.assertLess(item["final"][0],item["initial"][0])
            self.assertEqual(item["parameters"],21)
        for mode,row in report["plans"].items():
            self.assertLessEqual(row["moment"],report["cap"])
            self.assertLess(row["gap"],1.e-6)
            self.assertAlmostEqual(sum(row["weights"]),1.)
        val=json.loads((HERE/"direct_validation.json").read_text())
        old=json.loads((HERE/"cap_assessment.json").read_text())
        for data,rows in val.items():
            np.testing.assert_allclose(rows["third"]["mean"],old[data]["local_protect_ce"]["mean"],
                                       atol=1.e-12,rtol=0.)
            self.assertLess(rows["light"]["mean"][0],rows["third"]["mean"][0])
            self.assertGreater(rows["light"]["mean"][1],rows["third"]["mean"][1])


if __name__=="__main__":
    unittest.main()
