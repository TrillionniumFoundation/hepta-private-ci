"""Learn shared, local spatial/frequency corrections on the fitting split only."""
from residual import (c,m,np,sys,Path,json,dataset,center,score_batch,rounding,scale,summary,
                      fit_bank,K,SEED)
from frontier import prices
from itertools import product

SPEC=(None,'mean',.35,False)
STYLES=("baseline","shared","local","motion","slow","accent")


def shifts(x,sizes):
    if sizes==(10,10):
        a=x.reshape(len(x),*sizes)
        b=np.pad(a,((0,0),(1,1),(1,1)),mode="edge")
        return [b[:,i:i+10,j:j+10].reshape(len(x),-1) for i,j in
                  ((0,1),(1,0),(1,2),(2,1),(0,0),(2,2),(0,2),(2,0))]
    a=np.pad(x,((0,0),(4,4)),mode="edge")
    return [a[:,i:i+40] for i in (3,5,2,6,0,8)]


def design(x,vis,style):
    if vis:
        avg=x[:,182:282]
        last=x[:,2:102]
        delta=x[:,322:422]
        sizes=(10,10)
    else:
        avg=x[:,142:182]
        last=x[:,102:142]
        delta=x[:,282:322]
        sizes=(40,)
    repeat=lambda t:np.broadcast_to(t.reshape(len(x),1),avg.shape)
    cols=[avg]
    if style!="shared":
        cols+=shifts(avg,sizes)
        cols+=[repeat(avg.mean(1)),repeat(avg.std(1))]
    if style=="motion":
        cols+=[last-avg,last-delta-avg,abs(delta)]
        cols+=shifts(last-avg,sizes)
        cols+=shifts(last-delta-avg,sizes)
    if style=="accent":
        cols+=[avg**2,(avg-repeat(avg.mean(1)))**2,repeat(np.sqrt((delta**2).mean(1)))]
    return np.stack(cols,axis=2)


def local_correct(train,x,head,style):
    if style=="baseline":
        return np.zeros((len(x),4,train[2][head].shape[-1]))
    vis=head in (2,3)
    d=100 if vis else 40
    tr=train[1]
    rows=len(tr)
    fitted=center(train,tr,SPEC)[head]
    err=(train[2][head]-fitted).reshape(rows,4,-1,d).mean(2)
    z=design(np.vstack([tr,x]),vis,style)
    z-=z[:rows].mean(0)
    # Coefficients are shared across all spatial or frequency bins and output times.
    z/=np.maximum(.035,z[:rows].std(axis=(0,1)))
    data=z[:rows].reshape(-1,z.shape[-1])
    reg=1.0 if style=="slow" else .1
    gram=data.T@data + reg*len(data)*np.eye(z.shape[-1])
    weight=np.linalg.solve(gram,data.T@err.transpose(0,2,1).reshape(-1,4))
    corr=(z[rows:]@weight).transpose(0,2,1)
    return np.tile(corr,(1,1,train[2][head].shape[2]//d))


def local_mean(train,x,spec):
    mu=center(train,x,SPEC)
    return [mu[0]]+[mu[j]+local_correct(train,x,j,spec[min(j-1,1)]) for j in (1,2,3)]


def residual_bank(train,spec):
    a,x,y,_=train
    err=[np.empty_like(q) for q in y]
    for f in range(4):
        mask=a%4==f
        tr=(a[~mask],x[~mask],[t[~mask] for t in y],0)
        guess=local_mean(tr,x[mask],spec)
        for j in range(4):
            err[j][mask]=y[j][mask]-guess[j]
    rng=np.random.default_rng(SEED)
    ids=[rng.choice(np.flatnonzero(a==s)) for s in rng.choice(np.unique(a),size=K,replace=False)]
    return [x[ids]-x[ids].mean(0) for x in err]


def select(train,dev):
    a,x,y,_=dev
    base=center(train,x,SPEC)
    bank={key:[local_correct(train,x,j,key) for j in (1,2,3)] for key in STYLES}
    result={}
    for speech,visual in product(STYLES,repeat=2):
        item=[base[0],base[1]+bank[speech][0],base[2]+bank[visual][1],base[3]+bank[visual][2]]
        rows=c.average(score_batch(rounding(item),y,scale(train)),a)
        h,r=summary(rows)
        stress=prices(rows[:,0],1.645/np.sqrt(len(rows)-1))@rows[:,0]
        result[speech+"_"+visual]=[h,r,float(stress),float(stress+r)]
    choice=min(result,key=lambda k:result[k][-1]).split("_")
    return dict(spec=choice,sweep=result)


if __name__=="__main__":
    bags=dataset(*map(Path,sys.argv[1:3]))
    print(json.dumps(select(*bags[:2]),allow_nan=False))

