"""Only new decorated-collect regression controls; original five are not rerun."""
import functools,json,sys,unittest
from pathlib import Path
import torch
import model_source as S
import v2_fixture as old

class DecoratedCollectControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        old.CachedEvaluationControls.setUpClass()
        cls.work_records=old.CachedEvaluationControls.work_records
        cls.wrapper_observation={}
    def fixture(self):
        h=old.CachedEvaluationControls("test_original_one_and_five_caption_labels_metrics_work_and_restoration")
        m,ns,sets,features,binding=h.fixture()
        p=json.loads(Path("PROTOCOL.json").read_bytes())
        records=S.execute_definitions(Path("ORIGINAL_DECORATED_EVAL_FUNCTIONS.py").read_bytes(),
            p["decorated_eval_functions"],ns,("collect","rank","six"))
        self.assertEqual({x["name"]:x["decorators"] for x in records["definitions"]},{"collect":1,"rank":0,"six":0})
        return h,m,ns,sets,features,binding
    def test_original_decorated_collect_invoked_and_restored(self):
        h,m,ns,sets,features,binding=self.fixture();saved=h.saved(m,ns)
        wrapper=ns["collect"];body=wrapper.__wrapped__
        seen={"wrapper_calls":0,"original_body_calls":0,"body_grad_disabled":True}
        def observe(frame,event,arg):
            if event=="call" and frame.f_code is wrapper.__code__ and frame.f_locals.get("func")is body:
                seen["wrapper_calls"]+=1
            if event=="call" and frame.f_code is body.__code__:
                seen["original_body_calls"]+=1
                seen["body_grad_disabled"] &= not torch.is_grad_enabled()
        previous=sys.getprofile()
        try:
            sys.setprofile(observe)
            out=h.invoke(m,ns,sets,features,binding)
        finally:sys.setprofile(previous)
        self.assertEqual(seen,{"wrapper_calls":1,"original_body_calls":1,"body_grad_disabled":True})
        self.__class__.wrapper_observation=dict(seen)
        self.assertEqual(h.work["collect_namespace_contract"],"single_original_torch_no_grad_wrapper")
        self.assertEqual((h.work["head_calls_completed"],h.work["rank_calls_completed"],
                          h.work["rank_score_entries_completed"]),(16,6,112000))
        self.assertEqual(out["mean_r10"],1.)
        h.restored(m,ns,saved)
    def test_foreign_spoof_wrong_context_and_extra_wrapper_refused_before_work(self):
        for kind in ("foreign_namespace","spoof","enable_grad","nested","wrapped_mismatch"):
            with self.subTest(kind=kind):
                h,m,ns,sets,features,binding=self.fixture();body=ns["collect"].__wrapped__
                if kind=="foreign_namespace":
                    other=dict(ns);exec("def collect(*args,**kwargs): raise AssertionError('foreign body')",other)
                    replacement=torch.no_grad()(other["collect"])
                elif kind=="spoof":
                    @functools.wraps(body)
                    def replacement(*args,**kwargs):return body(*args,**kwargs)
                elif kind=="enable_grad":replacement=torch.enable_grad()(body)
                elif kind=="nested":replacement=torch.no_grad()(ns["collect"])
                else:
                    replacement=torch.no_grad()(body);replacement.__wrapped__=lambda:None
                ns["collect"]=replacement;saved=h.saved(m,ns)
                with self.assertRaises(ValueError):h.invoke(m,ns,sets,features,binding)
                self.assertEqual(h.work,{});self.assertEqual(h.prefix,[])
                self.assertEqual(h.state(m),saved["state"]);self.assertEqual(m.encoder_attempts,0)
                self.assertTrue(all(ns[k]is v for k,v in saved["functions"].items()))
                self.assertNotIn("feat",vars(m));self.assertNotIn("forward",vars(m))
if __name__=="__main__":unittest.main()
