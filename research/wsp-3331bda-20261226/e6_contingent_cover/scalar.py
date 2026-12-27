"""Necessary conditions for one and only one scalar change under the audited readout."""
from pool import F,BASE,CTX,np,check,Graph,U,W,D,RADIUS,Counter
from guard import dyadic,transfer
from sparse import layers
from prior import inputs

ERR=F(1,1<<17)
BASIS=((0,0,0,0),(1,0,0,0),(0,1,0,0),(0,0,1,0),(0,0,0,-1),(0,0,0,1))

def alternatives(p,t):
    states,actions,labels=check(p,t)
    actions.update({h:4+int(y) for h,y in labels.items()})
    out=[]
    for h,s in states.items():
        pred=BASE.predict(p,s)
        q=pred['q']
        y=actions[h]
        for j,allowed in enumerate(CTX.legal(p,s)):
            if allowed and q[j]>q[y]:
                delta=F(q[j])-F(q[y])
                c=tuple(a-b for a,b in zip(BASIS[y],BASIS[j],strict=True))
                out.append((delta,s,pred,c))
    return sorted(out,key=lambda item:-item[0])

def permits(p,t):
    # One edit with either sign. Each pair is checked against the same signed coordinate.
    w=layers(W)[1]
    rows=[dyadic(v) for v in w]
    coef=[tuple(map(F,v)) for v in w.T[:48]]
    left={(j,sign) for j in range(len(W)) for sign in (-1,1)}
    progress=[]
    changes=alternatives(p,t)
    for delta,state,pred,c in changes:
        x=list(map(F,np.r_[CTX.public_features(p,state),pred['mass'],pred['bank'],1.]))
        real=inputs(p,state,pred)
        h=list(map(F,real))
        transfer(rows,real,pred['q'])
        head=[]
        for a in c[:3]:
            head.append((F(a),F(a)))
        head.append((min(0,F(c[3],2)),max(0,F(c[3],2))))
        first=[]
        for row in coef:
            b=sum(a*v for a,v in zip(c[:3],row[:3],strict=True))
            d=b+c[3]*row[3]/2
            first.append((min(b,d),max(b,d)))
        def possible(j,sign):
            if j<D:
                r,k=divmod(j,len(x))
                lo,hi=first[r]
                val=sign*x[k]
                slack=ERR*max(abs(lo),abs(hi))
            else:
                r,k=divmod(j-D,len(h))
                lo,hi=head[r]
                val=sign*h[k]
                slack=0
            largest=hi if val>0 else lo
            return max(0,largest*val*RADIUS)+slack>=delta
        left={key for key in left if possible(*key)}
        progress.append(len(left))
        if not left:
            break
    return dict(active=len(changes),steps=len(progress),remaining=len(left),
                head=sum(int(j>=D) for j,sign in left),trace=progress)
