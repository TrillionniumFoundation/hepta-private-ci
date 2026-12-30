"""Diagnostic upper envelope for a finite hand-coded duration penalty family.
Never used to choose a coefficient or make online decisions."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_span_budget import *


def intervals(a,b,target,step,max_k):
    """Rank of target in stably sorted a*step+b*k at each integer k.
    Return maximal constant-rank half-open pieces, with no filter cutoff."""
    if target is None:return [(0,max_k+1,len(a)+1)]
    ahead=0
    moves={}
    for j in range(len(a)):
        if j==target:continue
        # Difference<=0 is enough for lower-address competitors,
        # otherwise require an integer difference <= -1.
        diff=(int(a[j])-int(a[target]))*step+int(j>target)
        slope=int(b[j])-int(b[target])
        ahead+=int(diff<=0)
        if slope>0 and diff<=0:
            n=(-diff)//slope+1
            if n<=max_k:moves[n]=moves.get(n,0)-1
        if slope<0 and diff>0:
            n=(diff-slope-1)//(-slope)
            if n<=max_k:moves[n]=moves.get(n,0)+1
    out=[];begin=0
    for m,switch in sorted(moves.items()):
        if switch==0:continue
        out.append((begin,m,1+ahead));ahead+=switch;begin=m
    out.append((begin,max_k+1,1+ahead))
    return out


def test():
    rng=np.random.default_rng(152109)
    exact=0
    for _ in range(512):
        a=rng.integers(-10,11,size=8);b=rng.integers(-10,11,size=8)
        x=int(rng.integers(8))
        for l,r,p in intervals(a,b,x,5,12):
            for k in range(l,r):
                ids=list(np.argsort(a*5+b*k,kind='stable'))
                require(ids.index(x)+1==p,'rank');exact+=1
    return exact


def envelope(training,voice,cache):
    truth,_=topics(training,voice)
    with np.load(cache,allow_pickle=False) as z:data={k:z[k] for k in z.files}
    cols=coarse(data)['short']
    n=np.take_along_axis(data['lengths'],cols,axis=1).astype('f8')
    ids=np.take_along_axis(data['ids'],cols,axis=1)
    # Separate fixed-point diagnostic; operational scores round after combining.
    a=np.rint((fine(data,cols)['balanced']-(1./np.sqrt(n.astype('f4'))))*SCALE).astype('i8')
    b=np.rint(SCALE/np.sqrt(n)).astype('i8')
    step=1<<14;maximum=3*step
    curves=np.zeros((2,2,maximum+2),dtype='i4')
    original=flags(data,order(measure(data,160,False)['original']),truth)
    harmful=np.zeros_like(curves)
    for i,t in enumerate(truth):
        match=np.flatnonzero(ids[i]==t)
        idx=int(match[0]) if len(match)>0 else None
        g=int(i>=288)
        for l,r,p in intervals(a[i],b[i],idx,step,maximum):
            for j,cut in enumerate((1,16)):
                if p<=cut:
                    curves[j,g,l]+=1;curves[j,g,r]-=1
                elif original[i,j]:
                    harmful[j,g,l]+=1;harmful[j,g,r]-=1
    hits=curves[:,:,:-1].cumsum(axis=-1);lost=harmful[:,:,:-1].cumsum(axis=-1)
    reports={}
    for j,tag in enumerate(('top1','top16')):
        aggregate=hits[j].sum(0);loss=lost[j].sum(0)
        prior=hits[j,0];new=hits[j,1]
        require(np.max(aggregate)<=547,'ceiling')
        reports[tag]=dict(best_total=int(aggregate.max()),best_initial=int(prior.max()),
            best_added=int(new.max()),fewest_initial_losses=int(lost[j,0].min()),
            fewest_total_losses=int(loss.min()),
            best_total_preserving_initial_count=int(aggregate[prior>=int(original[:288,j].sum())].max(initial=0)),
            best_total_without_any_loss=int(aggregate[loss==0].max(initial=0)),
            coefficients_without_loss=int((loss==0).sum()))
    return dict(grid=maximum+1,step_denominator=step,aggregate_only=reports,
                exhaustive_small_controls=test(),scope='retrospective upper bounds on the specified grid')

if __name__=='__main__':
    print(json.dumps(envelope(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
