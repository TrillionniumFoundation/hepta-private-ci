"""Verify the transfer boundaries by direct pairwise integer contractions, no LP."""
from panels import LOCAL,panels,design,targets,np,D,dump
from fractions import Fraction as F
from collections import defaultdict
import itertools,json,csv

def lift(a):
    # Exact signed mantissas at a common binary exponent, independent of
    # as_integer_ratio used by the boundary solver.
    m,e=np.frexp(a.astype('f8'))
    bits=(m*2**53).astype('i8')
    shift=max(0,53-int(e.min()))
    return bits.astype(object)*(2**(e.astype(object)+shift-53)),(1<<shift)

def recompute(P,get,target,W):
    wi,scale=lift(W);byhour=defaultdict(list);pairs=0
    for tag,b in P.items():
        full=targets(b)[target];valid=np.isfinite(full).all(1)
        px,sx=lift(get(b));py,sy=lift(np.nan_to_num(full))
        for t,h in enumerate(b.hour):
            ix=np.flatnonzero(valid&(b.ix>=4*t)&(b.ix<4*t+4))
            if len(ix)<2:continue
            edges=list(itertools.combinations(ix,2));i,j=map(list,zip(*edges))
            pairs+=len(i);z=(px[i]-px[j])@wi
            numer1=(z*(py[i]-py[j])).sum((1,2));numer2=(z*z).sum((1,2))
            normal=2*len(i)
            g=[F(int(x),scale*sx*sy*normal)for x in numer1]
            h2=[F(int(x),(scale*sx)**2*normal)for x in numer2]
            byhour[h].append(np.array([g,h2],dtype=object))
    byday=defaultdict(list)
    for hour,v in byhour.items():byday[hour//24].append(sum(v)/len(v))
    d=np.array([sum(v)/len(v)for _,v in sorted(byday.items())])
    return d[:,0],d[:,1],pairs

def verify():
    T,P=panels();get,masks,_=design(T)
    w=np.load(LOCAL/'timing_weights.npz',allow_pickle=False)
    z=np.load(LOCAL/'diagnostic_only.npz',allow_pickle=False)
    case=json.loads((D/'cone_bounds.json').read_bytes())
    assert case['heads']==list(masks)
    timing={(r['target'],r['against']):r for r in csv.DictReader((D/'timing.csv').open())}
    total={};peak=0.;compact={}
    for k,v in case['cases'].items():
        r=v['first_impossible_deletions']
        heads=[w[k+'__'+name]for name in masks]
        if r>0:heads.append(z[k])
        M,N,count=recompute(P,get,k,np.stack(heads))
        G,H=M[:,:7],N[:,:7]
        assert G.shape==(16,7)
        gains=(2*G-H).mean(0)
        for j,name in enumerate(masks):
            ref='zero' if name=='full' else name
            expected=gains[0]-(gains[j] if j else 0)
            peak=max(peak,abs(float(expected)-float(timing[k,ref]['gain'])))
        c=np.array(list(map(F,v['retained_date_masses'])),object)
        assert len(c)==16 and min(c)>=0 and max(c)<=1 and sum(c)==16-r
        upper=(c@G)/sum(c)
        assert max(upper)<0 and list(map(str,upper))==v['upper_slopes_by_head']
        stats=dict(pair_count=count,dual_pass=True,first_excluded=r)
        if r>0:
            wgt=np.array(list(map(F,v['mass_by_head'])),object)
            assert sum(wgt)==1 and min(wgt)>=0
            t=F(v['step']);assert t>0
            gmin=2*t*(G@wgt)-t*t*(H@wgt)
            im=2*M[:,-1]-N[:,-1]
            # Verify every deletion by direct enumeration, including none.
            keep=[q for j in range(17-r,17)for q in itertools.combinations(range(16),j)]
            for x,name in ((gmin,'guaranteed_gain'),(im,'measured_rational_gain_f32_weights')):
                value=min(sum(x[list(q)])/len(q) for q in keep)
                assert value==F(v[name]) and value>0
            stats.update(checked_deletions=len(keep),ideal_and_f32=True)
        # Retain date-level bounds to twelve decimal places only. No model or raw observations.
        enc=lambda x:int(x*10**12//1)
        compact[k]=dict(g_lower=[[enc(z)for z in row]for row in G],
                        h_lower=[[enc(z)for z in row]for row in H],
                        image_gain_lower=[enc(z)for z in 2*M[:,-1]-N[:,-1]] if r else [])
        total[k]=stats
    assert peak<1.e-12
    dump('aggregates.json',dict(scale=10**12,cases=compact))
    dump('verification.json',dict(cases=total,float_pair_gain_max_gap=peak,branches=63,method='integer pairwise expansion and all subsets, no optimizer'))
    print('exact boundaries:',len(total),'max floating gap',peak)
if __name__=='__main__':verify()
