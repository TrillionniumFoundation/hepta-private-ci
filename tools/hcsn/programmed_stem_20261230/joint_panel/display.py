"""Local synthetic foreground rasterizer. Only this module knows the layout."""
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from lexicon import LANGS,CAPTIONS,WORDS,PLACES,STATES

ROOT=Path(os.environ['FONTROOT'])
FACES={
    'sans':'truetype/dejavu/DejaVuSans.ttf',
    'latin':'truetype/liberation/LiberationSans-Regular.ttf',
    'bold':'truetype/dejavu/DejaVuSans-Bold.ttf',
    'han':'opentype/noto/NotoSansCJK-Regular.ttc',
    'open':'truetype/open-sans/OpenSans-Regular.ttf',
    'serif':'truetype/noto/NotoSerif-Regular.ttf',
    'book':'opentype/noto/NotoSerifCJK-Regular.ttc'}
SEEN=('sans','latin','bold','han')
NOVEL=('open','serif','book')


def checksum():
    return {key:sha256((ROOT/value).read_bytes()).hexdigest() for key,value in FACES.items()}


@lru_cache(200)
def font(face,size):
    return ImageFont.truetype(str(ROOT/FACES[face]),int(size),index=2 if face in ('han','book') else 0)


def stamp(word,face,size):
    fontobj=font(face,size)
    a,b,c,d=fontobj.getbbox(word)
    im=Image.new('L',(c-a+4,d-b+4))
    ImageDraw.Draw(im).text((2-a,2-b),word,font=fontobj,fill=255)
    if im.getbbox() is None:
        raise ValueError('empty mark')
    return im.crop(im.getbbox())


def content(seed):
    rng=np.random.default_rng(seed)
    phase=STATES[int(rng.integers(4))]
    site=PLACES[int(rng.integers(3))] if phase in ('hypothesis','stored') else None
    number=''.join(str(i) for i in rng.integers(10,size=int(rng.integers(3,7))))
    clock=f'{rng.integers(24):02}:{rng.integers(60):02}'
    return phase,site,number,clock


def render(case,lang,seed,layout,*,fresh=False,reduced=False,fault=''):
    phase,site,number,clock=case
    rng=np.random.default_rng(seed)
    def pick(seq):
        return seq[int(rng.integers(len(seq)))]
    def draw(a,b):
        return int(rng.integers(a,b+1))
    i=LANGS.index(lang)
    face=('book' if fresh else 'han') if lang=='zh' else pick(NOVEL[:2] if fresh else SEEN[:3])
    d={key:WORDS[key][i] for key in WORDS}
    fields=dict(phase=d[phase],place=site or d['hidden'],ticket=number,time=clock,action=d['unobserved'],
                past=pick([p for p in PLACES if p!=site]),queue=str(draw(1000,9999)),other=d['done'])
    if fault=='missing':
        del fields['action']
    elif fault=='executed':
        fields['action']=d['done']
    elif fault=='duplicate':
        fields['other']=d['done']
    elif fault=='clock':
        fields['time']='29:74'
    elif fault=='near':
        fields['place']='Mira Lakes'
    elif fault=='foreign':
        fields['place']='Copper View'
    elif fault=='gone':
        fields['phase']=d['revoked']
    elif fault=='letter':
        fields['ticket']='O689'
    elif fault=='contradiction':
        fields['action']=('Observed','Observado','已观测')[i]
    elif fault=='changed':
        fields['ticket']=number[:-1]+str((int(number[-1])+1)%10)
    elif fault not in ('','cover'):
        raise ValueError('unknown condition')
    tokens=[]
    mixed=list(fields)
    rng.shuffle(mixed)
    for key in mixed:
        label='action' if fault=='duplicate' and key=='other' else key
        a=stamp(CAPTIONS[label][i],face,draw(18,24))
        b=stamp(fields[key],face,draw(20,29))
        tokens.append((key,a,b))
    horizontal=layout=='across'
    cols=draw(1,2) if horizontal else draw(2,3)
    width=(max(a.width for _,a,_ in tokens)+max(b.width for _,_,b in tokens)+100
           if horizontal else max(max(a.width,b.width) for _,a,b in tokens)+70)
    height=draw(66,82) if horizontal else draw(104,125)
    pads=draw(12,36),draw(10,36)
    W=cols*width+2*pads[0]
    H=((len(tokens)+cols-1)//cols)*height+2*pads[1]
    dark=bool(draw(0,1))
    bg,paper,stroke=((21,28,38),(31,41,54),(52,65,80)) if dark else ((229,236,242),(250,252,255),(203,213,225))
    ink=((222,240,252),(245,243,240),(185,219,239)) if dark else ((17,42,63),(30,57,83),(32,47,69))
    screen=Image.new('RGB',(W,H),bg)
    painter=ImageDraw.Draw(screen)
    for k,(key,a,b) in enumerate(tokens):
        x=pads[0]+k%cols*width
        y=pads[1]+k//cols*height
        painter.rounded_rectangle((x+4,y+4,x+width-5,y+height-5),radius=draw(6,13),fill=paper,outline=stroke)
        x0=x+draw(14,26)
        if horizontal:
            ya=y+(height-a.height)//2+draw(-2,2)
            yb=y+(height-b.height)//2+draw(-2,2)
            xb=draw(x0+a.width+34,x+width-b.width-16)
        else:
            ya=y+draw(12,17)
            xb=x0+draw(-3,5)
            yb=y+height-22-b.height+draw(-4,2)
        for im,xx,yy in [(a,x0,ya),(b,xb,yb)]:
            tint=pick(ink)
            screen.paste(tint,(xx,yy,xx+im.width,yy+im.height),im)
        if key=='ticket' and fault=='cover':
            painter.rectangle((xb+b.width//3,yb-1,xb+b.width*2//3,yb+b.height+1),fill=paper)
    if reduced:
        screen=screen.filter(ImageFilter.GaussianBlur(.55))
        screen=screen.resize((round(W*.68),round(H*.68)),Image.Resampling.BILINEAR)
    # No target coordinates, renderer object or antialias metadata leaves this function.
    return np.asarray(screen,'u1').copy()
