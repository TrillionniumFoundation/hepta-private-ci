"""Compile the exact two forward device helpers as scalar C++ and verify with rationals."""
from fractions import Fraction as Q
from itertools import product
import json
from math import ceil
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

from implicit import tube
from implicit.cell import TABLE
from implicit.finite import SOURCE, LO, S_BOUND, H_BOUND, U_BOUND, arithmetic, identify


def cpu(batch):
    raw = SOURCE.read_text()
    body = raw[:raw.index("template<bool REV>")]
    reflection, = [line.strip() for line in raw.splitlines() if line.strip().startswith("s=2*v.s-s;")]
    code = r"""
#include <algorithm>
#include <cmath>
#include <cfenv>
#include <cstdio>
#include <limits>
#define __device__
using std::min;
using std::fabs;
""" + body + """
int main(){
    static_assert(std::numeric_limits<double>::is_iec559 && sizeof(double)==8);
    if(std::fegetround()!=FE_TONEAREST)return 4;
    double tab[4096*8],row[3];
    if(fread(tab,8,4096*8,stdin)!=4096*8)return 3;
    while(fread(row,8,3,stdin)==3){
        double s=row[0], h=row[1], u=row[2];
        auto v=root(s,h,.45,.0135,1.,u,tab);
        auto w=model(v.s,tab);
        double term=(w.r-h)/(1+.5*.0135);
        double gap=v.s-s+.5*.45*(w.c+term-u);
        double slope=1+.5*.45*(w.dc+w.dr/(1+.5*.0135));
""" + reflection + """
        double result[]={v.s,v.h,s,h,w.c,w.r,w.dc,w.dr,term,gap,slope};
        if(fwrite(result,8,11,stdout)!=11)return 2;
    }
}
"""
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
        exe = str(Path(tmp)/"cpu")
        subprocess.run(["g++","-x","c++","-std=c++17","-O2","-ffp-contract=off",
                        "-fno-fast-math","-o",exe,"-"],input=code.encode(),check=True)
        result = subprocess.run([exe],input=TABLE.tobytes()+batch.tobytes(),
                                stdout=subprocess.PIPE,check=True)
    return np.frombuffer(result.stdout,dtype=np.float64).reshape(len(batch),11)


def inputs():
    rng = np.random.default_rng(73821)
    top = np.nextafter(np.array(list(map(float,(S_BOUND,H_BOUND,U_BOUND)))),0.)
    corners = np.asarray(list(product(*zip(-top,top))))
    random = rng.uniform(-top,top,size=(8192,3))
    knots = []
    for i in range(1880,2210):
        m = Q(i,256)-8-Q(1,20)
        c,r,_,_ = tube.field(m)
        h = Q(1,8)
        # At exact s the prescribed zero-drive midpoint lies exactly at a knot.
        s = m+tube.A*c+tube.MU*(r-h)
        if abs(s)<Q(60,100):
            x = float(s)
            for z in (np.nextafter(x,-1.),x,np.nextafter(x,1.)):
                knots.append((z,float(h),0.))
    return np.vstack([corners,random,np.array(knots)])


def run():
    meta = identify()
    bounds = arithmetic()
    batch = inputs()
    out = cpu(batch)
    assert np.all(np.isfinite(out))
    worst = {}
    for before,after in zip(batch,out):
        s,h,u = [Q(float(x)) for x in before]
        assert abs(s)<=S_BOUND and abs(h)<=H_BOUND and abs(u)<=U_BOUND
        m,g,y,z,c,r,dc,dr,term,gap,slope = [Q(float(x)) for x in after]
        C,R,DC,DR = tube.field(m)
        T = (R-h)/(1+tube.B)
        residual = m-s+tube.A*(C+T-u)
        displacement = abs(residual)/LO
        errors = dict(C=abs(c-C),r=abs(r-R),dc=abs(dc-DC),dr=abs(dr-DR),
                      term=abs(term-T),gap=abs(gap-residual),
                      slope=abs(slope-1-tube.A*DC-tube.MU*DR),
                      root=displacement,
                      fast=abs(y-2*m+s)+2*displacement,
                      slow=abs(z-h-2*tube.B*T)+tube.NU*Q(1443,1000)*displacement)
        assert abs(gap)<Q(31,10**15)
        for key,e in errors.items():
            assert e<=Q(bounds[key],10**18),key
            worst[key]=max(worst.get(key,0),ceil(e*10**18))
    return dict(source=meta,lanes=len(batch),near_knots=len(batch)-8200,
                observed_upper_in_1e18ths=worst)


if __name__=="__main__":
    data = run()
    if "--write" in sys.argv:
        Path(__file__).with_suffix(".json").write_text(json.dumps(data,indent=2)+"\n")
    print(json.dumps(data,sort_keys=True))
