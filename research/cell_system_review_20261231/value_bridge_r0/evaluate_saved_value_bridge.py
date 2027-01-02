"""Exhaustive finite-support diagnostic; no samples, fits or owner adoption."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,itertools,json,resource,sys,time
P=Path(__file__).parent;START=time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(60,65))
resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(x):return (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
def fraction(x):return [str(x.numerator),str(x.denominator)]
protocol=json.loads((P/'VALUE_DIAGNOSTIC_PROTOCOL_R0.json').read_bytes())
for n,pin in protocol['sources'].items():
 b=(P/n).read_bytes();assert len(b)==pin['bytes'] and sha(b)==pin['sha256']
sys.path.insert(0,str(P))
import rational_log_interval as C
frozen=json.loads((P/protocol['frozen_input']).read_bytes())
catalog=frozen['catalog'];Q=2**24;D=7372800;BASE=Q//2
assert len(catalog)==32 and all(len(r)==2 and all(type(x) is int and 0<x<=D for x in r) for r in catalog)
assert sum(r[0] for r in catalog)==sum(r[1] for r in catalog)==D
histories=list(itertools.product((-1,1),repeat=5))
assert len(frozen['records'])==96
fees=[F(*r) for r in protocol['fees']]
assert fees==[F(0),F(1,10000),F(1,2000),F(1,1000),F(1,200)]
out=P/'VALUE_DIAGNOSTIC_R0';out.mkdir(mode=0o700)
def masses(word):return [(Q-word)*u+word*v for u,v in catalog]
cache={};identity_checks=0
def wealth(word,fee):
 global identity_checks
 key=(word,fee)
 if key in cache:return cache[key]
 m=masses(word);assert sum(m)==Q*D
 products=[];minimum=None
 for index,h in enumerate(histories):
  w=F(1)
  for t,y in enumerate(h):
   ids=[i for i,z in enumerate(histories) if z[:t]==h[:t]]
   total=sum(m[i] for i in ids);plus=sum(m[i] for i in ids if histories[i][t]==1)
   z=F(2*plus-total,total);assert -1<z<1
   g=1+z*y-fee*abs(z)
   if g<=0:raise ValueError('nonpositive fee wealth multiplier; whole task refused')
   minimum=g if minimum is None else min(minimum,g);w*=g
  if fee==0:assert w==F(32*m[index],Q*D);identity_checks+=1
  products.append(w)
 cache[key]=(products,minimum);return cache[key]

classification=[]
for prefix in itertools.product((-1,1),repeat=4):
 i=histories.index(prefix+(-1,));j=histories.index(prefix+(1,))
 du=catalog[j][0]-catalog[i][0];dv=catalog[j][1]-catalog[i][1]
 left=3*du+dv;right=du+3*dv;assert left*right>0
 classification.append({'prefix':list(prefix),'left_endpoint_signed_numerator':left,
                        'right_endpoint_signed_numerator':right,'decision':1 if left>0 else -1})
records=[];paths={};I0=F(2563761765487,47329091726400)
for saved in frozen['records']:
 c=saved['shrink_word'];assert Q//4<=c<=3*Q//4
 d=c+(1 if BASE>=c else -1)*(abs(BASE-c)//4)
 domain=(Q//4,d) if c<BASE else ((d,3*Q//4) if c>BASE else (Q//4,3*Q//4))
 for fee in fees:
  wc,mc=wealth(c,fee);wb,mb=wealth(BASE,fee)
  key=str(c)+'_'+str(fee.numerator)+'_'+str(fee.denominator)
  if key not in paths:
   ratios=[x/y for x,y in zip(wc,wb)]
   intervals=[C.log_ratio(r.numerator,r.denominator) for r in ratios]
   paths[key]={'candidate_word':c,'fee':fraction(fee),'minimum_multiplier':fraction(min(mc,mb)),
    'paths':[{'history':list(h),'wealth_candidate':fraction(x),'wealth_baseline':fraction(y),
              'ratio':fraction(r),'log_lower_q128':str(a),'log_upper_q128':str(b)}
             for h,x,y,r,(a,b) in zip(histories,wc,wb,ratios,intervals)]}
  path=paths[key];intervals=[(int(r['log_lower_q128']),int(r['log_upper_q128'])) for r in path['paths']]
  endpoints=[]
  for theta in domain:
   weights=[(n,Q*D) for n in masses(theta)]
   lo,hi=C.weighted_sum(intervals,weights)
   endpoints.append({'theta_word':theta,'lower_q128':str(lo),'upper_q128':str(hi)})
  lo=min(int(e['lower_q128']) for e in endpoints);hi=min(int(e['upper_q128']) for e in endpoints)
  theory=I0*F(BASE-c,Q)**2/6
  if fee==0:assert F(hi,C.SCALE)>=theory
  records.append({'family':saved['family'],'replica':saved['replica'],'candidate_word':c,'boundary_word':d,
    'original_midpoint_gate_accepted':saved['accepted'],'hypothetical_domain_words':list(domain),
    'fee':fraction(fee),'path_key':key,'endpoints':endpoints,'minimum_lower_q128':str(lo),
    'minimum_upper_q128':str(hi),'strictly_positive_fee_only_lower':lo>0,
    'nonfee_costs_measured':False,'zero_fee_theory_lower':fraction(theory) if fee==0 else None})
assert len(records)==480 and len(classification)==16
summary=[]
for family in ('quarter','half','three_quarters'):
 for fee in fees:
  subset=[r for r in records if r['family']==family and r['fee']==fraction(fee)]
  assert len(subset)==32
  summary.append({'family':family,'fee':fraction(fee),'records':32,
    'positive_fee_only_lower':sum(r['strictly_positive_fee_only_lower'] for r in subset),
    'zero_or_negative_fee_only_lower':sum(not r['strictly_positive_fee_only_lower'] for r in subset),
    'minimum_lower_q128':str(min(int(r['minimum_lower_q128']) for r in subset)),
    'maximum_lower_q128':str(max(int(r['minimum_lower_q128']) for r in subset))})
result={'schema':'hepta.value-bridge.saved-candidate-diagnostic.r0','records':records,'summary':summary,
 'classification_all_parameter_invariance':classification,'exact_no_fee_path_identities':identity_checks,
 'unique_policy_fee_paths':len(paths),'new_samples':0,'new_fits':0,'owner_adoptions':0,'HIA_calls':0,
 'new_statistical_gate_executions':0,'scope':'exploratory exact finite-support and hypothetical risk-domain diagnostic; all nonfee costs remain unmeasured',
 'protocol_sha256':sha((P/'VALUE_DIAGNOSTIC_PROTOCOL_R0.json').read_bytes()),'elapsed_seconds':time.monotonic()-START}
total=0
for name,obj in [('RESULT.json',result),('ALL_PATHS.json',paths)]:
 b=enc(obj);total+=len(b);assert total<=16*1024**2
 with (out/name).open('xb') as f:f.write(b)
 assert (out/name).read_bytes()==b
for n,pin in protocol['sources'].items():assert sha((P/n).read_bytes())==pin['sha256']
print(json.dumps({k:v for k,v in result.items() if k not in ('records','classification_all_parameter_invariance')},sort_keys=True))
