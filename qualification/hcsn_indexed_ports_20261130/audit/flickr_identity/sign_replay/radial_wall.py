"""Grouped radial encoders delivered as positive full-rollover boundaries."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import brentq


WIDTHS=(1,2,4,8,16,32)
SCALES=(.5,1.,2.)
SEED=81306


class RadialBoundaryPort:
    """Encode with a contract wall and recompute the first hit in a separate receiver."""
    def __init__(self,cell,table):
        self.cell=cell
        self.base_wall=float(table['boundary'])
        self.receiver_asset=1.38*self.base_wall
        self.lo=brentq(lambda x:self.hit(x)-.75,0.,2.,xtol=1e-14)
        self.hi=brentq(lambda x:self.hit(x)-.25,0.,2.,xtol=1e-14)
        x=np.linspace(self.lo,self.hi,8193)
        h=self.hit(x)
        assert np.all(np.diff(h)<0)
        self.inverse=PchipInterpolator(h[::-1],x[::-1])
        self.minimum=self.receiver_asset/(1+self.hi)
        self.maximum=self.receiver_asset/(1+self.lo)

    def hit(self,x):
        return self.cell.hit(self.cell.z(x),1.)

    def activation(self,z,name,scale,width):
        groups=z.reshape(z.shape[0],-1,width)
        rho=np.linalg.norm(groups,axis=2,keepdims=True)/np.sqrt(width)
        if name=='tanh':
            gain=np.tanh(scale*rho)
        else:
            gain=self.cell.transform(-rho,name,scale)-self.cell.transform(rho,name,scale)
        assert gain.min()>=-1.e-12 and gain.max()<=1+1.e-12
        ratio=np.zeros_like(gain)
        np.divide(gain,rho,out=ratio,where=rho>0)
        return (ratio*groups).reshape(z.shape)

    def transmit(self,y,width):
        target=.5+.25*y/np.sqrt(width)
        if np.any(target<.25-1.e-12) or np.any(target>.75+1.e-12):raise ValueError('outside genuine first-hit domain')
        return self.receiver_asset/(1+self.inverse(np.clip(target,.25,.75)))

    def receive(self,boundary,width):
        if np.any(boundary<=0):raise ValueError('nonpositive wall')
        x=self.receiver_asset/boundary-1
        return (self.hit(x)-.5)*(4*np.sqrt(width))

    def quantize(self,boundary,bits):
        cells=2**bits-1
        code=np.rint((boundary-self.minimum)*cells/(self.maximum-self.minimum))
        return self.minimum+np.clip(code,0,cells)*(self.maximum-self.minimum)/cells

    def inverse_check(self):
        prob=np.linspace(.25,.75,161)
        exact=np.array([brentq(lambda a:self.hit(a)-p,0.,2.,xtol=1e-14) for p in prob])
        approx=self.inverse(prob)
        return dict(max_margin_diff_from_independent_brent=float(abs(approx-exact).max()),
                    max_probability_residual=float(abs(self.hit(approx)-prob).max()),
                    base_wall=self.base_wall,receiver_asset=self.receiver_asset,
                    eligible_boundary_range=[self.minimum,self.maximum],physical_margin_range=[self.lo,self.hi])


def hashfile(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def write_new(path,body):
    if path.exists():
        if path.read_bytes()!=body:raise ValueError('immutable result differs')
    else:
        with path.open('xb') as fh:fh.write(body)


def execute(o):
    sys.path.insert(0,str(o.original))
    import paired as src
    q=o.original/'price_table.json';table=json.loads(q.read_bytes())
    cell=RadialBoundaryPort(src.Boundary(table),table)
    info=cell.inverse_check()
    assert info['max_probability_residual']<1e-10
    cert=json.loads(o.coordinates.read_bytes())
    raw=np.load(o.frames)
    n=7000 if o.stage=='fit' else 8000
    image=raw['image'][:n].reshape(n,-1).astype('f8')
    text=src.lexical(o.names,o.captions)[:n*5]
    vi,vt,spectrum=src.cca(image,text)
    assert np.max(np.abs(spectrum-cert['singular_values']))<2e-13
    sign=np.asarray(cert['left_singular']['sign'])
    x=src.center(vi,6000)[n-1000:]*sign;y=src.center(vt,30000)[5*(n-1000):]*sign
    wires={}
    o.output.mkdir(exist_ok=True,parents=True)
    def send(name,width,scale):
        a=cell.activation(x,name,scale,width);b=cell.activation(y,name,scale,width)
        return a,b,cell.transmit(a,width),cell.transmit(b,width)
    def score(a,b,ba,bb,width,bits):
        if bits:
            ba=cell.quantize(ba,bits);bb=cell.quantize(bb,bits)
        va,vb=cell.receive(ba,width),cell.receive(bb,width)
        m,per=src.ranks(va,vb)
        return m,per,dict(max_coordinate_residual=max(abs(va-a).max(),abs(vb-b).max()),
                          observed_wall_range=[min(ba.min(),bb.min()),max(ba.max(),bb.max())])
    if o.stage=='fit':
        for name in ('tanh','finance','brownian'):
            options=[]
            for width in WIDTHS:
                for scale in SCALES:
                    a,b,ba,bb=send(name,width,scale)
                    m,_,diag=score(a,b,ba,bb,width,None)
                    options.append(dict(width=width,scale=scale,mean_r5=m['5']['mean'],metrics=m,diags=diag))
            selected=max(options,key=lambda v:v['mean_r5'])
            wires[name]=dict(options=options,selected_width=selected['width'],selected_scale=selected['scale'])
        meta=dict(source_frames=hashfile(o.frames),captions=hashfile(o.captions),names=hashfile(o.names),
                  price_table=hashfile(q),training_coordinates=hashfile(o.coordinates),code=hashfile(Path(__file__)),
                  brent=info,choices=wires)
        write_new(o.output/'selection.json',(json.dumps(meta,indent=2,sort_keys=True)+'\n').encode());return
    selection=o.output/'selection.json'
    assert hashfile(selection)==o.seal
    prior=json.loads(selection.read_text());assert prior['price_table']==hashfile(q) and prior['code']==hashfile(Path(__file__))
    metrics={};groups={};per_case={}
    baseline,baseline_per=src.ranks(x,y);metrics['cca']=dict(metrics=baseline);per_case['cca']=baseline_per
    for name,v in prior['choices'].items():
        width,scale=v['selected_width'],v['selected_scale'];groups[name]=dict(width=width,scale=scale,
          number_of_groups=32//width,upstream_signed_financial_evaluations_per_embedding=2*(32//width) if name=='finance' else 0,
          downstream_financial_receiver_evaluations_per_embedding=32,positive_wall_scalars_per_embedding=32)
        a,b,ba,bb=send(name,width,scale)
        for bits in (None,8,12):
            key=name+'_'+('float64' if bits is None else str(bits))
            m,per,diag=score(a,b,ba,bb,width,bits);metrics[key]=dict(metrics=m,diags=diag);per_case[key]=per
    boot=np.random.default_rng(SEED).integers(0,1000,size=(5000,1000))
    for name,per in per_case.items():
        metrics[name]['comparisons']={}
        for against in ['cca','finance_float64','brownian_float64','tanh_float64']:
            delta=per[:,1]-per_case[against][:,1]
            metrics[name]['comparisons'][against]=dict(delta=float(delta.mean()),paired_95=np.quantile(delta[boot].mean(1),[.025,.975]).tolist())
    np.savez_compressed(o.output/'per-image.npz',**per_case)
    result=dict(seal=o.seal,inverse=info,deploy=groups,results=metrics,per_image_sha256=hashfile(o.output/'per-image.npz'))
    write_new(o.output/'test.json',(json.dumps(result,indent=2,sort_keys=True)+'\n').encode())


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('original','frames','names','captions','coordinates','output'):p.add_argument(k,type=Path)
    p.add_argument('stage',choices=['fit','test']);p.add_argument('--seal')
    execute(p.parse_args())
