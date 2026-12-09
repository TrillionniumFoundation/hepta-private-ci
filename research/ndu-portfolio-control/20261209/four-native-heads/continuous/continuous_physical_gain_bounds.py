"""Rational sensitivity bounds for the Gaussian physical head and its integer codec."""
from fractions import Fraction as F
from math import isqrt
import json
CHANNELS={'image':(768,255,1,7,F(27,80)), 'audio':(1024,32767,2,6,F(17,20)), 'video':(3072,255,1,7,F(27,80))}
SIGMA=F(7,200)

def up_sqrt(x,bits=80):
    n=isqrt((x.numerator << (2*bits))//x.denominator)
    q=F(n,2**bits)
    return q if q*q==x else F(n+1,2**bits)

def bound(gain_distance,gain_minimum=F(7,8)):
    if gain_minimum<=0 or set(gain_distance)!=set(CHANNELS) or any(d<0 for d in gain_distance.values()):
        raise ValueError('Positive gain minimum and all three nonnegative distances required')
    good_sq=F(0)
    coupled_sq=F(0)
    diameter_sq=F(0)
    dimensions=0
    for m,(num,scale,diam,threshold,lip) in CHANNELS.items():
        relative=F(gain_distance[m])/gain_minimum
        if not relative:
            continue
        dimensions+=num
        diameter_sq+=diam**2
        step=lip*relative+F(1,scale)
        good_sq+=min(F(diam**2),step**2)
        l1=diam*(F(threshold,2)/SIGMA+F(1,2))*relative
        coupled_sq+=diam*min(F(diam),l1)
    bad=min(F(1),F(2*dimensions,2**70))
    distance=min(up_sqrt(coupled_sq),up_sqrt(good_sq)+up_sqrt(diameter_sq)*bad)
    kernel=min(F(1),3*distance)
    return {'expected_distance':distance,'inverse_value_error':kernel,'conditional_MMD2_error':min(F(2),4*kernel)}

if __name__=='__main__':
    assert all(v==0 for v in bound(dict.fromkeys(CHANNELS,0)).values())
    cases={}
    for eps in (F(1,16),F(1,1000),F(1,10**6),F(1,10**16),F(0)):
        for family in ('audio','all'):
            d={m:eps if family=='all' or m=='audio' else F(0) for m in CHANNELS}
            row=bound(d)
            cases[str(eps)+'/'+family]={k:{'upper_fraction':str(v),'upper_in_trillionths':(v*10**12).__ceil__()} for k,v in row.items()}
    print(json.dumps({'cases':cases,'scope':'Ideal conditional Gaussian additive output law, nearest-even codec, shared prefix and text law.'},indent=2))
