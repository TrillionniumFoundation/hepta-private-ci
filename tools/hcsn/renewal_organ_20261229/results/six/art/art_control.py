"""Duration and locality checks with no additional waveform evaluation corpus."""
import numpy as np
import synth
from synth_words import VOCAB,fields
from synth_track import smooth,coefficients,HOP
from art_voice import plan,render
from art_choice import WIN,render as chosen,synth as selected
from art_diag import groups,check
def test():
    variants={}
    for mode in (0,16,WIN,WIN+16):
        rows=[]
        for style in range(4):
            n=[]
            for j,words in enumerate(VOCAB):
                vals=[]
                for k in range(len(words)):
                    y=[0]*6;y[j]=k
                    p,t=plan(y,style,mask=mode)
                    vals.append(int(t[j,1]-t[j,0]))
                n.append(len(set(vals)))
            if mode&16:check(n==[1]*6,'equal slot clocks')
            rows.append(dict(cardinalities=n,best_uniform=int(np.prod(n))))
        variants[mode]=rows
    numeric=[]
    for a in (0,1):
        options=dict(speed=(.72,1.36)[a],pitch=(1.2,.82)[a],tract=(1.1,.9)[a],durations=[(.68,1.44)[a]]*6)
        for style in range(4):
            lo=1.;hi=0.;size=set()
            for k in range(25):
                y=[k%len(col)for col in VOCAB]
                p,c=plan(y,style,mask=WIN+16,**options)
                size.add(len(p));lo=min(lo,float(p.min()));hi=max(hi,float(p.max()))
            check(len(size)==1,'time changed')
            numeric.append([a,style,lo,hi,next(iter(size))])
    old=groups()[0]
    for style,y in old:
        check(np.array_equal(synth.render(y,style)[0],selected(y,style,revert=True)),'rollback')
    # Hold slot durations fixed. Changing an old letter segment can influence a later
    # slot through B,A even when that later slot has byte-identical targets.
    samples=[]
    r,v,g,_,_=coefficients()
    rho=max(max(r+g),max(v))
    minimal=int(np.ceil(np.log(1.e-6)/np.log(rho)))
    for style,y in old:
        p,c=plan(y,style,mask=WIN+16)
        q,d=plan(y,style,mask=(WIN+16)&~(2+64))
        check(np.array_equal(c,d),'fixed timing')
        if np.array_equal(p,q):continue
        idx=np.flatnonzero(np.any(p!=q,axis=1))
        if idx[-1]>=c[4,0]//HOP:continue
        i=int(idx[-1]);k=int(c[4,0]//HOP)
        b,a=smooth(p,trace=True);f,h=smooth(q,trace=True)
        err=np.maximum(abs(b-f),abs(a-h)).max(axis=1)
        check(err[k]<=rho**(k-i)*err[i]+1.e-13,'residual')
        u,_=chosen(y,style,equal=True)
        z,_=render(y,style,mask=(WIN+16)&~(2+64))
        tail=int(np.sum(u[k*HOP:]!=z[k*HOP:]))
        samples.append([float(err[k]),tail])
    check(bool(samples),'no eligible edits')
    return dict(variants=variants,corner_clocks=numeric,rollback=len(old),scope_count=len(samples),
        contraction=float(rho),decay_ticks=minimal,tail_changed=sum(int(n>0)for _,n in samples),
        max_state_residual=max(v for v,n in samples),max_tail_pcm_delta_count=max(n for v,n in samples))
