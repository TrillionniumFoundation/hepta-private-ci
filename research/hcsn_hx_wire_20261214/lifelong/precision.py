"""Quantized storage of the lifted adapter. Decode into FP64 before arithmetic."""
from lift import (np,ROOT,exp,params,threadpool_limits,measured,snap,forward,cost,
                  maxabs,raw_train,MODELS,argparse,json,digest,HERE,Path,H,subset,
                  SEEDS,ridge,center,project,expand,assess)


def pack(a,terms):
    residual=a.copy()
    planes=[]
    for _ in range(terms):
        if maxabs(residual)==0.:
            break
        scale=int(np.ceil(np.log2(maxabs(residual))))-14
        word=np.ldexp(residual,-scale).astype(np.float16)
        if not np.all(np.isfinite(word)):
            raise ValueError('FP16 plane overflow')
        planes.append((np.int16(scale),word))
        residual-=np.ldexp(word.astype(float),scale)
    return planes


def unpack(planes):
    return sum(np.ldexp(word.astype(float),int(scale)) for scale,word in planes)


def size(planes):
    return sum(k.nbytes+w.nbytes for k,w in planes)


def evaluate(audio):
    (src,_,_),_,_=exp.load_data('audio',audio)
    train,_,(x,y,_)=exp.load_data('digits')
    obs=expand(x)
    alpha=1.e-4
    data={}
    for model in MODELS:
        p=params('audio',model)
        trial,_,_,_=center(p,src.mean(0)@p['win'])
        anchor,inv,_=project(p,trial)
        out={}
        for terms,slope in ((1,1),(2,1),(3,1),(3,2)):
            base=pack(anchor,terms)
            restored=unpack(base)
            attrs=dict(anchor_bytes=size(base),anchor_err=maxabs(restored-anchor))
            for n in (6,30):
                rows=[]
                for seed in SEEDS:
                    u,t=subset(train,n,seed)
                    w,bias=ridge(u,t)
                    ref=x.reshape(len(x),-1)@w+bias
                    a=np.vstack((w,bias))@H@inv.T
                    enc=pack(a,slope)
                    decoded=unpack(enc)
                    matrix=np.vstack((alpha*decoded[:-1],restored+alpha*decoded[-1]))
                    result=assess(dict(p,win=matrix),obs,y,ref,alpha)
                    rows.append(dict(result,weight_bytes=size(enc),delta_err=maxabs(a-decoded)))
                attrs[str(n)]=rows
            out[f'{terms}_{slope}']=attrs
        data[model]=out
    return data


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--audio',type=Path,default=ROOT.parent/'audio')
    args=parser.parse_args()
    with threadpool_limits(1):
        r=evaluate(args.audio)
        r.update(code=digest(Path(__file__)),common=digest(HERE/'lift.py'))
        print(json.dumps(r,allow_nan=False,indent=1))
