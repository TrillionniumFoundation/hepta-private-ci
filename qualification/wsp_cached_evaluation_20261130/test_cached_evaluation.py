"""Manufactured cached-readout controls; no private model, data, or encoder."""
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import random
import unittest
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
import feature_cache as C
import model_source as S
import cached_evaluation as E

class CachedEvaluationControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw=Path(os.environ["WSP_PUBLIC_CLASS_EXCERPT"]).read_bytes()
        ns=dict(nn=nn,F=F,torch=torch,np=np,math=math,__name__="original_public_forward")
        S.execute_definitions(raw,dict(bytes=5293,sha256="ea507144a8a10db71fe2692d9845c966a297f8ff6cff0801dc450a226f0faec6"),ns,("Mix","ScaleNet"))
        cls.original=ns["ScaleNet"];cls.work_records=[];torch.set_num_threads(1)
    def fixture(self,n=40,mult=5):
        original=self.original
        class Cell(nn.Module):
            def __init__(self):
                super().__init__();self.inp=nn.Linear(4,4);self.fb=nn.Linear(4,4)
                for k in ("at","edges","equity","loss","reset"):self.register_buffer(k,torch.zeros(12))
        class Manufactured(original):
            def __init__(self):
                nn.Module.__init__(self)
                self.maps=nn.ModuleList(nn.Linear(4,4) for _ in range(3));self.cells=nn.ModuleList(Cell() for _ in range(2))
                self.head=nn.ModuleList(nn.Linear(64,16,bias=False) for _ in range(3))
                self.register_buffer("center",torch.zeros(3,64));self.register_buffer("proj",torch.zeros(4,64));self.register_buffer("pos",torch.zeros(8,4))
                self.encoder_attempts=0
            def feat(self,j,idx):
                self.encoder_attempts+=1
                raise AssertionError("original encoder must never run")
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(17);net=Manufactured().eval()
        with torch.no_grad():
            for h in net.head:h.weight.zero_();h.weight[:,:16].copy_(torch.eye(16))
        net.cells[0].train(True)  # Heterogeneous input modes must be restored.
        def chunks(x,size):
            for i in range(0,len(x),size):yield x[i:i+size]
        ns=dict(np=np,torch=torch,dev="cpu",chunks=chunks,__name__="original_rank_control")
        raw=Path("ORIGINAL_EVAL_FUNCTIONS.py").read_bytes()
        protocol=json.loads(Path("PROTOCOL.json").read_bytes())
        S.execute_definitions(raw,protocol["original_eval_functions"],ns,("collect","rank","six"))
        base=np.arange(n,dtype="<i8")+1000
        caps=(5*base[:,None]+np.arange(mult,dtype="<i8")[None,:]).reshape(-1)
        sets=[base.copy(),caps.copy(),caps.copy()]
        angles=np.arange(n)*2*np.pi/n
        z=np.zeros((n,64),dtype="<f4");z[:,0]=np.cos(angles);z[:,1]=np.sin(angles)
        features=[z,np.repeat(z,mult,axis=0),np.repeat(z,mult,axis=0)]
        cache=dict(schema="manufactured-indexed-cache",indices=[C.identity(x) for x in sets],
                   features_pins=[C.identity(x) for x in features])
        raw=json.dumps(cache,sort_keys=True,separators=(",",":")).encode()
        binding=dict(indices=cache["indices"],features=cache["features_pins"],receipt_sha256=hashlib.sha256(raw).hexdigest())
        return net,ns,sets,features,binding
    def state(self,m):return {k:(tuple(v.shape),v.detach().numpy().tobytes()) for k,v in m.state_dict().items()}
    def saved(self,m,ns):
        return dict(state=self.state(m),modes=[(x,x.training) for x in m.modules()],
            functions={k:ns[k] for k in ("collect","six","rank","chunks")},python=random.getstate(),
            numpy=np.random.get_state(),torch=torch.get_rng_state().clone())
    def invoke(self,m,ns,sets,features,binding,emit=lambda *a:None):
        self.work,self.prefix={},[]
        try:return E.evaluate_cached(m,ns,sets,features,cache_binding=binding,
                work=self.work,prefix=self.prefix,emit=emit,budget=lambda:None)
        finally:self.__class__.work_records.append(dict(self.work))
    def restored(self,m,ns,old):
        self.assertEqual(self.state(m),old["state"])
        self.assertTrue(all(x.training==mode for x,mode in old["modes"]))
        self.assertTrue(all(ns[k]is v for k,v in old["functions"].items()))
        self.assertNotIn("feat",vars(m));self.assertNotIn("forward",vars(m))
        self.assertEqual(m.encoder_attempts,0);self.assertTrue(all(p.grad is None for p in m.parameters()))
        self.assertEqual(random.getstate(),old["python"])
        actual=np.random.get_state();self.assertEqual(actual[0],old["numpy"][0])
        np.testing.assert_array_equal(actual[1],old["numpy"][1]);self.assertEqual(actual[2:],old["numpy"][2:])
        self.assertTrue(torch.equal(torch.get_rng_state(),old["torch"]))
        for key in ("model_words_restored","namespace_restored","feature_method_restored","rng_restored"):
            self.assertTrue(self.work[key])
    def test_original_one_and_five_caption_labels_metrics_work_and_restoration(self):
        for mult in (1,5):
            with self.subTest(mult=mult):
                m,ns,sets,features,binding=self.fixture(mult=mult);old=self.saved(m,ns)
                def sink(_record,_work):random.random();np.random.random();torch.rand(1)
                out=self.invoke(m,ns,sets,features,binding,emit=sink)
                self.assertTrue(out["work"]["complete"]);self.assertEqual(out["original_collect_calls"],1)
                self.assertEqual(out["original_six_calls"],1);self.assertEqual(out["mean_r10"],1.)
                directions=out["original_six_summary"]["directions"]
                repeated_mrr=float(np.asarray([1/k for k in range(1,mult+1)],dtype="<f4").mean(dtype=np.float64))
                for role in ("it","ti","ia","ai"):
                    self.assertEqual(directions[role][:3],[1.,1.,1.])
                for role in ("at","ta"):
                    self.assertAlmostEqual(directions[role][0],1/mult,places=14)
                    self.assertEqual(directions[role][1],1.)
                    self.assertAlmostEqual(directions[role][2],repeated_mrr,places=14)
                self.assertAlmostEqual(out["mean_mrr"],(4+2*repeated_mrr)/6,places=14)
                n=[len(x) for x in sets]
                self.assertEqual(self.work["head_calls_completed"],sum((x+31)//32 for x in n))
                self.assertEqual(self.work["head_rows_completed"],sum(n))
                self.assertEqual(self.work["rank_query_rows_completed"],2*sum(n))
                self.assertEqual(self.work["rank_score_entries_completed"],2*(n[0]*n[1]+n[0]*n[2]+n[1]*n[2]))
                self.assertEqual(self.work["rank_chunks_completed"],2*sum((x+179)//180 for x in n))
                self.assertEqual([r["role"] for r in out["direction_work"]],["it","ti","ia","ai","at","ta"])
                self.assertTrue(all(a.shape==(40,4) and a.dtype==np.dtype("<f8") for a in out["direction_arrays"].values()))
                self.assertFalse(out["source_cache_current_trunk_and_pairing_authenticated_here"])
                self.restored(m,ns,old)
    def test_sealed_cache_association_and_preexisting_grad_refuse_before_work(self):
        for kind in ("indices_reordered","features_reordered","duplicate_indices","wrong_feature_pin","bad_receipt","grad"):
            with self.subTest(kind=kind):
                m,ns,sets,features,binding=self.fixture();old=self.state(m)
                saved_grad=None
                if kind=="indices_reordered":sets[0]=sets[0][::-1].copy()
                if kind=="features_reordered":features[0]=features[0][::-1].copy()
                if kind=="duplicate_indices":sets[0][1]=sets[0][0]
                if kind=="wrong_feature_pin":binding=copy.deepcopy(binding);binding["features"][0]["sha256"]="0"*64
                if kind=="bad_receipt":binding=copy.deepcopy(binding);binding["receipt_sha256"]="not-a-sha"
                if kind=="grad":
                    parameter=next(m.parameters());parameter.grad=torch.ones_like(parameter);saved_grad=parameter.grad
                with self.assertRaises(ValueError):self.invoke(m,ns,sets,features,binding)
                self.assertEqual(self.work,{});self.assertEqual(self.prefix,[]);self.assertEqual(self.state(m),old)
                self.assertEqual(m.encoder_attempts,0)
                if kind=="grad":self.assertIs(parameter.grad,saved_grad)
    def test_partial_second_direction_failure_retains_complete_prefix_and_restores(self):
        m,ns,sets,features,binding=self.fixture();old=self.saved(m,ns)
        def sink(record,_work):
            if record["kind"]=="DIRECTION_METRICS" and record["role"]=="ti":
                random.random();np.random.random();torch.rand(1);raise RuntimeError("second direction sink failure")
        with self.assertRaisesRegex(RuntimeError,"second direction sink"):
            self.invoke(m,ns,sets,features,binding,emit=sink)
        self.assertFalse(self.work["complete"]);self.assertEqual(self.work["collect_calls_completed"],1)
        self.assertEqual(self.work["rank_calls_completed"],2);self.assertEqual(self.work["rank_chunks_completed"],3)
        self.assertEqual(self.work["unresolved_six_calls"],1);self.assertEqual(self.work["unresolved_rank_calls"],0)
        self.assertEqual([r["role"] for r in self.prefix if r["kind"]=="DIRECTION_METRICS"],["it","ti"])
        self.assertEqual(len([r for r in self.prefix if r["kind"]=="EMBEDDING_RETURN"]),16)
        self.restored(m,ns,old)
    def test_signed_zero_and_trunk_mutation_is_rejected_then_every_state_word_restored(self):
        m,ns,sets,features,binding=self.fixture();old=self.saved(m,ns)
        def sink(_record,_work):
            m.center[0,0]=-0.;m.maps[0].weight[0,0]=.25
            raise RuntimeError("mutating sink")
        with self.assertRaisesRegex(RuntimeError,"read-only/restoration"):
            self.invoke(m,ns,sets,features,binding,emit=sink)
        self.assertFalse(self.work["model_words_unchanged_before_restore"])
        self.assertFalse(self.work["complete"]);self.assertEqual(self.work["head_calls_completed"],1)
        self.assertTrue(any(r["kind"]=="FAILED_PREFIX" and r["work"]["failure_message"]=="mutating sink" for r in self.prefix))
        self.restored(m,ns,old)
    def test_sink_model_call_is_rejected_without_running_encoder(self):
        m,ns,sets,features,binding=self.fixture();old=self.saved(m,ns)
        def sink(_record,_work):m(0,sets[0][:1])
        with self.assertRaisesRegex(ValueError,"serialization-only"):
            self.invoke(m,ns,sets,features,binding,emit=sink)
        self.assertEqual(self.work["head_calls_completed"],1);self.assertEqual(self.work["rank_calls_attempted"],0)
        self.restored(m,ns,old)

if __name__=="__main__":unittest.main()
