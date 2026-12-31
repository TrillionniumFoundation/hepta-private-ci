"""Fixed finite training stages, imported only after the producer clock is armed.
No test data is accepted by the warmup or selector-fit functions.
"""
import struct
from fractions import Fraction as F
import torch
import pc_contract as C
import pc_io as I
from pc_model import decode_hidden,clipped_sgd_step,Selector
from pc_retained import Bundle

def wire(q):return [q.numerator,q.denominator]
def raw(t):return t.detach().contiguous().numpy().tobytes(order='C')
def quality(y,x):
 a=list(struct.iter_unpack('<f',raw(y)));b=list(struct.iter_unpack('<f',raw(x)))
 I.require(len(a)==len(b) and len(a)%784==0,'Whole exact quality operands')
 return [-sum(((F.from_float(a[j][0])-F.from_float(b[j][0]))**2 for j in range(i*784,(i+1)*784)),F(0))/784 for i in range(len(a)//784)]

def parameters(bundle,prefix,module):
 for name,p in module.named_parameters():bundle.add(prefix+'/'+name,p)

def warmup(model,refiner,images,h0,writer,meter):
 I.require(images.shape[0]==64 and tuple(h0.shape)==(64,64),'Only fixed training role')
 history=[]
 for step in range(C.WARMUP_UPDATES):
  refiner.zero_grad(set_to_none=True);meter.begin('warmup/'+str(step).zfill(2))
  first=len(meter.calls)
  try:
   h1=refiner(h0,h0);y1=decode_hidden(model,h1)
   h2=refiner(h1,h0);y2=decode_hidden(model,h2)
   loss=((y1-images).square().mean()+(y2-images).square().mean())*0.5
   loss.backward()
  finally:meter.end()
  I.require(all(p.grad is None for p in model.parameters()),'No encoder/decoder gradient')
  zero_identity=(step==0 and torch.equal(h1,h0) and torch.equal(h2,h0) and torch.equal(y1,y2))
  if step==0:I.require(zero_identity,'Registered zero-refiner state identity')
  before,grads,deltas,after=clipped_sgd_step(refiner)
  nonzero=sum(int(torch.count_nonzero(g)) for g in grads.values())
  context=dict(stage='warmup',step=step,training_role='refiner_train',forced_continuations=2,
   first_linear_call=first,linear_calls=len(meter.calls)-first,backward_calls=1,
   coordinate_clip=[-1,1],learning_rate=[1,64],nonzero_gradient_coordinates=nonzero,
   zero_refiner_identity_checked=zero_identity,training_targets='same registered input images')
  b=Bundle(writer,'warmup/'+str(step).zfill(2),context)
  for group,values in (('before',before),('gradient',grads),('delta',deltas),('after',after)):
   for name,t in values.items():b.add(group+'/'+name,t)
  for name,t in (('h1',h1),('h2',h2),('y1',y1),('y2',y2),('loss',loss.reshape(1))):b.add(name,t)
  b.finish();history.append(context)
  del h1,h2,y1,y2,loss,before,grads,deltas,after,b
 for p in refiner.parameters():p.requires_grad_(False);p.grad=None
 writer.json('WARMUP_COMPLETE.json',dict(updates=16,nonzero_steps=sum(x['nonzero_gradient_coordinates']>0 for x in history),
  signal='OBSERVED_NONZERO' if any(x['nonzero_gradient_coordinates']>0 for x in history) else 'NO_SIGNAL',
  refiner_frozen=True,all_updates_preserved=True,hyperparameter_search=False,history=history))

def fit_selector(model,refiner,head,images,h0,writer,meter):
 I.require(images.shape[0]==16 and tuple(h0.shape)==(16,64),'Only fixed selector calibration role')
 meter.begin('selector_teacher');first=len(meter.calls)
 try:
  with torch.no_grad():
   y0=decode_hidden(model,h0);h1=refiner(h0,h0);y1=decode_hidden(model,h1)
   h2=refiner(h1,h0);y2=decode_hidden(model,h2)
 finally:meter.end()
 qualities=[quality(y,images) for y in (y0,y1,y2)]
 delta=[[],[]];teacher=[[],[],[]]
 for i in range(16):
  v=qualities[2][i];teacher[2].append(v)
  for t in (1,0):
   cont=v-F(C.COST['continue'],C.COST_DENOMINATOR)
   delta[t].append(cont-qualities[t][i])
   v=max(qualities[t][i],cont)-F(C.COST['selector'],C.COST_DENOMINATOR)
   teacher[t].append(v)
 features=torch.cat((Selector.features(h0,h0,0),Selector.features(h0,h1,1)),dim=0).detach()
 values=delta[0]+delta[1]
 # Registered two-stage conversion: exact rational -> Python binary64 -> F32.
 targets=torch.tensor([[-float(q)/2.0,float(q)/2.0] for q in values],dtype=torch.float32)
 context=dict(stage='selector_teacher',role='selector_fit',first_linear_call=first,linear_calls=len(meter.calls)-first,
  exact_quality=[[wire(v) for v in row] for row in qualities],exact_delta=[[wire(v) for v in row] for row in delta],
  exact_teacher=[[wire(v) for v in row] for row in teacher],teacher_is_deployable_policy=False,
  all_counterfactual_teacher_compute_paid=True,score_target_conversion='rational -> binary64 -> divide by 2 -> F32')
 b=Bundle(writer,'selector_teacher',context)
 for n,t in (('h0',h0),('h1',h1),('h2',h2),('y0',y0),('y1',y1),('y2',y2),('features',features),('targets',targets)):b.add(n,t)
 b.finish()
 for step in range(C.SELECTOR_UPDATES):
  head.zero_grad(set_to_none=True);meter.begin('selector_fit/'+str(step).zfill(2));first=len(meter.calls)
  try:
   scores=head(features);loss=(scores-targets).square().mean();loss.backward()
  finally:meter.end()
  I.require(all(p.grad is None for p in refiner.parameters()) and all(p.grad is None for p in model.parameters()),'Only head receives selector-fit gradients')
  before,grads,deltas,after=clipped_sgd_step(head)
  b=Bundle(writer,'selector_fit/'+str(step).zfill(2),dict(stage='selector_fit',step=step,role='selector_fit',
   first_linear_call=first,linear_calls=len(meter.calls)-first,backward_calls=1,learning_rate=[1,64],coordinate_clip=[-1,1]))
  for group,vals in (('before',before),('gradient',grads),('delta',deltas),('after',after)):
   for n,t in vals.items():b.add(group+'/'+n,t)
  b.add('scores',scores);b.add('loss',loss.reshape(1));b.finish()
 for p in head.parameters():p.requires_grad_(False);p.grad=None
 return context

def own_policy(model,refiner,head,images,h0,role,writer,meter,seal):
 I.require(role in ('selection_gate','diagnostic_test'),'Only registered policy evaluation roles')
 bundle=Bundle(writer,'own_'+role,dict(stage='own_policy',role=role,parameter_seal=seal,rows=[]))
 rows=[];baseline=[];selected=[];outputs=[]
 with torch.no_grad():
  for i in range(images.shape[0]):
   h=h0[i:i+1];initial=h;decisions=[];steps=0;head_calls=0
   meter.begin('own/'+role+'/'+str(i).zfill(2));first=len(meter.calls)
   try:
    for t in range(3):
     y=decode_hidden(model,h);prefix='r'+str(i).zfill(2)+'/t'+str(t)
     bundle.add(prefix+'/h',h);bundle.add(prefix+'/y',y)
     q=quality(y,images[i:i+1])[0]
     if t==0:baseline.append(q)
     if t==2:
      action='STOP';reason='terminal';scores=None
     else:
      features=Selector.features(initial,h,t);scores=head(features);head_calls+=1
      bundle.add(prefix+'/features',features);bundle.add(prefix+'/scores',scores)
      action='CONTINUE' if float(scores[0,1])>float(scores[0,0]) else 'STOP';reason='strict_visible_scores_or_tie_stop'
     decisions.append(dict(t=t,action=action,reason=reason,current_exact_quality=wire(q)))
     # The action is recorded before any possible next-state call. It has no
     # access to the uncomputed future output or to a future quality value.
     if action=='STOP':break
     h=refiner(h,initial);steps+=1
   finally:meter.end()
   cost=C.COST['base']+steps*C.COST['continue']+head_calls*C.COST['selector']
   selected.append(q-F(cost,C.COST_DENOMINATOR));outputs.append(raw(y))
   row=dict(index=i,decisions=decisions,continuations=steps,selector_calls=head_calls,dense_policy_macs=cost,
    first_linear_call=first,linear_calls=len(meter.calls)-first,terminal_exact_quality=wire(q),net_value=wire(selected[-1]))
   rows.append(row)
 bundle.context['rows']=rows;bundle.finish()
 return dict(rows=rows,baseline=baseline,values=selected,outputs=outputs)

def posthoc_test_audit(model,refiner,images,h0,own,writer,meter):
 """Paid full-branch audit after all test own actions were sealed. Not an upper
 bound after charging every branch; free-information relaxation is separate.
 """
 bundle=Bundle(writer,'test_counterfactuals',dict(stage='posthoc_audit',rows=[],all_actions_already_sealed=True))
 rows=[]
 with torch.no_grad():
  for i in range(8):
   h=h0[i:i+1];qs=[own['baseline'][i]];first=len(meter.calls)
   meter.begin('audit/diagnostic_test/'+str(i).zfill(2))
   try:
    for t in (1,2):
     h=refiner(h,h0[i:i+1]);y=decode_hidden(model,h)
     bundle.add('r'+str(i).zfill(2)+'/h'+str(t),h);yr=bundle.add('r'+str(i).zfill(2)+'/y'+str(t),y)
     qs.append(quality(y,images[i:i+1])[0])
     if own['rows'][i]['continuations']==t:I.require(yr==own['outputs'][i],'Same reached output in paid independent audit')
   finally:meter.end()
   forced=[qs[t]-F(C.COST['base']+t*C.COST['continue'],C.COST_DENOMINATOR) for t in range(3)]
   rows.append(dict(index=i,exact_quality=[wire(q) for q in qs],forced_net_values=[wire(q) for q in forced],
    free_information_selected_path_relaxation=wire(max(forced)),
    relaxation_omits_selector_fee_and_charges_only_selected_path=True,
    extra_actual_audit_macs=2*C.COST['continue'],first_linear_call=first,linear_calls=len(meter.calls)-first))
 bundle.context['rows']=rows;bundle.finish();return rows
