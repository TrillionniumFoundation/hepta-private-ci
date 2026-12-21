"""One complete factorial case from original world and saved baseline rows."""
import gzip, json, math, struct
from fractions import Fraction as F
from value_io import need, checked_file
from contract import LAWS, MODES, policy_key
from factorial_math import first_legal, reference_tables, construct_policies, explain_values, signed_summary
import frozen_value_core as core
ROW=struct.Struct('<50d')

def baseline(rec,raw,counts,budget):
 n=rec['states'];fraw=gzip.decompress(checked_file(rec['saved']['forward']))
 need(len(fraw)==400*n,'complete saved fifty-word baseline predictions')
 actions=list(checked_file(rec['saved']['actions']));need(len(actions)==n,'complete baseline actions')
 network=[]
 for i in range(n):
  if i%128==0:budget()
  words=ROW.unpack_from(fraw,i*400)
  need(all(math.isfinite(x) for x in words),'all original fifty outputs finite')
  q=[F(x) for x in words[:6]];network.append(q)
  counts['saved_baseline_forward_rows']+=1
  counts['saved_baseline_F64_score_decodes']+=6
  need(first_legal(q,raw['masks'][i])==actions[i],'same original first-legal argmax')
  counts['saved_baseline_argmax_rows']+=1
 values={}
 for law in LAWS:
  obj=json.loads(gzip.decompress(checked_file(rec['saved'][law])))
  need(obj['case_id']==rec['case_id'] and obj['arm']=='baseline' and obj['law']==law
       and obj['root']==rec['root'] and len(obj['values_exact'])==n,'same complete baseline value table')
  values[law]=[F(x) for x in obj['values_exact']]
  counts['saved_baseline_value_Fraction_decodes']+=n
 return network,actions,values

def evaluate_case(rec,raw,out,counts,budget):
 n=rec['states'];root=rec['root'];ordinal=rec['ordinal']
 need(set(raw)=={'masks','public','raw_laws','root','states'} and len(raw['states'])==n
      and len(raw['masks'])==n and raw['root']==root and set(raw['raw_laws'])==set(LAWS),'original world axes')
 prefix='cases/%03d_%s'%(ordinal,rec['case_id'])
 network,base_actions,base_values=baseline(rec,raw,counts,budget)
 laws={};tables={};advantages={};table_pins={}
 for law in LAWS:
  budget();laws[law]=core.prepare_law(raw['raw_laws'][law],raw['states'],raw['masks'],counts)
  out.event(dict(kind='REFERENCE_Q_BEGIN',ordinal=ordinal,law=law,states=n))
  tables[law],advantages[law]=reference_tables(laws[law],base_values[law],base_actions,network,counts,budget)
  table_pins[law]=out.json(prefix+'/'+law+'_REFERENCE_Q_AND_ADVANTAGES.json.gz',dict(
   case_id=rec['case_id'],law=law,reference='saved BP4 fixed policy',
   Q=[[None if x is None else str(x) for x in row] for row in tables[law]],
   A=[[None if x is None else str(x) for x in row] for row in advantages[law]]),True)
  out.event(dict(kind='REFERENCE_Q_COMPLETE',ordinal=ordinal,law=law,pin=table_pins[law]))
 policies=construct_policies(network,raw['masks'],tables,advantages,counts,budget)
 action_pins={};action_changes={}
 for key,actions in policies.items():
  action_pins[key]=out.save(prefix+'/'+key+'_ACTIONS.u8',bytes(actions));counts['policy_action_files']+=1
  matrix=[[0]*6 for _ in range(6)]
  for old,new in zip(base_actions,actions):matrix[old][new]+=1
  action_changes[key]=dict(matrix=matrix,changed=sum(matrix[i][j] for i in range(6) for j in range(6) if i!=j))
 values_report={};value_pins={};interactions={};interaction_pins={}
 for evaluation in LAWS:
  differences={};values_report[evaluation]={};value_pins[evaluation]={}
  for calibration in LAWS:
   for mode in MODES:
    budget();key=policy_key(calibration,mode)
    out.event(dict(kind='DP_BEGIN',ordinal=ordinal,evaluation_law=evaluation,policy=key,states=n))
    counts['DP_started']+=1
    values=core.evaluate(laws[evaluation],policies[key],counts,2124,923808)
    counts['DP_completed']+=1
    differences[key],summary=explain_values(laws[evaluation],policies[key],values,
        base_values[evaluation],advantages[evaluation],root,
        evaluation==calibration and mode=='B1_C1',counts,budget)
    summary['root_value_exact']=str(values[root]);summary['baseline_root_value_exact']=str(base_values[evaluation][root])
    values_report[evaluation][key]=summary
    value_pins[evaluation][key]=out.json(prefix+'/'+key+'__eval_'+evaluation+'_VALUES.json.gz',
      dict(case_id=rec['case_id'],calibration_law=calibration,mode=mode,evaluation_law=evaluation,
           root=root,values_exact=[str(x) for x in values]),True)
    out.event(dict(kind='DP_COMPLETE',ordinal=ordinal,evaluation_law=evaluation,policy=key,
                  value_pin=value_pins[evaluation][key],counts=counts))
  interactions[evaluation]={};interaction_pins[evaluation]={}
  for calibration in LAWS:
   d10=differences[policy_key(calibration,'B1_C0')]
   d01=differences[policy_key(calibration,'B0_C1')]
   d11=differences[policy_key(calibration,'B1_C1')]
   interaction=[c-a-b for a,b,c in zip(d10,d01,d11)]
   counts['factorial_interaction_rows']+=n
   interactions[evaluation][calibration]=signed_summary(interaction,root)
   interaction_pins[evaluation][calibration]=out.json(prefix+'/'+calibration+'__eval_'+evaluation+'_INTERACTION.json.gz',
      dict(case_id=rec['case_id'],calibration_law=calibration,evaluation_law=evaluation,
           definition='V11-V10-V01+V00',values_exact=[str(x) for x in interaction]),True)
 return dict(ordinal=ordinal,case_id=rec['case_id'],states=n,root=root,source_group_key=rec['source_group_key'],
   world_input=rec['world'],baseline_saved_inputs=rec['saved'],reference_tables=table_pins,
   action_artifacts=action_pins,action_changes=action_changes,values=values_report,value_artifacts=value_pins,
   interactions=interactions,interaction_artifacts=interaction_pins)
