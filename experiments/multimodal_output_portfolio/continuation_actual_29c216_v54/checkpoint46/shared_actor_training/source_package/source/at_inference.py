"""Pure deployment boundary: nine present features, legal mask, one shared head.

No file access and no target, reward, teacher, probability or future-node input.
Actual integration and current-mask qualification are separate future tasks.
"""
from fractions import Fraction

ACTIONS=('stop','flow:U','flow:TA','flow:IV','reset')

def infer_head(x,mask,weights):
    if type(x) not in (tuple,list) or len(x)!=9 or any(type(z) is not Fraction
        or abs(z.numerator).bit_length()>16384 or z.denominator.bit_length()>16384 or not 0<=z<=1 for z in x):
        raise ValueError('Exactly nine bounded rational visible features')
    if x[0]!=1 or type(mask) is not list or not mask or mask[0]!='stop' or mask!=[a for a in ACTIONS if a in mask]:
        raise ValueError('Original legal-mask order and constant feature')
    if type(weights) is not dict or set(weights)!=set(ACTIONS) or any(type(row) is not list or len(row)!=9
        or any(type(w) is not int or not -64<=w<=64 for w in row) for row in weights.values()):
        raise ValueError('One bounded shared five-by-nine integer head')
    if len(mask)==1:return 'stop'
    best=mask[0];best_score=sum((weights[best][j]*x[j] for j in range(9)),Fraction(0))
    for action in mask[1:]:
        score=sum((weights[action][j]*x[j] for j in range(9)),Fraction(0))
        if score>best_score:best,best_score=action,score
    return best
