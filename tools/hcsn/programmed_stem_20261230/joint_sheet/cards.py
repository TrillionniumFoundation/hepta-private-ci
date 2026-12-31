"""Independent synthetic raster cards. No formula, target quantity or file metadata."""
from io import BytesIO
from pathlib import Path
import sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'joint_signal'))
from observer import TABLE

# Item, first three daily demands in paper sheets, planning horizon, supply on hand.
LOTS=(
 ((11,3,7,11,6,32),(12,2,4,8,7,270),(13,8,11,14,8,148),
  (14,1,3,9,6,144),(15,9,14,19,7,100),(16,4,8,16,6,230)),
 ((21,3,9,27,6,245),(22,12,18,24,6,13),(23,6,12,24,7,800),
  (24,1,5,9,5,45),(25,2,6,18,7,2000),(26,4,7,10,8,116)))
WIDTHS=(2,3,3,3,1,4)
X=(30,104,204,304,406,480)


def source_digit(d):
    row=np.frombuffer(bytes.fromhex(TABLE[str(d)]),'u1')
    return ((row[:,None]>>np.arange(4,-1,-1))&1).astype(bool)


def png(rows,seed):
    out=Image.new('RGB',(596,310),'#f2f6fa')
    p=ImageDraw.Draw(out)
    main=ImageFont.load_default(size=18)
    small=ImageFont.load_default(size=12)
    p.rectangle((0,0,595,42),fill='#10324d')
    p.text((26,10),'PAPER LAB     /     MATERIAL STUDY',font=main,fill='#ffffff')
    for x,label in zip(X,('ITEM','DAY 1','DAY 2','DAY 3','DAYS','STOCK')):
        p.text((x,51),label,font=small,fill='#204358')
    for i in range(6):
        p.rectangle((16,70+37*i,579,104+37*i),fill='#ffffff')
    a=np.asarray(out).copy()
    rng=np.random.default_rng(seed)
    for i,row in enumerate(rows):
        for j,value in enumerate(row):
            digits=str(value).zfill(WIDTHS[j])
            if len(digits)!=WIDTHS[j]:
                raise ValueError('card dimensions')
            for k,d in enumerate(digits):
                x,y=X[j]+19*k,77+37*i
                mask=source_digit(d)
                crop=np.repeat(np.repeat(mask,3,0),3,1)
                # On one card invert one of each nine subpixels in every tile.
                if seed%2:
                    yy,xx=np.indices(mask.shape)
                    indexes=rng.integers(0,9,mask.shape)
                    crop[3*yy+indexes//3,3*xx+indexes%3]^=True
                a[y:y+21,x:x+15][crop]=(20,48,68)
    f=BytesIO()
    Image.fromarray(a).save(f,format='PNG')
    return f.getvalue()
