"""Score frozen, shared potential outcomes. Does not import a language model."""
from pathlib import Path
import hashlib,json,sys
import numpy as np
ROOT=Path(__file__).resolve().parent
def dump(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
def fixed_hash(k):return hashlib.sha256(('hepta-table-policy-72407/'+k).encode()).hexdigest()
def features(t,r):
 p=np.asarray(r['initial']['probabilities'],dtype=float);ordered=np.sort(p)
 entropy=float(-np.sum(p*np.log(np.maximum(p,1e-300)))/np.log(4))
 return [len(t['visible'])/4,entropy,float(ordered[-1]-ordered[-2]),r['gate']['probabilities'][1],1 if t['direction']=='largest' else -1]+r['gate']['projected_hidden']
def fixed_budget(scores,keys):
 top=sorted(range(len(keys)),key=lambda i:(-float(scores[i]),fixed_hash(keys[i])))[:len(keys)//4]
 out=np.zeros(len(keys),dtype=bool);out[top]=True;return out
def score(result,output):
 output.mkdir(exist_ok=True);tasks=json.loads((ROOT/'tasks.json').read_text());truth=json.loads((ROOT/'score_only.json').read_text())
 rows=[json.loads(z) for z in (result/'observations.jsonl').read_text().splitlines()]
 assert len(tasks)==len(rows)==80 and [t['id'] for t in tasks]==[r['id'] for r in rows]
 assert len({j for t in tasks for j in t['rows']})==320
 assert (json.loads((result/'costs.json').read_text())['model_observed_hooks']=={'model':240,'head':240})
 for t,r in zip(tasks,rows):
  assert r['initial_tool']['arguments']==t['visible'] and r['optional_tool']['arguments']==t['rows']
  assert set(r['initial']['allowed'])==set(r['after']['allowed'])==set('ABCD') and r['gate']['allowed']=='SL'
  assert all('ORDER BY rid' in r[k]['sql'] for k in ('initial_tool','optional_tool'))
  assert set(j[0] for j in r['optional_tool']['rows'])==set(t['rows']) and len(r['optional_tool']['rows'][0])==2
 y=np.asarray([r['initial']['choice']==truth[t['id']]['answer'] for t,r in zip(tasks,rows)])
 z=np.asarray([r['after']['choice']==truth[t['id']]['answer'] for t,r in zip(tasks,rows)])
 gains=z.astype(float)-y.astype(float);x=np.asarray([features(t,r) for t,r in zip(tasks,rows)])
 assert x.shape==(80,13) and np.isfinite(x).all()
 train=np.asarray([t['split']=='train' for t in tasks]);assert train.sum()==32
 mu=x[train].mean(axis=0);sd=x[train].std(axis=0);sd[sd==0]=1;std=(x-mu)/sd
 intercept=float(gains[train].mean());w=np.linalg.solve(std[train].T@std[train]+4*np.eye(13),std[train].T@(gains[train]-intercept))
 pred=intercept+std@w
 dump(output/'trained_value_head.json',{'mean':mu.tolist(),'scale':sd.tolist(),'weights':w.tolist(),'intercept':intercept,'training_ids':[t['id'] for t in tasks if t['split']=='train'],'lambda':4})
 summary={};individual=[]
 for split in ['train','validation','test']:
  ix=np.asarray([i for i,t in enumerate(tasks) if t['split']==split],dtype=int);n=len(ix)
  keys=[tasks[i]['id'] for i in ix];a=y[ix];b=z[ix];g=b.astype(int)-a.astype(int)
  list_of_policies={'never':np.zeros(n,dtype=bool),'always':np.ones(n,dtype=bool),'ordinary_model':x[ix,3]>.5,'missing_rows_rule':x[ix,0]<1,'value_over_0.10':pred[ix]>.1}
  for k,ranks in [('ordinary',x[ix,3]),('missing',1-x[ix,0]),('entropy',x[ix,1]),('value',pred[ix]),('hash',np.zeros(n))]:
   list_of_policies['budget_'+k]=fixed_budget(ranks,keys)
  policy_rows={};final_correct={}
  for k,take in list_of_policies.items():
   final=np.where(take,b,a);final_correct[k]=final
   need_gate=k in {'ordinary_model','budget_ordinary','budget_value','value_over_0.10'}
   def costs(matched):
    tok=fw=wall=tools=tool_wall=0
    for local,source in enumerate(ix):
     stages=['initial'];r=rows[source];tools+=1;tool_wall+=r['initial_tool']['wall_ns']
     if need_gate or matched:stages+=['gate']
     if take[local]:stages+=['after'];tools+=1;tool_wall+=r['optional_tool']['wall_ns']
     for stage in stages:
      fw+=1;tok+=r[stage]['input_tokens'];wall+=r[stage]['wall_ns']
    return {'tool_reads':tools,'model_forwards':fw,'input_tokens':tok,'constrained_output_tokens':fw,'sum_observed_forward_s':wall/1e9,'sum_observed_sql_s':tool_wall/1e9}
   looks=int(take.sum());gain=int((g*take).sum())
   policy_rows[k]={'n':n,'looks':looks,'correct':int(final.sum()),'accuracy':float(final.mean()),'net_corrections':gain,'fixed_utility_per_case':float((int(final.sum())-.10*looks)/n),'net_corrections_per_extra_read':gain/looks if looks else None,'beneficial_looks':int((take&(g==1)).sum()),'harmful_looks':int((take&(g==-1)).sum()),'neutral_looks':int((take&(g==0)).sum()),'false_accept_wrong_stop':int(((~take)&(~a)).sum()),'correctable_wrong_stop':int(((~take)&(g==1)).sum()),'false_reject_correct_look':int((take&a).sum()),'minimum_policy_cost':costs(False),'matched_deliberation_cost':costs(True),'look_ids':[keys[i] for i in np.flatnonzero(take)]}
  comparisons={}
  if split=='test':
   samples=np.random.default_rng(72409).integers(0,n,size=(5000,n))
   for a1,a2 in [('budget_value','budget_ordinary'),('budget_value','budget_missing'),('budget_value','budget_entropy'),('budget_value','budget_hash'),('budget_value','never'),('ordinary_model','never'),('always','never')]:
    delta=final_correct[a1].astype(float)-final_correct[a2].astype(float);lo,hi=np.percentile(delta[samples].mean(axis=1),[2.5,97.5])
    comparisons[a1+' minus '+a2]={'difference':float(delta.mean()),'ci95_fixed_policy_block_bootstrap':[float(lo),float(hi)],'wins':int((delta>0).sum()),'losses':int((delta<0).sum())}
  summary[split]={'cases':n,'opportunities':int((g==1).sum()),'harmful_if_look':int((g==-1).sum()),'neutral_if_look':int((g==0).sum()),'policies':policy_rows,'contrasts':comparisons,'value_prediction_mse':float(np.mean((pred[ix]-g)**2))}
  for j,i in enumerate(ix):
   individual.append({'id':keys[j],'split':split,'truth':truth[keys[j]]['answer'],'initial':rows[i]['initial']['choice'],'after':rows[i]['after']['choice'],'ordinary_action':rows[i]['gate']['choice'],'predicted_gain':float(pred[i]),'realized_gain':int(g[j]),'selections':{name:bool(mask[j]) for name,mask in list_of_policies.items()}})
 dump(output/'summary.json',summary);dump(output/'per_case.json',individual)
if __name__=='__main__':score(Path(sys.argv[1]),Path(sys.argv[2]))
