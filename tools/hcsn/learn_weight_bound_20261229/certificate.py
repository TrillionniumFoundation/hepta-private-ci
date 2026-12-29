"""Exact-rational worst-case envelopes for the three fixed HIA direction tables."""
import os
for name in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[name]='1'
from fractions import Fraction as R
from hashlib import sha256
import argparse
import json
import math
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
PRIOR=HERE.parent/'learn_weight_hia_20261229'
RESULT=HERE.parents[2]/'research/hcsn_learn_weight_hia_20261229/RESULT.json'
sys.path.insert(0,str(PRIOR))
from extract import projection,PINS
Q=1<<48
S=1<<62
BITS=112
ORIGINAL='302cd230618dde79b904e95f02f7325f834c9255ab258c41b2632a0b8480e8ca'
SOURCES={'extract.py':'42b7665251a022c63869479815dcc4f1b4c4c7aafd0a7f4922018f5285b7c033',
         'packer.py':'2822f392617ec49617c748af4c9cfe8e956b1f7266ae983b2c67ef8cf3583a5b',
         'native_rows.py':'425ba40cc5b9b5ad7dde43ba711654016bcab18f6cec180c0b6e095978ed4823',
         'pack.hepta':'704e2b616bff4ee2703ec7559ef4257d5e60fed185f4386038ecd453cd8720e8'}


def sha(x):
    return sha256(x).hexdigest()


def check(ok,why):
    if not ok:raise ValueError(why)


def ceiling(x):
    y=float(x)
    if R(y)<x:y=math.nextafter(y,math.inf)
    check(R(y)>=x,'upper rounding')
    return y


def enclosure(value):
    check(value>=0,'square root')
    r=math.isqrt((value.numerator<<(2*BITS))//value.denominator)
    lo=R(r,1<<BITS)
    hi=lo if lo*lo==value else R(r+1,1<<BITS)
    check(lo*lo<=value<=hi*hi and hi-lo<=R(1,1<<BITS),'enclosure')
    return lo,hi


def integer_matrix(matrix):
    powers=[float(v).as_integer_ratio() for v in matrix.flat]
    den=max(q for p,q in powers)
    check(all(den%q==0 for p,q in powers),'dyadic')
    data=np.array([int(p)*(den//q) for p,q in powers],dtype=object)
    check(all(type(v) is int for v in data),'big integer')
    return data.reshape(matrix.shape),den


def gram(u,d,n,invL):
    # Python integers throughout all matrix products. No BLAS rounding here.
    x,a=integer_matrix(u)
    y,b=integer_matrix(d)
    gram=x.T@x
    cross=y.T@x
    check(all(type(v) is int for v in gram.flat) and all(type(v) is int for v in cross.flat),'products')
    rows=[]
    for i in range(32):
        err=sum(abs(64*gram[i,j]-int(i==j)*n*a*a) for j in range(32))
        rows.append(R(err,n*a*a))
    direction=max(R(sum(map(abs,row)),a*b)*invL for row in cross)
    return max(rows),max(rows[4:16]),direction


def tables(repo,n):
    sys.path.insert(0,str(repo.resolve()))
    from tools.hcsn.standalone_20261228.hcsn import dct_modes
    all_u=np.frombuffer(projection(n),dtype='<f4').reshape(n,32)
    U=all_u[:,4:16].astype(float)
    D=dct_modes(n,range(32,40)).T
    L=math.sqrt(n)/8
    uq=np.ascontiguousarray(np.rint(U/(2*L*L)*S),dtype='<i8')
    dq=np.ascontiguousarray(np.rint(D/L*S),dtype='<i8')
    return all_u,D,uq,dq


def bound(n,u,d,uq,dq):
    check(u.shape==(n,32) and d.shape==(n,8) and uq.shape==(n,12) and dq.shape==(n,8),'table')
    check(np.isfinite(u).all() and np.isfinite(d).all(),'directions')
    il,ih=enclosure(R(64,n))
    max_u=R(int(abs(uq).max()),S)
    max_d=R(int(abs(dq).max()),S)
    check(max(max_u,max_d)<R(1,2),'integer slots')
    uerr=max(abs(R(float(x))*R(32,n)-R(int(y),S)) for x,y in zip(u[:,4:16].flat,uq.flat,strict=True))
    derr=max(max(abs(R(float(x))*r-R(int(y),S)) for r in (il,ih))
             for x,y in zip(d.flat,dq.flat,strict=True))
    # State amplitudes can be zero. Their signs become zero-valued coordinates.
    beta_error=R(8,Q)
    beta_cap=R(1,4)
    half=R(1,2*S)
    base_component=max_u+half
    state_component=(beta_cap+beta_error)*max_d+half
    check(max(base_component,state_component)<=R(1,2),'pack range')
    magnitude=base_component+state_component
    grid=uerr+beta_cap*derr+beta_error*max_d+2*half
    word=magnitude*R(1,1<<24)
    total=grid+word
    # Extra term for the conversion from a nonnegative unit simplex in exact real arithmetic.
    simplex_error=R(36,Q)+R(24,1<<80)
    extra=simplex_error*(max_u+uerr)
    full,active,cross=gram(u,d,n,ih)
    geometry=active*R(1,2)+cross*beta_cap
    factor=enclosure(R(n*n,64)*32*(1+full))[1]
    return dict(max_base_coordinate=max_u,max_state_coordinate=max_d,
                base_coordinate_error=uerr,state_coordinate_error=derr,
                base_component_bound=base_component,state_component_bound=state_component,
                palette_max=magnitude,quantization=grid,binary32=word,weight=total,
                real_simplex_extra=extra,per_hidden_l1=total,per_hidden_linf=n*total,
                normalized_gram_infinity=full,active_gram_infinity=active,
                cross_gram_infinity=cross,intrinsic_projection=geometry,
                projection_multiplier=factor,all_input_directions=geometry+factor*total,
                original_simplex_all_inputs=geometry+factor*total+simplex_error/2)


def encode(value):
    return dict(upper=ceiling(value),numerator=value.numerator,denominator=value.denominator)


def run(repo):
    check(sha(RESULT.read_bytes())==ORIGINAL,'reference')
    for k,v in SOURCES.items():check(sha((PRIOR/k).read_bytes())==v,k)
    cases={}
    for name,(n,pin) in PINS.items():
        u,d,uq,dq=tables(repo,n)
        check(sha(u.tobytes())==pin,'projection identity')
        b=bound(n,u,d,uq,dq)
        cases[name]=dict(width=n,projection=pin,state=sha(d.tobytes()),fixed_base=sha(uq.tobytes()),
                         fixed_state=sha(dq.tobytes()),bound={k:encode(v) for k,v in b.items()})
    return dict(source=ORIGINAL,inherited=SOURCES,grid=S,mass=Q,root_precision=BITS,cases=cases,
                scores_new_data=False,assumes_correct_integer_primitives=True,
                includes_accumulation=False,includes_network_dynamics=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('repo',type=Path)
    args=cli.parse_args()
    print(json.dumps(run(args.repo),indent=2,sort_keys=True,allow_nan=False))
