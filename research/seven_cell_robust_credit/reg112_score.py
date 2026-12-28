"""Score only the already sealed decisions. No refitting after the C reveal."""
from itertools import permutations
from reg112_base import ALL,OTHER,BASE,Q,FRAME,read,check,wire,digest,assign,assess
from reg112_review import review,allocation,score
import sys

RESET=("resetM","resetU","resetBoth")


def item(pred,counts):
    x,given=pred
    check(len(x)==len(given)==len(counts) and given==assign(x)==allocation(x))
    v=assess(x,counts)
    check(score(x,counts)==v)
    contributions=[]
    for ps,ns,j in zip(x,counts,given,strict=True):
        err=sum(4*p*p-2*Q*p*n+Q*Q*n for p,n in zip(ps,ns,strict=True))
        contributions.append((err,ns[j]))
    check(list(map(sum,zip(*contributions)))==v)
    return contributions


def summary(rows):
    loss,success=map(sum,zip(*rows))
    return dict(tasks=len(rows),loss_q48=loss,brier=loss/(16*len(rows)*Q**2),success=success)


def ceiling(counts):
    lo=hi=0
    for i in range(0,len(counts),4):
        group=counts[i:i+4]
        scores=[sum(x[j] for x,j in zip(group,p,strict=True)) for p in permutations(range(len(group)))]
        lo+=min(scores)
        hi+=max(scores)
    return [lo,hi]


def load():
    revealed=read("reveal")
    check(revealed["frame"]==FRAME and revealed["part"]=="reveal")
    counts=revealed["counts"]
    check(len(counts)==90 and all(len(x)==4 and all(type(n) is int and 0<=n<=4 for n in x) for x in counts))
    check(digest(read("frame"))==FRAME)
    freeze=read("review")
    check(freeze==review())
    return counts,freeze


def process(counts,seal):
    clock=read("clock")
    second=read("repeat")
    frame=read("frame")
    sw=counts[24:]
    group=[v[0] for v in frame["rows"][150:]]
    methods={}
    rows={}
    predictions={}
    for k in ALL:
        doc=read(k)
        check(digest(doc)==seal["algorithms"][k]["outputs"])
        h=[]
        history=[]
        for g,q in enumerate(doc["trace"]):
            c,transfer,repeat=q["panels"]
            h.extend(item(c,counts[4*g:4*g+4]))
            w=item(transfer,sw)
            history.append(summary(w))
            if g<5:
                check(repeat==[[],[]])
        rows[k]=w
        predictions[k]=transfer
        cpu=clock[k]["cpu_us"]
        methods[k]=dict(transfer=history[-1],trajectory=history,hcast=summary(h),first=summary(h[:4]),
                        retained=summary(item(repeat,counts[:4])),cpu_us=cpu,
                        peak_kib=clock[k]["rss_kib"],repeat_us=second[k]["cpu_us"],
                        priced=history[-1]["brier"]+cpu/10**10,decision=seal["algorithms"][k]["decisions"])
    def difference(other,exclude=None):
        return [sum((b[j]-a[j])*(1-2*j)
                    for a,b,id in zip(rows["carry"],rows[other],group,strict=True) if id!=exclude)
                for j in (0,1)]
    den=66*16*Q**2
    contrasts={}
    for name in ALL:
        cand=methods["carry"]
        alt=methods[name]
        loss,success=difference(name)
        dc=alt["cpu_us"]-cand["cpu_us"]
        dd=alt["repeat_us"]-cand["repeat_us"]
        pred,act=predictions[name]
        p,a=predictions["carry"]
        contrasts[name]=dict(gain_q48=loss,success=success,brier_gain=loss/den,
                             switched=sum(i!=j for i,j in zip(a,act,strict=True)),
                             changed=sum(x!=y for r,s in zip(pred,p,strict=True) for x,y in zip(r,s,strict=True)),
                             priced_gain=loss/den+dc/10**10,priced_win=loss*10**10+dc*den>0,
                             repeat_priced_win=loss*10**10+dd*den>0,
                             omit=[[k,*difference(name,k)] for k in sorted(set(group))])
    main=methods["carry"]
    compare=RESET+OTHER+BASE
    gains=main["transfer"]
    h=main["hcast"]
    gates=dict(brier=all(contrasts[k]["gain_q48"]>0 for k in compare),
               priced=all(contrasts[k]["priced_win"] for k in compare),
               strict_action=all(contrasts[k]["success"]>0 for k in RESET+OTHER),
               weak_action=all(contrasts[k]["success"]>=0 for k in BASE),
               retention=main["first"]["success"]<=main["retained"]["success"] and
                         main["first"]["loss_q48"]>=main["retained"]["loss_q48"],
               choices=0 in main["decision"] and any(main["decision"]),
               families=all(d>0 for _,d,_ in contrasts["resetM"]["omit"]),
               within_source=all(h["loss_q48"]<=methods[k]["hcast"]["loss_q48"] and
                                 h["success"]>=methods[k]["hcast"]["success"] for k in RESET))
    transfer_ceiling=ceiling(sw)
    best_control=max(methods[k]["transfer"]["success"] for k in RESET+OTHER)
    def panel(y):
        return dict(labels=16*len(y),successes=sum(map(sum,y)),action_bounds=ceiling(y),
                    failures_by_agent=[sum(4-r[j] for r in y) for j in range(4)])
    return dict(methods=methods,contrasts=contrasts,gates=gates,accepted=all(gates.values()),
                transfer=panel(sw),hcast=panel(counts[:24]),reveal=digest(read("reveal")),
                best_strict=best_control,max_strict_gain=transfer_ceiling[1]-best_control)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(process(*load())))
