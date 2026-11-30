"""Manufactured complete-state controls for original cached head-only optimization."""
import hashlib,math,os,random,unittest
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
import model_source as S
import head_bp as B

class HeadBPControls(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  raw=Path(os.environ["WSP_PUBLIC_CLASS_EXCERPT"]).read_bytes()
  space=dict(nn=nn,F=F,torch=torch,np=np,math=math,__name__="original_public_forward")
  S.execute_definitions(raw,dict(bytes=5293,sha256="ea507144a8a10db71fe2692d9845c966a297f8ff6cff0801dc450a226f0faec6"),space,("Mix","ScaleNet"))
  cls.original=space["ScaleNet"];cls.work_records=[];cls.reference_updates=0;torch.set_num_threads(1)
 def fixture(self):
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
    raise AssertionError("manufactured encoder must never run in frozen-head phase")
  with torch.random.fork_rng(devices=[]):
   torch.manual_seed(17);net=Manufactured().eval()
  def chunks(x,size):
   for i in range(0,len(x),size):yield x[i:i+size]
  ns=dict(torch=torch,F=F,dev="cpu",chunks=chunks,__name__="original_cached_control")
  raw=Path("ORIGINAL_FUNCTIONS.py").read_bytes()
  S.execute_definitions(raw,dict(bytes=558,sha256="c15b9b5d177762b9e1cbc292aafd8f7d9a3a16ef6c0a9f00ace004bc45700241"),ns,("objective","cached"))
  sets=[np.arange(2048,dtype="<i8") for _ in range(3)]
  rng=np.random.default_rng(418);features=[rng.normal(size=(2048,64)).astype("<f4") for _ in range(3)]
  return net,ns,sets,features
 def saved(self,m):return {k:v.detach().numpy().tobytes() for k,v in m.state_dict().items()}
 def invoke(self,m,ns,sets,features,seed=0,emit=lambda *a:None,budget=lambda:None):
  self.work,self.prefix={},[]
  try:return B.run_trial(m,ns,sets,features,seed,work=self.work,prefix=self.prefix,emit_snapshot=emit,budget=budget)
  finally:self.__class__.work_records.append(dict(self.work))
 def restored(self,m,before,ns,functions):
  self.assertEqual(self.saved(m),before)
  self.assertTrue(all(p.grad is None for p in m.parameters()))
  self.assertTrue(all(not x.training for x in m.modules()))
  self.assertTrue(all(ns[k]is f for k,f in functions.items()))
  self.assertTrue(self.work["whole_model_words_restored"]);self.assertTrue(self.work["rng_restored"])
  self.assertTrue(self.work["temporary_hooks_removed"]);self.assertTrue(self.work["original_feature_method_restored"])
  self.assertEqual(m.encoder_attempts,0);self.assertNotIn("feat",vars(m))
 def test_fixed128_head_trial_keeps_complete_trunk_and_restores(self):
  m,ns,sets,features=self.fixture();before=self.saved(m);functions={k:ns[k] for k in ("cached","objective","chunks")}
  seen=[];feature_pins=[hashlib.sha256(x.tobytes()).hexdigest() for x in features]
  def emit(step,state,_work):
   self.assertEqual(len(state),30);self.assertFalse(torch.is_grad_enabled());seen.append(step)
   for k,v in state.items():
    if not k.startswith("head."):self.assertEqual(v.tobytes(),before[k])
   if step==128:self.assertTrue(any(state[k].tobytes()!=before[k] for k in state if k.startswith("head.")))
   random.random();np.random.random();torch.rand(1)
  result=self.invoke(m,ns,sets,features,emit=emit)
  self.assertEqual(seen,[0,32,128]);self.assertTrue(result["work"]["complete"])
  self.assertEqual(self.work["paired_rows_completed"],3056);self.assertEqual(self.work["optimizer_updates_completed"],128)
  for phase in ("grad","no_grad"):
   self.assertEqual(self.work[phase+"_forward_calls_completed"],1146);self.assertEqual(self.work[phase+"_forward_rows_completed"],9168)
  self.assertEqual(self.work["head_backward_entry_calls"],1146)
  self.assertEqual(self.work["frozen_feature_reads"],2292);self.assertEqual(self.work["frozen_feature_rows"],18336)
  self.assertEqual([x["step"] for x in self.prefix if x["kind"]=="STEP_COMPLETED" and x["rows"]==8],[86])
  self.assertEqual([hashlib.sha256(x.tobytes()).hexdigest() for x in features],feature_pins)
  self.restored(m,before,ns,functions)
 def test_first_update_matches_independent_direct_contrastive_loss(self):
  m,ns,sets,features=self.fixture();ref,refns,_sets,_features=self.fixture()
  before=self.saved(m);functions={k:ns[k] for k in ("cached","objective","chunks")}
  positions=torch.randperm(2048,generator=torch.Generator().manual_seed(0))[:24]
  opt=torch.optim.AdamW(list(ref.head.parameters()),lr=.002,betas=(.9,.999),eps=1e-8,weight_decay=.01,foreach=False)
  vectors=[]
  for j in range(3):
   z=torch.from_numpy(features[j])[positions]
   vectors.append(torch.cat([F.normalize(ref.head[j](z[k:k+8]-ref.center[j]),dim=1,eps=1e-7) for k in range(0,24,8)]))
  loss=refns["objective"](vectors);loss.backward()
  torch.nn.utils.clip_grad_norm_(list(ref.head.parameters()),1.,error_if_nonfinite=True,foreach=False);opt.step();self.__class__.reference_updates+=1
  got=[]
  def stop():
   if self.work.get("optimizer_updates_completed")==1:
    got.extend(h.weight.detach().clone() for h in m.head);raise TimeoutError("after first actual head update")
  with self.assertRaisesRegex(TimeoutError,"first actual"):self.invoke(m,ns,sets,features,budget=stop)
  self.assertEqual(len(got),3)
  for a,h in zip(got,ref.head):torch.testing.assert_close(a,h.weight,atol=4e-6,rtol=2e-5)
  self.assertEqual(self.work["optimizer_updates_completed"],1)
  self.restored(m,before,ns,functions)
 def test_snapshot_failure_restores_trunk_center_and_signed_zero(self):
  m,ns,sets,features=self.fixture();before=self.saved(m);functions={k:ns[k] for k in ("cached","objective","chunks")}
  def fail(step,state,_work):
   if step==32:
    m.center[0,0]=-0.;m.maps[0].weight[0,0]=.25
    raise RuntimeError("snapshot sink failed")
  with self.assertRaisesRegex(RuntimeError,"snapshot sink"):self.invoke(m,ns,sets,features,seed=2,emit=fail)
  self.assertEqual([x["step"] for x in self.prefix if x["kind"]=="SNAPSHOT"],[0,32])
  self.assertEqual(self.work["optimizer_updates_completed"],32);self.assertFalse(self.work["complete"])
  self.restored(m,before,ns,functions)
 def test_bad_cache_or_index_pool_refuses_before_any_work(self):
  for kind in ("duplicate","range","shape","nan","dtype"):
   m,ns,sets,features=self.fixture();before=self.saved(m)
   if kind=="duplicate":sets[0][1]=sets[0][0]
   if kind=="range":sets[0][0]=40000
   if kind=="shape":features[0]=features[0][:-1]
   if kind=="nan":features[0][0,0]=np.nan
   if kind=="dtype":features[0]=features[0].astype("<f8")
   with self.subTest(kind=kind),self.assertRaises(ValueError):self.invoke(m,ns,sets,features)
   self.assertEqual(self.work,{});self.assertEqual(self.prefix,[]);self.assertEqual(self.saved(m),before)
 def test_snapshot_encoder_attempt_is_rejected_without_encoder_execution(self):
  m,ns,sets,features=self.fixture();before=self.saved(m);functions={k:ns[k] for k in ("cached","objective","chunks")}
  def invoke_encoder(_step,_state,_work):m(0,sets[0][:8])
  with self.assertRaisesRegex(ValueError,"serialize only"):self.invoke(m,ns,sets,features,emit=invoke_encoder)
  self.assertEqual(self.work["optimizer_updates_completed"],0);self.assertEqual(self.work["snapshots_completed"],0)
  self.restored(m,before,ns,functions)
 def test_existing_grad_slot_is_preserved_on_admission_failure(self):
  m,ns,sets,features=self.fixture();p=next(m.parameters());p.grad=torch.ones_like(p);old=p.grad
  with self.assertRaisesRegex(ValueError,"gradients must be None"):self.invoke(m,ns,sets,features)
  self.assertIs(p.grad,old);self.assertEqual(self.work,{});self.assertEqual(self.prefix,[])

if __name__=="__main__":unittest.main()
