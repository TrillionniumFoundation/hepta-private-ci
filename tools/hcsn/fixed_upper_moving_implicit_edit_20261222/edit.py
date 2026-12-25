"""Known-next-margin/Risk planning and prior-centered affine drive/logit editing."""
from dataclasses import dataclass
import math
from types import MappingProxyType
import numpy as np
from implicit import MovingImplicit,checked,frozen
from bounds import complete_budget


@dataclass(frozen=True)
class TargetPlan:
    signature: str
    before: np.ndarray
    desired_pairs: np.ndarray
    desired_state: np.ndarray
    desired_observation: np.ndarray
    raw_targets: np.ndarray
    target_boundaries: np.ndarray
    reachable_intervals: np.ndarray
    decoder_residuals: np.ndarray


@dataclass(frozen=True)
class Edit:
    signature: str
    plan: TargetPlan
    features: np.ndarray
    design: np.ndarray
    prior: np.ndarray
    theta: np.ndarray
    strength: float
    residual: np.ndarray
    singular_values: np.ndarray
    rank: int
    irreducible_target_residual: np.ndarray
    normal_scaled_residual: float


def design(features):
    value=np.asarray(features,dtype=float)
    if value.ndim!=2 or len(value)==0 or not np.all(np.isfinite(value)):
        raise ValueError('finite nonempty row-feature matrix required')
    return frozen(value),frozen(np.column_stack((value,np.ones(len(value)))))


def prepare_targets(operator,before,desired_pairs):
    if not isinstance(operator,MovingImplicit):
        raise ValueError('MovingImplicit operator required')
    before=np.asarray(before,dtype=float)
    if before.ndim!=2 or before.shape[1]!=3 or len(before)==0:
        raise ValueError('nonempty (anchors,3) old-state matrix required')
    before=checked(before,before.shape,'old anchor states')
    pairs=checked(desired_pairs,(len(before),2),'desired margin/Risk coordinates')
    p=operator.phase;h=operator.h;den=operator.constants['denominator']
    alpha=operator.constants['alpha'];lo,hi=p.boundary_box
    states=[];observations=[];raws=[];targets=[];intervals=[];residuals=[]
    for old,(margin,risk_goal) in zip(before,pairs):
        operator.state(old)
        reach_lo=operator.boundary_endpoint(old[2],lo)
        reach_hi=operator.boundary_endpoint(old[2],hi)
        if not reach_lo<reach_hi:
            raise ArithmeticError('strict reachable boundary interval unresolved')
        risk_lo=operator.geometry.at_margin(float(margin),reach_lo).risk
        risk_hi=operator.geometry.at_margin(float(margin),reach_hi).risk
        # Direct coordinate-space strictness also rejects encoded endpoints
        # before inverse rounding could make them appear interior.
        if not risk_lo<risk_goal<risk_hi:
            raise ValueError('desired pair is unreachable with a finite interior boundary logit')
        decoded=operator.geometry.decode(float(margin),float(risk_goal))
        z,bn=decoded.x,decoded.boundary
        if not reach_lo<bn<reach_hi:
            raise ArithmeticError('decoded strict reachable boundary is unresolved')
        target=float(old[2]+(bn-old[2])/alpha)
        probability=(target-lo)/(hi-lo)
        if not lo<target<hi or not 0<probability<1:
            raise ArithmeticError('finite target-boundary logit is unresolved')
        logit=math.log(probability)-math.log1p(-probability)
        vn=(old[1]+h*p.epsilon*z)/den
        c,risk,*_=p.channels(z,bn)
        drive=(z-old[0])/h+p.damping*z+p.restoring*c+p.risk_weight*risk+vn
        states.append([z,vn,bn]);observations.append([c,risk_goal,margin,bn])
        raws.append([drive,logit]);targets.append(target)
        intervals.append([reach_lo,reach_hi])
        residuals.append([math.fsum((z,-bn,-float(margin))),risk-float(risk_goal)])
    count=len(before)
    return TargetPlan(operator.signature(),before,pairs,
        checked(states,(count,3),'desired states'),
        checked(observations,(count,4),'desired observations'),
        checked(raws,(count,2),'required drive/logit targets'),
        checked(targets,(count,),'required physical target boundaries'),
        checked(intervals,(count,2),'reachable boundary intervals'),
        checked(residuals,(count,2),'decoder residuals'))


def realize(operator,features,before,desired_pairs,prior,*,strength=1e-4):
    features,x=design(features)
    if not math.isfinite(strength) or strength<=0:
        raise ValueError('positive finite ridge strength required')
    prior=checked(prior,(x.shape[1],2),'prior drive/logit weights')
    plan=prepare_targets(operator,before,desired_pairs)
    if len(features)!=len(plan.before):
        raise ValueError('feature and target row counts differ')
    augmented=np.vstack((x,math.sqrt(strength)*np.eye(x.shape[1])))
    target=np.vstack((plan.raw_targets-x@prior,np.zeros_like(prior)))
    delta,_,_,_=np.linalg.lstsq(augmented,target,rcond=None)
    theta=prior+delta
    residual=x@theta-plan.raw_targets
    normal=x.T@residual+strength*(theta-prior)
    scale=1+np.max(np.abs(x.T@plan.raw_targets))+strength*np.max(np.abs(prior))
    normal_scaled=float(np.max(np.abs(normal))/scale)
    if not np.all(np.isfinite(theta)) or not math.isfinite(normal_scaled) or normal_scaled>1e-9:
        raise ArithmeticError('ridge normal equation is unresolved')
    u,s,_=np.linalg.svd(x,full_matrices=False)
    threshold=np.finfo(float).eps*max(x.shape)*s[0]
    rank=int(np.count_nonzero(s>threshold))
    irreducible=plan.raw_targets-u[:,:rank]@(u[:,:rank].T@plan.raw_targets)
    return Edit(operator.signature(),plan,features,x,prior,frozen(theta),float(strength),
                frozen(residual),frozen(s),rank,frozen(irreducible),normal_scaled)

def verify_realization(operator,edit,*,features=None,before=None,digits=80):
    if not isinstance(edit,Edit) or edit.signature!=operator.signature() or edit.plan.signature!=operator.signature():
        raise ValueError('edit belongs to a different moving-implicit configuration')
    actual_features,x=design(edit.features if features is None else features)
    if actual_features.shape!=edit.features.shape:
        raise ValueError('actual feature shape differs from anchor shape')
    old=checked(edit.plan.before if before is None else before,edit.plan.before.shape,'actual old states')
    raw=x@edit.theta
    if not np.all(np.isfinite(raw)):raise ArithmeticError('nonfinite affine control')
    controls=operator.raw_control(raw)
    steps=tuple(operator.step(a,c) for a,c in zip(old,controls))
    budgets=tuple(complete_budget(operator,edit.plan.before[i],edit.plan.desired_state[i],
        edit.plan.desired_observation[i],edit.plan.raw_targets[i],edit.plan.target_boundaries[i],
        old[i],raw[i],steps[i],digits=digits) for i in range(len(old)))
    states=frozen([step.after for step in steps])
    observations=frozen([step.observation.value for step in steps])
    state_bound=frozen([budget['state'] for budget in budgets])
    observation_bound=frozen([budget['observation'] for budget in budgets])
    state_error=frozen(np.abs(states-edit.plan.desired_state))
    observation_error=frozen(np.abs(observations-edit.plan.desired_observation))
    feature_shift=(x-edit.design)@edit.theta
    actual_raw_residual=raw-edit.plan.raw_targets
    return MappingProxyType(dict(states=states,observations=observations,
        state_bound=state_bound,observation_bound=observation_bound,
        state_error=state_error,observation_error=observation_error,
        pair_error=frozen(np.abs(observations[:,[2,1]]-edit.plan.desired_pairs)),
        pair_bound=frozen(observation_bound[:,[2,1]]),
        actual_raw=frozen(raw),controls=controls,steps=steps,budgets=budgets,
        actual_raw_residual=frozen(actual_raw_residual),
        feature_shift_prediction=frozen(feature_shift),
        affine_decomposition_roundoff=frozen(actual_raw_residual-edit.residual-feature_shift),
        maximum_bound_excess=float(max(np.max(state_error-state_bound),
                                       np.max(observation_error-observation_bound)))))
