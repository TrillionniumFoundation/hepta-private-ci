from pathlib import Path
from fractions import Fraction as F
import hashlib,json,resource,sys,time

P=Path(__file__).parent
resource.setrlimit(resource.RLIMIT_CPU,(60,65))
resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,512*1024**2))
START=time.monotonic()
protocol=json.loads((P/'LOG_INTERVAL_PROTOCOL_R0.json').read_bytes())
def sha(b):return hashlib.sha256(b).hexdigest()
for name,pin in protocol['sources'].items():
 b=(P/name).read_bytes();assert len(b)==pin['bytes'] and sha(b)==pin['sha256']
sys.path.insert(0,str(P))
import rational_log_interval as C
assert C.SCALE==2**128 and C.TERMS==48

def exact_series(t):
 terms=sum((t**(2*k+1)/F(2*k+1) for k in range(48)),F(0))*2
 return terms,terms+2*t**97/(97*(1-t*t))

L2=exact_series(F(1,3))
def reference(r):
 e=0;s=r
 while s>=2:s/=2;e+=1
 while s<1:s*=2;e-=1
 lo,hi=exact_series((s-1)/(s+1))
 if e>=0:return lo+e*L2[0],hi+e*L2[1]
 return lo+e*L2[1],hi+e*L2[0]

cases=[]
for e in range(-128,129,16):
 for s in (F(1),F(3,2),F(7,6),F(2**64+1,2**64),F(2**64-1,2**63)):
  cases.append(s*(F(2**e) if e>=0 else F(1,2**(-e))))
cases.extend([F(2**127-1,2**127),F(2**127+1,2**127),F(2**4095),F(1,2**4095)])
assert len(cases)==89
records=[]
for r in cases:
 lo,hi=C.log_ratio(r.numerator,r.denominator);a,b=reference(r)
 assert F(lo,C.SCALE)<=a<=b<=F(hi,C.SCALE)
 records.append({'numerator':str(r.numerator),'denominator':str(r.denominator),
                 'lower_q128':str(lo),'upper_q128':str(hi),'width_units':hi-lo})
rejected=0
for n,d in [(0,1),(1,0),(-1,2),(True,1),(1,False),(1.0,2),(2**4096,1),(1,2**4096)]:
 try:C.log_ratio(n,d)
 except ValueError:rejected+=1
 else:raise AssertionError('invalid input accepted')
weights=[(1,7),(2,7),(4,7)]
intervals=[(-19,-17),(3,7),(-3,5)]
lo,hi=C.weighted_sum(intervals,weights)
assert lo<=sum(F(a*n,d) for (a,b),(n,d) in zip(intervals,weights))
assert hi>=sum(F(b*n,d) for (a,b),(n,d) in zip(intervals,weights))
assert C.log_ratio(1,1)==(0,0)
for name,pin in protocol['sources'].items():assert sha((P/name).read_bytes())==pin['sha256']
result={'schema':'hepta.value-log.reference-qualification.r0','finite_cases':89,
 'refusals':rejected,'exact_Fraction_series_and_analytic_tail_contained':True,
 'signed_weight_rounding_checked':True,'records':records,
 'maximum_width_q128_units':max(r['width_units'] for r in records),
 'new_samples':0,'new_fits':0,'HIA_calls':0,'native_calls':0,
 'elapsed_seconds':time.monotonic()-START,'protocol_sha256':sha((P/'LOG_INTERVAL_PROTOCOL_R0.json').read_bytes())}
with (P/'LOG_INTERVAL_RESULT_R0.json').open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
print(json.dumps({k:v for k,v in result.items() if k!='records'},sort_keys=True))
