"""Exact bounds on wide_probe.joint and direct HIA quotient/remainder checks.

Run with --root for a source checkout. HEPTA_Q38_ELF must point to the
upstream pinned native library if it is not alongside hia_q38.py.
"""
import argparse
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations, product
import json
from pathlib import Path
import sys

sys.dont_write_bytecode=True
Q,S,DEN=2**24,2**38,10**6
PINS={
    'wide_probe.py':'15977cda9bc3625538fd1c9383da3fd8d714e2160397e41e28f35db74adac918',
    'WIDE_PROBE_PROTOCOL_ZH.md':'b0ec4bdd1986dfaf0d41e39741c88113b56c323f9a1350adf826f76e985eb51e',
    'hia_q38.py':'98a10bf13cff9c49918965a8fe41e3d10557f90dbf9053738b896b282af32268',
    'hia_q38.hepta':'f2416a13149f9db2c482b11ef8094d6c8fdc9938be20255bb4297b12cea1c3f5',
    'pair_probe.py':'918adf6995bb6924b1c65891a866a8a2eafd454e54edf8efc3a91b3d9d43b84f',
    'evolve_hia.py':'8221598fe39131a3fda9666b1236d7a18268f7b6237d16d809c95c795b474252',
    'meta_hia.py':'65b4c6edddc17581e0f0b8dbe226a0fc8fdc1df3e32da49c26ee776879ec6eed',
    'meta_hia_guard.py':'181304a26df1bf363d1cf35463441bb147c33c54977f1a9a1aa9db995feb73d0',
}
BOX=((1210000,1350000),(25000,85000),(105000,174000),(-7000,7000),
     (35000,67000),(1500,6500),(0,60000),(0,120000))

def require(condition,what):
    if not condition:
        raise ArithmeticError(what)

def proof():
    (g0,g1),(h0,h1),(b0,b1),(_,c),(l0,l1),(k0,k1),(_,K),(_,D)=(
        tuple(F(x,DEN) for x in interval) for interval in BOX)
    x,p=F(9,32),F(1,4)
    q=(x-F(1,2))**2
    r,s=F(1,7),F(6,7)
    zgrid=tuple(F(i,7) for i in range(8))
    t0,t1=F('.25'),F('.67')
    tick,wtick=F(1,Q),F(1,S)
    mid,rad=(l0+l1+D)/2,(l1+D-l0)/2
    require(mid==F('.111') and rad==F('.076') and r+s==1,'specified midpoint and nodes')
    # V(z) <= K*[1-(1-z)^2] <= K on [0,1] when D_max=2 K_max.
    require(D==2*K,'loss cap')
    ylo=g0*x+h0*p-b1-c*q-l1-k1-K-tick
    yhi=g1*(1-x)+h1*(1-p)-b0+c*q+tick
    require(0<ylo<yhi<1,'pilot no inner or outer clamp')
    # Same-load subtraction cancels the second rounded term exactly.
    dg,dh,dm=tick/(1-2*x),2*tick,2*tick/(s-r)
    gl,gh=g0-dg,g1+dg
    hl,hh=h0-dh,h1+dh
    require(gl>1 and hl>0,'positive scale and lag')
    # Since r+s=1, secant M=ell+bend+K, independent of D.
    B0=l0+k0-mid-dm
    B1=l1+k1+K-mid+dm
    j0=min(mid+B0*z for z in zgrid[1:])
    j1=max(mid+B1*z for z in zgrid[1:])
    Pmax=max(mid*z+B1*z*z for z in zgrid)
    dev=c*q+rad*r*s+x*dg+(1-p)*dh+tick+r*r*dm
    d0lo,d0hi=b0-h1-dev,b1-h0+dev
    hdhi=b1+dev+dh
    extra_lo=j0/gh-4*wtick
    extra_hi=j1/gl+4*wtick
    row=(1+hdhi)/gl+F(3,2)*wtick
    lifted=(F(3,4)+hdhi+j1)/gl+F(47,8)*wtick
    require(min(1/gh,hl/gh,d0lo/gh)>wtick/2,'positive base coefficients')
    require(0<extra_lo<=extra_hi<1 and max(row,lifted)<1,'new_field for all rows')
    require(F(4,3)*t1+tick/2<=1,'expanded target')
    require((Q+1)*S-1<2**63,'all checked HIA i64 sums safe')
    # First bound actual command from compiled weights alone. No assumption
    # about evaluation output or command curvature is used in this step.
    du=F(3,2)*tick+F(19,8)*wtick
    umin=(t0+d0lo)/gh-du
    umax=(t1+hdhi+Pmax)/gl+du
    require(F('.18')<=umin<umax<=F('.82'),'command interval')
    # Compute both the stated radius and a strictly tighter optional one.
    curve=c*max(q,F('.32')**2-q)
    narrow_curve=c*max(q,max(F(1,2)-umin,umax-F(1,2))**2-q)
    designs=sorted((rad*max(abs((z-i)*(z-j)) for z in zgrid)/(i+j),i,j)
                   for i,j in combinations(zgrid,2))
    load=designs[0][0]
    require(len(designs)==28 and designs[0][1:]==(r,s) and load<designs[1][0],
            'unique best node pair for this construction')
    terms=dict(gain=dg*max(abs(x-umin),abs(x-umax)),lag=dh*max(p,1-p),
               anchor=tick,secant=dm*max(abs(z*z-r*r) for z in zgrid),
               command=gh*du,final_rounds=tick)
    ticks=sum(terms.values())*Q
    raw=load+curve+sum(v for k,v in terms.items() if k!='final_rounds')
    total=raw+tick
    protocol=load+curve+20*tick
    inner_lo,inner_hi=t0-raw-tick/2,t1+raw+K+tick/2
    final_lo,final_hi=t0-total,t1+total
    require(0<inner_lo and inner_hi<1 and 0<final_lo and final_hi<1,
            'no evaluation clipping at either stage')
    require(ticks<20 and total<protocol<F(Q//100,Q),'integer acceptance threshold')
    vals=dict(pilot_lower=ylo,pilot_upper=yhi,g_lower=gl,g_upper=gh,
              h_lower=hl,h_upper=hh,B_lower=B0,B_upper=B1,j_lower=j0,j_upper=j1,
              offset0_deviation=dev,d0_lower=d0lo,d0_upper=d0hi,h_plus_d0_upper=hdhi,
              extra_lower=extra_lo,extra_upper=extra_hi,row_upper=row,lifted_upper=lifted,
              u_lower=umin,u_upper=umax,command_quantization=du,
              curvature_bound=curve,curvature_tighter=narrow_curve,load_bound=load,
              inner_lower=inner_lo,inner_upper=inner_hi,final_lower=final_lo,final_upper=final_hi,
              error_upper=total,error_tighter=total-curve+narrow_curve,
              protocol_upper=protocol,roundoff_ticks=ticks,acceptance=F(Q//100,Q))
    return dict(exact={k:str(v) for k,v in vals.items()},values={k:float(v) for k,v in vals.items()},
                ticks={k:float(v*Q) for k,v in terms.items()},
                designs=[[int(7*i)+1,int(7*j)+1,str(v)] for v,i,j in designs],
                max_error_q24=int(total*Q),tighter_error_q24=int((total-curve+narrow_curve)*Q),
                tolerance_q24=Q//100,integer_slack=Q//100-int(total*Q),
                min_command_q24=-((-umin*Q)//1),max_command_q24=int(umax*Q))

def check(root,proof):
    for name,pin in PINS.items():
        require(sha256((root/name).read_bytes()).hexdigest()==pin,'reviewed source '+name)
    sys.path.insert(0,str(root.resolve()))
    import wide_probe as w
    require((w.Q,w.S,w.X0,w.P0,w.WIDE)==(Q,S,9*Q//32,Q//4,F('.111')),'scales and midpoint')
    require(w.limits()['node_pairs']==proof['designs'],'all 28 designs')
    native=w.Checked()
    source=w.m.h.CarryAssembly()
    def audited_step(x,rows,carry):
        y,c=native.step(x,rows,carry)
        sy,sc=source.step(x,rows,carry)
        for j,(i,k,a,b,d) in enumerate(rows):
            quotient,remainder=divmod(a*x[i]+b*x[k]+Q*d+carry[j],S)
            require((quotient,remainder)==(y[j],c[j])==(sy[j],sc[j]),'row quotient and remainder')
        return y,c
    class Audited:
        step=staticmethod(audited_step)
    engine=Audited()
    # Independent exact integer version of both rounding stages.
    def measure(theta,u,p,e):
        g,h,b,c,ell,bend,K,D=theta
        base=(g*u+h*p-b*Q)*Q*49+c*(u-Q//2)**2*49-(ell*e*7+bend*e*e)*Q*Q
        body=round(F(base,DEN*Q*49))
        val=body-round(F(Q*(K*e*e+D*e*(7-e)),DEN*49))
        require(0<body<Q and 0<val<Q,'sampled body and final unclipped')
        return val
    def read(i,u,p,e):
        return measure(params[i],u,p,e)
    corners=tuple(product(*BOX))
    checked=[set() for _ in range(8)]
    counts={1:0,6:0}
    max_err={1:0,6:0}
    min_u,max_u=Q,0
    tuples=list(product((Q//4,Q//3,Q//2,67*Q//100),
                        (0,Q//4,Q//2,3*Q//4,Q),(0,S-1)))
    for j in range(len(corners)):
        # Every corner appears in every physical slot. All eight channels
        # differ within a batch. Calibration uses the actual acquisition code.
        params=[corners[(j+31*i)%len(corners)] for i in range(8)]
        before=native.calls
        meter=w.m.Meter(read)
        samples=w.acquire(engine,meter)
        require(native.calls-before==11 and meter.observations==32,'acquisition cost')
        designs=[]
        for i,obs in enumerate(samples):
            e_lag=6 if i<6 else 1
            expected={(1,w.X0,w.P0),(1,Q-w.X0,w.P0),(6,w.X0,w.P0),(e_lag,w.X0,3*w.P0)}
            require(set(obs)==expected,'acquisition position')
            for e,u,p in expected:
                require(obs[e,u,p]==F(read(i,u,p,e),Q),'observed value')
            solution=w.solve(obs,w.WIDE)
            require(len(solution)==8 and all(map(w.env.new_field,solution)),'all eight rows valid')
            checked[i].add(params[i])
            designs.append(solution)
        for e,model in enumerate(zip(*designs,strict=True)):
            rows=w.env.coefficients(model,e)
            for index in range(len(tuples)):
                # Independent target, lag and carry combinations per row.
                items=[tuples[(index+7*i)%len(tuples)] for i in range(8)]
                norm=[round(F(4*t,3)) if e else t for t,_,_ in items]
                x=tuple(norm)+tuple(Q-p for _,p,_ in items)+(0,)*16
                carry=tuple(k for _,_,k in items)+(0,)*12
                commands,_=audited_step(x,rows,carry)
                for i,(t,p,_) in enumerate(items):
                    u=commands[i]
                    require(proof['min_command_q24']<=u<=proof['max_command_q24'],'command envelope')
                    err=abs(read(i,u,p,e)-t)
                    require(err<=proof['tighter_error_q24'],'sampled bound')
                    loc=6 if i<6 else 1
                    counts[loc]+=1
                    max_err[loc]=max(max_err[loc],err)
                    min_u=min(min_u,u)
                    max_u=max(max_u,u)
        if (j+1)%64==0:
            print('batches',j+1,'native_calls',native.calls,flush=True)
    require(all(len(x)==256 for x in checked),'all parameter corners in every channel')
    require(source.calls==native.calls==256*(11+8*len(tuples)),'execution counts')
    return dict(batches=len(corners),native_calls=native.calls,assembly_calls=source.calls,
                quotient_remainder_rows=20*native.calls,calibration_readings=32*len(corners),
                compiled_rows=8*8*len(corners),controller_row_checks=sum(counts.values()),
                by_lag_load={str(k):dict(checks=counts[k],max_error_q24=max_err[k]) for k in counts},
                max_error_q24=max(max_err.values()),min_command_q24=min_u,max_command_q24=max_u,
                elf=w.m.h.ELF,assembly=w.m.h.ASSEMBLY,
                scope='Independent row checks with fixed counterfactual load per row, not episodes')

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=Path(__file__).resolve().parent)
    p.add_argument('out',type=Path)
    args=p.parse_args()
    bounds=proof()
    print(json.dumps(bounds['values'],indent=1),flush=True)
    result=check(args.root,bounds)
    report=dict(script_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                reviewed=PINS,proof=bounds,implementation=result)
    print(json.dumps(result,indent=1))
    with args.out.open('x') as handle:
        json.dump(report,handle,indent=2,sort_keys=True)
        handle.write('\n')

if __name__=='__main__':
    main()
