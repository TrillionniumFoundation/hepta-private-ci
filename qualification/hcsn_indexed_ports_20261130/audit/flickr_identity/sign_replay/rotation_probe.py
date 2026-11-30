"""Training-coordinate checks for orthogonal transformations of physical CCA ports."""
import argparse,hashlib,json,sys
from pathlib import Path
import numpy as np


def normalized(x):
    return x/np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1e-14)


def test(c,output):
    work=c/'sign-replay-81306'
    sys.path.insert(0,str(c));from paired import Boundary
    cell=Boundary(json.loads((c/'price_table.json').read_bytes()))
    data=np.load(work/'system/train_coordinates.npz')
    # These inputs are exclusively original training rows.
    x=data['train_image'];y=data['train_text']
    signed=np.array(json.loads((work/'system/coordinates.json').read_text())['left_singular']['sign'])
    x=x*signed;y=y*signed
    f=lambda z:cell.transform(z,'finance',1.)
    f0=f(np.zeros((1,1)))[0,0]
    def nonlinear(z):return f(z)-f0
    def bipolar(z):return f(-z)-f(z)
    def radial(z,m):
        shape=z.shape
        groups=z.reshape(len(z),-1,m)
        radius=np.linalg.norm(groups,axis=2,keepdims=True)/np.sqrt(m)
        div=np.zeros_like(radius)
        np.divide(bipolar(radius),radius,out=div,where=radius>1e-12)
        return (div*groups).reshape(shape)
    rng=np.random.default_rng(81306109)
    q,_=np.linalg.qr(rng.normal(size=(32,32)))
    pairs=np.zeros((32,32));angles=[]
    for i in range(0,32,2):
        a=rng.uniform(.2,1.3);angles.append(a)
        pairs[i:i+2,i:i+2]=[[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]]
    signs=np.diag(rng.choice([-1.,1.],32))
    maps={'identity':lambda z:z,'tanh':np.tanh,'centered_finance':nonlinear,'bipolar_finance':bipolar,
          'radial_group2':lambda z:radial(z,2),'radial_group32':lambda z:radial(z,32)}
    vals={}
    sample=np.concatenate([x[:500],y[:1500]])
    for name,fn in maps.items():
        left=fn(sample);den=np.linalg.norm(left)
        err={}
        for grp,rot in [('sign',signs),('pair_rotations',pairs),('orthogonal32',q)]:
            diff=fn(sample@rot)-left@rot
            err[grp]=dict(relative_frobenius=np.linalg.norm(diff)/den,max_absolute=float(abs(diff).max()))
        xx=normalized(fn(x[:200]));yy=normalized(fn(y[:1000]))
        cos=xx@yy.T;orig=normalized(x[:200])@normalized(y[:1000]).T
        vals[name]=dict(equivariance=err,train_cosine_max_abs_change=float(abs(cos-orig).max()),train_cosine_rms=float(np.sqrt(np.mean((cos-orig)**2))))
    assert vals['bipolar_finance']['equivariance']['sign']['max_absolute']==0.
    assert vals['radial_group2']['equivariance']['pair_rotations']['relative_frobenius']<2e-13
    assert vals['radial_group32']['equivariance']['orthogonal32']['relative_frobenius']<2e-13
    assert vals['radial_group32']['train_cosine_max_abs_change']<3e-14
    assert vals['tanh']['equivariance']['pair_rotations']['relative_frobenius']>1e-2
    assert vals['bipolar_finance']['equivariance']['pair_rotations']['relative_frobenius']>1e-2
    D=np.diag([.65,.65,.20]);a=.67;R=np.eye(3);R[:2,:2]=[[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]]
    out=dict(synthetic_tied_cross_covariance_reconstruction_error=float(np.max(abs(R@D@R.T-D))),synthetic_tied_matrix=D.tolist(),
             rotation_angles=angles,construction="Pair rotations inside predeclared 2D groups, or one common 32D orthogonal matrix.",
             signal="Physical full-contract first-passage output, centered or bipolar, common scale 1.",
             observations="First 500 images and 1500 captions for equivariance, first 200 training images x 1000 training captions for cosine.",
             rows=vals)
    with output.open('x') as fh:json.dump(out,fh,indent=2,sort_keys=True);fh.write('\n')
    print(json.dumps(out),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('working_directory',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args();test(a.working_directory,a.output)
