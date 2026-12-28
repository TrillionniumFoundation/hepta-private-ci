"""Reconstruct each selected state from the B mean and each forecast via integer line search."""
from fractions import Fraction as F
import sys
from lineage_source import check,digest,wire
from reg82_review import Q,P,fetch,independent

KEYS="history direct prior guarded selected_direct selected_prior reset fixed all_ab".split()


def fit(raw):
    return round(F(Q*(sum(raw)+1),len(raw)+2))


def predict(prior,t):
    a,b,d,_=t
    alpha=sum(prior)+1+a
    x=fit(prior)
    pred=independent(alpha,len(prior)+3-alpha,x)[b+d]
    return [pred,fit(prior+t[:3]),x]


def check_one(name,i,labels):
    batches=[[[labels[w] for w in case] for case in stage] for stage in fetch("reg80_calendar")[name]["stages"]]
    result=fetch("reg83_score")[name]["details"][str(i)]
    saved=[]
    trace=[]
    fresh=[0]*len(KEYS)
    keep=[0]*3
    for j in range(4):
        history=[t for batch in batches[:j] for t in batch]
        a=[t[0] for t in history]
        if j:
            previous=[z for t in batches[j-1] for z in t[1:3]]
            mid=F(sum(previous)*Q,len(previous))
            d=(((fit(saved)-mid)**2-(fit(a)-mid)**2)*len(previous))
            check(result["stage"][j-1]==[[len(saved),sum(saved)],[len(a),sum(a)],fit(saved),fit(a),int(d>0),d])
            if d>0:
                saved=a
        def loss(batch,add):
            values=[0]*len(KEYS)
            for t in batch:
                preds=predict(a,t)+predict(saved,t)+[predict([],t)[0]]
                alpha=sum(a)+t[0]+1
                preds.append(independent(alpha,len(a)+3-alpha,P)[sum(t[1:3])])
                preds.append(fit([e for group in history+[t] for e in group[:3]]))
                for l,q in enumerate(preds):
                    values[l]+=(q-Q*t[-1])**2
                if add:
                    trace.append([len(a),sum(a),len(saved),sum(saved),*t,*preds])
                    keep[0]+=preds[0]==preds[2]
                    keep[1]+=preds[3]==preds[5]
                    keep[2]+=preds[7]==P
            return values
        if j==0:
            old=loss(batches[0],False)
        else:
            fresh=[x+y for x,y in zip(fresh,loss(batches[j],True),strict=True)]
        if j==3:
            last=loss(batches[0],False)
    check(digest(trace)==result["trace"])
    check(result["kept"]==dict(history=keep[0],guarded=keep[1],fixed=keep[2],tasks=len(trace)))
    return ([F(v,len(trace)*Q**2) for v in fresh],
            [F(e-o,len(batches[0])*Q**2) for e,o in zip(last,old,strict=True)])


def review():
    score=fetch("reg83_score")
    for name,rows in fetch("reg81_subset")["records"].items():
        checked=[]
        for i,r in enumerate(rows):
            if r["status"]=="complete":
                pairs=dict(zip(fetch("reg80_frame")[name]["ids"],map(int,r["bits"]),strict=True))
                checked.append(check_one(name,i,pairs))
        for field,idx,focus in [("new",0,0),("guarded",0,3),("drift",1,0)]:
            tab=score[name][field]
            n=len(checked)
            for j,key in enumerate(KEYS):
                check(sum(r[idx][j] for r in checked)/n==F(tab["mean"][key]))
                if j==focus:
                    continue
                drops=[sum(r[idx][j]-r[idx][focus] for k,r in enumerate(checked) if k!=i)/(n-1)
                       for i in range(n)]
                check([min(drops),max(drops)]==list(map(F,tab["delete"][key])))
    check(fetch("reg83_gpu")["report"]==fetch("reg83_cpu"))
    return dict(replay=digest(score),grid=digest(fetch("reg83_cpu")))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(review()))
