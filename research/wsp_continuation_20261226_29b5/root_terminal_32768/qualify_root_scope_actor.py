"""Old-world mechanics only; no RNG, generator calls or new sample."""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import argparse,gzip,json,struct,time,traceback
from root_scope_actor import Policies,Evaluation,LABELS,ROLES,need,wire,pin,read,put

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--request',required=True);ap.add_argument('--output',required=True);a=ap.parse_args()
 cpu,wall=time.process_time(),time.monotonic();raw=read(a.request);r=json.loads(raw)
 out=Path(a.output);out.mkdir(exist_ok=False,parents=True);counts=Counter();observations=[];policies=None;ev=None
 result={'schema':'hepta.root-scope.actor-qualification.v3','passed':False,'new_worlds':0,'new_entropy':0,'generator_calls':0,'request':pin(raw)}
 put(out/'STARTED.private.json',wire({'started_unix_ns':time.time_ns(),'request':pin(raw),'source':pin(Path(__file__).read_bytes())}))
 try:
  for name,ident in r['implementation'].items():need(pin(Path(__file__).with_name(name).read_bytes())==ident,'FROZEN_IMPLEMENTATION')
  policies=Policies(r);seal=wire({'stage':'candidates_frozen','selection_law':'learned','purpose':'fixed_already_seen_mechanics','models':{k:v['identity'] for k,v in r['models'].items()},'new_entropy':0})
  put(out/'MODEL_SEAL.private.json',seal);ev=Evaluation(policies,seal)
  for fixture in r['old_fixtures']:
   wr=read(fixture['worlds']['path'],fixture['worlds']['identity']);ar=read(fixture['actions']['path'],fixture['actions']['identity'])
   worlds=[json.loads(x) for x in gzip.decompress(wr).splitlines()];need(len(worlds)==1,'ONE_OLD_WORLD')
   world=worlds[0];acts=[json.loads(x) for x in gzip.decompress(ar).splitlines()]
   old=[x for x in acts if x['label']=='e6' and x['tick']==0];need(len(old)==1,'ONE_OLD_E6_ROOT')
   old=old[0];public=world['public'];decision=policies.decide(public)
   need(decision['parent_action']==old['action'],'OLD_PARENT_ROOT_ACTION_EXACT')
   oldraw=old['prediction_f64le_hex'];old50={'q':oldraw['q6'],'belief':oldraw['belief'],'mass':oldraw['mass'],'bank':oldraw['bank'],'logit':oldraw['out4'][48:]}
   actual=decision['complete_prediction_f64le_hex']['e6'];word_diff=0
   for key in old50:
    x,y=bytes.fromhex(old50[key]),bytes.fromhex(actual[key]);need(len(x)==len(y),'FIELD_EXTENT')
    word_diff+=sum(x[j:j+8]!=y[j:j+8] for j in range(0,len(x),8))
   counts['old_parent_full_fields_compared']+=50;counts['old_parent_words_different']+=word_diff
   ps,gains,tails=ev.observe(public,decision);flow_records={}
   if decision['parent_action'] in (4,5):
    counts['root_submit_worlds']+=1
    for law in ('learned','independent'):
     payoff={F(x):F(m) for x,m in world['laws'][law]['e6']['payoff']}
     expected=payoff.get(F(1),F()) if decision['parent_action']==5 else payoff.get(F(-1),F())
     need(ps[law]==expected,'OLD_ENDPOINT_F64_EXACT')
     counts['old_endpoint_exact_checks']+=1
    # Original PMF engine, with the already executed actual root decisions.
    def callback(label,pub,state,mask,key):
     need(state['tick']==0 and state['charges']==0,'ROOT_TERMINAL_FLOW_ONLY')
     return decision['parent_action'] if label=='e6' else decision['sides'][label]
    flow=policies.mods['policy_flow'].ReachableOriginalPolicy(public,policies.interfaces,policies.actors['e6'],ev.independent,callback,counts,lambda c:None)
    for law in ('learned','independent'):
     vals={label:flow.evaluate(law,label) for label in ROLES}
     need(vals['e6']['mean']==F(world['laws'][law]['e6']['mean']),'ORIGINAL_PARENT_PMF_MEAN')
     for label in LABELS:
      need(vals[label]['mean']-vals['e6']['mean']==gains[law][label],'ROOT_DIFFERENCE_EXACT_PMF')
      need(vals[label]['calls']==vals['e6']['calls']==1 and vals[label]['fees']==0,'SAME_STOPPING_FEES')
      counts['full_PMF_difference_checks']+=1
     flow_records[law]={label:{'mean':str(v['mean']),'calls':str(v['calls']),'payoff':[[str(x),str(m)] for x,m in sorted(v['payoff'].items())]} for label,v in vals.items()}
   else:
    need(len(decision['complete_prediction_f64le_hex'])==1 and all(s==decision['parent_action'] for s in decision['sides'].values()),'NONTERMINAL_NO_CHILD_CALL')
    need(all(x==0 for g in gains.values() for x in g.values()) and all(x==0 for x in tails.values()),'EXACT_ZERO_DIFFERENCES')
    counts['nonterminal_structural_zeros']+=1
   if fixture['cohort']=='iid':need(decision['scope'] is False,'DECLARED_IID_SCOPE_FALSE')
   else:need(decision['scope'] is True,'DECLARED_OOD_SCOPE_TRUE')
   observations.append({'cohort':fixture['cohort'],'index':fixture['index'],'source_world':fixture['worlds']['identity'],
    'public':public,'decision':decision,'old_parent_differing_words':word_diff,
    'endpoint_f64le_hex':{k:None if v is None else struct.pack('<d',float(v)).hex() for k,v in ps.items()},
    'gains':{k:{l:str(v) for l,v in gs.items()} for k,gs in gains.items()},'tails':{k:str(v) for k,v in tails.items()},'flow':flow_records})
   counts['old_worlds_complete']+=1
  need(counts['old_worlds_complete']==32 and counts['root_submit_worlds']>0,'FIXED_OLD_WORLD_EXTENT')
  policies.verify_unchanged();result['passed']=True
 except BaseException as exc:
  result['failure']={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
 finally:
  if policies is not None:
   result['Actor_counts']=dict(policies.counts);result['numeric_profile']=policies.profile
   try:policies.verify_unchanged();result['all_models_unchanged']=True
   except BaseException as exc:result['passed']=False;result['finalization_error']=str(exc)
  if ev is not None:result['evaluation_counts']=dict(ev.counts)
  result.update(counts=dict(counts),CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-wall,
   source=pin(Path(__file__).read_bytes()),implementation=r['implementation'],models={k:v['identity'] for k,v in r['models'].items()})
  body=gzip.compress(wire(observations),mtime=0);result['observations']=put(out/'OBSERVATIONS.private.json.gz',body)
  put(out/'RESULT.public.json',wire(result))
 print(json.dumps({'passed':result['passed'],'CPU_seconds':result['CPU_seconds'],'counts':dict(counts),'failure':result.get('failure')},sort_keys=True),flush=True)
 need(result['passed'],'OLD_WORLD_MECHANICS_FAILED')
if __name__=='__main__':main()
