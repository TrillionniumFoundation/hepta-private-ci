"""CPU qualification of the inherited HCSN forward path with finite-volume transport."""
import hashlib
import inspect
import json
import math
import os
import platform
import time
import unittest
from pathlib import Path

import numpy as np
import scipy
from scipy.linalg import expm
import torch

import hepta_spiking.network as reference
import hepta_spiking.pricing as pricing
from torch_fv import FiniteVolumeCell, FiniteVolumeHeptaNetwork

RECORD = {}


def git_blob(path):
    data = Path(path).read_bytes()
    return hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()


def setUpModule():
    torch.set_num_threads(1)
    hashes = [git_blob(inspect.getfile(mod)) for mod in (reference, pricing)]
    if hashes != ['c665014b834c968bdfad53c93b301998ac78615f',
                  'c407196927e11ff15553b10728513c19506ff678']:
        raise ValueError(f'Original network/pricing source changed: {hashes}')
    RECORD['environment'] = dict(torch=str(torch.__version__), numpy=np.__version__,
                                 scipy=scipy.__version__, python=platform.python_version(),
                                 dtype='FP64 except explicit FP32 mass check',threads=torch.get_num_threads())
    RECORD['source'] = dict(reference_network_and_pricing_git_blobs=hashes,
                            test_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                            cell_sha256=hashlib.sha256(Path(__file__).with_name('torch_fv.py').read_bytes()).hexdigest())


def tearDownModule():
    path = os.environ.get('HCSN_FV_RESULT')
    if path:
        with Path(path).open('x') as f:
            json.dump(RECORD, f, indent=2, allow_nan=False)
            f.write('\n')
    print(json.dumps(RECORD, sort_keys=True, allow_nan=False), flush=True)


def finite_volume_numpy(grid, mu, sigma):
    # Independent row construction. Scalar limits occur at exactly zero.
    diff = sigma**2 / 2
    edges = np.r_[0,(grid[1:]+grid[:-1])/2,grid[-1]+(grid[-1]-grid[-2])/2]
    volume = np.diff(edges)
    g = np.zeros((len(grid)+1,)*2)
    def flux(x):
        return x / math.expm1(x) if x else 1.
    for i, x in enumerate(grid):
        left = x-grid[i-1] if i else x
        g[i+1,i] = diff/(volume[i]*left)*flux(mu*left/diff)
        if i+1<len(grid):
            right = grid[i+1]-x
            g[i+1,i+2] = diff/(volume[i]*right)*flux(-mu*right/diff)
        g[i+1,i+1] = -g[i+1].sum()
    return g


def sample(seed, n):
    gen = torch.Generator().manual_seed(seed)
    y = torch.arange(n)%2
    x = torch.randn(5,n,2,generator=gen,dtype=torch.float64)*.12
    # A signed sustained cue plus a nuisance channel; no real-data quality gate.
    x[:,:,0] += 2*y-1
    return x,y


class TorchFVChecks(unittest.TestCase):
    def test_frozen_transport_partition_and_independent_value(self):
        cell = FiniteVolumeCell(1,1,atoms=12)
        x = cell.initial_state(1).active
        tests = []
        for mu in (-.1,0.,.1):
            def probe(n):
                drift = torch.tensor([[mu]],dtype=torch.float64,requires_grad=True)
                g = cell.generator(drift)
                p = torch.linalg.matrix_exp(g/n)
                total = torch.linalg.matrix_power(p,n)
                w = torch.nn.functional.pad(x,(1,0))
                out = (w.unsqueeze(-2)@total).squeeze(-2)
                f = out[...,0].sum()
                return (f.item(),torch.autograd.grad(f,drift)[0].item(),abs(out.sum().item()-1))
            single = probe(1)
            expected = finite_volume_numpy(cell.grid.numpy(),mu,cell.sigma)
            start = np.r_[0,x.flatten().numpy()]
            scipy_hit = float((start@expm(expected))[0])
            eps = 1e-5
            def scipy_value(offset):
                q = finite_volume_numpy(cell.grid.numpy(),mu+offset,cell.sigma)
                return float((start@expm(q))[0])
            fd = (scipy_value(-2*eps)-8*scipy_value(-eps)+8*scipy_value(eps)-scipy_value(2*eps))/(12*eps)
            self.assertLess(abs(single[0]-scipy_hit),1e-10)
            self.assertLess(abs(single[1]-fd),1e-8)
            for n in (1,64,1024):
                val,grad,mass=probe(n)
                self.assertLess(abs(val-single[0]),1e-10)
                self.assertLess(abs(grad-single[1]),1e-8)
                self.assertLess(mass,1e-10)
                tests.append(dict(drift=mu,substeps=n,hit=val,drift_grad=grad,mass_error=mass,
                                  scipy_hit=scipy_hit,scipy_fd=fd))
        RECORD['frozen_transport']=tests

    def test_two_layer_streaming_gradient_mass_and_boundary_wire(self):
        torch.manual_seed(314159)
        net=FiniteVolumeHeptaNetwork(2,3,2,layers=2,atoms=7)
        x,y=sample(521,4)
        x.requires_grad_()
        orig=reference.HeptaContinuousSpikingNetwork(2,3,2,layers=2,atoms=7)
        orig.load_state_dict(net.state_dict(),strict=True)
        net.load_state_dict(orig.state_dict(),strict=True)
        out,state=net(x)
        prefix,s=net(x[:2])
        suffix,carry=net(x[2:],s)
        self.assertTrue(torch.equal(torch.cat((prefix,suffix)),out))
        mass=max((st.active.sum(-1)+st.refractory-1).abs().max().item() for st in state)
        self.assertLess(mass,1e-11)
        for s0,s1 in zip(state,carry):
            for a,b in zip(s0,s1):
                self.assertTrue(torch.equal(a,b))
        fn=lambda inp:net(inp)[0][-1,0,0]
        early=torch.autograd.grad(out[-1,0,0],x,retain_graph=True)[0][0,0,0].item()
        eps=1e-4
        delta=torch.zeros_like(x)
        delta[0,0,0]=eps
        with torch.no_grad():
            fd=(fn(x+delta)-fn(x-delta)).item()/(2*eps)
        self.assertGreater(abs(early),1e-12)
        self.assertLess(abs(early-fd),2e-8)
        loss=torch.nn.functional.cross_entropy(out[-1],y)
        loss.backward()
        for p in net.parameters():
            self.assertIsNotNone(p.grad)
            self.assertTrue(torch.isfinite(p.grad).all())
        force=net.cells[0].force_logits.grad.norm().item()
        self.assertGreater(force,0.)
        hook=net.cells[1].input_projection.register_forward_pre_hook(lambda mod,args:(torch.zeros_like(args[0]),))
        try:
            a,_=net(x.detach()); b,_=net(-x.detach())
        finally:
            hook.remove()
        self.assertTrue(torch.equal(a,b))
        model32=FiniteVolumeHeptaNetwork(2,3,2,layers=2,atoms=7,dtype=torch.float32)
        model32.load_state_dict(net.state_dict(),strict=True)
        out32,s32=model32(x.float())
        self.assertTrue(torch.isfinite(out32).all())
        mass32=max((st.active.sum(-1)+st.refractory-1).abs().max().item() for st in s32)
        self.assertLess(mass32,3e-6)
        RECORD['two_layers']=dict(mass_error_fp64=mass,mass_error_fp32=mass32,first_frame_autograd=early,
                                  first_frame_central_difference=fd,hidden_price_gain_grad_norm=force,
                                  wire_cut_max_difference=(a-b).abs().max().item(),chunk_bitwise_match=True)

    def test_real_adam_updates_on_paired_tiny_sequence_task(self):
        torch.manual_seed(571)
        baseline=reference.HeptaContinuousSpikingNetwork(2,3,2,layers=2,atoms=7)
        fixed={k:v.detach().clone() for k,v in baseline.state_dict().items()}
        x,y=sample(812,8)
        held,hy=sample(997,16)
        result={}
        for name,model in [('original',baseline),('finite_volume',FiniteVolumeHeptaNetwork(2,3,2,layers=2,atoms=7))]:
            model.load_state_dict(fixed,strict=True)
            opt=torch.optim.Adam(model.parameters(),lr=.025)
            def metrics(xx, yy):
                z=model(xx)[0][-1]
                return torch.nn.functional.cross_entropy(z,yy), (z.argmax(-1)==yy).double().mean().item()
            with torch.no_grad():
                init=metrics(x,y)[0].item()
                held0,acc0=metrics(held,hy)
            start=time.perf_counter()
            for _ in range(24):
                opt.zero_grad(set_to_none=True)
                loss,_=metrics(x,y)
                loss.backward()
                opt.step()
            elapsed=time.perf_counter()-start
            with torch.no_grad():
                final=metrics(x,y)[0].item()
                held1,acc1=metrics(held,hy)
            movement=(model.cells[0].input_projection.weight-fixed['cells.0.input_projection.weight']).norm().item()
            self.assertGreater(movement,0.)
            self.assertLess(final,init)
            result[name]=dict(train_initial=init,train_final=final,held_initial=held0.item(),
                              held_final=held1.item(),held_accuracy_initial=acc0,held_accuracy_final=acc1,
                              actual_updates=24,first_layer_weight_displacement=movement,update_loop_seconds=elapsed)
        RECORD['synthetic_adam']=result


if __name__=='__main__':
    unittest.main(verbosity=2)
