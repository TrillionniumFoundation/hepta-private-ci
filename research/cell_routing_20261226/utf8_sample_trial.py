"""No input prefix, no teacher. Compare ordered and order-destroyed training using paired draws."""
from hashlib import sha256
from itertools import chain
from math import log2,fsum
from pathlib import Path
from random import Random
from struct import iter_unpack
import sys

from massive_panel import body,digest,require
from utf8_equal import prepare
from utf8_fused import Fused,train_words
from utf8_parallel import panel
from utf8_sample import Sampler,frame,TAG
from utf8_sample_check import replay,ROW
from utf8_suffix import JOINED
from utf8_switch_live import router

SEED=528251
SPAN=48
COUNT=64


def windows(texts,k):
    return [w[i:i+k] for w in texts for i in range(len(w)-k+1)]


def summarize(sample,train,test):
    metrics={}
    for k in (2,4,8,12):
        fit=set(windows(train,k))
        held=set(windows(test,k))-fit
        n=windows(sample,k)
        metrics[str(k)]=dict(total=len(n),unique=len(set(n)),copied=sum(t in fit for t in n),
                            held_only=sum(t in held for t in n),held_unique=len(held))
    return dict(digest=digest(sample),distinct=len(set(sample)),codepoints=sum(map(len,sample)),
                printable=sum(w.isprintable() for w in sample),
                controls=sum(not x.isprintable() for w in sample for x in w),
                with_letters=sum(any(x.isalpha() for x in w) for w in sample),
                repeated=sum(any(w.count(w[i:i+4])>=3 for i in range(len(w)-3)) for w in sample),
                windows=metrics)


def shuffle(groups):
    rng=Random(SEED+1)
    return [["".join(rng.sample(w,len(w))) for w in g] for g in groups]


def run(image,old,*args,sampler=Sampler):
    kernel,oracle=sampler(image),Fused(old)
    seq,_=prepare(*args)
    _,_,tests=panel(args[1])
    test=[w for w,b in zip(tests["test"]["words"],tests["test"]["keep"],strict=True) if b]
    groups=[seq[i] for i in JOINED]
    net=router(seq)
    train=list(chain.from_iterable(groups))
    rng=Random(SEED)
    draws=[TAG+rng.getrandbits(52) for _ in range(SPAN*COUNT)]
    reports={}
    for name,fit,mode in (("main",groups,0),("shuffle",shuffle(groups),0),("alt",groups,1)):
        data=frame(fit,draws,SPAN,*net,mode)
        rc,out,elapsed=kernel.invoke(data,len(draws))
        require(rc==0,"generation "+str(rc))
        sample=replay(oracle,fit,net,mode,SPAN,out)
        scores=[]
        visits=0
        extra=0
        for i,(row,d) in enumerate(zip(iter_unpack(ROW,out),draws,strict=True)):
            q,_,_,_,mask,gate,_,seen,_,mass,lo,hi,t=row
            require(0<q<=1. and 0<=lo<=t<hi<=mass<=1+1.e-11 and abs((hi-lo)-q)<2.e-15
                    and t==((d-TAG)+.5)/TAG*mass,"CDF")
            scores.append(-log2(q/mass))
            visits+=seen
            extra+=int(gate<10 and not (mask>>gate)&1)
        reports[name]=dict(mode=mode,source=sha256(train_words(fit)).hexdigest(),
                           frame=sha256(data).hexdigest(),result=sha256(out).hexdigest(),
                           visits=visits,extra=extra,elapsed_ns=elapsed,mean_draw_bits=fsum(scores)/len(scores),
                           stats=summarize(sample,train,test))
        print(name,elapsed,reports[name]["stats"]["printable"],file=sys.stderr,flush=True)
    return dict(image=sampler.pin,seed=SEED,span=SPAN,draws=digest(draws),requests=COUNT,
                train=digest(train),held=digest(test),test_count=len(test),
                reference=summarize(test,train,test),runs=reports)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*map(Path,sys.argv[1:])))+b"\n")
