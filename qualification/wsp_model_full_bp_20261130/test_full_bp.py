"""Manufactured complete-state models; exact public original cached/objective."""
import hashlib
import math
import os
from pathlib import Path
import random
import unittest
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
import model_source as S
import full_bp as B


class FullBPControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw=Path(os.environ["WSP_PUBLIC_CLASS_EXCERPT"]).read_bytes()
        space=dict(nn=nn,F=F,torch=torch,np=np,math=math,__name__="bp_public_class")
        S.execute_definitions(raw,dict(bytes=5293,sha256="ea507144a8a10db71fe2692d9845c966a297f8ff6cff0801dc450a226f0faec6"),space,("Mix","ScaleNet"))
        cls.original=space["ScaleNet"];torch.set_num_threads(1)

    def fixture(self,numpy_indices=True):
        original=self.original
        class Cell(nn.Module):
            def __init__(self):
                super().__init__();self.inp=nn.Linear(4,4);self.fb=nn.Linear(4,4)
                for k in ("at","edges","equity","loss","reset"):self.register_buffer(k,torch.zeros(12))
            def forward(self,x):return torch.tanh(self.inp(x)+self.fb(x))
        class Manufactured(original):
            def __init__(self):
                nn.Module.__init__(self)
                self.maps=nn.ModuleList(nn.Linear(4,4) for _ in range(3))
                self.cells=nn.ModuleList(Cell() for _ in range(2))
                self.head=nn.ModuleList(nn.Linear(64,16,bias=False) for _ in range(3))
                self.register_buffer("center",torch.zeros(3,64))
                self.register_buffer("proj",torch.sin(torch.arange(256).reshape(4,64).float()/17))
                self.register_buffer("pos",torch.zeros(8,4))
                g=torch.Generator().manual_seed(9101)
                self.data=[torch.randn(2048,4,generator=g) for _ in range(3)]
                self.index_kinds=[]
            def feat(self,j,idx):
                self.index_kinds.append(type(idx))
                h=self.maps[j](self.data[j][idx])
                for cell in self.cells:h=cell(h)
                return h@self.proj
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(17);net=Manufactured().eval()
        def chunks(x,size):
            for i in range(0,len(x),size):yield x[i:i+size]
        namespace=dict(torch=torch,F=F,dev="cpu",chunks=chunks,__name__="original_cached_control")
        raw=Path("ORIGINAL_FUNCTIONS.py").read_bytes()
        S.execute_definitions(raw,dict(bytes=558,sha256="c15b9b5d177762b9e1cbc292aafd8f7d9a3a16ef6c0a9f00ace004bc45700241"),namespace,("objective","cached"))
        sets=[np.arange(2048,dtype="<i8") if numpy_indices else torch.arange(2048) for _ in range(3)]
        return net,namespace,sets

    def saved(self,m):return {k:v.detach().numpy().tobytes() for k,v in m.state_dict().items()}

    def invoke(self,m,ns,sets,seed=0,emit=lambda *x:None,budget=lambda:None):
        self.work,self.prefix={},[]
        return B.run_trial(m,ns,sets,seed,work=self.work,prefix=self.prefix,emit_snapshot=emit,budget=budget)

    def restored(self,m,before,ns,functions):
        self.assertEqual(self.saved(m),before)
        self.assertTrue(all(p.grad is None for p in m.parameters()))
        self.assertTrue(all(not x.training for x in m.modules()))
        self.assertTrue(all(ns[k]is f for k,f in functions.items()))
        self.assertTrue(self.work["whole_model_words_restored"])
        self.assertTrue(self.work["rng_restored"])
        self.assertTrue(self.work["temporary_hooks_removed"])

    def test_original_cached128_numpy_batches_and_snapshot_dev_are_separate(self):
        m,ns,sets=self.fixture();before=self.saved(m);functions={k:ns[k] for k in ("cached","objective","chunks")}
        emitted=[];outer_dev=[]
        def emit(step,state,_work):
            self.assertFalse(torch.is_grad_enabled());self.assertFalse(m.training)
            self.assertEqual(len(state),30);emitted.append(step)
            outer_dev.append(m(0,np.arange(32,dtype="<i8")).detach().numpy().tobytes())
            random.random();np.random.random();torch.rand(1)
        result=self.invoke(m,ns,sets,emit=emit)
        self.assertEqual(emitted,[0,32,128]);self.assertEqual(len(outer_dev),3)
        self.assertEqual(self.work["paired_rows_completed"],3056)
        self.assertEqual(self.work["optimizer_updates_completed"],128)
        for phase in ("grad","no_grad"):
            self.assertEqual(self.work[phase+"_forward_calls_completed"],1146)
            self.assertEqual(self.work[phase+"_forward_rows_completed"],9168)
        self.assertEqual(self.work["head_backward_entry_calls"],1146)
        steps=[x for x in self.prefix if x["kind"]=="STEP_COMPLETED"]
        self.assertEqual([x["step"] for x in steps if x["rows"]==8],[86])
        self.assertEqual(set(m.index_kinds),{np.ndarray})
        self.assertTrue(result["work"]["complete"])
        self.assertFalse(result["original_training_trajectory_reproduced"])
        self.restored(m,before,ns,functions)

    def test_partial_backward_budget_failure_is_not_zero_work(self):
        m,ns,sets=self.fixture(False);before=self.saved(m);functions={k:ns[k] for k in ("cached","objective","chunks")}
        def stop():
            if self.work.get("grad_forward_calls_completed",0)>=2:raise TimeoutError("micro budget")
        with self.assertRaisesRegex(TimeoutError,"micro budget"):
            self.invoke(m,ns,sets,seed=1,budget=stop)
        self.assertEqual(self.work["no_grad_forward_calls_completed"],9)
        self.assertEqual(self.work["grad_forward_calls_completed"],2)
        self.assertEqual(self.work["head_backward_entry_calls"],1)
        self.assertEqual(self.work["cached_calls_completed"],0)
        self.assertEqual(self.work["unresolved_original_cached_calls"],1)
        self.assertEqual(self.work["optimizer_updates_completed"],0)
        self.assertTrue(any(x["kind"]=="FAILED_PREFIX" for x in self.prefix))
        self.restored(m,before,ns,functions)

    def test_snapshot32_failure_keeps_complete30_state_and_restores_signed_zero(self):
        m,ns,sets=self.fixture();before=self.saved(m);functions={k:ns[k] for k in ("cached","objective","chunks")}
        def fail(step,state,_work):
            if step==32:
                m.center[0,0]=-0.0
                raise RuntimeError("snapshot sink failure")
        with self.assertRaisesRegex(RuntimeError,"snapshot sink"):
            self.invoke(m,ns,sets,seed=2,emit=fail)
        snaps=[x for x in self.prefix if x["kind"]=="SNAPSHOT"]
        self.assertEqual([x["step"] for x in snaps],[0,32])
        self.assertTrue(all(len(x["state"])==30 for x in snaps))
        self.assertEqual(self.work["optimizer_updates_completed"],32)
        self.assertFalse(self.work["complete"])
        self.restored(m,before,ns,functions)

    def test_existing_gradient_refuses_without_clearing_original_slot(self):
        m,ns,sets=self.fixture();p=next(m.parameters());p.grad=torch.ones_like(p);old=p.grad
        with self.assertRaisesRegex(ValueError,"gradients must be None"):self.invoke(m,ns,sets)
        self.assertIs(p.grad,old);self.assertEqual(self.prefix,[])


if __name__=="__main__":unittest.main()
