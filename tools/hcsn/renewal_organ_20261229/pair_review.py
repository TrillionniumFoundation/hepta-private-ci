"""Independent rational certificate for pair_center plus an implementation check.

No imports from the checkout. Read only the four reviewed files. Reference
integer carry evaluation supplies a conditional arithmetic contract, not
a verification of the native kernel. Run with --root pointing to the four files.
"""
import argparse
import ast
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from types import SimpleNamespace

Q,S=2**24,2**38
N,DEN=8,10**6
R=F(1,7)
Z=tuple(F(j,7) for j in range(8))
PINS={
    'pair_probe.py':'918adf6995bb6924b1c65891a866a8a2eafd454e54edf8efc3a91b3d9d43b84f',
    'PAIR_PROBE_PROTOCOL_ZH.md':'44dc5e6f868be80e734f7fe5ecead63ca69de072e5f65e8895bbfa978980d4e0',
    'evolve_hia.py':'8221598fe39131a3fda9666b1236d7a18268f7b6237d16d809c95c795b474252',
    'meta_hia.py':'65b4c6edddc17581e0f0b8dbe226a0fc8fdc1df3e32da49c26ee776879ec6eed',
}
BOX=((1210000,1350000),(25000,85000),(105000,174000),(-7000,7000),
     (35000,67000),(1500,6500),(0,60000),(0,60000))

def require(ok,why):
    if not ok:
        raise ArithmeticError(why)

def proof():
    (g0,g1),(h0,h1),(b0,b1),(_,c),(l0,l1),(k0,k1),(_,K),(_,D)=(
        tuple(F(x,DEN) for x in pair) for pair in BOX)
    t0,t1=F(Q//4+1,Q),F(67*Q//100,Q)
    u=F(round(F(3*Q,10)),Q)
    v=F(round(F(7*Q,10)),Q)
    p=F(1,4)
    q=(u-F(1,2))**2
    tick=F(1,Q)
    wtick=F(1,S)
    r=R
    mid=(l0+l1+D)/2
    rad=(l1+D-l0)/2
    require(mid==F('.081') and rad==F('.046') and u+v==1,'design parameters')
    # Pilot pre-clip bounds. Extra loss is nonnegative and <= .06 z.
    require(K==D,'same upper bound for two kinds of extra loss')
    lo=g0*u+h0*p-b1-c*q-l1-k1-K-tick
    hi=g1*v+h1*(1-p)-b0+c*q+tick
    require(0<lo<hi<1,'both stages of pilot unclipped')
    # Error from the second round cancels for same-load differencing.
    dg=tick/(v-u)
    dh=2*tick
    ds=2*tick/(1-r)
    gl,gh=g0-dg,g1+dg
    hl,hh=h0-dh,h1+dh
    require(gl>1 and hl>0,'positive fitted gain and lag')
    # M = ell + (1+r)(bend+K) - r D.
    B0=(l0+(1+r)*k0-r*D-ds-mid)/(1+r)
    B1=(l1+(1+r)*(k1+K)+ds-mid)/(1+r)
    j0=min(mid+B0*z for z in Z[1:])
    j1=max(mid+B1*z for z in Z[1:])
    # d0 = b-h + truncation + measurement error. Preserve correlation
    # between h and d0 when bounding the sum of all weights.
    ddev=c*q+rad*r/(1+r)+u*dg+(1-p)*dh+tick+r*r*ds/(1+r)
    d0,d1=b0-h1-ddev,b1-h0+ddev
    hd=b1+ddev+dh
    extra_low=j0/gh-4*wtick
    extra_high=j1/gl+4*wtick
    row=(1+hd)/gl+F(3,2)*wtick
    lifted=(F(3,4)+hd+j1)/gl+F(47,8)*wtick
    require(min(1/gh,hl/gh,d0/gh)>wtick/2,'positive base coefficients')
    require(0<extra_low<=extra_high<1,'extra coefficient valid')
    require(max(row,lifted)<1,'new_field inequalities incl. unused full extra')
    # The effective offset after round(z*extra) errs by <=1/S.
    # A lifted scale errs by <=(3/8+1/2)/S and a lifted target by .5/Q.
    require(F(4,3)*t1+tick/2<=1,'lifted target in signal domain')
    du=F(3,2)*tick+F(19,8)*wtick
    # Max over a grid, not over a continuum of unrelated load values.
    load_bounds=[rad*max(abs((z-s)*(z-1)) for z in Z)/(1+s) for s in Z[:-1]]
    load=load_bounds[1]
    require([j for j,v0 in enumerate(load_bounds) if v0==min(load_bounds)]==[1],
            'unique first node for this bound')
    curve=c*max(q,F(1,4)-q)
    # Error in g,h is anchored to the first probe. Slope error multiplier
    # is (z^2-r^2)/(1+r), avoiding repeated counting of the same noise.
    terms=dict(gain=dg*max(u,1-u),lag=dh*max(p,1-p),anchor=tick,
               divided_difference=ds*max(abs((z*z-r*r)/(1+r)) for z in Z),
               command=gh*du,
               extra_curve_over_nominal=max(0,curve-F('.21')*c),
               final_two_rounds=tick)
    ticks=sum(terms.values())*Q
    unstaged=load+curve+sum(v0 for key,v0 in terms.items()
                            if key not in ('extra_curve_over_nominal','final_two_rounds'))
    total=unstaged+tick
    protocol=load+F('.21')*c+20*tick
    base_lo,base_hi=t0-unstaged-tick/2,t1+unstaged+K+tick/2
    final_lo,final_hi=t0-total,t1+total
    require(0<base_lo and base_hi<1 and 0<final_lo and final_hi<1,
            'neither output clamp ever binds')
    require(ticks<20 and total<=protocol<=F(Q//100,Q),'including integer tolerance')
    vals=dict(pilot_lo=lo,pilot_hi=hi,g_hat_lo=gl,g_hat_hi=gh,h_hat_lo=hl,h_hat_hi=hh,
              B_hat_lo=B0,B_hat_hi=B1,added_slope_lo=j0,added_slope_hi=j1,
              d0_lo=d0,d0_hi=d1,extra_low=extra_low,extra_high=extra_high,
              row_upper=row,lifted_upper=lifted,body_rounded_lo=base_lo,
              body_rounded_hi=base_hi,output_lo=final_lo,output_hi=final_hi,
              curvature=curve,load=load,roundoff_in_ticks=ticks,error_upper=total,
              protocol_upper=protocol,integer_tolerance=F(Q//100,Q))
    return dict(exact={k:str(v0) for k,v0 in vals.items()},
                values={k:float(v0) for k,v0 in vals.items()},
                ticks={k:float(v0*Q) for k,v0 in terms.items()},
                load_bounds=[str(v0) for v0 in load_bounds],
                max_integer_error=int(total*Q),integer_slack=Q//100-int(total*Q))

def read_source(root):
    src={k:(root/k).read_bytes() for k in PINS}
    for name,raw in src.items():
        require(sha256(raw).hexdigest()==PINS[name],name+' differs from reviewed revision')
    return src

def functions(raw,which,context):
    # Compile only the indicated functions of the pinned source, no imports.
    tree=ast.parse(raw)
    tree.body=[node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name in which]
    require({n.name for n in tree.body}==set(which),'source functions')
    exec(compile(tree,'<pinned definitions>','exec'),context)
    return SimpleNamespace(**{k:context[k] for k in which})

def check_corners(src,bounds):
    env=functions(src['evolve_hia.py'],['nearest','new_field','coefficients'],
                  dict(Q=Q,S=S,N=N,require=require))
    pp=functions(src['pair_probe.py'],['compile_channel','design'],
                 dict(F=F,Q=Q,S=S,m=SimpleNamespace(require=require)))
    require(pp.design()['exact_load_bound']==bounds['exact']['load'],'analytic design')
    rd=env.nearest
    # Independent exact Q24 fixture, both output rounding stages and clamps.
    def observe(u,p,e):
        base=(g*u+h*p-b*Q)*Q*49+c*(u-Q//2)**2*49-(ell*e*7+bend*e*e)*Q*Q
        y=rd(base,DEN*Q*49)
        require(0<y<Q,'inner clamp')
        y-=rd(Q*(K*e*e+D*e*(7-e)),DEN*49)
        require(0<y<Q,'outer clamp')
        return y
    n=cases=worst=0
    where=None
    for theta in product(*BOX):
        n+=1
        g,h,b,c,ell,bend,K,D=theta
        observations=[]
        for e,t0,p0 in ((1,30,25),(1,70,25),(7,30,25),(7,30,75)):
            u=rd(Q*t0,100)
            p=rd(Q*p0,100)
            observations.append((u,p,u,observe(u,p,e)))
        rows=pp.compile_channel(observations,R,True)
        require(len(rows)==8 and all(map(env.new_field,rows)),'all rows legal')
        for e,row in enumerate(rows):
            _,_,a,m,d=env.coefficients((row,),e)[0]
            for t,p,carry in product((Q//4+1,Q//3,Q//2,67*Q//100),
                                      (0,Q//4,Q//2,3*Q//4,Q),(0,S-1)):
                tx=rd(4*t,3) if e else t
                u=(tx*a+(Q-p)*m+Q*d+carry)//S
                require(0<=u<=Q,'command range')
                err=abs(observe(u,p,e)-t)
                cases+=1
                require(err<=bounds['max_integer_error'],'sample error above analytic certificate')
                if err>worst:
                    worst=err
                    where=dict(params_ppm=theta,e=e,t=t,p=p,carry=carry,u=u)
    return dict(corners=n,rows=n*8,one_step_checks=cases,max_seen_q24=worst,
                witness=where,engine='reference integer carry, not native')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parent)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    src=read_source(args.root)
    bounds=proof()
    report=dict(scope='conditional Q24/Q38 arithmetic contract, no native verification',
                reviewed=PINS,script_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                proof=bounds,corner_check=check_corners(src,bounds))
    print(json.dumps(report,indent=1))
    with args.output.open('x') as output:
        json.dump(report,output,sort_keys=True,indent=2)
        output.write('\n')

if __name__=='__main__':
    main()
