"""Manually specified English GRID phone scores. No recordings or learned templates."""
import numpy as np
VOCAB=tuple(tuple(g.split()) for g in (
    'bin lay place set','blue green red white','at by in with',
    'a b c d e f g h i j k l m n o p q r s t u v x y z',
    'one two three four five six seven eight nine zero','again now please soon'))
# Each duration is an integer number of milliseconds. Each pair of adjacent
# vowel symbols is one continuous nucleus with an explicit off-glide.
LEX={
 'bin':'b47 ih113 n89',
 'lay':'l72 ey105 ih64',
 'place':'p66 l53 ey100 ih45 s96',
 'set':'s96 eh114 t71',
 'blue':'b50 l58 uh52 uw137',
 'green':'g63 r61 ii151 n90',
 'red':'r81 eh136 d75',
 'white':'w68 aa93 ih68 t70',
 'at':'ae113 t70',
 'by':'b51 aa85 ih66',
 'in':'ih82 n80',
 'with':'w50 ih76 th75',
 'a':'ey120 ih112', 'b':'b60 ii187','c':'s115 ii184','d':'d62 ii188','e':'ii232',
 'f':'eh139 f142','g':'jh105 ii171','h':'ey107 ih60 ch149','i':'aa126 ih105',
 'j':'jh101 ey112 ih76','k':'k94 ey119 ih80','l':'eh141 ll115',
 'm':'eh136 m124','n':'eh136 n127','o':'ax76 oh86 uh80','p':'p98 ii184',
 'q':'k91 y68 uw160','r':'aa244','s':'eh138 s134','t':'t95 ii181',
 'u':'y79 uw187','v':'v108 ii189','x':'eh118 k69 s121',
 'y':'w74 aa116 ih92','z':'z106 eh125 d86',
 'one':'w70 ah130 n97','two':'t91 uh51 uw165',
 'three':'th104 r61 ii176','four':'f104 ao190',
 'five':'f100 aa106 ih71 v83','six':'s92 ih95 k57 s99',
 'seven':'s98 eh105 v61 ax55 n80','eight':'ey121 ih66 t83',
 'nine':'n79 aa103 ih74 n97','zero':'z94 ii83 ax48 r55 oh100 uh53',
 'again':'ax68 g60 eh154 n98','now':'n88 ae119 aw67 uh88',
 'please':'p83 l50 ii177 z119','soon':'s118 uh45 uw133 n110'}
# F1 F2 F3 (Hz), voicing level, nasal coupling
SON={
 'ii':(279,2290,3030,.91,0.),'ih':(394,1995,2590,.92,0.),
 'ey':(453,2040,2670,.96,0.),'eh':(557,1790,2510,.98,0.),
 'ae':(714,1745,2490,1.,0.),'aa':(742,1190,2520,1.,0.),
 'ah':(651,1290,2460,.98,0.),'ax':(477,1480,2470,.65,0.),
 'aw':(625,1190,2440,.96,0.),'ao':(490,873,2460,.98,0.),
 'oh':(486,990,2420,.95,0.),'uh':(431,1160,2280,.94,0.),
 'uw':(311,1010,2260,.91,0.),
 'w':(270,689,2200,.53,0.),'y':(262,2440,3090,.61,0.),
 'l':(367,1280,2710,.60,.12),'ll':(350,883,2690,.55,.21),
 'r':(387,1230,1500,.65,.02),
 'n':(272,1740,2680,.47,.95),'m':(250,1030,2360,.47,1.)}
VOWELS=set('ii ih ey eh ae aa ah ax aw ao oh uh uw'.split())
# Vocal tract locus (Hz), periodic fraction, turbulence level and noise envelope (Hz)
FR={
 's': ((330,1820,2590),0.,.34,5770,1380),
 'z': ((300,1770,2480),.29,.24,5260,1550),
 'f': ((308,1130,2300),0.,.162,3810,2590),
 'v': ((290,1190,2370),.31,.123,3510,2160),
 'th':((355,1540,2510),0.,.139,4310,2340),
 'sh':((320,1840,2610),0.,.36,3030,925),
 'zh':((319,1780,2540),.26,.29,2840,900)}
# Closure location, burst gain, centre, spread, aspirated fraction
STOP={
 'p':((250,820,2130),.31,1390,1570,.47),'b':((236,840,2160),.31,1480,1590,.14),
 't':((245,1720,2500),.40,5440,1730,.46),'d':((250,1760,2530),.35,4460,1840,.14),
 'k':((275,1890,2250),.40,2280,790,.44),'g':((265,1800,2180),.34,2020,755,.16)}
STYLES=((119.,1.,1.,.39),(149.,1.074,.91,.46),(105.,.955,1.075,.34),(182.,1.128,.98,.49))
def fields(y):
    y=tuple(y)
    if len(y)!=6 or any(isinstance(a,(bool,np.bool_)) or not isinstance(a,(int,np.integer)) or not 0<=int(a)<len(v) for a,v in zip(y,VOCAB)):
        raise ValueError('six local integer addresses required')
    return tuple(v[int(a)]for a,v in zip(y,VOCAB))
def phones(word):
    return [(s.rstrip('0123456789'),int(s[len(s.rstrip('0123456789')):]))for s in LEX[word].split()]
def units(name):
    if name in SON:return np.array(SON[name][:3],float)
    return np.array((FR if name in FR else STOP)[name][0],float)
def gestures(word):
    """Physical target rows of each phone phase. Duration, F1..3, voice, nasality, aspirate, hiss, centre and width."""
    p=phones(word)
    rows=[]
    def emit(ms,tract,voice=0.,nasal=0.,air=0.,hiss=0.,f=3850.,width=1800.):
        rows.append((ms,*map(float,tract),voice,nasal,air,hiss,f,width))
    for i,(name,ms)in enumerate(p):
        prev=p[i-1][0]if i else None
        after=p[i+1][0]if i+1<len(p)else None
        if name in ('ch','jh'):
            voiced=name=='jh'
            emit(29,(294,1780,2530),.12 if voiced else 0.)
            name='zh'if voiced else 'sh';ms-=29
        if name in SON:
            tract=units(name)
            v,n=SON[name][3:]
            a=.026*v
            onset=.30 if prev is None and name in VOWELS else .14
            final=.65 if after is None else 1.
            if prev in VOWELS and name in VOWELS:v*=.83
            if name in VOWELS and after in ('m','n'):n=.10
            # Input-specific transitions are defined only by adjacent phones.
            emit(ms*onset,tract,v*(.89 if prev is None else 1.),n,a)
            emit(ms*(.81-onset),tract,v,n,a)
            if name in VOWELS and after in STOP:
                tract=.73*tract+.27*units(after)
            if name in VOWELS and after in ('m','n'):n=.34
            emit(ms*.19,tract,v*final,n,a+.018*(after is None))
        elif name in FR:
            tract,v,h,f,width=FR[name]
            emit(ms*.17,tract,v*.94,0.,.01,.73*h,f,width)
            emit(ms*.64,tract,v,0.,.012,h,f,width)
            emit(ms*.19,tract,v*.71,0.,.006,.68*h,f,width)
        else:
            tract,h,f,width,asp=STOP[name]
            q=np.array(tract,float)
            if name in 'kg' and after is not None:
                q[1]=.64*q[1]+.36*units(after)[1]
                f=.78*f+.22*q[1]
            voiced=name in 'bdg'
            silence=.49 if not voiced else .60
            dur=ms*(.24 if voiced else .155)
            if after=='s':asp=.12
            emit(ms*silence,q,.118 if voiced else 0.,.43 if voiced else 0.)
            emit(dur,q,.10 if voiced else 0.,0.,.04,h,f,width)
            q2=units(after)if after is not None else q
            emit(ms*(1.-silence)-dur,.57*q+.43*q2,.235 if voiced else 0.,0.,asp,.19*h,f,width)
    return rows
