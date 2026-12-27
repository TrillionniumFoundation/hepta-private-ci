"""Exact descriptive summaries of the frozen factorial axes."""
from fractions import Fraction as F
from contract import LAWS, MODES, policy_key

def merge_summaries(rows, selector):
 roots={'positive':0,'zero':0,'negative':0};states=dict(roots)
 total=F(0);worst_root=worst_state=None;root_case=state_location=None
 for row in rows:
  value=selector(row);d=F(value['root_delta']);total+=d
  roots['positive' if d>0 else 'negative' if d<0 else 'zero']+=1
  for key in states:states[key]+=value['sign_counts'][key]
  if worst_root is None or d<worst_root:worst_root,root_case=d,row['case_id']
  w=F(value['worst_delta'])
  if worst_state is None or w<worst_state:
   worst_state=w;state_location=dict(case_id=row['case_id'],state_index=value['worst_state_index'])
 return dict(worlds=len(rows),root_sign_counts=roots,all_state_sign_counts=states,
  root_delta_sum_exact=str(total),root_delta_mean_exact=str(total/len(rows)),
  root_delta_mean_float_for_display=float(total/len(rows)),worst_root_delta_exact=str(worst_root),
  worst_root_case_id=root_case,worst_state_delta_exact=str(worst_state),worst_state_location=state_location)

def aggregate(reports):
 groups={'all_exposed_177':reports}
 for rec in reports:groups.setdefault(rec['source_group_key'],[]).append(rec)
 result={}
 for group,rows in groups.items():
  comparisons={};interactions={}
  for evaluation in LAWS:
   comparisons[evaluation]={};interactions[evaluation]={}
   for calibration in LAWS:
    for mode in MODES:
     key=policy_key(calibration,mode)
     comparisons[evaluation][key]=merge_summaries(rows,lambda r:r['values'][evaluation][key]['value_change'])
    interactions[evaluation][calibration]=merge_summaries(rows,lambda r:r['interactions'][evaluation][calibration])
  actions={}
  for calibration in LAWS:
   for mode in MODES:
    key=policy_key(calibration,mode);matrix=[[0]*6 for _ in range(6)]
    for r in rows:
     for i in range(6):
      for j in range(6):matrix[i][j]+=r['action_changes'][key]['matrix'][i][j]
    actions[key]=dict(rows='baseline action',columns='oracle diagnostic action',matrix=matrix,
       changed=sum(matrix[i][j] for i in range(6) for j in range(6) if i!=j))
  result[group]=dict(worlds=len(rows),states=sum(r['states'] for r in rows),
      comparisons_by_evaluation_law=comparisons,interactions=interactions,action_changes=actions)
 return result
