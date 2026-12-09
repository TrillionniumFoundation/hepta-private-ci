"""Isolated numerical decision with at most one discretionary inspection per block."""
import json,math,sys
from fractions import Fraction
def odds(p):return math.log(float(p))-math.log1p(-float(p))
def main():
 q=json.load(sys.stdin);arm=q['arm'];state=q['state'];i=q['index'];assert state['through']==i-1
 memory=arm in ('M','M_T');timed=arm in ('F_T','M_T','DP_T','DP_REVERSE');dp=arm.startswith('DP')
 receipt=q['previous_uniform_receipt'];h=.5*state.get('h',0.)
 if receipt is not None:
  assert receipt['index']==i-1 and receipt['y'] in (0,1)
  h+=receipt['y']-float(Fraction(state['previous_p']))
  if memory:
   c=state.setdefault('memory',{}).setdefault(receipt['crate'],[0,0]);c[0]+=1;c[1]+=receipt['y']
 p=Fraction(q['base'].get(q['crate'],q['global']))
 if memory:
  n,good=state.get('memory',{}).get(q['crate'],[0,0]);p=(8*p+good)/(8+n)
 pos=q['pos'];u=q['scheduled'];uniform=pos==u
 if pos==0:state['extra_used']=False
 future=sum(j!=u for j in range(pos+1,8));threshold=Fraction(q['dp'][future] if dp else q['threshold'])
 eligible=not uniform and not state['extra_used']
 multiplier=-1 if arm=='DP_REVERSE' else int(timed)
 if not eligible:extra=False
 elif not future:extra=True
 elif not multiplier or h==0:extra=p>=threshold
 else:extra=odds(p)+multiplier*h>=odds(threshold)
 if extra:state['extra_used']=True
 if pos==7:assert state['extra_used']
 if timed:state['h']=h
 state['through']=i;state['previous_p']=str(p)
 print(json.dumps(dict(index=i,probability=str(p),uniform=uniform,extra=extra,eligible=eligible,h=h if timed else None,discretionary_threshold=str(threshold),future_slots=future,state=state),sort_keys=True,separators=(',',':')))
if __name__=='__main__':main()
