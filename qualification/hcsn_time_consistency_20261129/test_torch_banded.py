"""Native banded HCSN and dense PyTorch end-to-end comparison."""
import hashlib
import json
import os
from pathlib import Path
import time
import unittest

import numpy as np
import torch

from test_torch_fv import sample, setUpModule as verify_reference
from torch_banded import BandedFVNetwork, native
from torch_fv import FiniteVolumeHeptaNetwork

RESULT={}


def setUpModule():
    verify_reference()
    tic=time.perf_counter()
    native()
    RESULT['compile_and_load_seconds']=time.perf_counter()-tic
    RESULT['torch']=str(torch.__version__)
    names=['torch_banded.py','test_torch_banded.py','batched_action.c','BANDED_PROTOCOL.md','torch_fv.py','test_torch_fv.py']
    RESULT['sha256']={n:hashlib.sha256(Path(__file__).with_name(n).read_bytes()).hexdigest() for n in names}


def tearDownModule():
    path=os.environ.get('HCSN_BANDED_RESULT')
    if path:
        with Path(path).open('x') as f:
            json.dump(RESULT,f,indent=2,allow_nan=False)
            f.write('\n')
    print(json.dumps(RESULT,allow_nan=False),flush=True)


def parameters(model):
    return torch.cat([p.reshape(-1) for p in model.parameters()]).detach()


class BandedTrainingChecks(unittest.TestCase):
    def test_batched_hidden_parameter_and_input_vjp(self):
        records=[]
        for dtype,tol in [(torch.float64,2e-8),(torch.float32,1e-4)]:
            torch.manual_seed(733)
            x,y=sample(812,8)
            x=x.to(dtype)
            dense=FiniteVolumeHeptaNetwork(2,3,2,layers=2,atoms=12,dtype=dtype)
            fast=BandedFVNetwork(2,3,2,layers=2,atoms=12,dtype=dtype)
            fast.load_state_dict(dense.state_dict(),strict=True)
            def read(model):
                xx=x.detach().requires_grad_()
                z,st=model(xx)
                # Positive and signed downstream cotangents and full live
                # probability feedthrough across frames and layers.
                loss=torch.nn.functional.cross_entropy(z[-1],y)+.037*st[-1].refractory.sum()
                gs=torch.autograd.grad(loss,(xx,*model.parameters()))
                mass=max((a.active.sum(-1)+a.refractory-1).abs().max().item() for a in st)
                return z.detach(),torch.cat([g.detach().reshape(-1) for g in gs]),mass
            z,gr,m0=read(dense)
            z1,gr1,m1=read(fast)
            output_error=(z-z1).abs().max().item()
            gradient_error=(gr-gr1).abs().max().item()
            records.append(dict(dtype=str(dtype),output_max_abs=output_error,
                                all_parameter_and_input_grad_max_abs=gradient_error,
                                dense_mass_error=m0,banded_mass_error=m1))
            self.assertLess(output_error,tol)
            self.assertLess(gradient_error,tol)
            self.assertLess(m1,tol)
        RESULT['paired_vjp']=records

    def test_paired_adam_training(self):
        x,y=sample(812,8)
        held,hy=sample(997,16)
        rows=[]
        RESULT['paired_training']=rows
        for case,(atoms,seed) in enumerate((k,s) for k in (7,24) for s in (571,733,991)):
            torch.manual_seed(seed)
            initializer=FiniteVolumeHeptaNetwork(2,3,2,layers=2,atoms=atoms)
            initial={k:v.detach().clone() for k,v in initializer.state_dict().items()}
            names=(('dense',FiniteVolumeHeptaNetwork),('banded',BandedFVNetwork))
            if case%2:
                names=names[::-1]
            paired={}
            numerical={}
            for name,cls in names:
                total_start=time.perf_counter()
                m=cls(2,3,2,layers=2,atoms=atoms)
                m.load_state_dict(initial,strict=True)
                optimizer=torch.optim.Adam(m.parameters(),lr=.025)
                start=time.perf_counter()
                losses=[]
                for _ in range(24):
                    optimizer.zero_grad(set_to_none=True)
                    out,_=m(x)
                    loss=torch.nn.functional.cross_entropy(out[-1],y)
                    loss.backward()
                    optimizer.step()
                    losses.append(loss.item())
                update_elapsed=time.perf_counter()-start
                with torch.no_grad():
                    held_scores=m(held)[0][-1]
                    train_scores=m(x)[0][-1]
                    held_nll=torch.nn.functional.cross_entropy(held_scores,hy).item()
                    train_nll=torch.nn.functional.cross_entropy(train_scores,y).item()
                    held_top1=(held_scores.argmax(-1)==hy).double().mean().item()
                    params=parameters(m)
                numerical[name]=(held_scores.clone(),params)
                paired[name]=dict(objective_initial=losses[0],train_final=train_nll,held_final=held_nll,
                                  held_top1=held_top1,update_seconds=update_elapsed,full_seconds=time.perf_counter()-total_start,
                                  training_history=losses,updates=24)
            dz=(numerical['dense'][0]-numerical['banded'][0]).abs().max().item()
            dw=(numerical['dense'][1]-numerical['banded'][1]).abs().max().item()
            rows.append(dict(atoms=atoms,seed=seed,order=[n for n,c in names],arms=paired,
                             max_final_logit_difference=dz,max_final_parameter_difference=dw,
                             parity_pass=dz<1e-7 and dw<1e-6))
        for row in rows:
            self.assertTrue(row['parity_pass'],str((row['atoms'],row['seed'],row['max_final_logit_difference'],
                                                   row['max_final_parameter_difference'])))
        for atoms in (7,24):
            subset=[row for row in rows if row['atoms']==atoms]
            RESULT.setdefault('times',{})[str(atoms)]={
                name:{key:float(np.median([r['arms'][name][key] for r in subset]))
                      for key in ('update_seconds','full_seconds')} for name in ('banded','dense')}


if __name__=='__main__':
    unittest.main(verbosity=2)
