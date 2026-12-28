"""Ordered public-query replay. Always commit readouts before looking up the target."""
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from struct import pack
import sys
import numpy as np

from circuit_recount import BIDS
from feedback_experts import ORIGIN,records,targets
from feedback_path import Transition
from feedback_readout import Readout,S
from feedback_train import Train
from massive_data import checked
from massive_panel import body,digest
from prefix_exact import decimal,difference,exact,gap,optimum,rounded,value_at,verify_step
from prefix_update import Update,answer,brute,frame,head,initial,model,need,state,stats
from reserve_check import FROZEN
from reserve_trial import arrays

FEATURES="3de5b57f3ef437ed08583096ba648b596e4c183d14fc052bf7590fdb5c537ae0"
NAMES=("prefix","single","path","rounded","zero")
ALL=("ideal",*NAMES)


def sha(b):
    return sha256(b).hexdigest()


def blank():
    return {k:0 for k in ALL}


def rational_hash(x):
    x=F(x)
    def encode(t):
        return int(t).to_bytes(1+(abs(t).bit_length()+7)//8,"little",signed=True)
    a,b=encode(x.numerator),encode(x.denominator)
    return sha(pack("<II",len(a),len(b))+a+b)


class Epoch:
    def __init__(self):
        self.prior=initial()
        self.exact=exact(self.prior)
        self.models={name:ORIGIN for name in NAMES}
        self.target_norm=self.beyond=self.max_jump=self.unfinished=0
        self.loss=blank()
        self.hits=blank()
        self.delta=blank()
        self.gain=blank()
        self.invalid_on_next=blank()
        self.sum_inc=self.leverage=F(0)
        self.num=self.known=0
        self.trace=sha256()
        self.pending=None

    def predict(self,idx,x,a,read):
        need(self.pending is None,"unobserved target")
        obs={k:read.evaluate(live,x) for k,live in self.models.items()}
        words=obs["prefix"]["words"]
        h=np.array([*words,S],dtype=object)
        d,U,V=self.exact
        scores={"ideal":h@U}
        for name,item in obs.items():
            live=self.models[name]
            scores[name]=np.array(item["logits"],dtype=object)
            need(item["words"]==words and np.array_equal(h@head(live),scores[name]),"real score")
        chosen={name:a[int(scores[name].argmax())] for name in ALL}
        # The complete sufficient statistics determine the ideal head.
        self.trace.update(body([idx,x,a,chosen,sha(self.prior),
            {k:[sha(self.models[k]),scores[k].tolist()] for k in NAMES},
            str(d),[str(int(x)) for x in scores["ideal"]]]))
        self.pending=obs,h,scores,chosen,tuple(a),tuple(x)
        self.num+=1

    def observe(self,label,train,route,update):
        need(self.pending is not None,"missing prediction")
        obs,h,scores,chosen,a,x=self.pending
        self.pending=None
        self.known+=int(label>=0)
        for k in ALL:
            self.hits[k]+=int(chosen[k]==label)
        self.trace.update(pack("<q",label))
        outcome=targets(a,label)
        if outcome is None:
            return
        y=np.array(outcome,dtype=object)
        d,U,V=self.exact
        previous=self.models
        raw=frame(previous["prefix"],x,outcome,self.prior)
        pair=update.invoke(raw,1312,144)
        need(pair[0]==0 and pair==brute(raw),"all prefix candidates")
        post,receipt,fit=answer(pair[1])
        n,A,B=state(self.prior)
        X=h.astype(np.int64)
        stat=stats(n+1,A+np.outer(X,X),B+np.outer(X,y.astype(np.int64)))
        need(stat==post,"sufficient statistics")
        before,_,single=train.advance(previous["single"],x,outcome)
        need(before==obs["single"],"single readout")
        fresh=exact(post)
        D,W,_=fresh
        quant=model(rounded(D,W))
        jump=int(np.abs(head(quant)-head(previous["rounded"])).sum(0).max())
        self.beyond+=int(jump>3)
        self.max_jump=max(self.max_jump,jump)
        _,left,_,step=route.propose(previous["path"],quant)
        self.unfinished+=int(max(left)>0)
        revised=dict(prefix=fit,single=single,path=step,rounded=quant,zero=ORIGIN)
        constant,square,inc,adjust=verify_step(self.exact,fresh,self.prior,post,self.target_norm,h,y)
        self.loss["ideal"]+=square
        self.sum_inc+=inc
        self.leverage+=adjust
        for name in NAMES:
            first=head(previous[name])
            next_head=head(revised[name])
            if name!="rounded":
                need(np.abs(next_head-first).sum(0).max()<=3,"transition radius")
            diff=y-scores[name]
            error=int(diff@diff)
            correction=gap((d,scores["ideal"]),scores[name],y)
            need(square+correction==error,"signed gap")
            self.loss[name]+=error
            self.delta[name]+=correction
            benefit=value_at(post,constant,first)-value_at(post,constant,next_head)
            self.gain[name]+=benefit
            self.invalid_on_next[name]+=int(benefit<0)
            if name=="prefix":
                need(benefit==sum(int(r[0]) for r in receipt)>=0,"prefix objective gain")
        self.prior=post
        self.exact=fresh
        self.models=revised
        self.target_norm=constant

    def summarize(self,read):
        d,U,V=self.exact
        best=optimum(self.prior,d,U,self.target_norm)
        need(self.pending is None and self.sum_inc==best and self.loss["ideal"]==best+self.leverage,
             "telescoping")
        terminal={"ideal":best}
        for name in NAMES:
            w=head(self.models[name])
            terminal[name]=value_at(self.prior,self.target_norm,w)
            need(self.loss[name]==self.loss["ideal"]+self.delta[name] and
                 terminal[name]==best+difference(d,U,self.prior,w),"final objective")
            read.evaluate(self.models[name],[0]*8)
        need(self.loss["zero"]==self.target_norm,"zero comparator")
        return dict(prior=sha(self.prior),readout={k:sha(v) for k,v in self.models.items()},
                    n=state(self.prior)[0],served=self.num,known=self.known,trace=self.trace.hexdigest(),
                    hits=self.hits,beyond=self.beyond,max_jump=self.max_jump,unfinished=self.unfinished,
                    loss={k:decimal(v) for k,v in self.loss.items()},exact_loss=rational_hash(self.loss["ideal"]),
                    delta={k:decimal(v) for k,v in self.delta.items()},
                    final={k:decimal(v) for k,v in terminal.items()},regret_term=decimal(self.leverage),
                    prefix_objective_increases=self.invalid_on_next,
                    decrease={k:decimal(v) for k,v in self.gain.items()})


def trial(data,labels,read,train,route,update,groups,reverse):
    epochs=[Epoch() for _ in range(groups)]
    for i,j,x,a,_,_ in (reversed(data) if reverse else data):
        unit=epochs[j%groups]
        unit.predict(i,x,a,read)
        label=int(labels[i,j])
        unit.observe(label,train,route,update)
    reports=[e.summarize(read) for e in epochs]
    need(sum(r["n"] for r in reports)==195 and sum(r["served"] for r in reports)==2551,"selection")
    sums={k:{name:sum(r[k][name] for r in reports) for name in ALL}
          for k in ("hits","prefix_objective_increases")}
    for key in ("delta","loss"):
        sums[key]={name:decimal(sum(getattr(e,key)[name] for e in epochs)) for name in ALL}
    return dict(reverse=reverse,groups=groups,reports=reports,**sums,
                beyond=sum(e.beyond for e in epochs),max_jump=max(e.max_jump for e in epochs),
                unfinished=sum(e.unfinished for e in epochs))


def run(folder,settings,bids,read,train,route,update):
    q=arrays(Path(folder),"freeze")
    menus=checked(Path(settings)/"reserve_frozen.json",FROZEN)["menus"]
    bid=checked(Path(bids)/"circuit_bid.json",BIDS)
    data,y,stamp=records(q,menus,bid,True)
    need(stamp==FEATURES,"features")
    ops=Readout(read),Train(train),Transition(route),Update(update)
    results=[]
    for k in (1,10):
        x,z=[trial(data,y,*ops,k,swap) for swap in (False,True)]
        for a,b in zip(x["reports"],z["reports"],strict=True):
            need(a["prior"]==b["prior"] and a["readout"]["rounded"]==b["readout"]["rounded"] and
                 a["final"]["ideal"]==b["final"]["ideal"],"order independent fit")
        need(x["hits"]["single"]==(2422 if k==1 else 2425) and x["hits"]["zero"]==2434,
             "known stream")
        results.extend([x,z])
    return dict(features=stamp,images=[op.image for op in ops],scale=10**6,results=results)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*sys.argv[1:]))+b"\n")
