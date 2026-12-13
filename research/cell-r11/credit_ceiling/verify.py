"""Check credit trajectory tables and the one-bit feasibility witness."""
from split_lags import *
import support

UNIT=10**100
POWER=136


def up(x,y):
    return (x+y-1)//y


@lru_cache(maxsize=None)
def exponential(z):
    """Bound exp(-z) with rational operations only."""
    assert z>=0
    d=z.denominator<<POWER
    a=z.numerator
    assert d>a
    lo=(d-a)*UNIT//d
    hi=up(d*UNIT,d+a)
    for _ in range(POWER):
        lo=lo*lo//UNIT
        hi=up(hi*hi,UNIT)
    assert 0<=lo<=hi<=UNIT
    return lo,hi


def prove_direction(event,log,eta):
    coeff,m=polynomial(event,log)
    low=high=0
    for k,c in enumerate(coeff):
        if not c: continue
        a,b=exponential(Fraction(eta)*k/m)
        low+=min(c*a,c*b)
        high+=max(c*a,c*b)
    assert low>0 or high<0
    return 1 if low>0 else -1


def rows(file):
    return list(csv.DictReader(Path(file).open()))


def test_lags(logs,points):
    selection=json.loads(Path("lag_selection.json").read_text())
    for key,reference in [("hindsight",[0,21,39,25,27,25]),("earlier",None)]:
        result=[]
        for g,r in enumerate(selection[key],1):
            b=points[points[:,1]==g]
            w=history(logs,g,r["mask"])
            high=logs[b[:,0]*6+g-1,4]>=r["q"]
            arr=[prove_direction(e,w,r["right"]if h else r["left"])for e,h in zip(b,high)]
            selected=np.where(high,decide(b,w,r["right"]),decide(b,w,r["left"]))
            assert np.array_equal(arr,selected)
            result.append(int((selected==b[:,4]).sum()-(b[:,19]==b[:,4]).sum()))
        if reference:
            assert result==reference
        else:
            assert sum(result)==30 and result[3:]==[3,2,-5]
        print(key,result)
    # Check the original pooled answer for all disagreements, using the exact real inequality.
    assert all(prove_direction(e,logs,8)==e[22] for e in points)


def verify_sweep(logs,points,full):
    stored=json.loads(Path("dyadic.json").read_text())
    result,lower,higher=solution(points,logs)
    for k in [k for k in stored if k!="rates_at_examples"]:
        assert stored[k]==result[k]
    assert result["threshold"]==[96,12,22,23]
    assert result["attainable"]==result["ceiling"]==[85,0,20,33,16,21,17]
    mask_rows=rows("temporal.csv")
    assert len(mask_rows)==63
    for g in range(1,7):
        b=points[points[:,1]==g]
        subset=[r for r in mask_rows if int(r["window"])==g]
        assert list(map(lambda r:int(r["mask"]),subset))==list(range(2**(g-1)))
        assert max(int(r["upper"])for r in subset)==max(int(r["best"])for r in subset)==[0,20,33,22,21,23][g-1]
        for r in subset:
            if not full and g!=5:
                continue
            w=history(logs,g,int(r["mask"]))
            x,_,_=solution(b,w)
            assert [x["attainable"][g],x["ceiling"][g]]==[int(r["best"]),int(r["upper"])]
    print("Temporal masks checked",63 if full else 16)


def integrity():
    for tag in PANELS:
        old=load(tag)
        now=materialize(tag)
        assert all(np.array_equal(x,y)for x,y in zip(old,now,strict=True))
    assert check_order()==[356,464,571,679,786,894]
    logs,points,_=load("hour193")
    # Current or later labels cannot modify the current decision.
    seq=json.loads(gzip.decompress((ROOT/"hour193.json.gz").read_bytes()))
    count=0
    for _,_,windows in seq[::13]:
        for w in windows:
            n,h,u,gap=w
            b=bytes.fromhex(h)
            before=votes(w)
            pos=(count*19+17)%(len(b)-n)
            raw=list(b)
            for i in range(n+pos,len(raw)):
                raw[i]^=128
                if i>n+pos: raw[i]^=64
            later=votes((n,bytes(raw).hex(),u,gap))
            assert all(np.array_equal(x[:pos+1],y[:pos+1])for x,y in zip(before[1:],later[1:],strict=True))
            count+=1
    print("Reconstructed 2,454 windows. Future perturbations",count)
    return logs,points


if __name__=="__main__":
    import sys
    assert __debug__
    logs,points=integrity()
    test_lags(logs,points)
    assert support.verify()==100000
    for x,y in zip(support.stats(logs,points),rows("support.csv"),strict=True):
        for k,v in x.items():
            if v is None:
                assert y[k]==""
            elif isinstance(v,str):
                assert y[k]==v
            else:
                assert abs(float(y[k])-v)<1.e-12
    verify_sweep(logs,points,"--full" in sys.argv)
    print("PASS")
