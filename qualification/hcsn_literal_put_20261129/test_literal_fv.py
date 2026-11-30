"""CPU end-to-end checks of credit loss, literal American put and zero-price control."""
import hashlib
import inspect
import json
import math
import os
from dataclasses import replace
from pathlib import Path
import unittest

import torch

from hepta_spiking import network as ref_network
from hepta_spiking import pricing
from literal_fv import FinancialChannelFVNetwork
from put_pricing import common_wall_put, decay_exponent
from torch_fv import FiniteVolumeHeptaNetwork

RESULT={}
MODES=('credit_loss','american_put','off')


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git_blob(module):
    content=Path(inspect.getfile(module)).read_bytes()
    return hashlib.sha1(f'blob {len(content)}\0'.encode()+content).hexdigest()


def setUpModule():
    if git_blob(ref_network)!='c665014b834c968bdfad53c93b301998ac78615f' or git_blob(pricing)!='c407196927e11ff15553b10728513c19506ff678':
        raise ValueError('Original HCSN source changed')
    if file_hash(inspect.getfile(FiniteVolumeHeptaNetwork))!='5acfeb8f89a79f9ce5e6cf75d3144c0c6e9d77db02ff3a51726d50fdc2ee9497':
        raise ValueError('Finite-volume source changed')
    torch.set_num_threads(1)
    RESULT['torch']=str(torch.__version__)
    RESULT['sha256']={n:file_hash(Path(__file__).with_name(n)) for n in ('put_pricing.py','literal_fv.py','test_literal_fv.py')}


def tearDownModule():
    if path:=os.environ.get('HCSN_LITERAL_RESULT'):
        with Path(path).open('x') as f:
            json.dump(RESULT,f,indent=2,allow_nan=False)
            f.write('\n')
    print(json.dumps(RESULT,allow_nan=False),flush=True)


def paired(dtype=torch.float64):
    torch.manual_seed(27631)
    common=FiniteVolumeHeptaNetwork(2,3,2,layers=2,atoms=7,dtype=dtype)
    models={mode:FinancialChannelFVNetwork(2,3,2,layers=2,atoms=7,dtype=dtype,
                                           risk_channel=mode).copy_trainable_from(common) for mode in MODES}
    gen=torch.Generator().manual_seed(46530)
    inp=torch.randn(5,4,2,generator=gen,dtype=dtype)*.33
    return common,models,inp


class LiteralChecks(unittest.TestCase):
    def test_original_graph_affine_issuance_and_wire(self):
        law=pricing.Contract()
        gamma=decay_exponent(law.r,law.payout,law.sigma)
        base=pricing.Prices(law)
        common,models,x=paired()
        results={}
        for mode,model in models.items():
            prev=None
            worst_quote=worst_equity=worst_wire=worst_balance=0.
            for frame in x:
                marks=[]
                hook=model.cells[1].input_projection.register_forward_pre_hook(
                    lambda mod,args:marks.append(args[0].detach().clone()))
                try:
                    _,state=model(frame.unsqueeze(0),prev)
                finally:
                    hook.remove()
                worst_wire=max(worst_wire,(marks[0]-state[0].log_boundary).abs().max().item())
                for cell,st in zip(model.cells,state):
                    worst_balance=max(worst_balance,(st.active.sum(-1)+st.refractory-1).abs().max().item())
                    # Independently issue the full contract from its principal at one tracked cell every step.
                    b0,w0=0,1
                    signal=math.expm1(st.log_boundary[b0,w0].item())/cell.log_wall_gain
                    issued=pricing.Prices(replace(law,principal=law.principal*(1+.28*signal)))
                    self.assertAlmostEqual(issued.boundary,base.boundary*math.exp(st.log_boundary[b0,w0].item()),places=11)
                    u=cell.grid.detach().cpu().numpy()
                    active=st.active[b0,w0].detach().cpu()
                    if mode=='credit_loss':
                        values=[issued.credit_loss(float(xx)) for xx in u]
                    elif mode=='american_put':
                        values=common_wall_put(u,issued.boundary,gamma)
                    else:
                        values=[0.]*len(u)
                    eq=active@torch.as_tensor([issued.equity(float(xx)) for xx in u],dtype=active.dtype)
                    q=active@torch.as_tensor(values,dtype=active.dtype)
                    worst_quote=max(worst_quote,abs(q.item()-st.risk_value[b0,w0].item()))
                    worst_equity=max(worst_equity,abs(eq.item()-st.equity[b0,w0].item()))
                prev=state
            allout,_=model(x)
            a,s=model(x[:2]);b,s=model(x[2:],s)
            self.assertTrue(torch.equal(torch.cat((a,b)),allout))
            if mode=='credit_loss':
                original,orig_state=common(x)
                self.assertTrue(torch.equal(original,allout))
                for v,w in zip(s,orig_state):
                    for i,j in zip(v,w):
                        self.assertTrue(torch.equal(i,j))
            if mode=='off':
                self.assertTrue(all(st.risk_value.count_nonzero().item()==0 for st in s))
            self.assertLess(worst_quote,1e-10)
            self.assertLess(worst_equity,1e-10)
            self.assertLess(worst_balance,2e-11)
            self.assertEqual(worst_wire,0.)
            results[mode]=dict(actual_contract_price_error=worst_quote,equity_error=worst_equity,
                               mass_error=worst_balance,interlayer_wire_error=worst_wire)
        z={k:m(x)[0] for k,m in models.items()}
        put_vs_credit=(z['american_put']-z['credit_loss']).abs().max().item()
        self.assertGreater(put_vs_credit,1e-5)
        RESULT['population_observables']=results
        RESULT['put_vs_credit_max_abs_logit_delta']=put_vs_credit

    def test_bptt_early_input_and_inward_force(self):
        _,models,x=paired()
        rows={}
        y=torch.tensor([0,1,1,0])
        def loss(model,frames):
            return torch.nn.functional.cross_entropy(model(frames)[0][-1],y)
        eps=2e-5
        for mode,model in models.items():
            frame=x.clone().requires_grad_()
            val=loss(model,frame)
            first,second=torch.autograd.grad(val,(frame,model.cells[0].force_logits))
            with torch.no_grad():
                dx=torch.zeros_like(frame);dx[0,1,0]=eps
                fd_input=(loss(model,frame+dx)-loss(model,frame-dx)).item()/(2*eps)
                gain=model.cells[0].force_logits[1,1]
                baseline=gain.item()
                gain.fill_(baseline+eps); plus=loss(model,frame).item()
                gain.fill_(baseline-eps); minus=loss(model,frame).item()
                gain.fill_(baseline)
                fd_gain=(plus-minus)/(2*eps)
            gi=first[0,1,0].item();gg=second[1,1].item()
            self.assertGreater(abs(gi),1e-12)
            self.assertLess(abs(gi-fd_input),4e-8)
            self.assertLess(abs(gg-fd_gain),4e-8)
            if mode=='off':
                self.assertEqual(float(second[:,1].abs().max()),0.)
            else:
                self.assertGreater(abs(gg),1e-12)
            with torch.no_grad():
                before=model.cells[0].input_projection.weight.clone()
            opt=torch.optim.Adam(model.parameters(),lr=.001)
            opt.zero_grad(set_to_none=True)
            loss(model,x).backward()
            self.assertTrue(all(p.grad is not None and torch.isfinite(p.grad).all() for p in model.parameters()))
            opt.step()
            moved=(model.cells[0].input_projection.weight-before).abs().max().item()
            self.assertGreater(moved,0.)
            rows[mode]=dict(early_input_gradient=gi,early_input_fd=fd_input,
                            risk_gain_gradient=gg,risk_gain_fd=fd_gain,first_layer_Adam_move=moved)
        RESULT['bptt']=rows

    def test_typed_checkpoint_and_stream_state(self):
        common,models,x=paired()
        put=models['american_put']
        credit=models['credit_loss']
        saved={k:(v.detach().clone() if torch.is_tensor(v) else v) for k,v in put.state_dict().items()}
        replica=FinancialChannelFVNetwork(2,3,2,layers=2,atoms=7,risk_channel='american_put')
        replica.load_state_dict(saved)
        self.assertTrue(torch.equal(replica(x)[0],put(x)[0]))
        _,sc=credit(x[:2])
        with self.assertRaises(TypeError):
            put(x[2:],sc)
        table=put.cells[0].loss_quotes.clone()
        before=[p.clone() for p in put.parameters()]
        with self.assertRaises(ValueError):
            put.load_state_dict(credit.state_dict(),strict=False)
        self.assertTrue(torch.equal(table,put.cells[0].loss_quotes))
        self.assertTrue(all(torch.equal(a,b) for a,b in zip(before,put.parameters())))
        with self.assertRaises(ValueError):
            put.load_state_dict(common.state_dict(),strict=False)
        mislabeled=dict(saved);mislabeled['cells.0.loss_quotes']=credit.cells[0].loss_quotes.clone()
        with self.assertRaises(ValueError):
            replica.load_state_dict(mislabeled,strict=True)
        for mode in MODES:
            _,arm,_=paired(torch.float32)
            small=arm[mode]
            z,st=small(x.float())
            self.assertTrue(torch.isfinite(z).all())
            self.assertLess(max((s.active.sum(-1)+s.refractory-1).abs().max().item() for s in st),2e-6)
        RESULT['checkpoint_and_stream_controls']='matched restore; different/untagged/mislabelled checkpoint and cross-channel stream rejected'


if __name__=='__main__':
    unittest.main(verbosity=2)
