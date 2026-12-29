"""Exact rational bounds on the ideal 36-coordinate readout, conditional on the stored Gram bound."""
from fractions import Fraction as F
from math import isqrt
import argparse
from hashlib import sha256
import json
from pathlib import Path

N=609
G=F(61,10**10)
S=1<<61


def root(v):
    d=1<<96
    p=isqrt(v.numerator*d*d//v.denominator)
    if not F(p*p,d*d)<=v<F((p+1)**2,d*d):raise ArithmeticError('root bracket')
    return F(p+1,d)


def up(v):
    d=10**16
    return str((v.numerator*d+v.denominator-1)//v.denominator//d)+'.'+str(
        ((v.numerator*d+v.denominator-1)//v.denominator)%d).zfill(16)


def limits():
    gain=root(F(N))/4
    coefficient=root(F(1,4)+F(1,16)+(F(1,4)+gain/4)**2)
    basis=root(1+36*G)
    row=coefficient*basis/4
    v=root(F(12*49,64)+17)
    agreement=coefficient*36*G
    grid_error=F(1,2*S)
    word_error=grid_error+(row+grid_error)*F(1,1<<24)
    if not row<F(47,100):raise ArithmeticError('unit interval')
    return dict(supervised_max=N,gram_entry_bound=up(G),nominal_tunable_directions=35,
                operator_gain=up(gain),coefficient_l2=up(coefficient),basis_spectral=up(basis),
                weight_l2=up(row),readout_geometry_offset=up(agreement*v),
                readout_geometry_hidden_l2_multiplier=up(agreement*basis/4),
                word_error_from_exact_projection_only=up(word_error),pred_bias='1/2',
                excludes=['numerical solution of linear systems','float64 matrix products',
                          'hidden storage and adaptation roundoff','F32 dot-product summation',
                          'upstream dynamics','statistical generalization'])


def main(receipt):
    report=json.loads(receipt.read_bytes())
    if not (report['supervised']==[N]*3 and report['gram']<float(G)):
        raise ValueError('conditions not met')
    return dict(receipt=sha256(receipt.read_bytes()).hexdigest(),
                conditional_on_gram_bound=True,reported_gram=report['gram'],limits=limits())


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('receipt',type=Path)
    print(json.dumps(main(cli.parse_args().receipt),indent=2,sort_keys=True))
