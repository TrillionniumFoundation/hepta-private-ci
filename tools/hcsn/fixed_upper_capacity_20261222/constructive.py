"""Explicit synthetic-anchor realization with the actual moving-network cell map."""
from fractions import Fraction as F
import math
from pathlib import Path
import sys
import numpy as np
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
sys.path.insert(0,str(BASE/'fixed_upper_moving_network_20261222'))
from network import MovingNetwork
from direct_target import DirectTargetPhase
from qualify_capacity import rational_matrix, fraction_json

def finite_matrix(value,name):
    a=np.asarray(value,dtype=float)
    if a.ndim!=2 or not np.all(np.isfinite(a)):
        raise ValueError(name+' requires a finite matrix')
    return a

def edit_head(targets,order,amplitude,upper_risk):
    targets=finite_matrix(targets,'targets')
    if len(targets)!=len(order):
        raise ValueError('target count differs from the stored ordering')
    ordered=targets[np.asarray(order)]
    changes=np.diff(ordered,axis=0)
    head=np.zeros((2*len(changes)+1,targets.shape[1]))
    gap=amplitude-upper_risk
    if not math.isfinite(gap) or gap<=0:
        raise ValueError('positive resolved risk amplitude gap required')
    head[1:-1:2]=-changes/gap
    head[-1]=ordered[0]+amplitude/gap*np.sum(changes,axis=0)
    if not np.all(np.isfinite(head)):
        raise ArithmeticError('head conversion overflow')
    return head

def construct(points,targets,direction,*,phase=None):
    points,targets=finite_matrix(points,'points'),finite_matrix(targets,'targets')
    if len(points)<2 or len(points)!=len(targets) or not points.shape[1] or not targets.shape[1]:
        raise ValueError('at least two matching nonempty anchors required')
    direction=np.asarray(direction,dtype=float)
    if direction.shape!=(points.shape[1],) or not np.all(np.isfinite(direction)):
        raise ValueError('finite separating direction required')
    exact_points=[[F.from_float(float(v)) for v in row] for row in points]
    exact_direction=[F.from_float(float(v)) for v in direction]
    projected=[sum((x*a for x,a in zip(row,exact_direction)),F(0)) for row in exact_points]
    order=sorted(range(len(points)),key=lambda i:projected[i])
    ordered=[projected[i] for i in order]
    gaps=[b-a for a,b in zip(ordered[:-1],ordered[1:])]
    if min(gaps)<=0:
        raise ValueError('projection collision: provide a separating direction')
    minimum_gap=min(gaps)
    thresholds=[(a+b)/2 for a,b in zip(ordered[:-1],ordered[1:])]
    phase=DirectTargetPhase(dt=.1,substeps=2) if phase is None else phase
    gain,g,qs,p,q_squared=rational_matrix(phase)
    lo,hi=phase.boundary_box
    boundary=lo+(hi-lo)*.5
    before=np.array([boundary+.3,boundary+.3,boundary])
    w0=np.array([F.from_float(float(v)) for v in before[:2]],dtype=object)
    power=np.array([[F(1),F(0)],[F(0),F(1)]],dtype=object)
    coefficient_sum=F(0)
    for _ in range(phase.substeps):
        coefficient_sum+=sum((abs((power@q)[0,0]) for q in qs),F(0))
        power=power@g
    forcing_bound=F.from_float(phase.restoring)+F.from_float(phase.risk_weight)
    remainder_bound=abs((power@w0)[0])+forcing_bound*coefficient_sum
    bf,hf=F.from_float(boundary),F.from_float(phase.model.upper)
    threshold_bound=max(remainder_bound-bf,hf+remainder_bound)
    slope=1
    while gain*slope*minimum_gap/2<=threshold_bound+1:
        slope*=2
        if slope.bit_length()>1023:
            raise ArithmeticError('separation slope exceeds binary64 range')
    slope_float=float(slope)
    with np.errstate(over='raise',invalid='raise'):
        drive_matrix=np.tile(slope_float*direction,(len(thresholds),1))
        drive_bias=np.array([float(-slope*t) for t in thresholds])
    if not np.all(np.isfinite(drive_matrix)) or not np.all(np.isfinite(drive_bias)):
        raise ArithmeticError('drive conversion overflow')

    realized_margins,coefficient_margins=[],[]
    for rank,index in enumerate(order):
        rounded=drive_matrix@points[index]+drive_bias
        if not np.all(np.isfinite(rounded)):
            raise ArithmeticError('anchor drive overflow')
        for j in range(len(thresholds)):
            exact_drive=sum((F.from_float(float(c))*x for c,x in zip(drive_matrix[j],exact_points[index])),F.from_float(float(drive_bias[j])))
            rounded_drive=F.from_float(float(rounded[j]))
            if rank<=j:
                cm=bf-(gain*exact_drive+remainder_bound)
                rm=bf-(gain*rounded_drive+remainder_bound)
            else:
                cm=gain*exact_drive-remainder_bound-hf
                rm=gain*rounded_drive-remainder_bound-hf
            if min(cm,rm)<=0:
                raise ArithmeticError('binary64 controls lose the declared anchor separation')
            coefficient_margins.append(cm);realized_margins.append(rm)
    amplitude=phase.channels(boundary,boundary)[1]
    upper_risk=phase.channels(phase.model.upper,boundary)[1]
    width=len(thresholds)
    net=MovingNetwork(sizes=(width,),input_size=points.shape[1],phase=phase)
    parameters=net.parameters(dict(U=[drive_matrix],V=[np.zeros_like(drive_matrix)],
        bias=[drive_bias],offset=[np.zeros(width)]))
    initial=net.state((np.tile(before,(width,1)),))
    head=edit_head(targets,order,amplitude,upper_risk)
    metadata=dict(width=width,input_dimension=points.shape[1],output_dimension=targets.shape[1],
        order=order,direction=direction.tolist(),slope=slope,
        exact_gain=fraction_json(gain),exact_remainder_bound=fraction_json(remainder_bound),
        minimum_projected_gap=fraction_json(minimum_gap),
        exact_coefficient_separation_margin=fraction_json(min(coefficient_margins)),
        rounded_control_separation_margin=fraction_json(min(realized_margins)),
        thresholds=[fraction_json(t) for t in thresholds],
        initial_state=before.tolist(),risk_amplitude=amplitude,upper_risk=upper_risk,
        scope='finite anchors, supplied separating direction; no generalization or efficiency guarantee',
        scalar_arithmetic_cost='O(n^2*d+n*q+n log n) including all-pair separation validation; excludes exact-rational bit complexity and physics setup')
    return dict(network=net,initial=initial,parameters=parameters,head=head,metadata=metadata)
