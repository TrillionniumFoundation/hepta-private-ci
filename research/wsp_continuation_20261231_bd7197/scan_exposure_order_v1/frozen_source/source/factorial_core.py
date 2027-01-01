"""Predeclared three-cell addendum, no execution or framework import at import.

The old E1/O0, lr=.001 cell is inherited by exact evidence identity.
The host must bind the original parent/runtime/official functions and own all
admission, byte-loading, output persistence and resource controls.
"""
from __future__ import annotations
import math
LR=0.001
CHECKPOINTS=(10,30,100,300)
CELL_ORDER=("E0_O0_gold_fold_forward","E1_O1_teacher_reverse","E0_O1_gold_fold_reverse")
EDIT_NAMES=("tok_emb.weight","head.weight","head.bias")
STARTED=False
SCORING_STARTED=False

COUNT_KEYS=(
 "derived_schedule_arrays","new_schedule_Generator_calls",
 "torch_manual_seed_calls","torch_rebuild_attempts","torch_rebuild_returns",
 "parity_attempts","parity_returns","torch_parity_forward_source_inferred_completed",
 "numpy_forward_attempts","numpy_forward_returns","numpy_forward_rows",
 "numpy_chunks_source_inferred_completed","train_forward_attempts","train_forward_returns",
 "train_forward_rows","backward_attempts","backward_returns","optimizer_attempts","optimizer_returns",
 "gradient_mask_applications","gradient_diagnostics_persisted","checkpoint_forward_attempts",
 "checkpoint_forward_returns","checkpoint_forward_rows","snapshots_persisted",
 "trajectories_returned","snapshots_evaluated")

def new_counts():
 return {k:0 for k in COUNT_KEYS}

def need(v,message):
 if not v:raise RuntimeError(message)

def prepare_cells(np,teacher,saved,counters):
 """Three deterministic schedules, no shuffle generator and no new labels."""
 need(teacher["x"].dtype==teacher["y"].dtype==np.int64
      and teacher["x"].shape==teacher["y"].shape==(14232,59),"fixed cached dataset")
 need(teacher["source_kind"].dtype==np.int8 and teacher["source_kind"].shape==(14232,),"source-kind shape")
 need(np.array_equal(teacher["source_kind"],np.concatenate([
  np.zeros(13203,dtype=np.int8),np.ones(964,dtype=np.int8),np.full(65,2,dtype=np.int8)])),
  "old, mapped-jump, official65 cache order")
 original=saved["batch_row_indices"]
 need(original.dtype==np.int64 and original.shape==(300,65),"saved schedule shape")
 need(np.all((0<=original)&(original<14232)),"saved schedule range")
 for name in ("permutation_0","permutation_1"):
  p=saved[name];need(p.dtype==np.int64 and p.shape==(14232,)
    and np.array_equal(np.sort(p),np.arange(14232,dtype=np.int64)),"saved permutation")
 need(np.array_equal(original,np.concatenate([saved["permutation_0"],saved["permutation_1"]])[:19500].reshape(300,65)),
      "original two-permutation prefix retained")
 # The fixed, label-blind row replacement is part of E0, not a data fitted rule.
 fold=np.where(original<14167,14167+(original%65),original).astype(np.int64,copy=False)
 reverse=np.array(original[::-1,:],copy=True)
 fold_reverse=np.array(fold[::-1,:],copy=True)
 need(np.all((14167<=fold)&(fold<14232)),"gold-only row support")
 need(np.array_equal(np.sort(original.ravel()),np.sort(reverse.ravel())),"teacher endpoint exposure multiset")
 need(np.array_equal(np.sort(fold.ravel()),np.sort(fold_reverse.ravel())),"gold endpoint exposure multiset")
 need(np.array_equal(reverse[::-1],original) and np.array_equal(fold_reverse[::-1],fold),"only whole-batch temporal reversal")
 result=dict(zip(CELL_ORDER,(np.array(fold,copy=True),reverse,fold_reverse)))
 for a in result.values():a.flags.writeable=False
 counters["derived_schedule_arrays"]+=3
 counters["new_schedule_Generator_calls"]+=0
 return result,{"per_cell_steps":300,"per_batch_rows":65,"per_cell_rows":19500,
  "new_random_permutations":0,"O1":"reverse the 300 complete batches, preserve within-batch order",
  "E0":"i<14167 ->14167+(i mod65); official-gold tail indices retain themselves",
  "only_step300_has_identical_exposure_multisets_across_O":True,
  "teacher_row_histogram":np.bincount(original.ravel(),minlength=14232),
  "folded_gold_row_histogram":np.bincount(fold.ravel()-14167,minlength=65)}

def inspect_candidate(np,base,params,masks):
 need(set(params)==set(base),"full parameter closure")
 changed=0
 for name,p in base.items():
  q=params[name];need(p.dtype==q.dtype==np.float32 and p.shape==q.shape and np.isfinite(q).all(),"finite F32 parameter shape")
  pb=np.ascontiguousarray(p).view(np.uint32);qb=np.ascontiguousarray(q).view(np.uint32)
  if name not in masks:need(np.array_equal(pb,qb),"uneditable tensor changed")
  else:need(np.array_equal(pb[~masks[name]],qb[~masks[name]]),"uneditable word changed")
  changed+=int(np.count_nonzero(pb!=qb))
 need(changed<=257,"257-word support")
 return changed

def run_three_cells(np,torch,SG,T,base,teacher,saved,forward,canonical,
                    persist_arrays,persist_json,event,due,counters):
 """Numerical core. Call once only, after separate Root/source/input admission.
Callbacks are the audited owner's create-only fsync I/O and fixed deadline.
No test/gold-reader or scoring callback is accepted by this training function.
"""
 global STARTED
 need(not STARTED,"no reentry, including failed prefixes");STARTED=True
 need(type(counters) is dict and set(counters)==set(COUNT_KEYS)
      and all(type(v) is int and v==0 for v in counters.values()),"fresh exact counter schema")
 due()
 need(np.__version__=="2.3.5" and torch.__version__=="2.9.1+cpu","reuse original actual runtime, not new Colab")
 need(torch.get_num_threads()==4 and torch.get_num_interop_threads()==1,"same original thread mode")
 need(SG.N_HEADS==4 and SG.S.IGNORE==-1 and SG.S.PAD==0
      and SG.ADAM_BETAS==(.9,.999) and SG.ADAM_EPS==1e-8,"original model/loss/optimizer constants")
 need(canonical(base)=="9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc","original parent")
 need(len(base)==70 and sum(p.size for p in base.values())==803975,"full parent dimensions")
 need(base["tok_emb.weight"].shape==(17,128) and base["head.weight"].shape==(7,128)
      and base["head.bias"].shape==(7,),"real edit tensor layout")
 masks={n:np.zeros(base[n].shape,dtype=bool) for n in EDIT_NAMES}
 masks["tok_emb.weight"][7,:]=True;masks["head.weight"][3,:]=True;masks["head.bias"][3]=True
 cells,schedule_info=prepare_cells(np,teacher,saved,counters)
 x,y=teacher["x"],teacher["y"]
 need(np.array_equal(y!=SG.S.IGNORE,x==SG.S.OUT),"original OUT-only supervision")
 need(np.all((y[y!=-1]>=0)&(y[y!=-1]<7)),"fixed teacher label range")
 # All 48 OUT slots, including END padding, are part of the existing objective.
 need(np.all((y!=-1).sum(axis=1)==48),"equal supervised-token budget")
 schedule_desc=persist_arrays("fixed_cell_schedules",dict(cells,
    teacher_histogram=schedule_info.pop("teacher_row_histogram"),
    folded_gold_histogram=schedule_info.pop("folded_gold_row_histogram")))
 persist_json("FIXED_SCHEDULES",dict(schedule_info,artifact=schedule_desc,
    new_trajectories=list(CELL_ORDER),inherited_cell="E1_O0_teacher_forward",
    same_saved_schedule_sha256="79c8afca5c19ef47334a5e4038c640ccb0a1ab8cdbd55627919e7fae1e43f9db"))
 # Exactly one fresh parity qualification; it neither regenerates teacher labels
 # nor evaluates a new checkpoint.
 torch.manual_seed(0);counters["torch_manual_seed_calls"]+=1
 counters["torch_rebuild_attempts"]+=1;model=SG.rebuild(base)
 counters["torch_rebuild_returns"]+=1
 def parity_forward(params,bx):
  need(set(params)==set(base) and all(params[k] is base[k] for k in base)
       and bx.dtype==np.int64 and np.array_equal(bx,x[14167:]),"only the original65 parity inputs")
  counters["numpy_forward_attempts"]+=1;z=forward(params,bx)
  counters["numpy_forward_returns"]+=1;counters["numpy_forward_rows"]+=65
  need(z.dtype==np.float32 and z.shape==(65,59,7) and np.isfinite(z).all(),"finite parity logits")
  counters["numpy_chunks_source_inferred_completed"]+=1
  return z
 counters["parity_attempts"]+=1
 parity=SG.seq_parity(model,base,parity_forward,np.array(x[14167:],copy=True))
 counters["parity_returns"]+=1
 counters["torch_parity_forward_source_inferred_completed"]+=1
 need(len(parity)==2 and all(math.isfinite(float(v)) for v in parity)
      and 0<=float(parity[0])<=float(parity[1]),"finite original parity gate")
 need(counters["numpy_forward_returns"]==1,"one parity NumPy forward")
 persist_json("PARITY",{"max_abs_logit_diff":parity[0],"bound":parity[1],"rows":65,
    "all_rows_parity_qualified":False,"no_new_teacher_forward":True})
 del model
 # Same durable public training cache for every trajectory. Never modify it.
 x_t=torch.from_numpy(np.array(x,copy=True));y_t=torch.from_numpy(np.array(y,copy=True))
 registry={};fits=[];start_parent=canonical(base)
 for cell in CELL_ORDER:
  due();torch.manual_seed(0);counters["torch_manual_seed_calls"]+=1
  counters["torch_rebuild_attempts"]+=1;model=SG.rebuild(base).to("cpu")
  counters["torch_rebuild_returns"]+=1
  named=dict(model.named_parameters());trainable=sorted(EDIT_NAMES)
  need(set(trainable)<=set(named),"trainable tensor names")
  for name,p in named.items():p.requires_grad_(name in trainable)
  gradient_masks={k:torch.from_numpy(v.astype(np.float32)) for k,v in masks.items()}
  optimizer=torch.optim.Adam([named[k] for k in trainable],lr=LR,
    betas=SG.ADAM_BETAS,eps=SG.ADAM_EPS,weight_decay=0.0,foreach=False)
  local=[]
  for step in range(1,301):
   due();ids_np=np.array(cells[cell][step-1],copy=True);ids=torch.from_numpy(ids_np)
   bx,by=x_t.index_select(0,ids),y_t.index_select(0,ids)
   optimizer.zero_grad(set_to_none=True)
   event({"event":"train_forward_intent","cell":cell,"step":step,"rows":65})
   counters["train_forward_attempts"]+=1;loss=SG.token_loss(model,bx,by)
   counters["train_forward_returns"]+=1;counters["train_forward_rows"]+=65
   value=float(loss.detach());need(math.isfinite(value),"finite CE")
   event({"event":"train_forward_return","cell":cell,"step":step,"ce":value})
   due();counters["backward_attempts"]+=1;loss.backward();counters["backward_returns"]+=1
   for key,mask in gradient_masks.items():
    g=named[key].grad;need(g is not None and torch.isfinite(g).all().item(),"finite gradient before mask")
    g.mul_(mask);counters["gradient_mask_applications"]+=1
    need(torch.isfinite(g).all().item(),"finite masked gradient")
   if step in (1,300):
    g=torch.cat([named["tok_emb.weight"].grad[7,:].detach().reshape(-1),
      named["head.weight"].grad[3,:].detach().reshape(-1),
      named["head.bias"].grad[3:4].detach().reshape(-1)])
    need(g.dtype==torch.float32 and g.numel()==257,"257 diagnostic gradient words")
    gd=persist_arrays(cell+"_step"+str(step)+"_gradient",
       {"row_indices":ids_np,"gradient_f32":g.cpu().numpy().copy()})
    counters["gradient_diagnostics_persisted"]+=1
    grad_l2=float(torch.linalg.vector_norm(g.to(torch.float64)).item())
    need(math.isfinite(grad_l2),"finite saved gradient diagnostic")
    persist_json(cell+"_step"+str(step)+"_gradient",{"artifact":gd,"loss_before_update":value,
       "l2_f64":grad_l2,
       "extra_forward_or_backward":False})
   due();counters["optimizer_attempts"]+=1;optimizer.step();counters["optimizer_returns"]+=1
   if step in CHECKPOINTS:
    due();counters["checkpoint_forward_attempts"]+=1
    with torch.no_grad():closs=float(SG.token_loss(model,bx,by))
    counters["checkpoint_forward_returns"]+=1;counters["checkpoint_forward_rows"]+=65
    need(math.isfinite(closs),"finite checkpoint CE")
    params={k:np.array(v,copy=True) for k,v in T.export_seq_params(model).items()}
    changed=inspect_candidate(np,base,params,masks)
    tag=cell+"_step"+str(step);need(tag not in registry,"unique fixed snapshot")
    coord={"tok_emb_row7":params["tok_emb.weight"][7,:].copy(),
           "head_weight_row3":params["head.weight"][3,:].copy(),
           "head_bias3":params["head.bias"][3:4].copy()}
    artifact=persist_arrays(tag+"_coordinates",coord)
    for a in params.values():a.flags.writeable=False
    registry[tag]=params
    fit={"tag":tag,"cell":cell,"lr":LR,"step":step,"canonical_sha256":canonical(params),
         "coordinates":artifact,"changed_words":changed,"checkpoint_batch_ce":closs,
         "same_multiset_comparison_only_at_step300":True,"test_used_for_selection":False}
    persist_json(tag+"_fit",fit);fits.append(fit);local.append(tag)
    counters["snapshots_persisted"]+=1
   event({"event":"step_return","cell":cell,"step":step})
  need(len(local)==4,"four fixed snapshots")
  counters["trajectories_returned"]+=1
  persist_json(cell+"_trajectory",{"cell":cell,"lr":LR,"steps":300,"snapshot_tags":local,
       "schedule_artifact":schedule_desc,"full_completion_required":True})
 need(canonical(base)==start_parent,"parent unchanged")
 expected={"derived_schedule_arrays":3,"new_schedule_Generator_calls":0,
   "torch_manual_seed_calls":4,"torch_rebuild_returns":4,"parity_returns":1,
   "train_forward_returns":900,"train_forward_rows":58500,"backward_returns":900,
   "optimizer_returns":900,"gradient_mask_applications":2700,"gradient_diagnostics_persisted":6,
   "checkpoint_forward_returns":12,"checkpoint_forward_rows":780,
   "snapshots_persisted":12,"trajectories_returned":3,"numpy_forward_returns":1,
   "numpy_forward_rows":65,"torch_parity_forward_source_inferred_completed":1}
 for k,v in expected.items():need(counters[k]==v,"complete training count "+k)
 seal=persist_json("ALL_TRAINING_AND_CHOICES_SEALED",{
   "schema":"hepta.scan-factorial.training-seal.v1","fixed_cells":list(CELL_ORDER),"lr":LR,
   "snapshots":fits,"snapshot_count":12,"counts":dict(counters),
   "test_array_semantic_decode_started":False,"selected_winner":None,
   "old_E1_O0_result_sha256":"f02843eeb3125de5fff67050f03f889e7012a0c28af4fe659c70fa3dd05257ac"})
 return registry,fits,seal

def score_sealed(np,SG,K,predict,forward,registry,fits,seal,load_saved_gold_after_seal,
                 saved_parent_predictions,persist_arrays,persist_json,due,counters):
 """The frozen owner supplies a hash-bound saved-gold NPZ loader, not a builder."""
 global SCORING_STARTED
 need(not SCORING_STARTED,"no scoring reentry, including failed prefixes");SCORING_STARTED=True
 need(STARTED and counters["trajectories_returned"]==3 and len(registry)==len(fits)==12,"full training before test")
 need(type(seal) is dict and len(seal["sha256"])==64,"durable seal descriptor")
 tests=load_saved_gold_after_seal(seal)
 need(set(tests)=={"new","old"},"cached test partitions")
 for split,n in (("new",2568),("old",1000)):
  d=tests[split]
  need(d["x"].dtype==d["y"].dtype==np.int64 and d["x"].shape==d["y"].shape==(n,59),"saved test layout")
  need(np.array_equal(d["y"]!=-1,d["x"]==SG.S.OUT) and np.all((d["y"]!=-1).sum(axis=1)==48),"saved OUT mask")
  pp=saved_parent_predictions[split]
  need(pp.shape==(n,59) and pp.dtype in (np.int8,np.int64)
       and np.all((0<=pp)&(pp<7)),"old saved parent prediction layout/range")
 predictions={};result=[];active_params=None
 def counted(params,bx):
  need(active_params is not None and set(params)==set(active_params)
       and all(params[k] is active_params[k] for k in active_params),"registered snapshot forward")
  due();n=len(bx);need(1<=n<=1024,"official readout chunk extent")
  counters["numpy_forward_attempts"]+=1;z=forward(params,bx)
  counters["numpy_forward_returns"]+=1;counters["numpy_forward_rows"]+=n
  need(z.dtype==np.float32 and z.shape==(n,59,7) and np.isfinite(z).all(),"finite original readout logits")
  counters["numpy_chunks_source_inferred_completed"]+=(n+511)//512
  return z
 for fit in fits:
  due();tag=fit["tag"];params=registry[tag];active_params=params;pred={}
  for split in ("new","old"):
   pred[split]=predict(counted,params,tests[split]["x"],1024)
   need(pred[split].shape==tests[split]["y"].shape and np.all((0<=pred[split])&(pred[split]<7)),"new prediction range")
   predictions[tag+"_"+split]=pred[split].astype(np.int8)
  readout={split:K.part_summary(tests[split]["y"],saved_parent_predictions[split],pred[split])
           for split in ("new","old")}
  readout["new_by_construction"]={
    name:K.part_summary(tests["new"]["y"][mask],saved_parent_predictions["new"][mask],pred["new"][mask])
     if mask.any() else {"n":0}
    for name,mask in K.construction_masks(tests["new"]["x"]).items()}
  readout["gain_points"]=100*readout["new"]["delta"]
  readout["clean_points"]=100*readout["old"]["delta"]
  readout["joint_points"]=readout["gain_points"]+readout["clean_points"]
  item=dict(fit,readout=readout);persist_json(tag+"_readout",item);result.append(item)
  counters["snapshots_evaluated"]+=1
 artifact=persist_arrays("new_predictions",predictions)
 expected={"numpy_forward_returns":49,"numpy_forward_rows":42881,
           "numpy_chunks_source_inferred_completed":97,"snapshots_evaluated":12}
 for k,v in expected.items():need(counters[k]==v,"full saved readout count "+k)
 return {"new_arms":result,"predictions":artifact,"seal":seal,"counts":dict(counters),
  "old_cell_recomputed":False,"teacher_targets_regenerated":False,"test_builder_calls":0,
  "new_schedule_rng_calls":0,"selected_winner":None,"prospective_generalization_claimed":False}
