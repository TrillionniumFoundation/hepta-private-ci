"""Read only verified numeric tables and replay frozen two-stage speech readouts."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
from pathlib import Path
import hashlib,json,sys
import numpy as np
def check(x):
    if not x:raise ValueError('invalid weight or score')
def sha(x):return hashlib.sha256(x).hexdigest()
def readflat(raw):
    check(sha(raw)=='1a55a17df1680fb7e805a2e146abc7381e17f6afd0014ba61c4c0ca3f2a92947')
    offset=0
    def take(*dims,kind='<f8'):
        nonlocal offset
        n=int(np.prod(dims));a=np.frombuffer(raw,kind,n,offset);offset+=a.nbytes
        check(np.isfinite(a).all())
        return a.astype('f8').reshape(dims)
    law=[take(161,385,4,kind='<f4')]+[take(4,kind='<f4')for _ in range(3)]+[float(take(kind='<f4'))]
    frozen={}
    for seed in [271,577,911]:
        first=[take(16),take(16),take(16,12),take(12,12),take(12),take(12),take(288),take(10),take(288,10)]
        edits=[[take(16,12),take(12,12)]for _ in range(2)]
        frozen[seed]=(first,edits,[take(96,10),take(96),take(96)])
    check(offset==len(raw))
    return law,frozen
def cell(cur,law,feedback,history):
    table,c,_,_,k=law
    m=.18;prior=0.;link=0.
    read=[]
    for drive in cur.transpose(1,0,2):
        signal=np.tanh(drive+link);base=np.log1p(k*signal)
        ix=80*(signal+1);iy=320*np.clip(m+prior-base,0,1.2)
        i=np.minimum(ix.astype(int),159);j=np.minimum(iy.astype(int),383)
        a=(ix-i)[...,None];b=(iy-j)[...,None]
        h=(1-a)*((1-b)*table[i,j]+b*table[i,j+1])+a*((1-b)*table[i+1,j]+b*table[i+1,j+1])
        read.append(np.concatenate((base[...,None],h[:,:,:3]),axis=2))
        if feedback:link=.15*np.tanh(h[:,:,:2]-c[:2]).sum(2)
        if history:m,prior=h[:,:,3],base
    return np.stack(read,axis=1)
def all_scores(x,p,law):
    q,edits,ridge=p
    xm,xs,A,B,km,ks,hm,bias,proj=q
    z=((x-xm)/xs).clip(-6,6)
    def forward(U,V,f1=True,f2=True,state=True):
        code=cell(z@U,law,f1,f1)[:,:,:,0]
        target=cell(((code-km)/ks)@V,law,f2,state).reshape(len(x),-1)
        return (target-hm)@proj+bias
    base=forward(A,B)
    W,center,scale=ridge
    extra=((z.reshape(len(x),-1)-center)/scale)@W
    a,b=edits[0]
    return dict(keep=base,joint=forward(a,b),bp=forward(*edits[1]),ridge=base+extra,
                bypass_source=forward(a,b,False),open_receiver=forward(a,b,True,False),
                open_both=forward(a,b,False,False),reset_receiver=forward(a,b,True,False,False),
                reset_both=forward(a,b,False,False,False),reset_parent=forward(A,B,False,False,False))
def run(root):
    x=Path(root+'.f32').read_bytes();m=json.loads(Path(root+'.json').read_bytes())
    check(sha(x)==m['x']=='924c1a82be310ee4bcb47ad61614b0e764b9b288ffa51da0fead43a8cec5e60c')
    x=np.frombuffer(x,dtype='<f4').reshape(-1,6,16).astype(float)
    law,p=readflat(Path(root+'.weights').read_bytes())
    pred={}
    for seed,item in p.items():
        logits=all_scores(x,item,law)
        check(all(np.isfinite(z).all()for z in logits.values()))
        pred[seed]={tag:z.argmax(axis=1).astype('u1')for tag,z in logits.items()}
    y=Path(root+'.u8').read_bytes();check(sha(y)==m['y']=='73a0cf2f7f24cb81ff0391d27de793e7e115e8e1b825dcf207d9357c25588ea2')
    y=np.frombuffer(y,dtype='u1')
    result={}
    for name,panel in m['panels'].items():
        i=panel['offset'];sel=slice(i,i+panel['n']);truth=y[sel]
        out={}
        for tag in pred[271]:
            ref='keep'if tag=='reset_parent'else 'joint'
            rows=[]
            for seed,pp in pred.items():
                v=pp[tag][sel];b=pp[ref][sel]
                rows.append([int((v==truth).sum()),int((v!=b).sum()),
                             int(((b==truth)&(v!=truth)).sum()),int(((v==truth)&(b!=truth)).sum())])
            out[tag]={'mean_accuracy':sum(row[0]for row in rows)/(3*len(truth)),
                      'reference':ref,'per_seed':rows}
        result[name]=out
    return dict(weights='1a55a17df1680fb7e805a2e146abc7381e17f6afd0014ba61c4c0ca3f2a92947',seeds=list(pred),panels=result)
if __name__=='__main__':
    result=run(sys.argv[1])
    with Path(sys.argv[2]).open('x')as f:
        json.dump(result,f,separators=(',',':'));f.write('\n')
    for k,r in result['panels'].items():print(k,[round(z['mean_accuracy'],5)for z in r.values()])
