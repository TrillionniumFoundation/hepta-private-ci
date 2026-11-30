"""Manufactured F32 cache controls using the original public ScaleNet forward."""
import math
import os
from pathlib import Path
from types import MethodType
import unittest
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
import feature_cache as C
import model_source as S

COLLECT = """@torch.no_grad()
def collect(net,sets,use_head):
 return [torch.cat([(net(j,b) if use_head else net.feat(j,b)) for b in chunks(k,32)]) for j,k in enumerate(sets)]
def chunks(x,size):
 for i in range(0,len(x),size):yield x[i:i+size]
"""
namespace = dict(torch=torch)
exec(compile(COLLECT, "manufactured-collect-contract.py", "exec"), namespace)
collect = namespace["collect"]


class CacheControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = Path(os.environ["WSP_PUBLIC_CLASS_EXCERPT"]).read_bytes()
        space = dict(torch=torch, nn=nn, F=F, np=np, math=math, __name__="original_class_control")
        S.execute_definitions(raw, dict(bytes=5293,
            sha256="ea507144a8a10db71fe2692d9845c966a297f8ff6cff0801dc450a226f0faec6"),
            space, ("Mix", "ScaleNet"))
        cls.original = space["ScaleNet"]
        torch.set_num_threads(1)

    def model(self, n=65):
        original = self.original
        class Manufactured(original):
            def __init__(self):
                nn.Module.__init__(self)
                self.head = nn.ModuleList(nn.Linear(64,16,bias=False) for _ in range(3))
                self.register_buffer("center",torch.arange(192,dtype=torch.float32).reshape(3,64)/100)
                self.features = [torch.sin(torch.arange(n*64,dtype=torch.float32).reshape(n,64)/97+j) for j in range(3)]
                self.features[0][0,0] = -0.0
                self.feature_invocations = 0;self.index_kinds=[]
                with torch.no_grad():
                    for j,h in enumerate(self.head):
                        h.weight.copy_(torch.cos(torch.arange(1024,dtype=torch.float32).reshape(16,64)/17+j))
                    self.head[0].weight[0].zero_()
            def feat(self,j,idx):
                self.feature_invocations += 1;self.index_kinds.append(type(idx))
                return self.features[j][idx]
        m=Manufactured().eval()
        return m,[torch.arange(n) for _ in range(3)]

    def run_cache(self,m,sets,fn=collect,emit=lambda *args:None,budget=lambda:None):
        work,prefix={},[]
        self.work,self.prefix=work,prefix
        with torch.no_grad():
            return C.cache_and_replay(m,sets,fn,work=work,prefix=prefix,emit=emit,budget=budget)

    def test_original_forward_same32_complete_words_one_encoder_pass(self):
        m,sets=self.model()
        previous=m.feat
        m.feat=MethodType(lambda model,j,idx:previous(j,idx),m)
        saved=m.feat
        result=self.run_cache(m,sets)
        self.assertTrue(result["same_chunk32_original_head_bit_parity"])
        self.assertIs(m.feat,saved)
        self.assertEqual(m.feature_invocations,9)
        self.assertEqual((self.work["feature_rows_completed"],self.work["stock_head_rows_completed"],
                          self.work["replay_head_rows_completed"]),(195,195,195))
        self.assertEqual(self.work["original_collect_calls_completed"],2)
        self.assertEqual(len(self.prefix),27)
        for j in range(3):
            self.assertEqual(result["features"][j].tobytes(),m.features[j].numpy().tobytes())
        self.assertEqual(int(result["features"][0].view(np.uint32)[0,0]),0x80000000)
        self.assertTrue(self.work["complete"])
        self.assertFalse(result["source_and_checkpoint_authenticated_here"])

    def test_unequal_held_views_use_their_original_lengths_without_replication(self):
        m,_=self.model(175)
        sets=[np.arange(n,dtype="<i8") for n in (35,175,175)]
        result=self.run_cache(m,sets)
        self.assertEqual(result["view_rows"],[35,175,175])
        self.assertEqual([len(x) for x in result["features"]],[35,175,175])
        self.assertEqual([len(x) for x in result["embeddings"]],[35,175,175])
        self.assertEqual(m.feature_invocations,14)
        self.assertEqual(m.index_kinds,[np.ndarray]*14)
        self.assertEqual((self.work["feature_rows_completed"],self.work["stock_head_rows_completed"],
                          self.work["replay_head_rows_completed"]),(385,385,385))
        for j,indices in enumerate(sets):
            self.assertEqual(result["features"][j].tobytes(),m.features[j][indices].numpy().tobytes())

    def test_third_view_head_failure_retains_two_embeddings_and_third_feature(self):
        m,sets=self.model(32)
        def fail(_x):raise RuntimeError("manufactured third-view head failure")
        m.head[2].forward=fail
        with self.assertRaisesRegex(RuntimeError,"third-view"):
            self.run_cache(m,sets)
        self.assertNotIn("feat",vars(m))
        self.assertEqual([r["view"] for r in self.prefix if r["kind"]=="EMBEDDING_RETURN"],[0,1])
        self.assertEqual([r["view"] for r in self.prefix if r["kind"]=="FEATURE_RETURN"],[0,1,2])
        self.assertEqual((self.work["stock_head_calls_attempted"],self.work["stock_head_calls_completed"]),(3,2))
        self.assertFalse(self.work["complete"])

    def test_numeric_equal_signed_zero_change_in_collect_is_rejected(self):
        m,sets=self.model(32);calls=[]
        def altered(net,indices,use_head):
            output=collect(net,indices,use_head);calls.append(1)
            if len(calls)==2:
                output[0]=output[0].clone()
                self.assertEqual(float(output[0][0,0]),0.0)
                output[0][0,0]=0.0 if bool(torch.signbit(output[0][0,0])) else -0.0
            return output
        with self.assertRaisesRegex(ValueError,"collect concatenation"):
            self.run_cache(m,sets,altered)
        self.assertNotIn("feat",vars(m))
        self.assertEqual(m.feature_invocations,3)
        self.assertFalse(self.work["complete"])

    def test_nonoriginal_chunk31_refuses_before_encoder(self):
        m,sets=self.model(65)
        def wrong(net,indices,use_head):return [net(0,indices[0][:31])]
        with self.assertRaisesRegex(ValueError,"ordered32"):
            self.run_cache(m,sets,wrong)
        self.assertEqual(self.work["feature_calls_attempted"],0)
        self.assertNotIn("feat",vars(m))

    def test_sink_failure_after_feature_preserves_prefix_before_head(self):
        m,sets=self.model(32)
        def stop(_record,_work):raise RuntimeError("manufactured sink failure")
        with self.assertRaisesRegex(RuntimeError,"sink failure"):
            self.run_cache(m,sets,emit=stop)
        self.assertEqual([x["kind"] for x in self.prefix],["FEATURE_RETURN"])
        self.assertEqual(self.work["feature_calls_completed"],1)
        self.assertEqual(self.work["stock_head_calls_attempted"],0)
        self.assertNotIn("feat",vars(m))
        self.assertFalse(self.work["complete"])


if __name__=="__main__":unittest.main()
