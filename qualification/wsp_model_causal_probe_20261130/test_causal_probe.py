"""Manufactured buffers/data only; original public feat/series expressions."""
import math
import os
from pathlib import Path
from types import MethodType
import unittest
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
import model_source as S
import causal_probe as C


class CausalControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw=Path(os.environ["WSP_PUBLIC_CLASS_EXCERPT"]).read_bytes()
        cls.space=dict(nn=nn,F=F,torch=torch,np=np,math=math,dev="cpu",
            Phi=lambda x:.5*torch.erfc(-x/math.sqrt(2)),__name__="manufactured_causal")
        S.execute_definitions(raw,dict(bytes=5293,
            sha256="ea507144a8a10db71fe2692d9845c966a297f8ff6cff0801dc450a226f0faec6"),
            cls.space,("Mix","ScaleNet"))
        torch.set_num_threads(1)

    def model(self):
        Mix,ScaleNet=self.space["Mix"],self.space["ScaleNet"]
        class Cell(Mix):
            def __init__(self):
                nn.Module.__init__(self);self.kind="full";self.w=2;self.use_fused=False
                self.inp=nn.Linear(2,4);self.fb=nn.Linear(2,4)
                for name,value in (("at",torch.linspace(.01,.12,12)),
                    ("edges",torch.arange(12)*.1),("equity",torch.linspace(.1,1.2,12)),
                    ("loss",torch.linspace(1.2,.1,12)),("reset",torch.eye(12)[4])):
                    self.register_buffer(name,value.float())
                with torch.no_grad():
                    self.inp.weight.fill_(.05);self.inp.bias.fill_(.01)
                    self.fb.weight.fill_(.2);self.fb.bias.zero_()
        class Manufactured(ScaleNet):
            def __init__(self):
                nn.Module.__init__(self);self.kind="full"
                self.maps=nn.ModuleList(nn.Linear(c,2) for c in (48,48,7))
                self.cells=nn.ModuleList(Cell() for _ in range(2))
                self.register_buffer("proj",torch.arange(256,dtype=torch.float32).reshape(4,64)/1000)
                with torch.no_grad():
                    for m in self.maps:m.weight.fill_(.01);m.bias.zero_()
        self.space["B"]=[torch.full((32,8,c),.1*(j+1)) for j,c in enumerate((48,48,7))]
        self.space["M"]=[None,None,None]
        return Manufactured().eval(),[torch.arange(32) for _ in range(3)]

    def run_probe(self,model,sets,emit=lambda *args:None):
        self.work,self.prefix={},[]
        with torch.no_grad():
            return C.causal_probe(model,sets,work=self.work,prefix=self.prefix,emit=emit,budget=lambda:None)

    def snapshot(self,m):
        return {k:v.detach().numpy().tobytes() for k,v in m.state_dict().items()}

    def test_original_series_three_fixed_probes_and_complete_model_restore(self):
        m,sets=self.model();before=self.snapshot(m)
        sets=[np.arange(32,dtype="<i8") for _ in range(3)]
        result=self.run_probe(m,sets)
        self.assertEqual(len(result["reports"]),18)
        self.assertTrue(all(x["required_prefix_unchanged"] for x in result["reports"]))
        self.assertTrue(all(x["intervention_nonempty"] for x in result["reports"]))
        self.assertEqual((self.work["feature_calls_completed"],self.work["feature_rows_completed"]),(3,96))
        self.assertEqual((self.work["baseline_series_completed"],self.work["intervention_series_completed"]),(6,18))
        self.assertEqual(self.work["series_neuron_tick_units_completed"],24*32*8*2)
        self.assertEqual(self.snapshot(m),before)
        self.assertTrue(self.work["whole_model_words_restored"])
        self.assertTrue(all("series" not in vars(c) and not c.inp._forward_hooks for c in m.cells))
        self.assertFalse(result["original_source_and_checkpoint_authenticated_here"])

    def test_no_hit_manufactured_transport_is_inconclusive_not_positive(self):
        m,sets=self.model()
        cell=m.cells[0]
        with torch.no_grad():
            cell.inp.weight.zero_();cell.inp.bias.zero_()
            cell.fb.weight.zero_();cell.fb.bias.zero_()
        def no_hit(_cell,drift):
            n,w=drift.shape
            K=torch.eye(12).expand(n,w,12,12)
            return K,torch.zeros(n,w,12),K
        cell.transport=MethodType(no_hit,cell)
        result=self.run_probe(m,sets)
        rows=[x for x in result["reports"] if x["cell"]==0]
        self.assertEqual(len(rows),9)
        self.assertTrue(all(x["status"]=="INCONCLUSIVE_NO_FINAL_STATE_WORD_CHANGE" for x in rows))
        self.assertTrue(all(not x["later_mark_change_observed"] for x in rows))

    def test_reset_output_sink_failure_retains_prefix_and_restores_everything(self):
        m,sets=self.model();before=self.snapshot(m)
        def stop(record,_work):
            if record["kind"]=="INTERVENTION_RETURN" and record["intervention"]=="RESET_RELEASE":
                raise RuntimeError("manufactured reset sink failure")
        with self.assertRaisesRegex(RuntimeError,"reset sink"):
            self.run_probe(m,sets,stop)
        self.assertEqual(self.snapshot(m),before)
        self.assertEqual(sum(x["kind"]=="COMPARISON" for x in self.prefix),2)
        self.assertEqual(self.prefix[-1]["intervention"],"RESET_RELEASE")
        self.assertEqual(self.work["intervention_series_completed"],3)
        self.assertTrue(self.work["instance_series_restored"])
        self.assertTrue(self.work["projection_hooks_removed"])
        self.assertFalse(self.work["complete"])

    def test_fused_precondition_refuses_before_feature_call(self):
        m,sets=self.model();m.cells[0].use_fused=True;calls=[]
        def forbidden(*_args):calls.append(1);raise AssertionError("no feature call")
        m.feat=forbidden
        with self.assertRaisesRegex(ValueError,"full/unfused"):
            self.run_probe(m,sets)
        self.assertEqual(calls,[])
        self.assertEqual(self.prefix,[])

    def test_unexpected_parameter_mutation_is_restored_and_rejected(self):
        for kind in ("parameter","training_mode"):
            with self.subTest(kind=kind):
                m,sets=self.model();before=self.snapshot(m)
                modes=[(module,module.training) for module in m.modules()]
                def damage(record,_work):
                    if record["kind"]=="COMPARISON":
                        if kind=="parameter":m.maps[0].weight[0,0]+=1
                        else:m.cells[1].training=True
                        raise RuntimeError("manufactured mutation")
                with self.assertRaisesRegex(RuntimeError,"preserve the full original model"):
                    self.run_probe(m,sets,damage)
                self.assertEqual(self.snapshot(m),before)
                self.assertTrue(all(module.training==mode for module,mode in modes))
                self.assertTrue(self.work["unexpected_model_mutation"])
                self.assertTrue(self.work["whole_model_words_restored"])
                self.assertTrue(self.work["training_modes_restored"])
                self.assertEqual(self.work["training_modes_unchanged"],kind=="parameter")
                self.assertFalse(self.work["complete"])


if __name__=="__main__":unittest.main()
