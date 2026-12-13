"""All causal subsets of past windows for a fixed pooled-credit family."""
from continuum import *
from support import table,optimal
from scipy.stats import t


def history(l, g, mask):
    """Bit zero points to the most recent previous window, never today's outcomes."""
    assert 1<=g<=6 and 0<=mask<2**(g-1)
    out=l.copy()
    blocks=l.reshape(-1,6,l.shape[-1])
    slots=[g-2-j for j in range(g-1) if mask & (1<<j)]
    out[g-1::6,4]=blocks[:,slots,3].sum(1)
    out[g-1::6,5:17]=blocks[:,slots,17:29].sum(1)
    if mask==2**(g-1)-1:
        assert np.array_equal(out,l)
    return out


def decide(a,w,rate):
    mem=w[6*a[:,0]+a[:,1]-1]
    D=mem[:,5:17]
    denom=mem[:,4:5].clip(min=1)
    return cast(a[:,7:19],np.exp(rate*(D-D.max(1,keepdims=True))/denom),a[:,5])


def enumerate_masks():
    l,a,_=load("hour193")
    records=[]
    for g in range(1,7):
        b=a[a[:,1]==g]
        ref=b[:,19]
        y=b[:,4]
        for mask in range(2**(g-1)):
            w=history(l,g,mask)
            sol,_,_=solution(b,w)
            eta=sol["rates_at_examples"][g]
            hit=decide(b,w,8)
            if mask==2**(g-1)-1:
                assert np.array_equal(hit,b[:,22])
            changes=hit!=ref
            won=int(((hit==y)&changes).sum())
            observed=2*won-int(changes.sum())
            assert observed==int((hit==y).sum()-(ref==y).sum())
            probe=decide(b,w,eta)
            evidence=int((probe==y).sum()-(ref==y).sum())
            assert evidence==sol["attainable"][g]
            series_gain=np.bincount(b[:,0],weights=(probe==y).astype(int)-(ref==y),minlength=222)
            k=np.sqrt(222)*t.ppf(1-.05/24,221)*series_gain.std(ddof=1)
            records.append(dict(window=g,mask=mask,lags=" ".join(str(j+1) for j in range(g-1) if mask&(1<<j)),
                         changed=int(changes.sum()),won=won,net=observed,best=evidence,upper=sol["ceiling"][g],
                         eta=eta,example_lower=(series_gain.sum()-k)/11988))
        print(g,sorted([r for r in records if r["window"]==g],key=lambda r:-r["upper"])[:1],flush=True)
    table("temporal.csv",records)


if __name__=="__main__":
    enumerate_masks()
