"""Independent scalar checks of public records. Run with Python 3.10+.

The historical observations are taken from the Git blobs in findings_sources.json.
This file reproduces arithmetic on the published quantities. It does not execute
historical models, HIA binaries, training, provider workflows or remote services.
"""
import json
from fractions import Fraction as F
from math import floor, sqrt


def require(cond):
    if not cond:
        raise ValueError('record or numeric result inconsistent')


def field():
    # Protected zero intercept leaves the time, energy and resource subspace.
    # For timing use a scalar metric 2 + 1/4. For the last two coordinates
    # use diag(3,1) plus a two-node Laplacian of edge weight 1/2.
    before=[F('0.05'),F('0.002'),F('0.1')]
    alternative=[F('0.06'),F('0.003'),F('0.08')]
    coefficients=[2,10,1]
    dot=lambda a,b:sum(x*y for x,y in zip(a,b,strict=True))
    diagonal=F(9,4)
    a,c,d=F(7,2),F(-1,2),F(3,2)
    det=a*d-c*c
    require(det>0 and a>0)
    u,v,w=coefficients
    # Solve the three-variable equality using the exact normal direction.
    normal=[u/diagonal,(d*v-c*w)/det,(-c*v+a*w)/det]
    target=F('0.23')
    factor=(target-dot(before,coefficients))/dot(normal,coefficients)
    update=[factor*t for t in normal]
    written=[a+b for a,b in zip(before,update,strict=True)]
    require(dot(coefficients,written)==dot(coefficients,alternative)==target)
    require(written!=alternative)
    require(all(abs(float(x)-y)<2e-16 for x,y in zip(
        written,[.050257815017724784,.002899129874315177,.10049307122139865],strict=True)))
    x,y,z=update
    require([diagonal*x,a*y+c*z,c*y+d*z]==[t*factor for t in coefficients])
    joint_residual=F(1)
    equal_owner=sum((joint_residual/2 for _ in range(2)),F(0))
    duplicate_owner=sum((joint_residual for _ in range(2)),F(0))
    require(equal_owner==1 and duplicate_owner==2)
    return dict(endpoint_before=str(dot(before,coefficients)),endpoint_after=str(target),
        shared_residual_total=int(equal_owner),duplicated_residual_total=int(duplicate_owner),
        minimum_change_weights=[str(x) for x in written],alternative=[str(x) for x in alternative],
        timing_only_gap=float(abs(written[0]-alternative[0])))


def numerical_radius():
    old=float.fromhex('0x1.7d783ffffffffp+26')
    delta=(1e8-old)/2
    new=[old+delta,delta]
    analytic=2*F(delta)**2
    stored=(F(new[0])-F(old))**2+F(new[1])**2
    limit=F(1.2e-8)**2
    require(analytic<limit<stored)
    # A second independent example tests representability of squared cost.
    underflow=1e-20*1e-300*1e-20
    exact=F(1e-300)*F(1e-20)**2
    tiny_limit=F(1e-180)**2
    require(underflow==0 and exact>tiny_limit)
    return dict(proposed_norm=sqrt(float(analytic)),stored_norm=sqrt(float(stored)),
                stored_excess_pct=100*(sqrt(float(stored/limit))-1),
                floating_quadratic=underflow,true_norm_over_tiny_radius=sqrt(float(exact/tiny_limit)))


def quantized_grid():
    # The original report certifies the active envelopes. This check uses
    # only their published intersections, with no full-grid machine execution.
    n=2**30
    exact=(F(100402822607229,1936931871189581),F(10798697010419785,12885134202631769))
    integer=(F(35906847,692700817),F(34792027,41514262))
    transitions=[]
    for a,b in zip(exact,integer,strict=True):
        require((n*a).denominator>1 and (n*b).denominator>1)
        lo,hi=sorted([floor(n*a),floor(n*b)])
        transitions.extend(range(lo+1,hi+1))
    require(transitions==[55658493,899875193])
    def action(bounds,r):
        # Two low-probability regions map to hold. The upper region maps to emit.
        return 'emit' if F(r,n)>bounds[-1] else 'hold'
    changed=sum(action(exact,r)!=action(integer,r) for r in transitions)
    require(changed==1)
    return dict(grid_size=n+1,mismatch_grid_points=transitions,policy_disagreements=len(transitions),
                action_changes=changed)


def training_feature_width():
    total=2*16*2*(684+222+405)
    require(total==83904)
    rows={}
    for bits,mismatch,agree,cert,grouped,c in [
            (8,600,83304,79527,48.051,12.402),
            (12,43,83861,83601,183.649,50.106),
            (16,0,83904,83881,182.789,48.760)]:
        require(cert<=agree and mismatch+agree==total)
        rows[str(bits)]=dict(changes=mismatch,change_pct=mismatch*100/total,
             agreement_without_original_certificate=agree-cert,ratio_of_median_hia_to_c=grouped/c)
    return dict(comparisons_per_width=total,widths=rows)


def access_and_lag():
    held=480
    lag=(.01371492452,.03389755072,.07082298782)
    edited=(.01368546458,.03405186564,.07343962445)
    movement=[100*(x/y-1) for x,y in zip(edited,lag,strict=True)]
    require(movement[0]<0<min(movement[1:]))
    return dict(extra_unlabeled_access_pp=[100*(b-a)/held for a,b in ((304,470),(364,480))],
                edited_relative_to_lag_pct=dict(zip(('normalized_mse','raw_mse','normalized_mae'),movement,strict=True)))


if __name__=='__main__':
    print(json.dumps(dict(field=field(),radius=numerical_radius(),quantized_policy=quantized_grid(),
                     training_features=training_feature_width(),access_and_lag=access_and_lag()),
                     sort_keys=True,indent=2,allow_nan=False))
