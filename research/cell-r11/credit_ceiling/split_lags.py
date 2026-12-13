"""Split by total past disagreement exposure, then use a common lag mask with two rates."""
from contextual import *


def optimize(tag):
    l,a,s=load(tag)
    counts=np.bincount(l[:,0])
    assert all(counts==6)
    m=len(s)
    options=[]
    best=[]
    for g in range(1,7):
        hist=l[g-1::6,4]
        b=a[a[:,1]==g]
        for mask in range(2**(g-1)):
            w=history(l,g,mask)
            v=np.stack([decide(b,w,r) for r in SPEEDS],axis=1)
            d=np.zeros((m,len(SPEEDS)),int)
            np.add.at(d,b[:,0],(v==b[:,4:5]).astype(int)-(b[:,19:20]==b[:,4:5]))
            den=l[g-1::6,2,None]
            X=d/den
            for q in THRESHOLDS:
                right=hist>=q
                y=((~right[:,None])*X).sum(0).argmax()
                z=(right[:,None]*X).sum(0).argmax()
                r=np.where(right,d[:,z],d[:,y])
                options.append(dict(panel=tag,window=g,mask=mask,q=q,left=SPEEDS[y],right=SPEEDS[z],
                                    mean=float((r/den[:,0]).mean()),net=int(r.sum())))
        winner=max((z for z in options if z["window"]==g),key=lambda z:z["mean"])
        best.append(winner)
    return best,options


def score(tag,options,name):
    l,a,s=load(tag)
    chosen=[]
    for g,r in enumerate(options,1):
        b=a[a[:,1]==g]
        w=history(l,g,r["mask"])
        high=l[b[:,0]*6+g-1,4]>=r["q"]
        v=np.where(high,decide(b,w,r["right"]),decide(b,w,r["left"]))
        net=np.zeros(len(s),int)
        np.add.at(net,b[:,0],(v==b[:,4]).astype(int)-(b[:,19]==b[:,4]))
        chosen.append(net)
    A=np.stack(chosen,axis=1)/54
    B=(l[:,30]-l[:,29]).reshape(-1,6)/54
    return evaluate(A[:,:,None],B,np.zeros_like(A),[(1,0,0)]*6,name)


if __name__=="__main__":
    best,_=optimize("hour193")
    early,_=optimize("hour97")
    Path("lag_selection.json").write_text(json.dumps(dict(hindsight=best,earlier=early),indent=2)+"\n")
    records=score("hour193",best,"hindsight")+score("hour193",early,"hour97")
    table("lag_test.csv",records)
    print(best)
    for row in records:
        if row["window"] not in (1,2,3):
            print(row["selector"],row["window"],row["base"],row["standin_hits"],round(100*row["lower"],4))
