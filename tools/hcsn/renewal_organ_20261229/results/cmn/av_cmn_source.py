"""Reversible ten-digit Mandarin source in 16 kHz signed PCM.
Only arithmetic, the frozen HIA recurrence and explicitly authored gestures.
No eSpeak library, recorded clip or recognizer is used here.
"""
import numpy as np
import av_patch_voice as organ

# Character, tone and gesture durations. All phones/tones are handwritten.
WORDS=(
    ('零',2,'l55 ee89 ih68 ng117'),
    ('一',1,'ee286'),
    ('二',4,'eh52 er162 r79'),
    ('三',1,'s98 aa148 n100'),
    ('四',4,'s100 apical182'),
    ('五',3,'w48 uu316'),
    ('六',4,'l42 ee37 sch60 oh83 uu55'),
    ('七',1,'cl20 jq16 sh51 asp49 ee219'),
    ('八',1,'cl22 p15 aa240'),
    ('九',3,'cl18 jq17 sh35 ee44 sch58 oh130 uu83'))
CONTOURS={1:[1.15,1.16,1.15,1.15,1.14],2:[.91,.89,.93,1.04,1.18],
          3:[.88,.77,.71,.77,1.01],4:[1.21,1.13,.99,.85,.71]}


# Initial /s/ in si precedes an unrounded sustained apical vowel.
# Ling, yi, san preserve the previous bitstream. The remaining edits can
# also be applied one digit at a time to localize any regression.
EDIT={
    2:'rhotic124 retro77 trail47',
    4:'hiss89 zhi138 apend48',
    5:'w44 roundoff47 moon153 darku84',
    6:'l40 fronti68 glide43 backo37 darku47',
    7:'cl21 jq11 alveo49 wind49 onset33 ee145',
    8:'cl20 lip13 plosive13 opena181 dimma48',
    9:'cl19 jq12 alveo34 fronti72 glide48 backo49 darku76'}
def source(styles=None):
    a=organ.isolated('old',styles)
    f=a.unit
    a.UNITS.update(
        apical=f(410,1560,2410,.77,.035,5140,1240),
        jq=f(315,2150,2780,0,.34,3780,1280,h=.02),
        rhotic=f(545,1320,1720,.96),retro=f(535,1210,1600,.84),trail=f(465,1170,1560,.48),
        hiss=f(335,1600,2540,0,.28,5200,1530,h=.015),
        zhi=f(350,1480,2330,.86,.026,4850,1570),apend=f(330,1440,2260,.69),
        roundoff=f(260,665,2170,.56),moon=f(315,790,2240,.96),darku=f(298,825,2170,.85),
        fronti=f(277,2160,2940,.82),glide=f(335,1870,2770,.72),backo=f(401,895,2460,.84),
        alveo=f(320,2190,2860,0,.29,3800,1360,h=.03),
        wind=f(308,2310,2800,0,.038,3780,1590,h=.21,b=1.6),
        onset=f(326,2300,2960,.65,.005,3800,1600,h=.11),
        plosive=f(330,921,2290,0,.17,1460,1270,h=.012),
        opena=f(732,1210,2510,.99),dimma=f(719,1210,2400,.63))
    return a

def tone_knots(parent,engine,index,style,flat=False,edited=False):
    if type(index)!=int or index not in range(10):raise ValueError('isolated digit')
    if type(style)!=int or style not in range(len(parent.STYLES)):raise ValueError('style')
    if type(flat)!=bool or type(edited)!=bool:raise ValueError('branch')
    _,tone,seq=WORDS[index]
    if edited:seq=EDIT.get(index,seq)
    u=parent.knots(engine,seq,style)
    times=np.arange(len(u))
    active=times[u[:,3]>.22]
    start,end=active[0],active[-1]
    goal=np.interp(times,np.linspace(start,end,5),CONTOURS[1 if flat else tone])*parent.STYLES[style][0]
    data=np.rint(goal/300*parent.Q).astype(int)
    last=int(data[0]);res=(0,)*20
    k=round(parent.S*.54)
    rows=((0,1,parent.S-k,k,0),)+((0,0,0,0,0),)*19
    for i,x in enumerate(data):
        raw=(parent.S-k)*int(x)+k*last+res[0]
        result,res=engine.step([int(x),last]+[0]*30,rows,res)
        if (result[0],res[0])!=divmod(raw,parent.S):raise ArithmeticError('meter')
        last=result[0];u[i,10]=300*last/parent.Q
    return u

def samples(parent,engine,index,style,flat=False,edited=False):
    u=tone_knots(parent,engine,index,style,flat,edited)
    raw=parent.voiced(u,style,'direct')
    return np.rint(raw*(26500./np.max(abs(raw)))).astype('<i2')


def digit(engine,value,style=0,edited=False):
    return samples(source(),engine,value,style,edited=edited)
