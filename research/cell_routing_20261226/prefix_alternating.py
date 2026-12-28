"""Prequential quantization on the actual HIA prefix image. No recorded target is read early."""
from fractions import Fraction as F
from hashlib import sha256
import json
import sys

from feedback_experts import ORIGIN
from feedback_readout import Q,S,Readout
from prefix_exact import exact,rounded
from prefix_update import OUT,WORK,Update,answer,brute,frame,head,initial,need,state


def run(prefix,read):
    op,reader=Update(prefix),Readout(read)
    prior=initial()
    live=prior_live=ORIGIN
    trace=sha256()
    x=[Q//2]*8
    rows=[]
    total=zero=gains=ideal=mean=F(0)
    for t in range(1,257):
        old,now=[reader.evaluate(m,x)["logits"] for m in (prior_live,live)]
        need(old[1:]==now[1:]==[0]*3 and now[0]==S*((t-1)%2),"served bias")
        d,U,_=exact(prior)
        best=F(int(S*U[8,0]),d)
        avg=F(old[0]+now[0],2)
        need(avg==(S//2 if t>1 else 0),"two snapshots")
        y=S*5//4 if t%2 else -S//4
        tar=[y,0,0,0]
        total+=(now[0]-y)**2
        zero+=y*y
        ideal+=(best-y)**2
        mean+=(avg-y)**2
        raw=frame(live,x,tar,prior)
        result=op.invoke(raw,OUT,WORK)
        need(result[0]==0 and result==brute(raw),"objective choice")
        trace.update(result[1])
        prior,report,next_live=answer(result[1])
        gain=sum(int(p[0]) for p in report)
        gains+=gain
        need(gain==(Q//2 if t%2 else Q),"gain")
        d,U,_=exact(prior)
        w=head(next_live)
        need((w==rounded(d,U)).all() and w[8,0]==t%2 and abs(w).sum()==t%2,"next readout")
        prior_live,live=live,next_live
        if not t%2:
            m=t//2
            need(total==25*m*Q//8 and zero==13*m*Q//8 and
                 total-zero==gains==3*m*Q//2 and mean-zero==Q*(2-m)//2,"all even horizons")
            if t in (2,4,8,16,32,64,128,256):
                rows.append(dict(n=t,loss=int(total),zero=int(zero),excess=int(total-zero),
                    decrease=int(gains),two_snapshot=int(mean),ideal_floor=int(ideal)))
    end=frame(live,x,[0]*4,prior)
    need(state(prior)[0]==256 and op.invoke(end,OUT,WORK)==brute(end)==(2,None),"limit")
    return dict(image=op.image,readout=reader.image,constant_input=x,
                exact_even_horizons=128,trace=trace.hexdigest(),rows=rows)


if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:]),indent=2,sort_keys=True))
