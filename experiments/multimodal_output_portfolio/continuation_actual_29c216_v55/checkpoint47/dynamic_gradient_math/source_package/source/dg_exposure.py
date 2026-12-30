"""Simultaneous held drive in law order; all four modes including zero shares."""
from fractions import Fraction as F
import dg_interval as I
from dg_contract import need


def validate(alpha, drives):
    need(type(alpha) in (tuple,list) and len(alpha)==4 and all(type(x) is F and x>=0 for x in alpha)
         and sum(alpha,F(0))==1, 'Exact feasible simultaneous exposure')
    need(len(drives)==4 and all(len(row)==5 and all(type(x) is F for x in row) for row in drives),
         'Four actual original driven buffers, shape1x5 in T,A,I,V order')


def forward(alpha, drives):
    validate(alpha,drives)
    return tuple(I.bounded(sum((alpha[m]*drives[m][j] for m in range(4)),F(0))) for j in range(5))


def jvp(alpha, drives, dalpha, ddrives):
    validate(alpha,drives)
    need(len(dalpha)==4 and all(type(x) is F for x in dalpha) and sum(dalpha,F(0))==0,
         'Simplex-tangent exposure direction')
    need(len(ddrives)==4 and all(len(row)==5 and all(type(x) is F for x in row) for row in ddrives),
         'Complete original drive directions')
    return tuple(I.bounded(sum((dalpha[m]*drives[m][j]+alpha[m]*ddrives[m][j]
                                for m in range(4)),F(0))) for j in range(5))


def vjp(alpha, drives, held_bar):
    validate(alpha,drives)
    need(len(held_bar)==5, 'Full physical held-drive cotangent')
    return {'drive_bar':tuple(tuple(I.scale(seed,a) for seed in held_bar) for a in alpha),
            'alpha_bar':tuple(I.total(I.scale(seed,value) for seed,value in zip(held_bar,row))
                              for row in drives),
            'actual_RN64_mixed_forward_reproduced':False,
            'derivative_of_RNE_claimed':False}


def bidirectional_feasible(alpha, dalpha, epsilon):
    need(type(epsilon) is F and epsilon>0, 'Positive exact finite-difference step')
    need(len(alpha)==len(dalpha)==4 and sum(dalpha,F(0))==0, 'Full tangent')
    return all(a-epsilon*abs(d)>=0 for a,d in zip(alpha,dalpha))
