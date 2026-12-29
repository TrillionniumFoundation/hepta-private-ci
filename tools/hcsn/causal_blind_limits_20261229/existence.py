"""Outcome-dependent existence bound only. No parameters or fitted predictions are exported."""
from limits import Panel, COST, R, U, interval, val, sign, rc, need, Fraction
class Quadratics:
 def __init__(self,m,costs,enc="q24",mode="fixed"):
  self.m=m
  self.cs=costs
  self.k=enc
  self.cols=m.cols["0.1B",enc,costs[-1]]
  self.d=self.cols["parent"]
  self.base=self.cols["sma4"]
  self.lo={};self.hi={}
  for x in m.keys:
   lo,hi=interval(enc,m.mask(x,self.d,costs,mode))
   self.lo[x]=val(lo,enc)/U;self.hi[x]=val(hi,enc)/U
  self.sets=[]
  self.free=[]
  self.forced=[]
  for i,s in enumerate(m.rows):
   obs={x:(s[x,1],s[x,1]+s[x,0]) for x,y in s}
   criterion=sum(f*(y-self.base[x]/U)**2 for (x,y),f in s.items())
   if criterion==0:
    if all(self.lo[x]<=y<=self.hi[x] for x,y in s):
     for x,y in s:self.lo[x]=self.hi[x]=float(y)
     self.free.append(i)
    else:self.forced.append(i)
   else:self.sets.append((i,obs,criterion))
 def project(self,q,S,delta):
  i,obs,r=S
  def proj(z):
   a={x:min(self.hi[x],max(self.lo[x],(q[x]+z*y)/(1+z*n))) for x,(y,n) in obs.items()}
   t=sum(n*a[x]**2+(1-2*a[x])*y for x,(y,n) in obs.items())-r+delta
   return a,t
  low,high=0.,1.
  if proj(0)[1]<=0:return
  while high<1e6 and proj(high)[1]>0:high*=2
  for _ in range(24):
   mid=(low+high)*.5
   if proj(mid)[1]>0:low=mid
   else:high=mid
  q.update(proj(high)[0])
 def _witness(self,omit=(),iterations=12,delta=.0001):
  q={x:max(self.lo[x],min(self.hi[x],self.m.pos[x]/n)) for x,n in self.m.total.items()}
  for _ in range(iterations):
   for S in self.sets:
    if S[0] not in omit:self.project(q,S,delta)
  return {x:round(z*R)*(U//R) for x,z in q.items()}


def test_joint(panel,q,mode):
    # Revalidate in integer arithmetic after discarding the floating solver state.
    # The candidate is exactly representable in both formats on every occupied cell.
    need(all(0<=v<=U and v%(U//R)==0 for v in q.values()),"common discrete lattice")
    worst=Fraction()
    min_gain=Fraction(2)
    min_loo=Fraction(2)
    fee_worse=0
    for (size,fmt,cost),cols in panel.cols.items():
        parent=cols["parent"]
        fee,price=panel.decision(q,parent,cost)
        if fee["added"] or (mode=="fixed" and fee["flips"]):
            return None
        if panel.decision(q,panel.cols[size,"fp32",cost]["parent"],cost)[0]["added"]:
            return None
        baseline=panel.losses(q)
        fees=[panel.decision(cols[b],parent,cost)[1] for b in rc.CONTROLS]
        fee_worse+=int(price>min(fees))
        for ref in rc.CONTROLS:
            gains=[x-y for x,y in zip(panel.losses(cols[ref]),baseline,strict=True)]
            w=sum(u>0 for u in gains)
            l=sum(u<0 for u in gains)
            worst=max(worst,sign(w,l))
            if worst>Fraction(1,120):
                return None
            if sum(gains)<=max(gains) or sum(gains)<=0:
                return None
            if ref=="parent" and 100*sum(gains)<=panel.V:
                return None
            min_gain=min(min_gain,Fraction(sum(gains),panel.V))
            min_loo=min(min_loo,Fraction(sum(gains)-max(gains),panel.scale*(panel.m-1)*U*U))
    if mode=="zero_added_empirical" and fee_worse:
        return None
    return dict(all_12_settings=True,on_common_q24_lattice=True,all_parent_gains_over_001=True,
        all_strong_gains_and_deletions_positive=True,zero_empirical_new_misses=True,
        worst_single_sign_tail=str(worst),six_times_tail=float(6*worst),
        all_six_holm_possible=True,fee_failures_out_of_12=fee_worse,
        minimum_gain_against_any_comparator=float(min_gain),minimum_loo_gain=float(min_loo))


def possible(panel,mode):
    # Cyclic projection on empirical loss ellipsoids. The search is not the certificate.
    # Only an exactly checked feasible point can establish attainability.
    worker=Quadratics(panel,COST,mode=mode)
    original=worker.sets[:]
    for repo in panel.rows:
        count={x:(repo[x,1],repo[x,1]+repo[x,0]) for x,y in repo}
        threshold=sum(n*(y-.9)**2 for (_,y),n in repo.items())
        worker.sets=original+[(panel.m,count,threshold)]
        for skip in [-1]+[r[0] for r in original]:
            q=worker._witness([skip])
            bound=test_joint(panel,q,mode)
            if bound:
                # Strengthen the existence statement to six distinct maps. Keep them in memory.
                # Only the worst admissible tail is published; no fitted scores or selected subsets.
                for x,v in q.items():
                    for direction in (1,-1):
                        alt=[test_joint(panel,{**q,x:v+direction*j*(U//R)},mode)
                             for j in range(6) if 0<=v+direction*j*(U//R)<=U]
                        if len(alt)==6 and all(alt):
                            worst=max(Fraction(b["worst_single_sign_tail"]) for b in alt)
                            return dict(distinct_maps=6,common_on_observed_support=True,
                              single_p_max_exact=str(worst),family_adjusted_p_upper=float(6*worst),
                              smallest_gain=min(b["minimum_gain_against_any_comparator"] for b in alt),
                              smallest_leave_one_out_gain=min(b["minimum_loo_gain"] for b in alt),
                              over_001=True,cross_encoding_added=0,
                              fee_failures_each={str(k):sum(b["fee_failures_out_of_12"]==k for b in alt)
                                   for k in sorted(set(b["fee_failures_out_of_12"] for b in alt))})
    raise ArithmeticError("no witness found; search failure is not evidence of impossibility")
