"""Independent high-precision checks of interval susceptibility algebra."""
import hashlib
import json
from pathlib import Path
import sys

import mpmath as mp

from verified_small_gain import (constants, entire_divided, interval_response,
                                 loop_interval, tail_bound, iv)

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'upstream'))
from stationary import Contract
from susceptibility import response


def enclosed(interval,value):
    lo=mp.make_mpf(interval._mpi_[0])
    hi=mp.make_mpf(interval._mpi_[1])
    return bool(lo<=value<=hi)


def contains_complex(interval,value):
    return enclosed(interval.real,mp.re(value)) and enclosed(interval.imag,mp.im(value))


def main():
    mp.mp.dps=110
    contract=Contract(**{name:mp.mpf(value) for name,value in dict(drift='-.5',sigma='.25',
        discount='.5',reward='1',reset='.2',delay='.1',boundary_low='-.45',
        boundary_high='-.05',call_reference_length='2').items()})
    entire=[]
    for re,im in [('0','0'),('0','1e-12'),('-.7','.2'),('.2','.5'),('2','3')]:
        z=mp.mpc(re,im)
        zi=iv.mpc(iv.mpf(re),iv.mpf(im))
        for order in [1,2]:
            value=(mp.mpf(1)/mp.factorial(order) if z==0 else
                (-mp.expm1(-z)/z if order==1 else (mp.expm1(-z)+z)/(z*z)))
            bound=entire_divided(zi,order)
            passed=contains_complex(bound,value)
            assert passed
            entire.append(dict(real=re,imag=im,order=order,enclosure=str(bound),contains_reference=passed))
    rows=[]
    tailchecks=[]
    for bracket,center in [(['-.348600275','-.348600274'],'-.3486002745'),
                            (['-.076219943','-.076219942'],'-.0762199425')]:
        b=mp.mpf(center)
        for frequency in ['0','1e-8','.01','.1','1','10','100','10000']:
            omega=mp.mpf(frequency)
            # The upstream zero wrapper uses s=1e-20. A genuine b bracket,
            # rather than a fictitious 50-digit point equality, contains that
            # explicitly documented finite-limit approximation.
            bounds=interval_response(frequency,bracket if omega==0 else center)
            ref=response(mp.j*omega,b,contract)
            tests=[contains_complex(bound,value) for bound,value in zip(bounds,ref)]
            assert all(tests),(bracket,frequency,bounds,ref)
            rows.append(dict(boundary=center,frequency=frequency,
                boundary_enclosure=bracket if omega==0 else [center,center],
                reference=[str(v) for v in ref],enclosures=[str(v) for v in bounds],contains=tests))
        bound=tail_bound(bracket)['gain']
        coefficient=mp.mpf('1.5')*mp.mpf('.4')*((b+mp.mpf('.45'))/mp.mpf('.4'))*(1-(b+mp.mpf('.45'))/mp.mpf('.4'))
        for radius in ['100','200','1000','1000000']:
            for fraction in [mp.mpf(0),mp.mpf(1)/6,mp.mpf(1)/2]:
                s=mp.mpf(radius)*mp.exp(mp.j*mp.pi*fraction)
                _,call,risk=response(s,b,contract)
                gain=abs(coefficient*(-mp.mpf('.7')*call+mp.mpf('14.5')*risk)/(s+mp.mpf('1.5')))
                assert gain<mp.make_mpf(bound._mpi_[1])
                tailchecks.append(dict(boundary=center,radius=radius,angle_pi_fraction=str(fraction),
                    actual_gain=str(gain),analytical_tail_enclosure=str(bound)))
    sources=[Path(__file__),ROOT/'verified_small_gain.py',ROOT/'upstream'/'stationary.py',ROOT/'upstream'/'susceptibility.py']
    result=dict(schema='hcsn.small-gain-interval-formula-qualification.v1',
        scope='Independent 110-digit point evaluation of the original scalar susceptibility versus the new interval formula, explicit entire-function checks, and complex right-half-plane tail spot checks. These checks do not replace the continuous interval cover or analytical tail proof.',
        entire_function_checks=entire,response_checks=rows,tail_spot_checks=tailchecks,
        success=True,source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources})
    (ROOT/'INTERVAL_FORMULA_QUALIFICATION.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(success=True,entire_checks=len(entire),response_points=len(rows),
        response_components=3*len(rows),tail_points=len(tailchecks)),indent=2))


if __name__=='__main__':main()
