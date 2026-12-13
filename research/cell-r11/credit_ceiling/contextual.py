"""Retrospective one-bit diagnostic. Credit policies vary only by already observed disagreement count."""
from temporal import *

SPEEDS=(0.,.5,1.,2.,3.,4.,5.,6.,8.,10.,12.,16.,24.,32.,64.,128.,256.)
THRESHOLDS=(1,2,3,4,5,6,8,10,12,16,20,24,28,32,40,48,56,64,80)
NWIN=6


def states(tag):
    l,a,series=load(tag)
    rates=np.stack([decide(a,l,v) for v in SPEEDS],axis=1)
    assert np.array_equal(rates[:,0],a[:,19]) and np.array_equal(rates[:,8],a[:,22])
    # Unit = one named series, six windows. Each row scores accuracy, not raw hits.
    by=np.zeros((len(l),len(SPEEDS)))
    np.add.at(by, a[:,0]*6+a[:,1]-1, (rates==a[:,4:5]).astype(int)-(a[:,19:20]==a[:,4:5]))
    den=l[:,2:3]
    assert np.array_equal(by[:,8],l[:,32]-l[:,29])
    alt=(l[:,30]-l[:,29])[:,None]
    return (by/den).reshape(-1,6,len(SPEEDS)),(alt/den).reshape(-1,6),l[:,4].reshape(-1,6)


def grid_score(A,B,M):
    best=0
    detail=[]
    opt=[]
    for j in range(NWIN):
        combos=[]
        for q in THRESHOLDS:
            bit=M[:,j]>=q
            lo=(A[:,j]*~bit[:,None]).mean(0)
            hi=(A[:,j]*bit[:,None]).mean(0)
            hit=lo.max()+hi.max()
            combos.append((hit,q,int(lo.argmax()),int(hi.argmax())))
        v,q,left,right=max(combos,key=lambda t:t[0])
        pre=np.where(M[:,j]>=q,A[:,j,right],A[:,j,left])
        assert abs(v-pre.mean())<1e-14
        opt.append((q,left,right))
        detail.append(dict(window=j+1,threshold=q,low=SPEEDS[left],high=SPEEDS[right],
               delta_reset=float(v),delta_meta=float(v-B[:,j].mean()),
               activated=int((M[:,j]>=q).sum())))
    return opt,detail


def evaluate(A,B,M,options,tag):
    diff=np.column_stack([np.where(M[:,j]>=q,A[:,j,right],A[:,j,left])
                         for j,(q,left,right) in enumerate(options)])
    records=[]
    for g in (0,1,2,3,4,5,6):
        z=diff[:,g-1] if g else diff.mean(1)
        y=B[:,g-1] if g else B.mean(1)
        for name,d in [("reset",z),("meta",z-y)]:
            tcrit=t.ppf(1-.05/24,len(d)-1)
            lower=d.mean()-tcrit*d.std(ddof=1)/np.sqrt(len(d))
            records.append(dict(selector=tag,window=g,base=name,score=float(d.mean()),lower=float(lower),
                                standin_hits=int(round(d.sum()*(54 if g else 324)))))
    return records


def check_order():
    data=json.loads(gzip.decompress((ROOT/"hour193.json.gz").read_bytes()))
    starts=[]
    for _,_,ep in data:
        timeline=bytes.fromhex(ep[0][2])
        anchors=[]
        for n,h,train,gap in ep:
            assert gap==0 and timeline[-480:]==bytes.fromhex(train)
            bits=bytes.fromhex(h)
            assert all(((v>>6)&1)==(bits[t-1]>>7 if t else timeline[-1]) for t,v in enumerate(bits))
            anchors.append(len(timeline)+n)
            timeline+=bytes(r>>7 for r in bits)
        assert len(timeline)==948
        starts.append(anchors)
    assert len(set(map(tuple,starts)))==1
    return starts[0]


def run():
    # Development rule estimated on H49 through H192, evaluated once on the archived later block.
    earlier=[states(tag)for tag in ("hour49","hour97")]
    old=tuple(np.concatenate(x,axis=0)for x in zip(*earlier))
    full=states("hour193")
    fit,dev=grid_score(*old)
    hindsight,test=grid_score(*full)
    records=evaluate(*full,fit,"earlier")+evaluate(*full,hindsight,"hindsight")
    table("context.csv",records)
    report=dict(anchors=check_order(),thresholds=THRESHOLDS,speeds=SPEEDS,development=dev,hindsight=test)
    Path("context.json").write_text(json.dumps(report,indent=2)+"\n")
    print(report["anchors"])
    for row in records:
        if row["window"] not in (1,2,3):
            print(row["selector"],row["window"],row["base"],row["standin_hits"],round(100*row["lower"],4))


if __name__=="__main__":
    run()
