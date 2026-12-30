"""Equal-candidate and equal-alignment controls. All new rankings use only
measurements of the query clip and the isolated candidate recording."""
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_span_rank import *


def cap_first(candidates,new_order,r=32):
    n,width=candidates.shape
    out=np.empty((n,160),dtype='i4')
    for i,row in enumerate(new_order):
        old=set(candidates[i,:r])
        keep=old.copy()
        for k in row:
            if len(keep)==160:break
            keep.add(int(k))
        out[i]=[k for k in row if k in keep]
        require(len(keep)==160 and old<=keep,'prefix')
    return out


def coarse(data):
    m=data['ids'].shape[1]
    raw=np.tile(np.arange(160),(len(data['ids']),1))
    n=data['lengths'];d=data['coarse'];left=data['ca']
    right=np.minimum(data['cb'],data['question_length'][:,None])
    duration=variable_span(left,right,n)
    new=order(d+.56/np.sqrt(n)+.2*duration)
    short=order(d+.2*duration)
    return dict(original=raw,duration=new[:,:160],
            short=short[:,:160],retain32=cap_first(raw,new,32),
            short_retain32=cap_first(raw,short,32),short_retain80=cap_first(raw,short,80),
            short_retain128=cap_first(raw,short,128))


def fine(data,cols):
    n=np.take_along_axis(data['lengths'],cols,axis=1)
    f=lambda k:np.take_along_axis(data[k],cols,axis=1)
    a=f('rawa');b=f('rawb');d=f('raw')
    rho=variable_span(a,b,n)
    e=iou_defect(a,b,f('ca'),f('cb'))
    correction=.2*rho+.08*e
    revised=d+.56/np.sqrt(n)+correction
    old=d+2./np.sqrt(n)
    return dict(nearest=old,repaired=revised,balanced=d+1./np.sqrt(n)+correction,
          original_with_span=old+correction,guard_half=d+1.5/np.sqrt(n)+correction,
          balanced_duration=d+1./np.sqrt(n)+.2*rho)


def choose(data,cols,first='original_with_span'):
    z=fine(data,cols)
    q=lambda name:order(np.rint(z[name]*SCALE).astype('i8'))
    champion=q(first)[:,0]
    others=q('repaired')
    selected=np.column_stack((champion,others[others!=champion[:,None]].reshape(len(cols),-1)[:,:15]))
    return np.take_along_axis(cols,selected,axis=1)


def report(data,truth):
    base=order(measure(data,160,False)['original'])
    old=flags(data,base,truth)
    groups=segments(truth,data['gallery_lengths'])
    out={}
    q=data['question_length'].astype('i8');g=data['gallery_lengths'].astype('i8')
    initial=int(((q+3)//4).sum()*((g+3)//4).sum())
    ref=int((q[:,None]*data['lengths'][:,:160].astype('i8')).sum())
    for tag,cols in coarse(data).items():
        lengths=np.take_along_axis(data['lengths'],cols,axis=1)
        charge=int((q[:,None]*lengths.astype('i8')).sum())
        cap=(np.take_along_axis(data['ids'],cols,axis=1)==truth[:,None]).any(axis=1)
        original=(data['ids'][:,:160]==truth[:,None]).any(axis=1)
        rows={}
        for name in fine(data,cols):
            picked=choose(data,cols,name)
            outcome=flags(data,picked,truth)
            rows[name]={k:summarize(truth,old,outcome,m,cap) for k,m in groups.items()}
        out[tag]=dict(arms=rows,refined_cells=charge,coarse_gain=int((cap&~original).sum()),
                      coarse_loss=int((~cap&original).sum()))
    return dict(trials=out,coarse_cells=initial,original_refined_cells=ref,
                original_total=ref+initial,score_only_160=True)


if __name__=='__main__':
    training,voice,cache=map(Path,sys.argv[1:])
    truth,_=topics(training,voice)
    with np.load(cache,allow_pickle=False) as z:data={k:z[k] for k in z.files}
    print(json.dumps(report(data,truth),indent=1,sort_keys=True))
