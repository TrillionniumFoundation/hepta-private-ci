"""Original Actor validation, development only, with two explicit parent references."""
import argparse,gzip,hashlib,json,math,os,platform,sys,time
from fractions import Fraction as F
from pathlib import Path
import numpy as np
E=Path('/home/qian-qi/hepta-belief-joint-7b12-v1.verified/full_scientific_evidence')
PS='f51f30195db1ed5d3fe5cc9903889ae67948ae2c33e58be3a71048ff49ee0033'
PROTO='f91d69794557cf03fefc9e21ecf1289c5221ca29ed18e612e687a97ca57d74b8'
def ident(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def bits(a,b):
 x,y=np.asarray(a,dtype='<f8'),np.asarray(b,dtype='<f8')
 return x.shape==y.shape and x.tobytes()==y.tobytes()
def check(p,a,p0,a0,L,U):
 p,p0,L,U=map(F,(p,p0,L,U));d=max((p-p0)*(p+p0-2*q) for q in (L,U))
 stop=a==a0 if a0<4 else a in (4,5)
 sign=a0<4 or a==a0 or (a0==4 and a==5 and L>=F(1,2)) or (a0==5 and a==4 and U<=F(1,2))
 return {'brier':d<=0,'stopping':bool(stop),'sign':bool(sign),'brier_delta':str(d),'passed':bool(d<=0 and stop and sign)}
def prior_action(r):
 if r['target']<4:return r['target']
 q={4:1-2*r['parent'],5:2*r['parent']-1}
 return max((a for a in (4,5) if r['mask'][a]),key=lambda a:q[a])
def counts(rows):
 out={k:sum(not r[k] for r in rows) for k in ('brier','stopping','sign')}
 out['any_contract']=sum(not r['passed'] for r in rows);return out
def main(args):
 cpu,wall=time.process_time(),time.perf_counter()
 source=Path(__file__).resolve().parent/'frozen_source';sys.path.insert(0,str(source))
 from fresh_interfaces_4304 import load_interfaces
 from experiment_base import inputs,actor,physical_states,q_bounds,MUTABLE,PROTECTED,first_legal
 raw=(source/'FROZEN_PROTOCOL.json').read_bytes();assert hashlib.sha256(raw).hexdigest()==PROTO
 proto=json.loads(raw);closure=source/'private_inputs/source_closure'
 assert ident((closure/'SOURCE_IDENTITY.json').read_bytes())==proto['source_closure_manifest']
 I=load_interfaces(np,closure);model,bodies,_=inputs(source/'private_inputs');parent=bodies['parent']
 assert hashlib.sha256(parent.tobytes()).hexdigest()==PS
 raw=Path(args.candidate).read_bytes()
 assert len(raw)==1568 and hashlib.sha256(raw).hexdigest()==args.sha256
 candidate=np.frombuffer(raw,dtype='<f8').copy();assert np.isfinite(candidate).all()
 assert bits(candidate[PROTECTED],parent[PROTECTED])
 delta=[F(float(a))-F(float(b)) for a,b in zip(candidate[MUTABLE],parent[MUTABLE])]
 assert max(map(abs,delta))<=F(1,16) and sum(x*x for x in delta)<=F(49,256)
 worlds=json.loads((E/'development/worlds.json').read_bytes())
 assert len(worlds)==64
 publics={w['world_id']:w['public'] for w in worlds};assert len(publics)==64
 paths=sorted((E/'development').glob('constraint_rows_*.json.gz'));rows=[]
 for p in paths:rows+=json.loads(gzip.decompress(p.read_bytes()))
 assert len(rows)==466
 cr_raw=Path(args.contract_rows).read_bytes();assert hashlib.sha256(cr_raw).hexdigest()==args.contract_sha256
 cr_loaded=json.loads(gzip.decompress(cr_raw));cr_rows=cr_loaded if isinstance(cr_loaded,list) else cr_loaded['rows']
 cr_map={(x['world_id'],x['state_index']):x for x in cr_rows};assert len(cr_map)==466
 assert all('parent_action' in x for x in cr_rows)
 states={}
 for name,public in publics.items():
  ss,_,masks=physical_states(I,public);states[name]=(ss,masks)
 policies={n:actor(I,model,b) for n,b in [('parent',parent),('candidate',candidate)]}
 cost={n:{'count':0,'cpu_seconds':0.,'wall_seconds':0.} for n in policies};out=[]

 for j,r in enumerate(rows):
  name,slot=r['world_id'],r['state_index'];ss,masks=states[name]
  assert list(masks[slot])==r['mask']
  preds={}
  for n,policy in policies.items():
   c,w=time.process_time(),time.perf_counter();preds[n]=policy.predict(publics[name],ss[slot])
   cost[n]['count']+=1;cost[n]['cpu_seconds']+=time.process_time()-c;cost[n]['wall_seconds']+=time.perf_counter()-w
  p0,p=preds['parent'],preds['candidate'];a0=first_legal(p0['q'],r['mask']);a=first_legal(p['q'],r['mask'])
  archived_a=prior_action(r);lo,hi=q_bounds(p0['bank']);cr=cr_map[(name,slot)]
  assert F(cr['parent'])==F(r['parent']) and list(cr['mask'])==r['mask']
  assert F(cr['q_lower'])==F(r['q_lower']) and F(cr['q_upper'])==F(r['q_upper'])
  fixed={k:bits(p0[k],p[k]) for k in ('mass','bank')};fixed['q0_to_q3']=bits(p0['q'][:4],p['q'][:4])
  out.append({'row':j,'world_id':name,'state_index':slot,'archived_parent_probability':r['parent'],
   'current_parent_probability':p0['belief'],'candidate_probability':p['belief'],
   'planning_parent_probability':cr['planning_parent_probability'],
   'r2_contract_fixed_q':cr['fixed_q'],'current_parent_fixed_q':p0['q'][:4],
   'current_candidate_fixed_q':p['q'][:4],'current_parent_fixed_q_bits_equal_to_contract':bits(p0['q'][:4],cr['fixed_q']),
   'archived_parent_action':archived_a,'current_parent_action':a0,'candidate_action':a,'r2_contract_parent_action':int(cr['parent_action']),
   'teacher_action':r['target'],'archived_q_bounds':[str(F(r['q_lower'])),str(F(r['q_upper']))],
   'current_q_bounds':[str(F(lo)),str(F(hi))],'protected_outputs':fixed,
   'against_archived_parent':check(p['belief'],a,r['parent'],archived_a,r['q_lower'],r['q_upper']),
   'against_same_producer_parent':check(p['belief'],a,p0['belief'],a0,r['q_lower'],r['q_upper']),
   'against_planning_parent':check(p['belief'],a,cr['planning_parent_probability'],int(cr['parent_action']),r['q_lower'],r['q_upper']),
   'against_archived_p_current_Q_hybrid':check(p['belief'],a,r['parent'],first_legal(p0['q'][:4]+[1-2*r['parent'],2*r['parent']-1],r['mask']),r['q_lower'],r['q_upper']),
   'parent_platform_drift_alone':check(p0['belief'],a0,r['parent'],archived_a,r['q_lower'],r['q_upper']),
   'parent_probability_bits_equal_to_archive':bits([p0['belief']],[r['parent']]),
   'candidate_probability_bits_equal_to_current_parent':bits([p['belief']],[p0['belief']])})
 ref={key:counts([r[key] for r in out]) for key in ('against_archived_parent','against_same_producer_parent','against_planning_parent','against_archived_p_current_Q_hybrid','parent_platform_drift_alone')}
 preservation={k:sum(not r['protected_outputs'][k] for r in out) for k in ('mass','bank','q0_to_q3')}
 summary={'schema':'hepta-union-r2-original-actor-development-validation-v1',
  'candidate':ident(raw),'parent_sha256':PS,'protocol_sha256':PROTO,'r2_contract_rows':ident(cr_raw),
  'source_closure_manifest':proto['source_closure_manifest'],'validator':ident(Path(__file__).read_bytes()),
  'development_worlds':64,'development_states':len(rows),'confirmation_rows_read':0,
  'new_worlds':0,'new_candidate_bodies':0,'new_optimizer_calls':0,'full_original_Actor_forwards':cost,
  'semantic_union_contract':'robust Brier AND parent continuation/STOP preservation AND robust terminal sign, regardless of teacher-selected branch',
  'references':{'against_archived_parent':'archived p0, archived parent action inferred from protected teacher category and terminal sign, archived q envelope',
  'against_planning_parent':'r2 planning p0/action from saved-feature head arithmetic, archived q envelope',
  'against_archived_p_current_Q_hybrid':'diagnostic hybrid of archived p0 and current producer Q; not a full archived baseline',
  'against_same_producer_parent':'same original Actor producer parent p0/action, with archived q envelope held fixed; current bank envelope recorded separately',
  'parent_platform_drift_alone':'same parent bytes evaluated on this producer against archived p0/action/envelope; not edit benefit'},
  'failures':ref,'protected_output_failures':preservation,
  'r2_fixed_q_reference_scope':'r2 fixed Q reconstructed from frozen phi/head; original development rows did not store complete original Actor Q values',
  'archived_original_full_Q_snapshot_available':False,
  'current_parent_fixed_q_drift_rows_vs_r2_contract':sum(not r['current_parent_fixed_q_bits_equal_to_contract'] for r in out),
  'max_current_parent_fixed_q_drift_vs_r2_contract':max(abs(float(a)-float(b)) for r in out for a,b in zip(r['current_parent_fixed_q'],r['r2_contract_fixed_q'])),
  'current_parent_probability_drift_vs_planning_rows':sum(not bits([r['current_parent_probability']],[r['planning_parent_probability']]) for r in out),
  'max_current_parent_probability_drift_vs_planning':max(abs(r['current_parent_probability']-r['planning_parent_probability']) for r in out),
  'parent_probability_drift_states':sum(not r['parent_probability_bits_equal_to_archive'] for r in out),
  'parent_action_drift_states':sum(r['archived_parent_action']!=r['current_parent_action'] for r in out),
  'current_parent_action_drift_vs_r2_contract':sum(r['current_parent_action']!=r['r2_contract_parent_action'] for r in out),
  'archived_action_inference_drift_vs_r2_contract':sum(r['archived_parent_action']!=r['r2_contract_parent_action'] for r in out),
  'current_producer_parent_support_complete_verified':all(r['archived_parent_action']==r['current_parent_action']==r['r2_contract_parent_action'] for r in out),
  'max_parent_probability_drift':max(abs(r['current_parent_probability']-r['archived_parent_probability']) for r in out),
  'candidate_probability_changed_states':sum(not r['candidate_probability_bits_equal_to_current_parent'] for r in out),
  'candidate_strict_brier_improvement_states_against_live':sum(F(r['against_same_producer_parent']['brier_delta'])<0 for r in out),
  'candidate_changes_parent_action_states':sum(r['candidate_action']!=r['current_parent_action'] for r in out),
  'candidate_teacher_action_mismatches':sum(r['candidate_action']!=r['teacher_action'] for r in out),
  'exact_actual_max_abs_delta':str(max(map(abs,delta))),'exact_actual_norm2':str(sum(x*x for x in delta)),
  'protected_parameter_words':147,'mutable_parameter_words':49,
  'strict_all_three_reference_contracts_passed':not ref['against_planning_parent']['any_contract'] and all(r['archived_parent_action']==r['current_parent_action']==r['r2_contract_parent_action'] for r in out) and not any(preservation.values()) and not ref['against_archived_parent']['any_contract'] and not ref['against_same_producer_parent']['any_contract'],
  'automatic_promotion':False,'production_changes':0,'scientific_scope':'development-only posthoc candidate diagnosis, no confirmation use',
  'runtime':{'python':platform.python_version(),'numpy':np.__version__,'thread_env':{k:os.environ.get(k) for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS')}},
  'cost':{'cpu_seconds':time.process_time()-cpu,'wall_seconds':time.perf_counter()-wall}}
 dest=Path(args.output);dest.mkdir(parents=True,exist_ok=False)
 for name,data in [('ACTOR_VALIDATION.json',summary),('ACTOR_VALIDATION_ROWS.json',out)]:
  (dest/name).write_text(json.dumps(data,sort_keys=True,indent=2)+'\n')
 print(json.dumps(summary))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--candidate',required=True);p.add_argument('--sha256',required=True);p.add_argument('--output',required=True);p.add_argument('--contract-rows',required=True);p.add_argument('--contract-sha256',required=True)
 main(p.parse_args())
