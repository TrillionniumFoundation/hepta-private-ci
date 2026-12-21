"""Exact action-value calibration and paired finite-DAG decompositions."""
from fractions import Fraction as F
from value_io import need
from contract import LAWS, MODES, policy_key

def first_legal(scores,mask):
 need(len(scores)==len(mask)==6,'six-action axes')
 best=None
 for a,legal in enumerate(mask):
  if legal:
   need(type(scores[a]) is F,'finite rational legal score')
   if best is None or scores[a]>scores[best]:best=a
 need(best is not None,'nonempty legal set')
 return best

def reference_tables(law,baseline_values,baseline_actions,network,counts,budget):
 n=law['n'];need(len(baseline_values)==len(baseline_actions)==len(network)==n,'baseline axes')
 qs=[];advantages=[]
 for i in range(n):
  if i%128==0:budget()
  row=[None]*6;arow=[None]*6
  need(network[i][0]==law['rewards'][i][0]==0,'fixed STOP score equals reference reward')
  counts['constant_STOP_identity_checks']+=1
  for a in range(6):
   if not law['masks'][i][a]:continue
   if a in (0,4,5):q=law['rewards'][i][a]
   else:
    edges=law['edges'][i][a]
    q=sum((p*(baseline_values[ch]-fee) for p,ch,fee in edges),F(0))
    counts['reference_Q_continuation_edge_products']+=len(edges)
   row[a]=q;arow[a]=q-baseline_values[i]
   counts['reference_Q_legal_values']+=1;counts['reference_advantage_differences']+=1
  need(arow[baseline_actions[i]]==0,'saved baseline Bellman equality under original law')
  counts['baseline_zero_advantage_checks']+=1;qs.append(row);advantages.append(arow)
 return qs,advantages

def construct_policies(network,masks,tables,advantages,counts,budget):
 policies={}
 for calibration_law in LAWS:
  reference=tables[calibration_law]
  for mode in MODES:
   actions=[]
   for i,mask in enumerate(masks):
    if i%128==0:budget()
    scores=list(network[i])
    if mode in ('B1_C0','B1_C1'):
     for a in (4,5):
      if mask[a]:scores[a]=reference[i][a]
    if mode in ('B0_C1','B1_C1'):
     for a in (1,2,3):
      if mask[a]:scores[a]=reference[i][a]
    action=first_legal(scores,mask);actions.append(action)
    counts['privileged_policy_argmax_rows']+=1
    if mode=='B1_C1':
     need(advantages[calibration_law][i][action]>=0,'own-law full greedy advantage is nonnegative')
     counts['own_calibration_full_greedy_advantage_checks']+=1
   policies[policy_key(calibration_law,mode)]=actions
 return policies

def signed_summary(values,root):
 need(len(values)>0 and 0<=root<len(values),'nonempty summary')
 signs={'positive':0,'zero':0,'negative':0};worst=best=values[0];wi=bi=0
 for i,d in enumerate(values):
  signs['positive' if d>0 else 'negative' if d<0 else 'zero']+=1
  if d<worst:worst,wi=d,i
  if d>best:best,bi=d,i
 return dict(states=len(values),sign_counts=signs,root_delta=str(values[root]),
    worst_delta=str(worst),worst_state_index=wi,best_delta=str(best),best_state_index=bi)

def explain_values(law,actions,values,baseline,advantage,root,own_full_greedy,counts,budget):
 delta=[]
 for x,y in zip(values,baseline):
  delta.append(x-y);counts['paired_state_value_differences']+=1
 selected=[]
 for i,a in enumerate(actions):
  if i%128==0:budget()
  adv=advantage[i][a];need(type(adv) is F,'selected legal advantage')
  selected.append(adv);counts['selected_advantage_lookups']+=1
  future=F(0)
  if a in (1,2,3):
   edges=law['edges'][i][a]
   future=sum((p*delta[ch] for p,ch,_ in edges),F(0))
   counts['selected_future_difference_edge_products']+=len(edges)
  need(delta[i]==adv+future,'exact local advantage plus candidate-future change')
  counts['exact_value_decomposition_checks']+=1
  if own_full_greedy:
   need(delta[i]>=0,'DAG full-greedy policy improvement under its own calibration law')
   counts['own_calibration_full_greedy_value_checks']+=1
 return delta,dict(value_change=signed_summary(delta,root),
    selected_reference_advantage=signed_summary(selected,root))
