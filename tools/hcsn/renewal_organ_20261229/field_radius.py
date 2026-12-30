"""Exact exclusion test for a per-row Euclidean radius on a frozen Q24 field.

Compute score gaps on integer baseline tensors. No change uses a gold class.
The labels join the gaps only when measuring the coverage of the bound.
"""
import argparse
from pathlib import Path
from fractions import Fraction
from hashlib import sha256
import json
import numpy as np
from sklearn.datasets import load_digits
from hia_readout import feature_rows
from unseen import check,BLOBS

Q=1<<24
BASE=Path(__file__).resolve().parent


def digest(a):
    return sha256(a.tobytes()).hexdigest()


def scores(x,b):
    if x.dtype!='<i8' or b.dtype!='<i8' or max(abs(x).max(),abs(b).max())>Q:
        raise ValueError('outside integer score proof')
    if x.shape[1]!=320 or b.shape!=(8640,320):
        raise ValueError('wrong shape')
    # All partial sums lie in [-320*Q^2,320*Q^2].
    data=[]
    for j in range(0,len(x),64):
        dots=x[j:j+64]@b.T
        p=np.sort(dots.reshape(-1,10,8,108).max(axis=3),axis=2)
        data.append(4*p[:,:,7]+p[:,:,6])
    return np.concatenate(data)


def report(s,x,y):
    pos=np.arange(len(s))
    top=s.argmax(1)
    true=s[pos,y]
    best=s[pos,top]
    second=np.sort(s,axis=1)[:,-2]
    gaps=np.where(top==y,best-second,best-true)
    norms=(x*x).sum(1)
    if min(norms)<=0:
        raise ValueError('zero norm')
    # Gap > 2r ||x||, with integer gaps in units of 1/(5Q^2).
    # Cast to unbounded Python integers BEFORE squaring.
    correct=top==y
    tests={}
    for exp in (6,7,8,9,10,12,14,16):
        keep=np.array([(int(g)*(1<<exp))**2 > (10*Q)**2*int(n) for g,n in zip(gaps,norms)])
        fixed_errors=int((keep&~correct).sum())
        tests['2^-'+str(exp)]=dict(correct_guaranteed=int((keep&correct).sum()),
                    errors_uncorrectable=fixed_errors,correct_upper_bound=len(s)-fixed_errors)
    radii=gaps.astype(float)/(10.*Q*np.sqrt(norms.astype(float)))
    return dict(n=len(s),correct=int(correct.sum()),wrong=int((~correct).sum()),tests=tests,
        quantiles=[.0,.1,.5,.9,1.],wrong_radius=np.quantile(radii[~correct],[0,.1,.5,.9,1]).tolist(),
        right_radius=np.quantile(radii[correct],[0,.1,.5,.9,1]).tolist(),
        q48_output_sha256=digest(np.column_stack((s,top)).astype('<i8')),
        xq_sha256=digest(x),margin_numerator_and_norm_sq_sha256=digest(np.stack([gaps,norms],axis=1)))


def witness(x,b,s,index):
    # A label-independent tie between the top two classes, in real arithmetic.
    # Shift every prototype of these classes by the same within-class vector.
    i=index
    order=s[i].argsort()
    k,j=map(int,order[-2:])
    delta=int(s[i,j])-int(s[i,k])
    norm=int(x[i]@x[i])
    if delta<=0:
        raise ValueError('strict winner needed')
    # Quantities in Q24 integer coordinates, using a common denominator.
    # delta_real / (2 ||x_real||^2) = delta / (10 * norm).
    factor=Fraction(delta,10*norm)
    sup=0
    for cls,sign in [(j,-1),(k,1)]:
        rows=b[cls*864:(cls+1)*864]
        mx=abs(rows).max(0)
        sup=max(sup,max(Fraction(int(a),Q)+factor*Fraction(abs(int(z)),Q) for a,z in zip(mx,x[i])))
        if Fraction(int(s[i,cls]))+sign*5*factor*norm!=Fraction(int(s[i,k])+int(s[i,j]),2):
            raise ArithmeticError('tie construction')
    if sup>1:
        raise ArithmeticError('witness violates coordinate bound')
    # Separate discrete repair, round each component toward zero then grow
    # by a fixed multiplier until it strictly changes the order.
    for multiplier in (Fraction(1),Fraction(10001,10000),Fraction(101,100),Fraction(11,10),Fraction(2)):
        step=np.array([int(factor*multiplier*int(z)) for z in x[i]],dtype='<i8')
        alt=b.copy()
        alt[j*864:(j+1)*864]-=step
        alt[k*864:(k+1)*864]+=step
        t=scores(x[i:i+1],alt)[0]
        if t[k]>t[j]:
            return dict(index=index,old=j,new=int(t.argmax()),target=k,real_tie_factor=str(factor),
                        coordinate_upper=float(sup),multiplier=str(multiplier),
                        real_infimum=delta/(10*Q*np.sqrt(float(norm))),
                        actual_q24_radius=np.sqrt(float(step@step))/Q,
                        q24_shift_sha256=digest(step),edited_q24_bank_sha256=digest(alt),
                        strictly_flipped=True)
    raise ArithmeticError('no crossed grid witness')


def experiment(root,field,source,out):
    out.mkdir(parents=True,exist_ok=False)
    original=load_digits()
    check(source/'optdigits.tra',BLOBS[0])
    other=np.loadtxt(source/'optdigits.tra',dtype='u1',delimiter=',',usecols=range(64))
    data={}
    for name,images in (('original',original.images/16.),('second',other.reshape(-1,8,8).astype(float)/16)):
        v,w,identity=feature_rows(root,'0.1B',field,images)
        x,b=(np.rint(t.astype('f8')*Q).astype('<i8') for t in (v,w))
        s=scores(x,b)
        points=[witness(x,b,s,int(np.argmin(np.diff(np.sort(s,axis=1)[:,-2:],axis=1))))]
        # The experiment never deploys or retains a label-directed change.
        y=original.target if name=='original' else np.loadtxt(source/'optdigits.tra',dtype='u1',delimiter=',',usecols=64)
        z=report(s,x,y)
        if name=='original':
            locked=json.loads((BASE/'hia_readout.json').read_text())['q24_native']
            if z['q48_output_sha256']!=locked['q48_output_sha256']:
                raise ValueError('HIA baseline changed')
            identical=True
        else:
            old=json.loads((BASE/'results/blind.json').read_text())['predictions']['child_dense']
            identical=old==s.argmax(1).tolist()
        data[name]=dict(identity=identity,identical_labels=identical,summary=z,grid_witness=points)
        (out/(name+'.json')).write_text(json.dumps(data[name],indent=2)+'\n')
        print(name,z['correct'],z['tests']['2^-8'],identical,flush=True)
    (out/'radius.json').write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('root','field','source','out'):
        p.add_argument(k,type=Path)
    experiment(**vars(p.parse_args()))
