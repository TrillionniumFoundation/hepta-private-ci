"""Numerical tests of the full graph, including trainable recurrence and input."""
import json
import unittest
import numpy as np
import flow


def coordinate_check():
    rng = np.random.default_rng(5003)
    x = rng.normal(size=(2, 6, 3))
    params = flow.init("hx", 3, 4, 3, rng)
    dy = rng.normal(size=(2, 3))
    report = {}
    for name in flow.KINDS:
        _, _, grads, s = flow.run(name, params, x, dy, input_grad=True)
        grads["X"] = s['dX']
        err = {}
        for key, arr in dict(params, X=x).items():
            def obj():
                return (flow.run(name, params, x)[0]*dy).sum()
            fd = np.empty_like(arr)
            eps = 1e-6
            for ix in np.ndindex(arr.shape):
                orig = arr[ix]
                arr[ix] = orig + eps
                right = obj()
                arr[ix] = orig - eps
                left = obj()
                arr[ix] = orig
                fd[ix] = (right-left)/(2*eps)
            err[key] = float(np.max(np.abs(fd-grads[key])))
        report[name] = err
    return report


def interpolation_check():
    x = np.r_[np.linspace(-.1, 5, 60001), np.geomspace(1e-14, .01, 4096)]
    return [float(np.max(abs(a-b))) for a, b in zip(flow.exact(x), flow.forces(x))]


class FlowTests(unittest.TestCase):
    def test_force(self):
        for diff, limit in zip(interpolation_check(), [1e-10, 1e-10, 1e-7, 1e-7]):
            self.assertLess(diff, limit)
        c, p, dc, dp = flow.forces(0.)
        self.assertEqual((float(c),float(p),float(dc),float(dp)), (0.,1.,0.,0.))
        with self.assertRaises(FloatingPointError):
            flow.forces(5.1)

    def test_gradient(self):
        for dx in coordinate_check().values():
            self.assertLess(max(dx.values()), 1e-7)

    def test_boundary_only(self):
        rng = np.random.default_rng(9)
        inputs = rng.normal(size=(12, 32, 4))
        params = flow.init("excitable",4,8,3,rng)
        y, f, _, s = flow.run("excitable", params, inputs)
        b = flow.HX0.B * np.exp(.25*s["wire"])
        wire = 4*np.log(b/flow.HX0.B)
        np.testing.assert_allclose(wire,s["wire"],atol=1e-14)
        np.testing.assert_allclose(y,np.c_[wire.mean(1),wire[:,-1]]@params["out"]+params["bias"],atol=1e-13)
        self.assertGreater(s["repeat"],0)
        truncated = flow.run("excitable", params, inputs[:, :12])[3]["wire"]
        np.testing.assert_allclose(wire[:, :12],truncated,atol=1e-13)

    def test_bounded(self):
        rng = np.random.default_rng(432)
        x = rng.normal(size=(4,1024,8))*100
        p = flow.init("excitable",8,16,10,rng)
        p["w"] *= 1e3
        s = flow.run("excitable",p,x)[3]
        self.assertLessEqual(s["high"],flow.D+.8+1.8+.45)
        self.assertGreaterEqual(s["low"],flow.D-.8-1.8-.45)


if __name__ == "__main__":
    print(json.dumps(dict(fd=coordinate_check(), force=interpolation_check()),indent=2))
