"""Independent complete SGD, teacher, policy and dense-operation relationships."""
import math,struct
from fractions import Fraction as Q
import pc_contract as C
import pc_io as I
import pc_saved_arithmetic as A

class Calls:
 def __init__(self,rows):
  I.require(type(rows) is list and len(rows)<=2048,'Finite complete call list');self.rows=rows;self.cursor=0
 def phase(self,tag,operations,context=None):
  first=self.cursor
  for label,xshape,wshape in operations:
   yshape=xshape[:-1]+[wshape[0]]
   expected=dict(sequence=self.cursor,phase=tag,module=label,input_shape=xshape,weight_shape=wshape,output_shape=yshape,
    macs=math.prod(xshape[:-1])*wshape[0]*wshape[1])
   I.require(self.cursor<len(self.rows) and I.exact(self.rows[self.cursor],expected),'Every registered actual dense operation')
   self.cursor+=1
  if context is not None:
   I.require(type(context['first_linear_call']) is int and context['first_linear_call']==first and type(context['linear_calls']) is int and context['linear_calls']==self.cursor-first,'Typed phase call interval')
  return first,self.cursor-first

def refine(n):return [('refiner.A',[n,128],[32,128]),('refiner.B',[n,32],[64,32])]
def decode(n):return [('hcsn.decoder.2',[n,64],[784,64])]
def head(n):return [('selector',[n,130],[2,130])]
def cache_calls(region,n,context,calls):
 ops=[('hcsn.stem.input_projection',[n,28,28],[32,28])]
 for i in range(2):
  for part in ('drive','time','gate','out'):ops.append((f'hcsn.stem.blocks.{i}.{part}',[n,28,32],[32,32]))
 ops.append(('hcsn.decoder.0',[n,128],[64,128]));calls.phase('cache/'+region,ops,context)

def shape(fields,shapes,name,expected):
 I.require(name in fields and I.exact(shapes[name],expected),'Exact field shape')

def check_updates(fields,shapes,registered,previous):
 current={};nonzero=0
 for n,s in registered:
  for group in ('before','gradient','delta','after'):shape(fields,shapes,group+'/'+n,list(s))
  I.require(fields['before/'+n]==previous[n],'Every SGD before equals previous exact after')
  nonzero+=A.update(fields['before/'+n],fields['gradient/'+n],fields['delta/'+n],fields['after/'+n]);current[n]=fields['after/'+n]
 return current,nonzero

def warmup(bodies,cache,initial,calls):
 target=cache[0]['images'];h0=cache[0]['h0'];current={n:initial['refiner/'+n] for n,_ in C.REFINER_SHAPES};history=[]
 for n in ('a','B','b'):I.require(set(A.words(current[n]))<={0},'Registered exactly zero residual initialization')
 I.require(all(abs(x)<=A.UNIT//8 for x in A.integers(current['A'])),'Registered random hidden initialization range')
 for step in range(16):
  fields,shapes,ctx=A.tensor_bundle(bodies,'warmup/'+str(step).zfill(2))
  expected={group+'/'+n for group in ('before','gradient','delta','after') for n,_ in C.REFINER_SHAPES}|{'h1','h2','y1','y2','loss'}
  I.require(set(fields)==expected,'Full warmup operands, no omissions')
  current,nonzero=check_updates(fields,shapes,C.REFINER_SHAPES,current)
  for n,s in (('h1',[64,64]),('h2',[64,64]),('y1',[64,28,28]),('y2',[64,28,28]),('loss',[1])):shape(fields,shapes,n,s)
  for t in (1,2):I.require(all(abs(v)*8<=(8+t)*A.UNIT for v in A.integers(fields['h'+str(t)])),'Residual hidden-state range')
  q1=A.quality(fields['y1'],target);q2=A.quality(fields['y2'],target)
  A.approximate_loss(fields['loss'],-A.mean(q1+q2))
  if step==0:I.require(fields['h1']==h0==fields['h2'] and fields['y1']==fields['y2'],'Actual zero-refiner identity')
  start,count=calls.phase('warmup/'+str(step).zfill(2),(refine(64)+decode(64))*2)
  expected_context=dict(stage='warmup',step=step,training_role='refiner_train',forced_continuations=2,
   first_linear_call=start,linear_calls=count,backward_calls=1,coordinate_clip=[-1,1],learning_rate=[1,64],
   nonzero_gradient_coordinates=nonzero,zero_refiner_identity_checked=(step==0),training_targets='same registered input images')
  I.require(I.exact(ctx,expected_context),'All typed warmup metadata');history.append(expected_context)
 summary=I.parse(bodies['WARMUP_COMPLETE.json']);nonzero_steps=sum(r['nonzero_gradient_coordinates']>0 for r in history)
 I.require(I.exact(summary,dict(updates=16,nonzero_steps=nonzero_steps,signal='OBSERVED_NONZERO' if nonzero_steps else 'NO_SIGNAL',
  refiner_frozen=True,all_updates_preserved=True,hyperparameter_search=False,history=history)),'Complete warmup history and zero-signal retention')
 return current

def selector_fit(bodies,cache,initial,calls):
 fields,shapes,ctx=A.tensor_bundle(bodies,'selector_teacher')
 expected_shapes={'h0':[16,64],'h1':[16,64],'h2':[16,64],'y0':[16,28,28],'y1':[16,28,28],'y2':[16,28,28],'features':[32,130],'targets':[32,2]}
 I.require(I.exact(shapes,expected_shapes) and set(fields)==set(expected_shapes),'Complete teacher graph')
 I.require(fields['h0']==cache[0]['h0'],'Teacher begins at actual complete encoded state')
 quality=[A.quality(fields['y'+str(t)],cache[0]['images']) for t in range(3)]
 deltas=[[],[]];values=[[],[],[]]
 for i in range(16):
  v=quality[2][i];values[2].append(v)
  for t in (1,0):
   cont=v-Q(C.COST['continue'],C.COST_DENOMINATOR);deltas[t].append(cont-quality[t][i])
   v=max(quality[t][i],cont)-Q(C.COST['selector'],C.COST_DENOMINATOR);values[t].append(v)
 expected_features=b''
 for t in (0,1):
  for i in range(16):expected_features+=fields['h0'][i*256:(i+1)*256]+fields['h'+str(t)][i*256:(i+1)*256]+struct.pack('<ff',t/2,(2-t)/2)
 I.require(fields['features']==expected_features,'Teacher features contain only visible states/time/budget')
 targets=b''.join(struct.pack('<ff',-float(d)/2.0,float(d)/2.0) for d in deltas[0]+deltas[1])
 I.require(fields['targets']==targets,'Exact registered two-stage teacher-label rounding')
 start,count=calls.phase('selector_teacher',decode(16)+(refine(16)+decode(16))*2)
 I.require(I.exact(ctx,dict(stage='selector_teacher',role='selector_fit',first_linear_call=start,linear_calls=count,
  exact_quality=[[A.wire(q) for q in r] for r in quality],exact_delta=[[A.wire(q) for q in r] for r in deltas],
  exact_teacher=[[A.wire(q) for q in r] for r in values],teacher_is_deployable_policy=False,
  all_counterfactual_teacher_compute_paid=True,score_target_conversion='rational -> binary64 -> divide by 2 -> F32')),'All teacher values and finite-cost recursion')
 current={n:initial['selector/'+n] for n,_ in C.SELECTOR_SHAPES}
 I.require(all(set(A.words(raw))<={0} for raw in current.values()),'Head initialized at exact zero')
 target_int=A.integers(targets)
 for step in range(16):
  f,s,c=A.tensor_bundle(bodies,'selector_fit/'+str(step).zfill(2))
  expected={g+'/'+n for g in ('before','gradient','delta','after') for n,_ in C.SELECTOR_SHAPES}|{'scores','loss'}
  I.require(set(f)==expected,'Every head update operand retained');current,_=check_updates(f,s,C.SELECTOR_SHAPES,current)
  shape(f,s,'scores',[32,2]);shape(f,s,'loss',[1]);scores=A.integers(f['scores'])
  A.head_scores(fields['features'],f['scores'],f['before/weight'],f['before/bias'])
  exact_loss=Q(sum((a-b)**2 for a,b in zip(scores,target_int)),64*(1<<298));A.approximate_loss(f['loss'],exact_loss)
  start,count=calls.phase('selector_fit/'+str(step).zfill(2),head(32))
  I.require(I.exact(c,dict(stage='selector_fit',step=step,role='selector_fit',first_linear_call=start,linear_calls=count,backward_calls=1,learning_rate=[1,64],coordinate_clip=[-1,1])),'Complete typed head training metadata')
 return current

def own(bodies,region,cache,seal,parameters,calls):
 n=C.COUNTS[C.REGIONS.index(region)];fields,shapes,ctx=A.tensor_bundle(bodies,'own_'+region)
 I.require(type(ctx) is dict and set(ctx)=={'stage','role','parameter_seal','rows'} and ctx['stage']=='own_policy' and ctx['role']==region and I.exact(ctx['parameter_seal'],seal),'Actual own-policy identity')
 I.require(type(ctx['rows']) is list and len(ctx['rows'])==n,'All own rows')
 names=set();baseline=[];net=[];outputs=[];rows=[]
 for i in range(n):
  initial=cache[0]['h0'][i*256:(i+1)*256];decisions=[];ops=[];continuations=0;head_calls=0
  for t in range(3):
   prefix='r'+str(i).zfill(2)+'/t'+str(t);hn=prefix+'/h';yn=prefix+'/y';names|={hn,yn}
   shape(fields,shapes,hn,[1,64]);shape(fields,shapes,yn,[1,28,28]);h=fields[hn];y=fields[yn]
   I.require(all(abs(v)*8<=(8+t)*A.UNIT for v in A.integers(h)),'Own hidden-state range')
   if t==0:I.require(h==initial,'Own starts at the complete encoder state')
   q=A.quality(y,cache[0]['images'][i*3136:(i+1)*3136])[0];ops+=decode(1)
   if t==0:baseline.append(q)
   if t==2:action='STOP';reason='terminal'
   else:
    fn=prefix+'/features';sn=prefix+'/scores';names|={fn,sn};shape(fields,shapes,fn,[1,130]);shape(fields,shapes,sn,[1,2])
    I.require(fields[fn]==initial+h+struct.pack('<ff',t/2,(2-t)/2),'Exact latent-only selector inputs')
    A.head_scores(fields[fn],fields[sn],parameters['selector/weight'],parameters['selector/bias'])
    scores=A.integers(fields[sn]);action='CONTINUE' if scores[1]>scores[0] else 'STOP';reason='strict_visible_scores_or_tie_stop'
    head_calls+=1;ops+=head(1)
   decisions.append(dict(t=t,action=action,reason=reason,current_exact_quality=A.wire(q)))
   if action=='STOP':break
   continuations+=1;ops+=refine(1)
  start,count=calls.phase('own/'+region+'/'+str(i).zfill(2),ops)
  cost=C.COST['base']+continuations*C.COST['continue']+head_calls*C.COST['selector'];value=q-Q(cost,C.COST_DENOMINATOR)
  expected=dict(index=i,decisions=decisions,continuations=continuations,selector_calls=head_calls,dense_policy_macs=cost,
   first_linear_call=start,linear_calls=count,terminal_exact_quality=A.wire(q),net_value=A.wire(value))
  I.require(I.exact(ctx['rows'][i],expected),'Whole selected history, every charge, and exact own value')
  rows.append(expected);net.append(value);outputs.append(y)
 I.require(set(fields)==names,'No saved unpaid future branch in own trace')
 return dict(rows=rows,baseline=baseline,values=net,outputs=outputs)
