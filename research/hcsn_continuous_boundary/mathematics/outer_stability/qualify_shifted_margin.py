"""Independent point checks; not a replacement for the interval proof."""
import hashlib
import json
from pathlib import Path
import sys

import mpmath as mp

from qualify_interval_formula import contains_complex
from shifted_margin import interval_response, pole, tail_bound

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'upstream'))
from stationary import Contract
from susceptibility import response


def main():
    mp.mp.dps=110
    contract=Contract(**{name:mp.mpf(value) for name,value in dict(drift='-.5',sigma='.25',
        discount='.5',reward='1',reset='.2',delay='.1',boundary_low='-.45',
        boundary_high='-.05',call_reference_length='2').items()})
    eps=mp.mpf('.05');v=mp.mpf('.5');D=mp.mpf('.03125');tau=mp.mpf('.1')
    response_checks=[];pole_checks=[];tail_checks=[]
    for bracket,center in [(['-.348600275','-.348600274'],'-.3486002745'),
                            (['-.076219943','-.076219942'],'-.0762199425')]:
        b=mp.mpf(center);g=mp.mpf('.2')-b
        for omega in ['0','1e-8','.01','.1','1','10','100','10000']:
            s=-eps+mp.j*mp.mpf(omega)
            enclosed=interval_response(omega,center)
            reference=response(s,b,contract)
            contains=[contains_complex(bound,value) for bound,value in zip(enclosed,reference)]
            assert all(contains),(center,omega,reference,enclosed)
            response_checks.append(dict(boundary=center,frequency=omega,
                reference=[str(x) for x in reference],enclosures=[str(x) for x in enclosed],contains=contains))
        for index in [1,2,10]:
            kappa=(-(g+tau*v)+mp.sqrt((g+tau*v)**2+8*mp.pi*mp.j*index*tau*D))/(2*tau*D)
            s=(2*mp.pi*mp.j*index-g*kappa)/tau
            principal=(mp.sqrt(v*v+4*D*s)-v)/(2*D)
            residual=tau*s+g*principal-2*mp.pi*mp.j*index
            assert abs(residual)<mp.mpf('1e-100')
            enclosure=pole(center,index)
            assert contains_complex(enclosure,s)
            pole_checks.append(dict(boundary=center,index=index,pole=str(s),
                exponent_residual=str(residual),enclosure=str(enclosure),contains=True))
        bound=tail_bound(bracket)['gain'];upper=mp.make_mpf(bound._mpi_[1])
        u=(b+mp.mpf('.45'))/mp.mpf('.4');coefficient=mp.mpf('1.5')*mp.mpf('.4')*u*(1-u)
        for radius in [mp.mpf('100'),mp.mpf('1000'),mp.mpf('1000000')]:
            for x in [-eps,mp.mpf(0),radius/2,radius]:
                s=mp.mpc(x,mp.sqrt(radius*radius-x*x))
                _,call,risk=response(s,b,contract)
                loop=abs(coefficient*(-mp.mpf('.7')*call+mp.mpf('14.5')*risk)/(s+mp.mpf('1.5')))
                assert loop<upper
                tail_checks.append(dict(boundary=center,s=str(s),radius=str(radius),actual_gain=str(loop),
                    analytical_tail_enclosure=str(bound)))
    result=dict(schema='hcsn.shifted-margin-independent-qualification.v1',success=True,
        scope='Independent 110-digit original susceptibility point checks at Re(s)=-.05, complex shifted-tail checks, and principal-branch renewal-pole checks. Complements but does not replace the outward continuous cover and analytic proof.',
        response_checks=response_checks,pole_checks=pole_checks,tail_checks=tail_checks,
        source_sha256={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
            for name in ['qualify_shifted_margin.py','shifted_margin.py','verified_small_gain.py',
                         'upstream/susceptibility.py','upstream/stationary.py']})
    (ROOT/'SHIFTED_MARGIN_QUALIFICATION.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(success=True,response_points=len(response_checks),response_components=3*len(response_checks),
        pole_checks=len(pole_checks),tail_points=len(tail_checks))))


if __name__=='__main__':main()
