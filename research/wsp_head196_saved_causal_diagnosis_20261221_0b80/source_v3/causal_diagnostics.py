"""Saved first-divergence/value identities and occupation regret; no graph propagation."""
from fractions import Fraction
from bounded_arithmetic import *
from state_diagnostics import ARMS,need,category
LAWS=('learned','independent')
SEMANTICS=('legacy','canonical')
def values(reader,key,n):
 a=reader.json(key)['values_exact'];need(len(a)==n,'value axis')
 return [parse(x) for x in a]
def occupancy(saved,n):
 a=saved['occupancy_exact'];need(len(a)==n,'occupancy axis')
 out=[parse(x) for x in a];need(all(x>=0 for x in out),'nonnegative saved occupancy')
 return out
def exact_sum(xs):
 result=Fraction(0)
 for x in xs:result=add(result,x)
 return result
def assert_identity(writer,kind,context,lhs,rhs):
 if lhs!=rhs:writer.failed_identity(kind,context,lhs,rhs)
def exposure(ctx,policy,occ):
 indices=[i for i,p in enumerate(occ) if p>0]
 sq=sum(ctx['row_squares'][policy][i] for i in indices)
 return {'reachable_states':len(indices),'reachable_teacher_nonoptimal_states':sum(ctx['nonoptimal'][policy][i] for i in indices),
  'reachable_Q1to3_logit_unweighted_SSE':dyadic_record(sq,2*DYADIC_EXP),
  'scope':'support-only SSE; not probability weighted and not a new training objective'}
class WorstFirstHit:
 def __init__(self):self.rows=[]
 def put(self,value,key,witness):
  if value>=0:return
  self.rows.append((value,key,witness));self.rows.sort(key=lambda t:(t[0],t[1]))
  if len(self.rows)>20:self.rows.pop()
 def output(self):return [x[2] for x in self.rows]
def parent_regret(ctx,actions,occ):
 total=terminal=continuation=Fraction(0)
 for i,(a,o) in enumerate(zip(actions,occ)):
  need(0<=a<6 and ctx['masks'][i][a],'legal parent teacher action')
  v=mul(o,ctx['teacher_gaps'][i][a]);total=add(total,v)
  if a in (0,4,5):terminal=add(terminal,v)
  else:continuation=add(continuation,v)
  count('parent_regret_terms')
 return {'total':total,'terminal':terminal,'continuation':continuation}
def regret_record(r):return {k:record(v) for k,v in r.items()}
def analyze_case(reader,writer,ctx,worst):
 case=ctx['case'];n=case['states'];saved_summary=reader.json(case['evaluation_summary'])
 need(saved_summary['output_name']==case['output_name'],'evaluation case identity')
 baseline_summary=reader.json(case['baseline_summary'])
 need(baseline_summary['case_id']==case['case_id'] and baseline_summary['states']==n,'baseline summary case identity')
 out={'world':case['output_name'],'group':case['group'],'split':case['split'],'states':n,'laws':{}}
 parent_regrets={};saved_regs={}
 for arm in ARMS:
  raw=reader.json(case['candidates'][arm]['regret'])['summary']
  r={k:parse(raw[k]['exact']) for k in ('total','terminal','continuation')}
  assert_identity(writer,'saved_candidate_regret_parts',{'case':case['output_name'],'arm':arm,'source':case['candidates'][arm]['regret']},r['total'],add(r['terminal'],r['continuation']))
  saved_regs[arm]=r
 for law in LAWS:
  bv={};bo={};bp={};ba={}
  for base in ('e6','r3'):
   paths=case['baselines'][base];ba[base]=reader.raw(paths['actions'])
   need(len(ba[base])==n,'baseline action axis')
   bv[base]={sem:values(reader,paths['laws'][law][sem],n) for sem in SEMANTICS}
   bp[base]=reader.json(paths['laws'][law]['pmf']);bo[base]=occupancy(bp[base],n)
   assert_identity(writer,'saved_baseline_calls',{'case':case['output_name'],'law':law,'base':base,'source':paths['laws'][law]['pmf']},exact_sum(bo[base]),parse(baseline_summary['laws'][law][base]['calls']['exact']))
   if law=='learned':
    r=parent_regret(ctx,ba[base],bo[base]);parent_regrets[base]=r
    assert_identity(writer,'parent_own_C_regret',{'case':case['output_name'],'base':base,'pmf':paths['laws'][law]['pmf'],'teacher':case['teacher_optimal']},r['total'],sub(ctx['teacher_values'][0],bv[base]['legacy'][0]))
    count('parent_regret_identities')
  need(ba['e6']==ctx['actions']['e6'],'same parent actions')
  lr={'parent_E6_exposure':exposure(ctx,'e6',bo['e6']),'arms':{}}
  for ai,arm in enumerate(ARMS):
   paths=case['candidates'][arm];pmf=reader.json(paths['laws'][law]['pmf']);occ=occupancy(pmf,n)
   first={}
   for key,s in pmf['firsthit_exact'].items():
    i=int(key);mass=parse(s)
    need(str(i)==key and 0<=i<n and mass>=0 and mass<=1,'firsthit state/probability')
    need(ctx['actions'][arm][i]!=ba['e6'][i],'firsthit belongs to E6 changed set')
    first[i]=mass
   hitmass=exact_sum(first.values());need(hitmass<=1,'firsthit total mass')
   ar={'firsthit_mass':record(hitmass),'firsthit_support_states':sum(p>0 for p in first.values()),
    'candidate_exposure':exposure(ctx,arm,occ),'semantics':{},
    'saved_risk_and_cost':{k:saved_summary['laws'][law][arm][k] for k in ('cvar95','cvar95_difference','calls','continuation','task_fees','call_delta','task_fee_delta')},
    'risk_scope':'saved PMF CVaR only; no additive CVaR attribution or new pricing'}
   for sem in SEMANTICS:
    cv=values(reader,paths['laws'][law][sem],n);delta=sub(cv[0],bv['e6'][sem][0]);total=Fraction(0);buckets={}
    for i,mass in sorted(first.items()):
     count('firsthit_terms')
     if not mass:continue
     d=sub(cv[i],bv['e6'][sem][i]);term=mul(mass,d);total=add(total,term)
     old=ba['e6'][i];new=ctx['actions'][arm][i];bucket=category(old)+'->'+category(new)
     b=buckets.setdefault(bucket,{'states':0,'mass':Fraction(0),'contribution':Fraction(0),'negative_states':0,'positive_states':0})
     b['states']+=1;b['mass']=add(b['mass'],mass);b['contribution']=add(b['contribution'],term)
     b['negative_states']+=term<0;b['positive_states']+=term>0
     if term<0:
      witness={'world':case['output_name'],'group':case['group'],'split':case['split'],'arm':arm,'law':law,'semantics':sem,'state':i,
       'parent_action':old,'candidate_action':new,'mask':ctx['masks'][i],'teacher_optimal_bits':ctx['optimal_bits'][i],
       'firsthit_mass':record(mass),'candidate_minus_E6_value':record(d),'contribution':record(term),
       'parent_Q_units_hex':[hex(x) for x in ctx['tails']['e6'][i][:6]],
       'candidate_Q_units_hex':[hex(x) for x in ctx['tails'][arm][i][:6]],'units_denominator_power_of_two':1074,
       'teacher_Q_exact':[None if x is None else str(x) for x in ctx['teacher_Q'][i]],
       'pinned_sources':{'pmf':paths['laws'][law]['pmf'],'candidate_values':paths['laws'][law][sem],
        'parent_values':case['baselines']['e6']['laws'][law][sem],'tail':paths['tail'],'teacher':case['teacher_optimal']},
       'interpretation':'conditional value includes every subsequent change; not instantaneous action effect'}
      worst.put(term,(case['ordinal'],ai,law,sem,i),witness)
    context={'case':case['output_name'],'arm':arm,'law':law,'semantics':sem,'pmf':paths['laws'][law]['pmf'],
     'candidate_values':paths['laws'][law][sem],'parent_values':case['baselines']['e6']['laws'][law][sem]}
    assert_identity(writer,'firsthit_root_gain',context,total,delta);count('firsthit_identities')
    ar['semantics'][sem]={'root_delta_E6':record(delta),'firsthit_sum':record(total),'identity_passed':True,
     'action_categories':{k:{f:record(v) if isinstance(v,Fraction) else v for f,v in b.items()} for k,b in buckets.items()}}
    if law=='learned' and sem=='legacy':
     r=saved_regs[arm]
     assert_identity(writer,'candidate_own_C_regret',context,r['total'],sub(ctx['teacher_values'][0],cv[0]))
     count('candidate_regret_identities')
     ar['regret_changes']={}
     for base in ('e6','r3'):
      differences={k:sub(parent_regrets[base][k],r[k]) for k in r}
      assert_identity(writer,'regret_gain_decomposition',{**context,'baseline':base},
       add(differences['terminal'],differences['continuation']),sub(cv[0],bv[base]['legacy'][0]))
      count('regret_decomposition_identities')
      ar['regret_changes'][base]={'parent_regret':regret_record(parent_regrets[base]),'candidate_regret':regret_record(r),
       'parent_minus_candidate_regret':regret_record(differences)}
   lr['arms'][arm]=ar
  out['laws'][law]=lr
 return out
def affine_price_certificate(saved_result,source_key):
 rows={}
 for law in LAWS:
  src=saved_result['aggregate']['all']['arms']['direct_joint196']['laws'][law]
  gain=src['legacy']['e6']['mean_root_gain']['exact'];calls=src['cost']['mean_call_delta']['e6']['exact']
  gv=sign_saved_rational(gain);cv=sign_saved_rational(calls)
  rows[law]={'saved_mean_value_delta_exact':gain,'saved_mean_call_delta_exact':calls,
   'signs':{'value':gv,'calls':cv},'strictly_dominated_for_all_nonnegative_declared_prices':gv<0 and cv>0,
   'source_json_pointer':'/aggregate/all/arms/direct_joint196/laws/'+law}
 return {'source':source_key,'rows':rows,'candidate':'direct_joint196','reference':'e6','cohort':'all305 exposed',
  'objective':'J = mean legacy task value - kappa * mean inclusive decisions - edit_cost / reuse',
  'assumptions':{'kappa':'>= 0, common per-inclusive-decision charge','edit_cost':'>= 0, candidate-only additional cost','reuse':'> 0'},
  'conditional_proof':'Delta V < 0 and Delta calls > 0 imply Delta J = Delta V - kappa Delta calls - edit_cost/reuse < 0',
  'scope':'only this affine mean objective; task fees already in V, no repricing them; not every NDU, no production price asserted'}
