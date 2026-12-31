"""Deterministic synthetic fixtures. No benchmark or user data."""
from pathlib import Path
import sys,json,math
from fractions import Fraction as F
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import six_abstain as s

Y=(0,0,0,0,0,0)
Z=(1,0,0,0,0,0)
W=(0,0,0,0,0,1)
def need(x):
    if not x:raise AssertionError('regression')

def activity():
    x=np.zeros((8,31),dtype='<i2');x[2:4,3]=40
    good=(x,Y,6.,4.,.20)
    quiet=np.zeros_like(x);static=quiet+12
    clipped=x.copy();clipped[0,25]=-32768
    low=quiet.copy();low[4,0]=7
    tests=[(quiet,Y,6,4,0),(static,Y,6,4,0),(low,Y,6,4,0),(clipped,Y,6,4,0),
           (x[:5],Y,6,4,0),(x[:,1:],Y,6,4,0),(x.astype('f4'),Y,6,4,0),
           (x,Y,4,4,0),(x,Y,4,6,0),(x,Y,float('inf'),4,0),(x,Y,6,float('nan'),0),
           (x,Y,6,4,.25),(x,Y,6,4,-1),(x,Y,6,4,None),(x,s.QUIET,6,4,0),
           (x,(-1,0,0,0,0,0),6,4,0),(x,(0,0,0,25,0,0),6,4,0)]
    need(s.issue(*good)==list(Y))
    for args in tests:need(s.issue(*args)==list(s.QUIET))
    # A changing non-speech tensor can pass. Activity is not proof of semantics.
    need(s.issue(x,Z,6,4,.20)==list(Z))
    return dict(structural_negatives=len(tests),positive_accepted=True,non_speech_can_pass=True)

def ranks():
    source=[[(0,j+1,Y,Z),(1,None,s.QUIET,s.QUIET)] for j in range(20)]
    errors=release=0
    for i,person in enumerate(source):
        q=s.family(source[:i]+source[i+1:])
        need(q['parts']['union']['order']==19)
        if person[0][1]>q['cutoff']:errors+=1;release+=1
    need(errors==1 and release==1)
    tied=[[(0,1.,Y,Z)]]*19
    need(s.family(tied)['cutoff']==1 and s.family(tied*2,separate=True)['always_abstain'])
    need(s.family(tied[:18])['always_abstain'])
    arr=[[(0,1.,Y,W),(1,.1,Z,s.QUIET)]]*59
    need(s.family(arr[:33],columns=s.FOUR)['cutoff']==.1)
    need(s.family(arr[:33],columns=s.SIX)['cutoff']==1.)
    r33=s.family(arr[:33]);r58=s.family(arr[:58],beta=.05);r59=s.family(arr,beta=.05)
    need(r58['always_abstain'] and not r59['always_abstain'])
    need(abs(r59['parts']['union']['calibration_failure_upper']-.95**59)<1e-12)
    return dict(exchangeable_rotations=20,rotations_with_false_action=errors,rotations_emitting=release,
        wrong_given_issue=errors/release,pooled_33=r33['parts'],tolerance_58_disabled=r58['always_abstain'],
        tolerance_59=r59['parts'],separate_33_disabled=s.family(arr[:33],separate=True)['always_abstain'])

def independent_reject(counts,h,p,j,cover):
    u=F(j,s.SCALE)
    means=[]
    for theta in (F(1),F(1,2),F(1,4)):
        value=F(1)
        for a,e in counts:
            residual=(F(a,h)-u)/u if cover else (u*a-e)/(h*(1-u))
            value*=1+theta*residual
        means.append(value)
    return sum(means)*p>=3

def exact_population():
    # Exhaust all possible sample compositions under each pair of block types.
    total=0;max_r=max_c=F(0);na=0
    alpha=F(1,20);h=50
    for n in (5,12,33):
        for x,y in [((50,0),(50,50)),((50,0),(1,1)),((1,1),(3,0)),((0,0),(50,1)),((25,1),(25,12))]:
            table=[]
            for k in range(n+1):
                rows=[x]*(n-k)+[y]*k
                up,low=s._interval(rows,h,alpha)
                for j,cover,expected in [(up,False,True),(up-1,False,False),(low,True,True),(low+1,True,False)]:
                    if (0<j<=s.SCALE if cover else 0<=j<s.SCALE):
                        need(independent_reject(rows,h,alpha,j,cover)==expected);na+=1
                table.append((F(up,s.SCALE),F(low,s.SCALE)))
            for p in (F(1,20),F(1,10),F(1,3),F(1,2),F(4,5)):
                a=(1-p)*x[0]+p*y[0];err=((1-p)*x[1]+p*y[1])/a
                r=c=F(0);sumprob=F(0)
                for k,(up,low) in enumerate(table):
                    mass=math.comb(n,k)*p**k*(1-p)**(n-k)
                    sumprob+=mass
                    if up<err:r+=mass
                    if low>a/h:c+=mass
                need(sumprob==1 and r<=alpha and c<=alpha)
                max_r=max(max_r,r);max_c=max(max_c,c);total+=1
    return dict(populations=total,adjacent_exact_checks=na,per_tail=float(alpha),
                max_risk_noncoverage=float(max_r),max_coverage_noncoverage=float(max_c))

def demo():
    groups=[]
    for i in range(33):
        rows=[]
        for m in (0,1):
            for j in range(50+(1-2*m if i==0 else 0)):
                bad=j<(7 if m==0 else 15)
                rows.append((m,.2 if bad else .85,Z if bad else Y,Y))
        groups.append(rows)
    frozen=(0.,.2,.95)
    strict=s.selective(groups,frozen,target=.05)
    loose=s.selective(groups,frozen,target=.35,min_coverage=.30)
    need(strict['always_abstain'] and loose['cutoff']==.2)
    need(strict['candidates'][1]['modes']['p']['wrong']==strict['candidates'][1]['modes']['l']['wrong']==0)
    need(strict['candidates'][2]['pooled_coverage_lower_ppm']==0)
    # Treating repeated rows as independent can invalidate a 95% claim.
    n=33;joint=.92**n
    need(joint>.05 and (1-.05**(1/3300))<.08)
    # Among speakers with any issue, 1 bad speaker per 20. That speaker
    # emits 50 wrong actions, while each good speaker emits just 1.
    return dict(strict=strict,loose_threshold=loose['cutoff'],loose_target=.35,loose_min_coverage=.30,
        all_correct_probability_if_true_error_8pct=joint,invalid_independent_row_zero_error_bound=1-.05**(1/3300),
        fixed_threshold_one_sided_cluster_bound_zero_errors=1-.05**(1/n),users_wrong_rate=1/20,
        actions_wrong_rate=50/69)

def mutants():
    n=0
    for f in [lambda:s.selective([], [0]),lambda:s.selective([[]],[0,0]),
              lambda:s.family([[(0,.3,s.QUIET,Y)]]),lambda:s.family([[(1,.3,Y,Z)]*52]),
              lambda:s.family([[(2,.3,Y,Z)]]),lambda:s.family([[(0,-.1,Y,Y)]]),
              lambda:s.selective([[]],[float('nan')]),lambda:s.family([[]],risk=1.)]:
        try:f()
        except ValueError:n+=1
    need(n==8)
    return n

if __name__=='__main__':
    print(json.dumps(dict(scope='synthetic_only',activity=activity(),rank=ranks(),exact=exact_population(),
                    example=demo(),invalid_protocols_denied=mutants()),sort_keys=True,indent=1,allow_nan=False))
