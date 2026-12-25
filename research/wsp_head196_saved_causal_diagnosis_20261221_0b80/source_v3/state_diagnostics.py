"""Same-state saved-word metrics and exact representation alias witnesses."""
import struct
from fractions import Fraction
from bounded_arithmetic import *
ARMS=('direct_q147','direct_belief49','direct_joint196','pgd20','pgd100','pgd500','pgd2000')
def need(c,m):
 if not c:raise ValueError(m)
def category(a):return 'STOP' if a==0 else ('SUBMIT'+str(a) if a in (4,5) else 'CONTINUE'+str(a))
class AliasIndex:
 def __init__(self):self.groups={};self.states=0
 def put(self,hbytes,mask,optimal,actions,where):
  key=hbytes+bytes([sum((1<<i) for i,v in enumerate(mask) if v)])
  self.states+=1;count('alias_state_records')
  if key not in self.groups:
   refs=[] if optimal==key[-1] else [(where,optimal)]
   self.groups[key]=[optimal,1,refs,actions];return
  g=self.groups[key];g[1]+=1
  need(g[3]==actions,'identical H/mask different observed actions')
  new=g[0]&optimal
  if new!=g[0]:
   g[2].append((where,optimal));need(len(g[2])<=6,'at most six alias witnesses');g[0]=new
 def output(self):
  conflicts=[]
  for key,g in self.groups.items():
   if g[0]==0 and len(conflicts)<512:conflicts.append({'hidden_f64le_hex':key[:-1].hex(),'mask_bits':key[-1],'states':g[1],'witnesses':[{'location':w,'teacher_optimal_bits':b} for w,b in g[2]],'observed_parent_and_seven_actions':list(g[3])})
  return {'states':self.states,'distinct_exact_inputs':len(self.groups),'conflicting_input_groups':sum(g[0]==0 for g in self.groups.values()),'witness_group_cap':512,'witness_selection':'first 512 groups in fixed world/state order','conflicts':conflicts,'extra_dynamic_readout_inputs':[],
   'source_contract':'fixed deterministic W2/b2, sigmoid/out8, first-legal mask decoder','no_global_policy_or_root_impossibility_claim':True}
def prepare_state(reader,case,aliases):
 n=case['states'];world=reader.json(case['world']);masks=world['masks']
 need(world['root']==0 and len(masks)==len(world['states'])==n,'world shape')
 need(all(len(m)==6 and all(type(v) in (bool,int) and v in (0,1) for v in m) and any(m) for m in masks),'legal masks')
 teacher=reader.json(case['teacher_optimal']);witness=reader.json(case['teacher_witness'])
 need(witness['passed'] is True and witness['states']==n and witness['new_maxDP']==0,'saved Bellman qualification')
 need(len(teacher['values'])==len(teacher['q'])==len(teacher['optimal_actions_bitset'])==n,'teacher axes')
 vals=[parse(x) for x in teacher['values']];q=[];gaps=[]
 for i,(row,mask) in enumerate(zip(teacher['q'],masks)):
  need(len(row)==6,'teacher six Q')
  qr=[None if v is None else parse(v) for v in row]
  need(all((v is not None)==good for v,good in zip(qr,mask)),'teacher/legal matching')
  bits=0;gr=[]
  for a,v in enumerate(qr):
   if v is None:gr.append(None);continue
   need(v<=vals[i],'saved local teacher maximum')
   if v==vals[i]:bits|=1<<a
   gr.append(sub(vals[i],v));count('teacher_legal_Q')
  need(bits==teacher['optimal_actions_bitset'][i] and bits>0,'full optimal set')
  q.append(qr);gaps.append(gr)
 hraw=reader.decoded(case['hidden']);need(len(hraw)==n*48*8,'hidden shape')
 for w, in struct.iter_unpack('<Q',hraw):
  need(((w>>52)&2047)!=2047,'finite hidden word');count('hidden_words_checked')
 frows=raw_words(reader.decoded(case['forward50']),50,n)
 owords=raw_words(reader.decoded(case['out0']),4,n)
 targets=[[units(x) for x in row] for row in raw_words(reader.decoded(case['target']),4,n)]
 actions={'e6':reader.raw(case['baselines']['e6']['actions'])};tails={'e6':[]}
 need(len(actions['e6'])==n,'parent action axis')
 for i,row in enumerate(frows):
  need(tuple(row[j] for j in (1,2,3,7))==owords[i],'saved OUT0 identity')
  qr=[units(x) for x in row[:8]];tails['e6'].append(qr)
  need(first_legal(qr[:6],masks[i])==actions['e6'][i],'parent saved argmax')
  count('parent_state_rows')
 for arm in ARMS:
  actions[arm]=reader.raw(case['candidates'][arm]['actions'])
  need(len(actions[arm])==n,'candidate action axis')
  tails[arm]=[[units(x) for x in row] for row in raw_words(reader.decoded(case['candidates'][arm]['tail']),8,n)]
  for i,row in enumerate(tails[arm]):
   need(first_legal(row[:6],masks[i])==actions[arm][i],'candidate saved argmax')
   count('candidate_state_rows')
 for i in range(n):
  aliases.put(hraw[i*384:(i+1)*384],masks[i],teacher['optimal_actions_bitset'][i],
   bytes(actions[p][i] for p in ('e6',)+ARMS),{'world':case['output_name'],'state':i,'group':case['group']})
 stats={};row_squares={};nonoptimal={}
 for policy in ('e6',)+ARMS:
  heads=[SSE() for _ in range(4)];sqrows=[];bad=[];transitions={}
  selected_gap=Fraction(0);gap_state=None;min_margin=None;tie_rows=0
  pair_min=None;pair_max=None;pair_sign={'negative':0,'zero':0,'positive':0}
  terminal_error=[(Fraction(0),None),(Fraction(0),None)]
  for i,(row,mask) in enumerate(zip(tails[policy],masks)):
   a=actions[policy][i];old=actions['e6'][i];square=0
   for j,k in enumerate((1,2,3,7)):
    if j<3 and not mask[k]:continue
    square+=heads[j].put(row[k],targets[i][j])
   sqrows.append(square)
   is_bad=not (teacher['optimal_actions_bitset'][i]&(1<<a));bad.append(is_bad)
   if gaps[i][a]>selected_gap:selected_gap=gaps[i][a];gap_state=i
   others=[row[k] for k,v in enumerate(mask) if v and k!=a]
   margin=row[a]-max(others) if others else None
   if margin is not None:
    need(margin>=0,'saved selected margin')
    min_margin=margin if min_margin is None else min(min_margin,margin);tie_rows+=margin==0
   pd=(row[a]-row[old])-(tails['e6'][i][a]-tails['e6'][i][old])
   pair_min=pd if pair_min is None else min(pair_min,pd);pair_max=pd if pair_max is None else max(pair_max,pd)
   pair_sign['negative' if pd<0 else 'positive' if pd>0 else 'zero']+=1
   key=category(old)+'->'+category(a);transitions[key]=transitions.get(key,0)+1
   for k in (4,5):
    if not mask[k]:continue
    err=abs(sub(fraction_units(row[k]),q[i][k]));count('terminal_Q_error_comparisons')
    if err>terminal_error[k-4][0]:terminal_error[k-4]=(err,i)
  row_squares[policy]=sqrows;nonoptimal[policy]=bad
  stats[policy]={'head_residuals':[x.output() for x in heads],'nonoptimal_states':sum(bad),
   'selected_teacher_gap_max':{'value':record(selected_gap),'state':gap_state},
   'minimum_selected_margin':None if min_margin is None else dyadic_record(min_margin),
   'selected_tie_rows':tie_rows,'parent_to_candidate_action_categories':transitions,
   'selected_vs_parent_pair_margin_change':{'minimum':dyadic_record(pair_min),'maximum':dyadic_record(pair_max),'sign_counts':pair_sign},
   'terminal_Q_exact_teacher_max_errors':[{'action':k+4,'error':record(x),'state':i} for k,(x,i) in enumerate(terminal_error)]}
 rounding=[]
 for j,a in enumerate((1,2,3)):
  mx=Fraction(0);idx=None;rows=0
  for i,mask in enumerate(masks):
   if not mask[a]:continue
   err=abs(sub(fraction_units(targets[i][j]),q[i][a]));rows+=1;count('target_rounding_comparisons')
   if err>mx:mx=err;idx=i
  rounding.append({'head':a,'rows':rows,'max_error':record(mx),'state':idx})
 return {'case':case,'world':world,'masks':masks,'teacher_values':vals,'teacher_Q':q,'teacher_gaps':gaps,
  'optimal_bits':teacher['optimal_actions_bitset'],'actions':actions,'tails':tails,
  'row_squares':row_squares,'nonoptimal':nonoptimal,
  'summary':{'policies':stats,'target_Q_rounding':rounding,'belief_target_scope':'saved clipped own posterior logit; not exact terminal Q'}}
