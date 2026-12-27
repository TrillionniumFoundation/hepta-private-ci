import unittest
from unittest.mock import patch
from dataclasses import replace
from rescue import (plan,features,penalty,forward,jac,subset,secants,sqp,joint_sqp,
                    json,HERE,digest,np,BASE,panels,RADIUS,F,exposures,present)
from dispatch import direct_public,compile_schedule
from budget import bound,terms


class Rescue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p=panels()['cheap'][627]
        cls.batch,_=plan(cls.p)
        cls.t=cls.batch['reduced'][0][1]
        cls.case=features(cls.p,cls.t)

    def test_upper_budget_impossible(self):
        r=json.loads((HERE/'budget.json').read_bytes())
        H=terms()
        z=bound(H,r['weights'])
        self.assertEqual(z,F(r['minimum_squared']))
        self.assertGreater(z,RADIUS**2)
        with self.assertRaises(AssertionError):
            bound(H,[(1,-1)])

    def test_real_actuator(self):
        for method in ('direct','gradient'):
            job,notes=compile_schedule(self.p,self.batch,method)
            self.assertEqual(job.fallback,'reduced')
            self.assertEqual(len(job.choices[0][1].words),244*8)
            actor=job.activate(self.p)
            self.assertEqual(present(self.p,actor),self.t)
            changed=np.any(actor.network['w1']!=BASE.network['w1'],axis=0)
            self.assertEqual(list(np.flatnonzero(changed)),[8])
            self.assertEqual(actor.network['w1'][:,3].tolist(),[0.]*48)
            self.assertTrue(notes[0]['expanded']['restored'])

    def test_disabled_gradient_and_bad_jobs(self):
        with (patch('rescue.minimize',side_effect=AssertionError),
              patch('writer.minimize',side_effect=AssertionError),
              patch('native.minimize',side_effect=AssertionError)):
            job=direct_public(self.p)
            self.assertEqual(present(self.p,job.activate(self.p)),self.t)
        bad=replace(job.choices[0][1],words=b'')
        with self.assertRaises(ValueError):
            replace(job,choices=((F(1),bad),)).activate(self.p)
        bad=replace(job.choices[0][1],archive='0'*64)
        with self.assertRaises(ValueError):
            replace(job,choices=((F(1),bad),)).activate(self.p)

    def test_readout_gradient(self):
        c=self.case
        v=np.random.default_rng(1023).normal(size=196)
        x=v*.01
        eps=1e-6
        finite=(forward(c,x+eps*v)[0]-forward(c,x-eps*v)[0])/(2*eps)
        self.assertLess(np.max(abs(finite-jac(c,x)@v)),1.e-8)

    def test_joint_backpropagation(self):
        c=self.case
        rng=np.random.default_rng(778)
        x=rng.normal(size=4324)*.001
        v=rng.normal(size=4324)
        v/=np.linalg.norm(v)
        for k in (1.e-4,1.e-5,1.e-6):
            fn=lambda z:penalty(c,z,.001)
            value,gradient=fn(x)
            finite=(fn(x+k*v)[0]-fn(x-k*v)[0])/(2*k)
            self.assertLess(abs(finite-gradient@v),2.e-8)

    def test_constructor_objective_failures(self):
        x,_=secants(self.p,self.t,self.case)
        y,_=sqp(self.p,self.t,self.case)
        self.assertIsNone(x)
        self.assertIsNone(y)
        z,_=secants(self.p,self.t,self.case,4324,subset([8]))
        self.assertIsNotNone(z)
        self.assertLess(np.linalg.norm(z),float(RADIUS))


if __name__=='__main__':
    unittest.main()
