"""Manufactured real-Torch controls for caching and weight/optimizer rollback.

No actual checkpoint, market row, teacher, live service, or provider is used.
The original DecisionModel.forward runs on a tiny frozen manufactured encoder.
"""
import copy,types,unittest
from unittest import mock
import torch
from tensor_words import same_bits
from torch import nn
import cached_features as C
import bounded_arms as A
from original.resident_model import ResidentDecisionCell
from original.resident_price_input import RAW
from laya.common import DecisionModel

COUNTS={"manufactured_full_forward_attempts":0,"manufactured_full_forward_returned":0,"manufactured_adamw_calls":0}

class ManufacturedCell(ResidentDecisionCell):
    def forward(self,**batch):
        COUNTS["manufactured_full_forward_attempts"]+=1
        result=super().forward(**batch)
        COUNTS["manufactured_full_forward_returned"]+=1
        return result

def rows(count):
    return [{"sample_id":("%064x"%(i+1)),"horizon_sec":300,
             "outcome_receipt_digest":("%064x"%(i+1000)),
             "target_class":i%7,"teacher_probs":None,"manufactured_index":i}
            for i in range(count)]

def encoded(tokenizer,chosen,**kw):
    ids=torch.tensor([[r["manufactured_index"]%8,*range(1,8)] for r in chosen],dtype=torch.long)
    return {"input_ids":ids,"attention_mask":torch.ones_like(ids),
            "marker_pos":torch.tensor([list(range(1,8)) for _ in chosen]),
            "marker_mask":torch.ones((len(chosen),7),dtype=torch.bool),
            "qtype":torch.zeros(len(chosen),dtype=torch.long)}

class Encoder(nn.Module):
    def __init__(self):
        super().__init__();self.config=types.SimpleNamespace(hidden_size=768)
        self.embedding=nn.Embedding(8,768)
    def forward(self,input_ids,attention_mask):
        # An explicit manufactured distinction ensures the key cannot collapse
        # grad and no-grad contexts, even when real backend differences are rare.
        value=self.embedding(input_ids)
        if torch.is_grad_enabled():value=value+.125
        return types.SimpleNamespace(last_hidden_state=value)

def work():
    return {k:0 for k in ("full_forward_attempts","full_forward_rows_attempted",
        "full_forward_completed","cache_parity_checked","selected_full_verifications",
        "direct_svd_attempts","direct_svd_completed","proxy_gradient_steps",
        "neural_backward_attempts","neural_backward_completed","optimizer_steps_attempted",
        "optimizer_steps_completed","optimizer_steps_applied","optimizer_steps_rolled_back",
        "optimizer_exception_rollbacks")}

def fixture():
    torch.manual_seed(48151)
    model=DecisionModel(Encoder(),head_layers=0,n_act=2,dropout=0.)
    cell=ManufacturedCell(model,"0"*64)
    with torch.no_grad():cell.adapters["scorer.3"].B.fill_(.0001)
    saved=cell.trainable_state();events=[];artifacts={}
    def persist(name,tensors):
        if name in artifacts:raise AssertionError("overwritten control artifact")
        artifacts[name]={k:v.detach().clone() for k,v in tensors.items()}
        return {"bytes":sum(v.numel()*v.element_size() for v in tensors.values()),
                "sha256":"MANUFACTURED_IN_MEMORY_WRITER"}
    w=work();cache=C.Cache(cell,None,events.append,w,persist)
    return cell,cache,saved,events,artifacts,w

def same(a,b):
    return set(a)==set(b) and all(same_bits(a[n],b[n]) for n in a)

class Controls(unittest.TestCase):
    def setUp(self):
        self.encode=mock.patch.object(C,"encode_rows",side_effect=encoded);self.encode.start()
    def tearDown(self):self.encode.stop()

    def test_original_forward_cache_separates_grad_and_batch_shape(self):
        positive=torch.tensor(0.,dtype=torch.float32);negative=torch.tensor(-0.,dtype=torch.float32)
        self.assertFalse(same_bits(positive,negative))
        self.assertFalse(same_bits(positive,positive.double()))
        self.assertTrue(same_bits(positive,positive.clone()))
        cell,cache,saved,events,artifacts,w=fixture();r=rows(2)
        one=cache.capture(RAW,r[:1],False)
        grad=cache.capture(RAW,r[:1],True)
        pair=cache.capture(RAW,r,True)
        self.assertFalse(same_bits(one["m"],grad["m"]))
        self.assertEqual(len(cache.entries),3)
        self.assertEqual(w["full_forward_completed"],3)
        self.assertEqual(w["cache_parity_checked"],3)
        self.assertEqual(len(artifacts),3)
        with torch.no_grad():
            self.assertIs(cache.get(RAW,r[:1],False),one)
            with self.assertRaisesRegex(ValueError,"grad mode"):cache.get(RAW,r[:1],True)
            with self.assertRaises(KeyError):cache.get(RAW,r,False)

    def test_bad_cache_parity_retains_returned_original_tensors_and_cost(self):
        cell,cache,saved,events,artifacts,w=fixture();original=cell.forward
        def corrupt(**batch):
            price,act=original(**batch);price=price.clone();price[0,0]+=1.
            return price,act
        with mock.patch.object(cell,"forward",side_effect=corrupt):
            with self.assertRaisesRegex(ArithmeticError,"bitwise"):cache.capture(RAW,rows(1),False)
        self.assertEqual(w["full_forward_attempts"],1)
        self.assertEqual(w["full_forward_completed"],1)
        self.assertEqual(w["cache_parity_checked"],0)
        self.assertEqual(cache.entries,{})
        self.assertIn("original_price",artifacts["FEATURE_001.safetensors"])
        self.assertIn("act_input",artifacts["FEATURE_001.safetensors"])
        self.assertIn("replayed_price",artifacts["CACHE_REPLAY_FAILURE_001.safetensors"])
        self.assertGreaterEqual(events[0]["forward_self_cpu_seconds"],0.)
        self.assertTrue(events[0]["original_forward_returned"])

    def test_bad_selected_full_forward_retains_actual_and_expected(self):
        cell,cache,saved,events,artifacts,w=fixture();r=rows(1)
        cache.capture(RAW,r,False);original=cell.forward
        def corrupt(**batch):
            price,act=original(**batch);act=act.clone();act[0,0]+=1.
            return price,act
        with mock.patch.object(cell,"forward",side_effect=corrupt):
            with self.assertRaisesRegex(ArithmeticError,"full forward mismatch"):
                cache.full_verify(RAW,r,"MANUFACTURED")
        self.assertEqual(w["full_forward_completed"],2)
        self.assertEqual(w["selected_full_verifications"],0)
        self.assertEqual(set(artifacts["VERIFY_001.safetensors"]),
            {"expected_price","expected_act","actual_price","actual_act"})
        self.assertEqual(events[-1]["parity"],"FAILED")

    def test_partially_applied_optimizer_exception_restores_weights_and_state(self):
        cell,cache,saved,events,artifacts,w=fixture();r=rows(32)
        cache.capture(RAW,r[:2],True);failed=[];seen=[]
        original_step=torch.optim.AdamW.step
        def fail_after_real_update(optimizer,*args,**kwargs):
            seen.append(optimizer);COUNTS["manufactured_adamw_calls"]+=1;original_step(optimizer,*args,**kwargs)
            raise RuntimeError("MANUFACTURED_POST_UPDATE_FAILURE")
        with mock.patch.object(torch.optim.AdamW,"step",new=fail_after_real_update):
            with self.assertRaisesRegex(RuntimeError,"MANUFACTURED_POST_UPDATE_FAILURE"):
                A.train(cell,cache,RAW,r,True,{},w,events.append,
                        lambda state,reason:failed.append((copy.deepcopy(state),reason)))
        self.assertEqual(w["optimizer_steps_attempted"],1)
        self.assertEqual(w["optimizer_steps_completed"],0)
        self.assertEqual(w["optimizer_exception_rollbacks"],1)
        self.assertEqual(seen[0].state_dict()["state"],{})
        self.assertTrue(same(saved,cell.trainable_state()))
        self.assertTrue(any(not same(saved,state) for state,_ in failed))

    def test_norm_rejection_restores_adam_moments_before_next_batch(self):
        cell,cache,saved,events,artifacts,w=fixture();r=rows(32)
        cache.capture(RAW,r[:2],True);failed=[];seen=[];get=cache.get
        def first_pair_only(profile,pair,grad):
            if pair[0]["manufactured_index"]!=0:raise RuntimeError("STOP_AFTER_ONE_REJECTION")
            return get(profile,pair,grad)
        original_step=torch.optim.AdamW.step
        def observe(optimizer,*args,**kwargs):
            seen.append(optimizer);COUNTS["manufactured_adamw_calls"]+=1;return original_step(optimizer,*args,**kwargs)
        rejected={"within_profile":False,"manufactured_norm_gate":True}
        with mock.patch.object(cache,"get",side_effect=first_pair_only), \
             mock.patch.object(cell,"norm_report",return_value=rejected), \
             mock.patch.object(torch.optim.AdamW,"step",new=observe):
            with self.assertRaisesRegex(RuntimeError,"STOP_AFTER_ONE_REJECTION"):
                A.train(cell,cache,RAW,r,True,{},w,events.append,
                        lambda state,reason:failed.append((copy.deepcopy(state),reason)))
        self.assertEqual(w["optimizer_steps_attempted"],1)
        self.assertEqual(w["optimizer_steps_completed"],1)
        self.assertEqual(w["optimizer_steps_rolled_back"],1)
        self.assertEqual(w["optimizer_steps_applied"],0)
        self.assertEqual(seen[0].state_dict()["state"],{})
        self.assertTrue(same(saved,cell.trainable_state()))
        self.assertTrue(any(not same(saved,state) for state,_ in failed))

if __name__=="__main__":
    import json,resource,time
    torch.set_num_threads(2);torch.set_num_interop_threads(1)
    began=time.monotonic();cpu=time.process_time()
    tests=unittest.defaultTestLoader.loadTestsFromTestCase(Controls)
    result=unittest.TextTestRunner(verbosity=2).run(tests)
    print(json.dumps({"schema":"hepta-laya-cached-head-driver-controls-v1",
        "tests":result.testsRun,"failures":len(result.failures),"errors":len(result.errors),
        "self_cpu_seconds":time.process_time()-cpu,"wall_seconds":time.monotonic()-began,
        "original_checkpoint_reads":0,"original_dataset_reads":0,"original_model_forwards":0,
        "actual_manufactured_counts":COUNTS}))
    raise SystemExit(0 if result.wasSuccessful() else 1)
