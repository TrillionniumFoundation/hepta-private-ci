"""Eight predeclared finite bridge cases; exact rational arithmetic only."""
from fractions import Fraction as F
from math import isqrt

NAMES = ("F1_affine", "F2_ce", "F3_recursive", "F4_representation",
         "F5_projection", "F6_gradient", "F7_partition", "F8_fees")
WORK = dict(physical_atoms=0, quadratic_roots=0, linear_steps=0,
            rational_square_roots=0, dual_reference_evaluations=0)
INPUTS = {
    "F1_affine": "Public L/R equiprobable; shared p=1/2; oracle pL=1,pR=0; H=3,B=1; action/STOP fee=1/2 each; terminal payload 2 or 0.",
    "F2_ce": "Same F1 tree; gamma=log(2); exact exponential moments via integral powers of 2.",
    "F3_recursive": "Same F1 tree; root y=m+3*y*y/16 on [-4/3,4/3]; child actor levels remain affine.",
    "F4_representation": "Target odds (3,1/3); same features (1,1) impossible; visible features (1,-1), log(3) coefficient unit.",
    "F5_projection": "F3 shared p=1/2; child e=(1,1); integrated sensitivities=(2/3,2/3); physical reach=(1/2,1/2).",
    "F6_gradient": "theta=0; encoder x=theta; v+=(1+x),v-=x; p=1/4+theta/16; h=3/16; driver=y/4+z*z/16.",
    "F7_partition": "Implicit y=v+h*y/4; v=1; one h=1 versus two h=1/2 steps.",
    "F8_fees": "Implicit y=v+h*y/4-c; h=v=1,c=1/4 versus subtracting c after fee-free evaluation."
}

class Dual:
    def __init__(self, value, tangent=0):
        self.value, self.tangent = F(value), F(tangent)
    @staticmethod
    def coerce(x):
        return x if isinstance(x, Dual) else Dual(x)
    def __add__(self, x):
        x=self.coerce(x); return Dual(self.value+x.value, self.tangent+x.tangent)
    __radd__=__add__
    def __neg__(self):
        return Dual(-self.value, -self.tangent)
    def __sub__(self, x):
        return self+-self.coerce(x)
    def __rsub__(self, x):
        return self.coerce(x)+-self
    def __mul__(self, x):
        x=self.coerce(x); return Dual(self.value*x.value, self.tangent*x.value+self.value*x.tangent)
    __rmul__=__mul__
    def __truediv__(self, x):
        x=self.coerce(x)
        return Dual(self.value/x.value, (self.tangent*x.value-self.value*x.tangent)/(x.value*x.value))
    def __rtruediv__(self, x):
        return self.coerce(x)/self

def atoms(left, right):
    result=[]
    for history, p in (("L",left),("R",right)):
        for action, chance in (("A",p),("B",1-p)):
            quality=F(2 if (history,action) in (("L","A"),("R","B")) else 0)
            ledger=(("reveal_"+history,1,F(0),F(0)),("choose_"+action,1,F(1,2),F(1,2)),
                    ("STOP",1,F(1,2),F(1,2)))
            result.append(dict(history=history,action=action,probability=chance/2,
                receipt_probability=F(1,2),action_probability=chance,ledger=ledger,
                quality=quality,reward=quality-sum(row[2] for row in ledger),
                action_fee=ledger[1][2],stop_fee=ledger[2][2],
                hard_spend=sum(row[3] for row in ledger),time=sum(row[1] for row in ledger),
                completed=True,absorbed_after_stop=True))
    WORK["physical_atoms"]+=len(result)
    return result

def total(rows, key):
    return sum((r["probability"]*r[key] for r in rows),F(0))

def sqrt_fraction(value):
    WORK["rational_square_roots"]+=1
    n,d=isqrt(value.numerator),isqrt(value.denominator)
    assert n*n==value.numerator and d*d==value.denominator
    return F(n,d)

def recursive_root(mean):
    WORK["quadratic_roots"]+=1
    return (1-sqrt_fraction(1-F(3,4)*mean))/F(3,8)

def linear_step(value, length, fee=F(0)):
    WORK["linear_steps"]+=1
    return (value-fee)/(1-length/F(4))

def F1_affine():
    shared,oracle=atoms(F(1,2),F(1,2)),atoms(F(1),F(0))
    WORK["dual_reference_evaluations"]+=1
    p=Dual(F(1,2),1); closed=p-p
    complete=all(r["hard_spend"]<=1 and r["time"]==3 and r["completed"] and
                 r["absorbed_after_stop"] and r["ledger"][-1][0]=="STOP" and
                 r["action_fee"]+r["stop_fee"]==1 and all(sum(x[3] for x in r["ledger"][:k])<=1
                 and sum(x[1] for x in r["ledger"][:k])<=3 for k in (1,2,3)) for r in shared+oracle)
    checks=[
      ("atom_count",len(shared+oracle),8),("shared_mass",sum(r["probability"] for r in shared),F(1)),
      ("oracle_mass",sum(r["probability"] for r in oracle),F(1)),
      ("shared_mean",total(shared,"reward"),F(0)),("oracle_mean",total(oracle,"reward"),F(1)),
      ("shared_closed",total(shared,"reward")-(F(1,2)-F(1,2)),F(0)),
      ("oracle_closed",total(oracle,"reward")-(F(1)-F(0)),F(0)),
      ("shared_probability_gradient",closed.tangent,F(0)),("paid_completion",complete,True),
      ("oracle_conflicts_with_equal_feature",F(1)!=F(0),True)]
    return dict(shared=shared,oracle=oracle,closed_mean=closed.value,shared_p=F(1,2),
                oracle_probabilities=(F(1),F(0)),actor_features_equal=True),checks

def F2_ce():
    shared,oracle=atoms(F(1,2),F(1,2)),atoms(F(1),F(0))
    def moment(rows):
        assert all(r["reward"].denominator==1 for r in rows)
        return sum((r["probability"]*F(2)**(-int(r["reward"])) for r in rows),F(0))
    ms,mo=moment(shared),moment(oracle)
    WORK["dual_reference_evaluations"]+=1
    p=Dual(F(1,2),1); closed=F(5,4)-F(3,4)*(p-p)
    checks=[
      ("shared_moment",ms,F(5,4)),("oracle_moment",mo,F(1,2)),
      ("shared_closed",ms-closed.value,F(0)),("oracle_closed",mo-(F(5,4)-F(3,4)),F(0)),
      ("shared_ce_negative",ms>1,True),("oracle_ce_is_one",mo==F(1,2),True),
      ("shared_positive_support",all(r["probability"]>0 for r in shared),True),
      ("shared_moment_gradient",closed.tangent,F(0))]
    return dict(shared=shared,oracle=oracle,shared_moment=ms,oracle_moment=mo,
                gamma="log(2)",no_log_evaluation=True),checks

def F3_recursive():
    shared,oracle=atoms(F(1,2),F(1,2)),atoms(F(1),F(0))
    def children(rows):
        return tuple(sum((r["probability"]*r["reward"] for r in rows if r["history"]==h),F(0))/F(1,2) for h in ("L","R"))
    vs,vo=children(shared),children(oracle); ms,mo=sum(vs)/2,sum(vo)/2
    ys,yo=recursive_root(ms),recursive_root(mo)
    checks=[
      ("shared_children",vs,(F(0),F(0))),("oracle_children",vo,(F(1),F(1))),
      ("shared_root",ys,F(0)),("oracle_root",yo,F(4,3)),
      ("shared_polynomial_residual",ys-ms-F(3,16)*ys*ys,F(0)),
      ("oracle_polynomial_residual",yo-mo-F(3,16)*yo*yo,F(0)),
      ("roots_in_declared_interval",all(-F(4,3)<=y<=F(4,3) for y in (ys,yo)),True),
      ("uniform_D_lower",1-F(3,8)*F(4,3),F(1,2)),
      ("uniform_contraction",F(3,8)*F(4,3),F(1,2)),
      ("other_oracle_root_excluded",F(4)>F(4,3),True),("shared_policy_gap",yo-ys,F(4,3))]
    return dict(shared=shared,oracle=oracle,children_shared=vs,children_oracle=vo,
                roots=(ys,yo),root_interval=(-F(4,3),F(4,3))),checks

def F4_representation():
    target=(F(1),F(-1)); same=((F(1),F(1)),(F(1),F(1)))
    visible=((F(1),F(1)),(F(-1),F(1))); coefficient=(F(1),F(0))
    solved=tuple(sum(a*b for a,b in zip(row,coefficient)) for row in visible)
    odds=tuple(F(3)**int(t) for t in solved)
    probabilities=tuple(o/(1+o) for o in odds); rows=atoms(*probabilities)
    checks=[
      ("same_feature_rows",same[0]==same[1],True),("conflicting_targets",target[0]!=target[1],True),
      ("contradiction_minor",same[0][0]*target[1]-same[1][0]*target[0],F(-2)),
      ("visible_feature_solution",solved,target),("exact_probabilities",probabilities,(F(3,4),F(1,4))),
      ("inverse_target_odds",odds[0]*odds[1],F(1)),
      ("physical_mass",sum(r["probability"] for r in rows),F(1)),
      ("represented_affine_value",total(rows,"reward"),F(1,2))]
    return dict(target_logits_in_log3_units=target,same_features=same,visible_features=visible,
                coefficients_in_log3_units=coefficient,odds=odds,atoms=rows),checks

def F5_projection():
    y0,y1=recursive_root(F(0)),recursive_root(F(1))
    e=(F(1),F(1)); integrated=((y1-y0)/2,)*2
    physical=(F(1,2),F(1,2)); current=(F(1,2),F(1,2))
    weighted=sum(a*b for a,b in zip(integrated,e)); upper=F(2)
    checks=[
      ("local_losses",e,(F(1),F(1))),("integrated_sensitivities",integrated,(F(2,3),F(2,3))),
      ("projection_expansion",weighted,F(4,3)),("direct_root_difference",y1-y0,F(4,3)),
      ("wrong_physical_weighting",sum(a*b for a,b in zip(physical,e)),F(1)),
      ("wrong_point_derivative_weighting",sum(a*b for a,b in zip(current,e)),F(1)),
      ("uniform_row_sum_bound",upper,F(2)),("bound_covers_gap",weighted<=upper,True)]
    return dict(local_losses=e,root_values=(y0,y1),integrated_sensitivities=integrated,
                physical_reach=physical,current_sensitivity=current,
                reference="Exact antiderivative endpoint difference via the fundamental theorem, not numerical quadrature."),checks

def F6_gradient():
    h,p,a,b=F(3,16),F(1,4),F(1,4),F(1,16)
    delta=F(1); s=sqrt_fraction(p*(1-p)/h); z=s*delta; denominator=1-h*a
    value=(p+h*b*z*z)/denominator; fz=2*b*z
    alpha=((p+h*fz*s)/denominator,(1-p-h*fz*s)/denominator)
    sp=s*(1-2*p)/(2*p*(1-p)); bp=(delta+h*fz*sp*delta)/denominator
    encoder=sum(alpha); probability=bp/F(16); full=encoder+probability
    missing_encoder=probability; missing_normalization=encoder+delta/F(16)/denominator
    WORK["dual_reference_evaluations"]+=1
    theta=Dual(0,1); pp=F(1,4)+theta/F(16); vp,vm=1+theta,theta
    reference=(pp*vp+(1-pp)*vm+b*pp*(1-pp)*(vp-vm)*(vp-vm))/denominator
    pbox=(F(1,4)-F(1,16)/16,F(1,4)+F(1,16)/16)
    margin=min(pbox[0],1-pbox[1])-F(1,8)*F(1,4)*F(9,8)
    checks=[
      ("noise_scale",s,F(1)),("utility_integrand",z,F(1)),("implicit_denominator",denominator,F(61,64)),
      ("implicit_value",value,F(67,244)),("dual_value",reference.value,F(67,244)),
      ("full_adjoint",full,F(545,488)),("independent_dual",reference.tangent,F(545,488)),
      ("gradient_difference",full-reference.tangent,F(0)),("encoder_contribution",encoder,F(64,61)),
      ("probability_contribution",probability,F(33,488)),("omitted_encoder",missing_encoder,F(33,488)),
      ("omitted_noise_normalization",missing_normalization,F(68,61)),
      ("omitted_encoder_error",full-missing_encoder,F(64,61)),
      ("omitted_normalization_error",full-missing_normalization,F(1,488)),
      ("positive_child_derivatives",all(x>0 for x in alpha),True),
      ("theta_neighborhood_probability",pbox,(F(63,256),F(65,256))),
      ("uniform_comparison_margin",margin,F(27,128))]
    return dict(h=h,p=p,driver=(a,b),value=value,alpha=alpha,sp=sp,bp=bp,
                full=full,dual=reference.tangent,encoder=encoder,probability=probability,
                missing_encoder=missing_encoder,missing_normalization=missing_normalization,
                theta_interval=(-F(1,16),F(1,16)),child_difference_interval=(F(7,8),F(9,8))),checks

def F7_partition():
    coarse=linear_step(F(1),F(1)); middle=linear_step(F(1),F(1,2))
    fine=linear_step(middle,F(1,2))
    checks=[
      ("coarse",coarse,F(4,3)),("two_half_steps",fine,F(64,49)),
      ("nonzero_partition_difference",coarse-fine,F(4,147)),("middle",middle,F(8,7)),
      ("coarse_residual",coarse-1-coarse/F(4),F(0)),
      ("first_half_residual",middle-1-middle/F(8),F(0)),
      ("second_half_residual",fine-middle-fine/F(8),F(0)),
      ("same_total_duration",F(1,2)+F(1,2),F(1))]
    return dict(coarse=coarse,middle=middle,fine=fine,
                continuous_exact_value="exp(1/4), not numerically evaluated"),checks

def F8_fees():
    fee=F(1,4); correct=linear_step(F(1),F(1),fee)
    wrong=linear_step(F(1),F(1))-fee
    implied_fee=1+wrong/F(4)-wrong
    checks=[
      ("flow_fee_value",correct,F(1)),("wrong_posthoc_fee_value",wrong,F(13,12)),
      ("fee_location_value_difference",wrong-correct,F(1,12)),
      ("correct_equation_residual",correct-1+fee-correct/F(4),F(0)),
      ("wrong_equation_residual",wrong-1+fee-wrong/F(4),F(1,16)),
      ("actual_paid_fee",fee,F(1,4)),("wrong_implied_driver_fee",implied_fee,F(3,16)),
      ("fee_within_declared_budget",fee<=1,True)]
    return dict(correct=correct,wrong=wrong,paid_fee=fee,implied_wrong_driver_fee=implied_fee),checks

def evaluate(name):
    if name not in NAMES:
        raise ValueError("undeclared case")
    return globals()[name]()

