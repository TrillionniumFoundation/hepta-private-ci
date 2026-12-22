"""Exact bounded-dual exclusion; candidate multipliers need not be optimal."""
from fractions import Fraction as F
import math

GUARD=F(1,2**30)

def check_bound(vector,lower,radius,support=None):
    norm2=sum((x*x for x in vector),F(0))
    radius2=radius*radius
    strict=lower>0 and lower*lower>radius2*norm2
    return dict(verified_exclusion=bool(strict),scope='uniform2^-30 guarded affine good-witness system and exact radius only',
        lower_exact=str(lower),dual_vector_exact=list(map(str,vector)),
        dual_vector_norm_squared_exact=str(norm2),radius_exact=str(radius),
        radius_squared_exact=str(radius2),positive_lower=lower>0,
        squared_gap_exact=str(lower*lower-radius2*norm2),
        sparse_lambda_support=support or [],not_a_global_network_infeasibility_claim=True)

def generic(A,b,weights,radius):
    weights=list(map(F,weights));radius=F(radius)
    if any(x<0 for x in weights):
        return dict(verified_exclusion=False,valid_multipliers=False,reason='negative multiplier')
    assert len(A)==len(b)==len(weights) and radius>=0
    width=len(A[0])
    vector=[sum((weights[i]*F(A[i][j]) for i in range(len(A))),F(0)) for j in range(width)]
    lower=sum((w*F(y) for w,y in zip(weights,b)),F(0))
    return dict(check_bound(vector,lower,radius),valid_multipliers=True)

def rhs_exact(spec,z0,epsilon,tie_margin):
    kind,state,good,bad=spec
    gap=F(float(z0[state,good]))-F(float(z0[state,bad]))
    if kind=='root':
        margin=epsilon
    else:
        assert kind=='safety'
        margin=min(tie_margin,gap/2) if bad<good else F(0)
        assert gap>=margin and (bad>=good or margin>0)
        if good in (1,2,3) or bad in (1,2,3):margin+=GUARD
    return margin-gap

def candidate_weights(multipliers,scales):
    if multipliers is None or len(multipliers)!=len(scales):
        return None,dict(available=False,reason='missing or wrong-sized solver multiplier vector')
    out=[];projected=0
    for m,s in zip(multipliers,scales):
        m,s=float(m),float(s)
        if not math.isfinite(m) or not math.isfinite(s) or s<=0:
            return None,dict(available=False,reason='non-finite multiplier or nonpositive scale')
        projected+=int(m<0)
        value=max(0.,m)/s
        if not math.isfinite(value):
            return None,dict(available=False,reason='non-finite unscaled candidate')
        out.append(F(value))
    return out,dict(available=True,negative_components_projected=projected,
        transform='F64 max(0,lambda_scaled)/row_scale, then exact rational reinterpretation',
        no_optimal_multiplier_claim=True)

def from_specs(specs,H,z0,weights,radius,epsilon,tie_margin):
    assert len(specs)==len(weights) and all(w>=0 for w in weights)
    vector=[F(0)]*147;lower=F(0);support=[];products=0
    for i,(spec,w) in enumerate(zip(specs,weights)):
        if not w:continue
        kind,state,good,bad=spec
        b=rhs_exact(spec,z0,epsilon,tie_margin)
        lower+=w*b
        support.append(dict(row=i,spec=list(spec),lambda_exact=str(w),rhs_exact=str(b)))
        for action,sign in ((good,1),(bad,-1)):
            if action in (1,2,3):
                start=49*(action-1)
                for j in range(49):
                    vector[start+j]+=sign*w*F(float(H[state,j]));products+=1
    result=check_bound(vector,lower,radius,support)
    result['exact_products']=products
    result['valid_multipliers']=True
    return result

def qualify():
    cases=[
        ('negative_lower',[[1]],[-2],[1],1,False),
        ('zero_lower',[[1]],[0],[1],1,False),
        ('negative_multiplier',[[1]],[2],[-1],1,False),
        ('zero_dual_vector',[[1],[-1]],[1,0],[1,1],1,True),
        ('boundary_equality',[[1]],[1],[1],1,False),
        ('strict_norm_exclusion',[[1]],[2],[1],1,True),
        ('feasible_half_radius',[[1]],[F(1,2)],[1],1,False)]
    checked=[]
    for name,A,b,w,r,expected in cases:
        result=generic(A,b,w,r)
        assert result['verified_exclusion'] is expected,name
        checked.append(dict(name=name,expected=expected,result=result))
    transformed,info=candidate_weights([2.,-3.],[2.,4.])
    assert transformed==[F(1),F(0)] and info['negative_components_projected']==1
    result=generic([[1],[-1]],[2,99],transformed,1)
    assert result['verified_exclusion']
    checked.append(dict(name='row_scale_inverse_and_nonnegative_projection',transform=info,result=result))
    return dict(completed=True,checks=checked,new_worlds=0,real_model_forwards=0,real_weight_updates=0)
