"""All-sign calculation for a fixed matching-block projection, separate from sequential replay."""
from pathlib import Path
import json,sys
import numpy as np
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D.parent/'joint_distribution'),str(D)]
from run import K,pairs,logistic,step,project
from codec import require

def frozen(obj,which):
    m,bits,q,inv,c=obj
    L,d,_=bits.shape
    n=d//128
    prod=K.Portable()
    a,beta,gamma,scale,tb,gb=c
    lift=q[:,:32].astype('<f4')
    reader=q[:,32:].T.astype('<f4')*4096
    ids=d*which+np.arange(d)
    x=pairs(ids,d)
    sources=x[:d:128]
    u=sources@lift.T
    v=x[d:d+128]@lift.T
    base=v@reader.T
    drive=prod(sources.astype('f8')*a,q[:,:32].T).astype('<f4')
    time=prod(sources.astype('f8')*(.25*a),q[:,:32].T).astype('<f4')
    gate=prod(K.gate(which,d,beta,gamma),q[:,:32].T).astype('<f4')
    def norm(z):return z/np.sqrt((z*z).mean(1,keepdims=True)+1e-6)
    u=norm(u);v=norm(v)
    A=B=np.full((n,n),.5,dtype='<f4')
    B,A=step(u@drive.T,.05+.95*logistic(u@time.T+np.float32(tb)),B,A)
    B,A=step((v@drive.T)[None],(.05+.95*logistic(v@time.T+np.float32(tb)))[None],B[:,None],A[:,None])
    mask=logistic(v@gate.T+np.float32(gb))
    return ((6*(B-.375)).astype('f8').reshape(n,128,n),mask.astype('f8'),reader.astype('f8'),
            q[:,32:],base.astype('f8'),inv,float(scale)/np.sqrt(L))

def assess(data):
    A,G,R,H,base,V,c=data
    U=A@V
    F=R@H
    require(all(np.isfinite(t).all() for t in data[:-1]) and 0<c<1,'nonfinite or scale')
    def outer(a,b,c):return a[:,:,None]*b[None,:,None]*c[None,None,:]
    diag=outer(U.diagonal(axis1=0,axis2=2).T,G.diagonal(),F.diagonal())*c
    total=outer(abs(U).sum(2),abs(G).sum(1),abs(F).sum(1))*c
    absolute=outer(abs(A)@abs(V).sum(1),abs(G).sum(1),abs(R)@abs(H).sum(1))*c
    ideal=2*diag-total-abs(base)[None,:,:]
    # One F32 rounding in W and intentionally loose padding for binary64 work before final sign.
    error=(2.**-24+2.**-30)*(1+absolute+abs(base)[None,:,:])
    conservative=ideal-error
    i,j,k=map(int,np.unravel_index(conservative.argmin(),conservative.shape))
    # Against this coordinate, build a worst sign field using the computed factorization.
    target=-1 if base[j,k]>=0 else 1
    coeff=U[i,j,:,None,None]*G[j,None,:,None]*F[k,None,None,:]*c
    signs=np.where(coeff>=0,-target,target)
    signs[i,j,k]=target
    field=(signs>0).astype('u1').reshape(-1,28)
    signed=target*(base[j,k]+(coeff*signs).sum())
    require(abs(signed-ideal[i,j,k])<1.e-10 and diag.min()>0,'witness')
    return dict(row=[i,j,k],diagonal=float(diag.min()),leakage=float((total-diag).max()),
                base=float(abs(base).max()),ideal=float(ideal.min()),lower=float(conservative.min()),
                error=float(error.max()),absolute=float(absolute.max()),sign=int(target),
                witness=K.sha(field),candidate=float(signed)),field

def certificate(key):
    obj=K.load(key)
    b=obj[1]
    records=[]
    for i in range(len(b)):
        r,_=assess(frozen(obj,i))
        records.append(r)
    idx=min(range(len(b)),key=lambda i:records[i]['lower'])
    worst,field=assess(frozen(obj,idx))
    require(records[idx]==worst,'changed controls')
    b[idx]=field
    matrix,read=project(obj,None,idx)
    src,j,k=worst['row']
    signed=float(worst['sign']*read[128*src+j,k])
    require(np.array_equal(read>0,field) and abs(signed-worst['candidate'])<=worst['error'],'physical witness')
    return dict(depth=len(b),width=b.shape[1],bits_per_bank=field.size,weakest=idx,
                real_projection=worst['ideal'],before_final_cast=worst['lower'],
                physical_matrix=K.sha(matrix),physical_target=signed,physical_minimum=float(abs(read).min()),
                worst=worst,maximum_error=max(r['error'] for r in records),minimum_ideal=min(r['ideal'] for r in records),
                inputs_digest=K.sha(np.array([[r[x] for x in ('ideal','lower','absolute','base')] for r in records],'<f8')))
if __name__=='__main__':
    print(json.dumps({k:certificate(k) for k in ['05','10']},sort_keys=True,indent=1))
