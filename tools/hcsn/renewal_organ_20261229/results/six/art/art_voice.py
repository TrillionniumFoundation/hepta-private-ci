"""Manually articulated GRID. No classifier, training examples or evaluation code."""
import numpy as np
from synth_words import STYLES,fields,gestures,phones,VOWELS,SON,FR,STOP
from synth_track import D,HOP,smooth,UNIT
from synth import source,pcm

# Bit 1 controls labial onsets and velar/alveolar place, 2 vowel and letter
# gestures, 4 linking of function words, 8 light room, 16 same length per slot.
CHANGES={
 'bin':'b46 ih115 n107','b':'b44 ih41 ii167','p':'p72 ih36 ii157',
 'a':'eh38 ey91 ii85','e':'ih37 ii173',
 'f':'eh147 f130','g':'jh95 ih34 ii142','j':'jh90 eh54 ey59 ih58',
 'k':'k79 eh46 ey75 ii62','l':'eh127 ll128','n':'eh122 n135',
 'o':'ax103 oh45 uw110','q':'k75 y86 uw166','t':'t77 ii180',
 'u':'y98 uw192','y':'w93 aa110 ih105','v':'v113 ii177',
 'in':'ih82 n94','with':'w69 ih98 th64'}
TARGET_MS=(283.,312.,198.,279.,345.,390.)
def duration(ms,total):
    # Largest remainders, guaranteed positive. The total is set by the caller.
    raw=np.array(ms,dtype=float)
    a=1.+(total-len(ms))*raw/raw.sum()
    ticks=a.astype(int)
    d=total-int(ticks.sum())
    ticks[np.argsort(-(a-ticks),kind='stable')[:d]]+=1
    if ticks.sum()!=total or ticks.min()<1:raise ValueError('word clock')
    return ticks
def events(word,j,mask):
    old=phones(word)
    q=gestures(word)
    spans=[];last=0
    for a,_ in old:
        n=4 if a in ('jh','ch')else 3
        spans.append((a,q[last:last+n]))
        last+=n
    rewrite=(word=='bin'and mask&1)or(j==3 and mask&2)or(j==2 and mask&4)
    if rewrite and word in CHANGES:
        # Re-use gesture shapes for vowels and continuants in a new chain.
        new=[]
        for s in CHANGES[word].split():
            name=s.rstrip('0123456789')
            ms=int(s[len(name):])
            samples=[r for a,r in spans if a==name]
            if not samples:
                f1,f2,f3,v,n=SON[name]
                rows=[(ms*w,f1,f2,f3,v*b,n,v*.026,0.,3850.,1800.)for w,b in
                      ((.17,.85),(.64,.93),(.19,.77))]
            else:
                r=samples[0]
                scale=ms/sum(row[0] for row in r)
                rows=[(u[0]*scale,*u[1:]) for u in r]
            new.append((name,rows))
        spans=new
    out=[]
    for i,(a,rows)in enumerate(spans):
        prev=spans[i-1][0] if i else ''
        after=spans[i+1][0] if i+1<len(spans) else ''
        for h,r in enumerate(rows):
            d,f1,f2,f3,v,n,asp,turb,freq,spread=r
            if mask&1:
                if a in ('p','b'):
                    # Weak labial burst, low oral locus and very short voiced VOT.
                    f1,f2,f3=(238.,743.,2130.) if h<2 else (282.,1020.,2220.)
                    if a=='b':
                        v=(.23,.32,.49)[h];n=(.46,.16,.01)[h]
                        asp=(0.,.02,.035)[h]
                        turb=(0.,.121,.031)[h]
                    else:
                        asp*=.69
                        turb*=.63
                    freq,spread=1050.,1640.
                elif a in ('t','d')and after:
                    freq,spread=6150.,1470.
                    if a=='t':asp*=.71;turb*=.80
                elif a in ('k','g')and after:
                    freq,spread=2140.,620.
                if prev in ('p','b')and a in VOWELS and h==0:
                    f1*=.90;f2=.64*f2+.36*1030.;f3*=.936
                if a=='n' and prev in ('ih','eh'):
                    f1=266.;f2=1865.;n=.88;v*=1.15
                if after=='n' and a in VOWELS and h==2:
                    f1*=.83;f2=1850.;n=.45
            if mask&2 and j==3:
                if a in ('y','w'):
                    v*=1.15
                    if a=='y':f1,f2,f3=273.,2610.,3170.
                    else:f1,f2,f3=256.,635.,2210.
                if a=='uw':f2=1190. if prev=='y' else 890.
                if a=='ll':f1,f2,f3,n,v=385.,850.,2780.,.12,.69
                if a=='m':f1,f2,f3,n=225.,945.,2330.,1.
                if a=='f':freq=2990.;spread=3100.;turb*=.66
                if a in ('ch','jh')and h>0:
                    freq=3140.;spread=1010.
                if a in VOWELS and i==0 and h==0:
                    v*=.85;asp*=1.3
            if mask&4 and j==2:
                if a=='th':
                    # A quiet voiced /dh/ rather than a hissy final /th/.
                    v=.32 if h<2 else .20
                    turb*=.68;freq=3870.
                if a=='w':f2=650.;v=.71
                if a=='ih':f2=1970.;v*=.93
            if mask&32 and word=='bin':
                # A voiced stop still has a distinct release. The short lax vowel
                # centralizes towards the coronal nasal before oral closure.
                if a=='b':
                    v=(.068,.133,.38)[h];asp=(0.,.04,.074)[h]
                    n=(.57,.10,0.)[h]
                    turb=(0.,.198,.051)[h]
                    freq,spread=1510.,1700.
                    d*=.87
                if a=='ih':
                    f1=(345.,426.,322.)[h]
                    f2=(1440.,1950.,1640.)[h]
                    n=(0.,.08,.51)[h]
                    d*=.87
                if a=='n':
                    f1=238.;f2=1610.;n=1.;asp*=.35
                    v=(.54,.39,.19)[h];d*=1.05
            if mask&64 and j==3:
                if word in ('b','p'):
                    if a=='b':
                        d*=1.20;v=(.04,.12,.46)[h]
                        turb=(0.,.23,.04)[h];freq,spread=1270.,1090.
                    if a=='p':
                        d*=1.16;freq,spread=920.,1080.
                        asp*=.58;turb*=.77
                    if a=='ih':
                        f1=(250.,310.,348.)[h];f2=(1150.,1480.,1830.)[h]
                        f3=2350.;d*=1.08
                if word=='t'and a=='t':
                    asp*=.41;freq=6550.;spread=1140.
                    if h==1:d*=.87
                    if h==2:d*=.69
                if word=='e' and a=='ih':
                    f1=323.;f2=2160.;d*=.58
                if word=='f' and a=='f':
                    freq=2810.;spread=1420.;turb*=1.35
                if word=='g':
                    if a=='jh':d*=.87
                    if a=='ih':f1=310.;f2=2190.;d*=.80
                    if a=='ii':d*=1.2
                if word=='k' and a=='k':
                    freq=2360.;spread=460.;turb*=.77
                    if h==2:asp*=.52
                if word=='n':
                    if a=='eh' and h==2:f2=1970.;n=.17
                    if a=='n':f1=282.;f2=2050.;f3=2670.;n=.68
                if word=='o':
                    if a=='ax':f1=480.;f2=1270.;d*=.72
                    if a=='oh':f1=458.;f2=1010.;d*=1.48
                    if a=='uw':f1=314.;f2=850.
                if word in ('q','u'):
                    if a=='y':v*=.66;f1=254.;f2=2320.;f3=2920.
                    if a=='uw':f1=324.;f2=865.;d*=1.08
                    if a=='k':d*=.87;asp*=.65
                if word=='y' and a=='w':
                    v=.73;f1=305.;f2=784.;d*=1.23
            if mask&256 and word=='bin':
                # Compact /b/ release, a strong front lax vowel, then fully nasal.
                if a=='b':
                    v=(.023,.115,.33)[h];n=(.66,.20,0.)[h]
                    asp=(0.,.013,.042)[h];turb=(0.,.23,.038)[h]
                    freq=878.;spread=1010.
                    if h==1:d*=.61
                if a=='ih':
                    f1=(286.,361.,330.)[h];f2=(1440.,2085.,2010.)[h]
                    f3=2690.;v*=1.08;d*=1.18
                if a=='n':
                    f1=270.;f2=1930.;f3=2700.;v=(.52,.36,.12)[h];n=.99
                    asp*=.5;d*=.82
            if mask&512:
                # More emphatic consonant-to-vowel onset; retain the coda envelope.
                if i==0 and a not in VOWELS:
                    if a in STOP and h==1:d*=.86
                    if a in FR:turb*=1.09
                if a in VOWELS and i and prev not in VOWELS and h==0:
                    v*=.84;asp*=1.55
                if a in ('n','ll','m') and after=='':asp*=.58
            out.append((d,f1,f2,f3,v,n,asp,turb,freq,spread))
    return out
def plan(y,style=0,*,mask=7,pitch=1.,tract=1.,speed=1.,durations=None):
    if isinstance(style,(bool,np.bool_))or not isinstance(style,(int,np.integer))or not 0<=style<4:raise ValueError('style')
    if not .82<=pitch<=1.20 or not .90<=tract<=1.10 or not .72<=speed<=1.36:raise ValueError('voice scale')
    if type(mask)!=int or not 0<=mask<1024:raise ValueError('mask')
    weights=np.ones(6)if durations is None else np.array(durations,dtype=float)
    if weights.shape!=(6,)or not np.all((.68<=weights)&(weights<=1.44)):raise ValueError('durations')
    f0,scale,pace,tilt=STYLES[style]
    f0*=pitch;scale*=tract;pace/=speed
    words=fields(y)
    out=[];cuts=[]
    def pause(position,ms):
        row=np.r_[position,0.,0.,0.,0.,3550.,1600.,f0]
        out.append(np.tile(row,(round(ms/D),1)))
    def now():return sum(map(len,out))*HOP
    for s,word in enumerate(words):
        gest=events(word,s,mask)
        if not s:pause(gest[0][1:4],135.)
        else:pause(gest[0][1:4],13. if mask&4 and s in (2,3)else 17.)
        amount=pace*weights[s]/D
        ms=np.array([r[0]for r in gest])
        ticks=(duration(ms,round(TARGET_MS[s]*amount)) if mask&16 else np.maximum(1,np.rint(ms*amount).astype(int)))
        steps=np.repeat(np.array(gest)[:,1:],ticks,axis=0)
        x=(np.arange(len(steps))+.5)/len(steps)
        focus=[1.,1.08,.91,1.06,1.03,.99][s]
        contour=([1.015,1.055,.96,1.012,.983,.957][s]+
                 [.082,.115,.040,.126,.095,.071][s]*np.sin(np.pi*x)-
                 [.038,.073,.048,.034,.058,.172][s]*x)
        if mask&512:
            accent=[.11,.06,-.07,.16,.06,.04][s]
            contour+=accent*.68*np.sin(np.pi*x)
            focus*=1.+accent*.4
        steps[:,3]*=focus*(1.-.045*x)
        a=now()
        out.append(np.column_stack([steps,f0*contour]))
        cuts.append((a,now()))
        pause(gest[-1][1:4],(18.,27.,16.,29.,25.,195.)[s])
    p=np.vstack(out)
    p[:,:3]*=scale
    p[:,7:9]*=scale**.56
    t=np.arange(len(p))*D*.001
    p[:,9]*=1.+.0097*np.sin(2*np.pi*4.65*t)+.0049*np.sin(2*np.pi*8.29*t+.37)
    p[:,3]*=1.+.021*np.sin(2*np.pi*5.41*t+.8)
    c=p/UNIT
    if not np.all((c>=0)&(c<=1)):raise ValueError('control range')
    return c,np.asarray(cuts)
def render(y,style=0,*,mask=7,native=None,**options):
    p,cuts=plan(y,style,mask=mask,**options)
    ctrl=smooth(p,native)
    v,h,b=source(ctrl,style)
    x=v+h+b
    if mask&128:
        # Mild radiation shelf to expose upper formant transitions at consonants.
        v=v+.52*(v-np.r_[v[0],v[:-1]])
        x=.94*v+1.4*h+b
    if mask&8:
        orig=x.copy()
        for d,a in ((86,.18),(151,-.13),(246,.081),(368,.046),(472,-.032)):
            x[d:]+=a*orig[:-d]
        gate=np.minimum(1.,np.minimum(np.arange(len(x)),np.arange(len(x))[::-1])/960.)
        x+=.007*gate*np.random.default_rng(304).normal(size=len(x))
    return pcm(x),cuts
