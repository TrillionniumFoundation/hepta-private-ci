"""Exact finite algebra checks; no model, training data or network."""
from fractions import Fraction as F
import json, hashlib, pathlib, platform

def moments(rows):
    n=F(len(rows)); mx=sum((F(x) for x,y in rows),F(0))/n; my=sum((F(y) for x,y in rows),F(0))/n
    s=sum(((F(x)-mx)**2 for x,y in rows),F(0))/n
    b=sum(((F(y)-my)*(F(x)-mx) for x,y in rows),F(0))/n
    return mx,my,s,b

checks=[]
def record(name,ok,detail):
    assert ok,name
    checks.append({'name':name,'passed':True,'detail':detail})

mx,my,s,b=moments([(1,5),(3,11)])
record('nonzero_mean_centering',s==1 and b==3 and b/s==3,{'centered_Z':'3','uncentered_Z':'19/5'})
a=[(-1,-1),(1,1)]; c=[(9,-1),(11,1)]
ma=moments(a); mc=moments(c); merged=moments(a+c)
record('local_centering_is_not_global_centering',ma[2:]==mc[2:]==(F(1),F(1)) and merged==(F(5),F(0),F(26),F(1)),{'local_Z':'1','global_Z':'1/26','between_variance':'25'})
rows=a+c; n=F(len(rows)); sm=sum(F(x) for x,y in rows); su=sum(F(y) for x,y in rows); smm=sum(F(x*x) for x,y in rows); sum_=sum(F(x*y) for x,y in rows)
record('uncentered_sum_merge',smm/n-(sm/n)**2==merged[2] and sum_/n-(su/n)*(sm/n)==merged[3],{'N':4,'Sigma':'26','B':'1'})
z=(F(3),F(-1)); sigma=((F(2),F(1)),(F(1),F(2)))
record('correlated_full_rank_driver',tuple(sum(z[i]*sigma[i][j] for i in range(2)) for j in range(2))==(F(5),F(1)),{'Z':['3','-1'],'B':['5','1']})
record('time_only_denominator_failure',F(6)/F(2)==3 and F(6)/F(1)!=3,{'dt':'1','Sigma':'2','B':'6','correct_Z':'3','time_only_Z':'6'})
solutions=[]
for t in [F(-7),F(0),F(11,3)]:
    v=(F(3,5)-2*t,F(6,5)+t)
    assert v[0]+2*v[1]==3
    for ss in [-1,1]:assert v[0]*ss+v[1]*(2*ss)==3*ss
    solutions.append([str(q) for q in v])
record('singular_nonidentifiability',len({tuple(x) for x in solutions})==3,{'different_Z_same_predictions':solutions})
for t in [F(-7),F(0),F(11,3)]:
    assert (F(3,5)-2*t)**2+(F(6,5)+t)**2==F(9,5)+5*t*t
record('minimum_norm_selects_one_representative',True,{'norm_squared':'9/5 + 5 a^2'})
zstar=F(1,26)
for z0 in [F(-2),F(0),F(1),F(5,7)]:
    loss=lambda z:1-2*z+26*z*z
    assert loss(z0)-loss(zstar)==26*(z0-zstar)**2
record('excess_loss_identity',True,{'L(z)-L(zstar)':'26 (z-1/26)^2'})
root=pathlib.Path(__file__).resolve().parent; proof=root/'CONDITIONAL_REGRESSION_AND_CELL_MERGE.zh-CN.md'
result={'schema':'pft.conditional-regression-exact-checks.v1','python':platform.python_version(),'arithmetic':'fractions.Fraction exact rational','checks':checks,'failures':0,'model_or_data_loaded':False,'new_training_samples':0,'source_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),'proof_sha256':hashlib.sha256(proof.read_bytes()).hexdigest()}
(root/'EXACT_CHECKS.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'checks':len(checks),'failures':0,'proof_sha256':result['proof_sha256']}))
