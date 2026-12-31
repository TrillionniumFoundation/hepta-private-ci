"""Private synthetic challenge renderer. No screen access, no external fonts."""
from pathlib import Path
import sys
from functools import lru_cache
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'joint_panel'))
from display import SEEN,ROOT,render,content,LANGS,stamp
from lexicon import PLACES,STATES,CAPTIONS,WORDS

FRESH=('truetype/noto/NotoSans-Regular.ttf','truetype/liberation/LiberationSerif-Regular.ttf',
       'opentype/noto/NotoSansCJK-Bold.ttc')
NEW_WORDS=('Mira Lakeside','Mira Late','Mira Loke','Silver Marks','Silver Mank','Amber Crowe',
           'Amher Crown','Mira Cake','Mira Luke','Amber Crows','Silver Merck','Silver Marn')


@lru_cache(30)
def font(code,size):
    return ImageFont.truetype(str(ROOT/FRESH[code]),size,index=2 if code==2 else 0)


def shrink(rgb,scale):
    if scale==1:
        return rgb
    image=Image.fromarray(rgb)
    size=(round(image.width*scale),round(image.height*scale))
    return np.asarray(image.filter(ImageFilter.GaussianBlur(.48)).resize(size,Image.Resampling.BILINEAR)).copy()


def frame(case,lang,seed,layout,defect=''):
    # Rows and card spacings are reset for each fresh image.
    rng=np.random.default_rng(seed)
    def pick(a,b):
        return int(rng.integers(a,b+1))
    i=LANGS.index(lang)
    code=2 if i==2 else pick(0,1)
    phase,place,ticket,clock=case
    rows=dict(phase=WORDS[phase][i],place=place or WORDS['hidden'][i],
              ticket=ticket,time=clock,action=WORDS['unobserved'][i],
              queue=str(pick(1100,9899)),other=WORDS['done'][i],past=PLACES[pick(0,2)])
    if defect=='done':
        rows['action']=WORDS['done'][i]
    if defect in ('O','I','S'):
        rows['ticket']=defect+'458'
    if defect=='missing':
        del rows['action']
    labels=list(rows)
    rng.shuffle(labels)
    across=layout=='across'
    cols=pick(1,2) if across else pick(2,3)
    cellw=pick(443,486) if across else pick(238,286)
    dy=pick(65,82) if across else pick(100,114)
    margin=pick(20,35)
    H=2*margin+dy*((len(rows)+cols-1)//cols)
    W=2*margin+cols*cellw
    if pick(0,1):
        bg=(226,232,240)
        surface=(247,250,254)
        inks=[(32,50,69),(25,64,79)]
    else:
        bg=(22,24,28)
        surface=(37,40,49)
        inks=[(218,229,242),(200,236,247)]
    image=Image.new('RGB',(W,H),bg)
    brush=ImageDraw.Draw(image)
    for j,k in enumerate(labels):
        left=margin+cellw*(j%cols)
        top=margin+dy*(j//cols)
        brush.rectangle((left+4,top+3,left+cellw-5,top+dy-4),fill=surface)
        x=left+pick(12,24)
        a=font(code,pick(18,24))
        b=font(code,pick(21,28))
        name=CAPTIONS[k][i]
        if across:
            y=top+dy//2+pick(-2,2)
            xb=left+pick(159,191)
            yb=y+pick(-2,2)
        else:
            y=top+pick(23,29)
            xb=x+pick(-5,5)
            yb=top+dy-pick(23,30)
        brush.text((x,y),name,fill=inks[pick(0,1)],font=a,anchor='lm')
        brush.text((xb,yb),rows[k],fill=inks[pick(0,1)],font=b,anchor='lm')
    return np.asarray(image).copy()
