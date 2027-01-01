"""Numerical regressions for the explicit second-order renewal profile."""
import unittest
import torch
from tools.hcsn.direct_stem_20261227.upstream.config import HCSNConfig
from tools.hcsn.direct_stem_20261227.upstream.model import HCSNStem,renewal_scan as sequential_scan
from .scan import KEYS,renewal_scan as first_order_scan
from .second_order import renewal_scan as second_order_scan
from .second_order_stem import SecondOrderStem


def clone_leaves(values):
    return [v.detach().clone().requires_grad_() for v in values]


def flat(values):
    return torch.cat([v.reshape(-1) for v in values])


def derivatives(objective,values,direction):
    gradient=torch.autograd.grad(objective,values,create_graph=True,allow_unused=True)
    gradient=[torch.zeros_like(v) if g is None else g for v,g in zip(values,gradient)]
    dot=sum((g*d).sum() for g,d in zip(gradient,direction))
    hvp=torch.autograd.grad(dot,values,allow_unused=True)
    return gradient,[torch.zeros_like(v) if h is None else h for v,h in zip(values,hvp)]


class SecondOrderRegression(unittest.TestCase):
    def make_case(self,b,t,d,dtype=torch.float64):
        gen=torch.Generator().manual_seed(2026122804+t)
        raw=[torch.randn((b,d,t),generator=gen,dtype=dtype).transpose(1,2) for _ in range(5)]
        values=[.4+.5*raw[0].sigmoid(),.05*raw[1],.05*raw[2],.3+.6*raw[3].sigmoid(),.05*raw[4]]
        values.extend(torch.randn((b,d),generator=gen,dtype=dtype) for _ in range(2))
        direction=[torch.randn(v.shape,generator=gen,dtype=dtype) for v in values]
        length=flat(direction).norm()
        return values,[v/length for v in direction]

    def evaluate(self,source,direction,mode):
        values=clone_leaves(source);q=dict(zip(KEYS,values[:5]));initial=values[5:]
        if mode=="sequential":b,a=sequential_scan(q,initial,"sequential")
        elif mode=="manual":b,a=first_order_scan(q,initial,"manual")
        else:b,a=second_order_scan(q,initial)
        objective=(.3*b+.7*a+.1*b.square()+.13*a.square()).sum()
        objective=objective+.005*(b.sum()+.3*a.sum()).square()/b.numel()
        gradient,hvp=derivatives(objective,values,direction)
        return [b,a],gradient,hvp

    def test_all_coefficient_and_initial_hessian_products(self):
        for dtype in (torch.float64,torch.float32):
            atol,rtol=(5e-10,5e-9) if dtype==torch.float64 else (2e-5,3e-4)
            for shape in ((1,1,1),(2,3,2),(2,8,3),(1,17,4)):
                with self.subTest(dtype=dtype,shape=shape):
                    values,direction=self.make_case(*shape,dtype=dtype)
                    reference=self.evaluate(values,direction,"sequential")
                    actual=self.evaluate(values,direction,"second_order")
                    for expected,got in zip(reference,actual):
                        torch.testing.assert_close(flat(got),flat(expected),atol=atol,rtol=rtol)
        values,direction=self.make_case(1,17,4)
        old_values=clone_leaves(values)
        old_outputs=first_order_scan(dict(zip(KEYS,old_values[:5])),old_values[5:],"manual")
        old_loss=sum(x.square().sum() for x in old_outputs)
        old_gradient=torch.autograd.grad(old_loss,old_values,create_graph=True)
        old_scalar=sum((g*d).sum() for g,d in zip(old_gradient,direction))
        with self.assertRaisesRegex(RuntimeError,"once_differentiable"):
            old_scalar.backward()

    def test_independent_numerical_double_backward(self):
        values,_=self.make_case(1,3,2)
        def function(*items):
            return second_order_scan(dict(zip(KEYS,items[:5])),items[5:])
        args=dict(eps=1e-6,atol=2e-5,rtol=2e-4,fast_mode=False)
        with torch.random.fork_rng():
            torch.manual_seed(2026122804)
            self.assertTrue(torch.autograd.gradcheck(function,tuple(clone_leaves(values)),**args))
            self.assertTrue(torch.autograd.gradgradcheck(function,tuple(clone_leaves(values)),**args))

    def test_complete_two_layer_stem_and_chunk_state(self):
        with torch.random.fork_rng():
            torch.manual_seed(2026122804)
            config=HCSNConfig(width=8,layers=2,input_dim=3,
                heads={"activity":{"dim":2,"kind":"mse"}})
            baseline=HCSNStem(config,dtype=torch.float64)
            candidate=SecondOrderStem(config,dtype=torch.float64)
            candidate.load_state_dict(baseline.state_dict())
            x0=torch.randn((2,5,3),dtype=torch.float64)
            target=torch.randn((2,5,2),dtype=torch.float64)
            direction=[torch.randn_like(v) for v in [x0]+list(baseline.parameters())]
            length=flat(direction).norm();direction=[v/length for v in direction]
        def evaluate(model,chunked=False):
            x=x0.detach().clone().requires_grad_()
            if chunked:
                first=model(x[:,:2]);last=model(x[:,2:],first["state"])
                out={"hidden":torch.cat((first["hidden"],last["hidden"]),1),
                     "heads":{"activity":torch.cat((first["heads"]["activity"],last["heads"]["activity"]),1)},
                     "state":last["state"]}
            else:out=model(x)
            objective=(out["heads"]["activity"]-target).square().mean()+.1*out["hidden"].square().mean()
            objective=objective+.01*sum(v.square().mean() for pair in out["state"] for v in pair)
            gradient,hvp=derivatives(objective,[x]+list(model.parameters()),direction)
            outputs=[out["hidden"],out["heads"]["activity"]]+[v for pair in out["state"] for v in pair]
            return outputs,gradient,hvp
        reference=evaluate(baseline)
        for chunked in (False,True):
            with self.subTest(chunked=chunked):
                actual=evaluate(candidate,chunked)
                for expected,got in zip(reference,actual):
                    torch.testing.assert_close(flat(got),flat(expected),atol=2e-8,rtol=2e-7)


if __name__=="__main__":
    unittest.main()
