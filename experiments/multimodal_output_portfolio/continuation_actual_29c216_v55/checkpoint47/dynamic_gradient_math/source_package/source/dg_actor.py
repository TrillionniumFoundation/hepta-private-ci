"""Optional exact root head; not adopted by the minimal shared-alpha forward.

Input is current cache16 plus root encoded5, with no target/reward. This new
profile has shared3x22 theta. The minimal successor may instead supply one
shared alpha; shared_simplex_vjp then provides its three-coordinate gradient.
"""
from fractions import Fraction as F
import dg_interval as I
from dg_contract import need


def features(x):
    need(type(x) in (list,tuple) and len(x)==21 and all(type(v) is F for v in x),
         'Current cache16 and same-root encoded5, complete ordered words')
    return (F(1),)+tuple(I.bounded(v/(1+v*v)) for v in x)


def validate(theta):
    need(len(theta)==3 and all(len(row)==22 and all(type(v) is F for v in row)
         and sum((abs(v) for v in row),F(0))<=F(1,16) for row in theta),
         'Shared3x22 parameter; each row L1<=1/16')


def forward(theta, x):
    validate(theta); f=features(x)
    z=tuple(I.bounded(sum((a*b for a,b in zip(row,f)),F(0))) for row in theta)
    alpha=tuple(F(1,4)+v for v in z)+(F(1,4)-sum(z,F(0)),)
    need(sum(alpha,F(0))==1 and min(alpha)>=F(1,16), 'Exact positive actor simplex')
    return {'features':f,'alpha':alpha,'parameter_shape':(3,22),
            'actual_model_inference_qualified':False,'target_fields_used':False}


def vjp(theta, x, alpha_bar):
    validate(theta); f=features(x)
    need(len(alpha_bar)==4, 'Four actual exposure cotangents')
    free=tuple(I.sub(alpha_bar[j],alpha_bar[3]) for j in range(3))
    theta_bar=tuple(tuple(I.scale(seed,fk) for fk in f) for seed in free)
    fbar=tuple(I.total(I.scale(free[j],theta[j][k]) for j in range(3)) for k in range(22))
    xbar=tuple(I.scale(fbar[k+1],(1-xk*xk)/(1+xk*xk)**2) for k,xk in enumerate(x))
    return {'theta_bar':theta_bar,'current_cache_feature_bar':xbar[:16],
            'same_root_encoded_bar':xbar[16:],'constant_feature_bar_diagnostic':fbar[0]}


def jvp(theta, x, dtheta, dx):
    validate(theta); f=features(x)
    need(len(dtheta)==3 and all(len(row)==22 and all(type(v) is F for v in row) for row in dtheta)
         and len(dx)==21 and all(type(v) is F for v in dx), 'Complete independent actor direction')
    df=(F(0),)+tuple(I.bounded((1-a*a)*da/(1+a*a)**2) for a,da in zip(x,dx))
    dz=tuple(I.bounded(sum((dtheta[j][k]*f[k]+theta[j][k]*df[k] for k in range(22)),F(0)))
             for j in range(3))
    return dz+(-sum(dz,F(0)),)


def accumulate_shared(records):
    need(type(records) in (list,tuple) and 1<=len(records)<=10, 'Bounded shared-actor calls')
    return tuple(tuple(I.total(rec['theta_bar'][j][k] for rec in records) for k in range(22))
                 for j in range(3))


def shared_simplex_vjp(row_alpha_bars):
    need(type(row_alpha_bars) in (list,tuple) and len(row_alpha_bars)==2
         and all(len(row)==4 for row in row_alpha_bars), 'Exactly two fixed task rows')
    total=tuple(I.total(row[j] for row in row_alpha_bars) for j in range(4))
    return {'shared_alpha_bar':total,'three_free_coordinates':tuple(I.sub(total[j],total[3]) for j in range(3)),
            'additional_division_by_two':False,'mu_already_in_initial_seed':True}
