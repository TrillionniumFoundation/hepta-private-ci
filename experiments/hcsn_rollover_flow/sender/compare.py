"""Scalar codecs evaluated on a shared, previously seen actor holdout."""
import argparse
from pathlib import Path
import numpy as np
from joint.frame import acoustic,data,PREFIX,shape,kernel,krr
from joint.study import reports,summarize,save
from joint.inference import comparisons
from .codec import MODES, RATES, roundtrip

HERE=Path(__file__).resolve().parent
PAIRS=tuple((f'hx{b}',f'{k}{b}') for b in RATES for k in ('innovation','pcm','poly','leak','none','no_call','no_risk'))


def readout(x,y):
    a,v=x[:,:,:10],x[:,:,10:]
    n=len(y)
    k=.5*(kernel(acoustic(a),n)+kernel(shape(a),n)+kernel(shape(v),n))
    return krr(k,y,.5)


def run(root,out):
    x,y,who=data(root)
    yy=y[PREFIX:]
    n=PREFIX
    scale=np.maximum(np.std(x[:n],axis=(0,1)),1.)
    pred={'raw':readout(x,y[:n])}
    details=[];scales=[]
    for b in RATES:
        for m in MODES:
            z,meta,span=roundtrip(x,m,b,n)
            pred[m+str(b)]=readout(z,y[:n])
            mse=(((z[n:,1:]-x[n:,1:])/scale)**2).mean((0,1))
            details.append(dict(**meta,audio_mse=mse[:10].mean(),video_mse=mse[10:].mean(),
                                correct=np.sum(np.argmax(pred[m+str(b)],1)==np.argmax(yy,1))))
            scales.append(dict(mode=m,bits=b,**{f'span{j:02}':v for j,v in enumerate(span)}))
            print(m,b,details[-1]['correct'],meta['check'],flush=True)
    save(out/'codec.csv',details)
    save(out/'widths.csv',scales)
    results,actors=reports('all',pred,yy,who[n:])
    save(out/'actors.csv',actors)
    save(out/'summary.csv',results)
    save(out/'paired.csv',comparisons('all',summarize(pred,yy,who[n:]),PAIRS))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--output',type=Path,default=HERE)
    args=p.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    run(args.root,args.output)
