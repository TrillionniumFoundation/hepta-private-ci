"""Synthetic dual observation producer. This file is never imported by a reader."""
from functools import lru_cache
from hashlib import sha256
import os
from pathlib import Path
import sys
import json
import numpy as np
from PIL import Image,ImageFont,ImageDraw,ImageFilter

HERE=Path(__file__).resolve().parent
F=Path(os.environ['FONTROOT'])/'truetype'
FACES={'dev':['dejavu/DejaVuSerif.ttf','liberation/LiberationMono-Bold.ttf'],
       'held':['freefont/FreeSerif.ttf','liberation/LiberationSerif-Italic.ttf',
               'lato/Lato-Bold.ttf','dejavu/DejaVuSansMono-BoldOblique.ttf']}
PARAM={'dev':(120,10582),'held':(480,49136)}


def create(split):
    n,seed=PARAM[split]
    streams=[np.random.default_rng(s) for s in np.random.SeedSequence(seed).spawn(10)]
    scene,tagger,rules,family=streams[:4]
    # Integrating the occupancy probability from 0 to 1 makes all ten totals equiprobable.
    trays=scene.random((n,9))<scene.random((n,1))
    alternate=trays.copy()
    j=scene.integers(0,9,n)
    alternate[np.arange(n),j]=~alternate[np.arange(n),j]
    tags=tagger.permutation(np.arange(1,4096))[:n]
    order=family.integers(0,len(FACES[split]),n)
    terms=[]
    for _ in range(n):
        d=int(rules.integers(1,4))
        periods=int(rules.integers(2,7))
        cap=int(rules.choice([13,27,45,99,99]))
        periods_text='前'+str(periods)+'项和' if rules.random()<.5 else 'a_'+str(periods)
        terms.append(f'等差数列，首项为□，公差为{d}，求{periods_text}。限额{cap}。')
    readings=dict(tag=tags.astype('<i4'),query=np.array(terms))
    for key,surface,which,rng in (
      ('a',numeral,trays,streams[4]),('b',rack,trays,streams[5]),
      ('again',numeral,trays,streams[6]),('shiftA',numeral,alternate,streams[7]),
      ('shiftB',rack,alternate,streams[8]),('rough',noisy,trays,streams[9])):
        readings[key]=np.stack([surface(m,int(tag),FACES[split][f],rng)
                                for m,tag,f in zip(which,tags,order,strict=True)])
    return readings,trays,alternate,order


def stamp(tag,rng):
    board=np.full((32,32),21.,float)
    for j in range(12):
        code=(tag>>j)&1
        x=4+2*j
        for bit in (0,1):
            board[2+2*bit:4+2*bit,x:x+2]=rng.uniform(214,255) if bit==code else rng.uniform(1,42)
    return board


@lru_cache(None)
def font(face):
    return ImageFont.truetype(str(F/face),64)


def numeral(mask,tag,face,rng):
    # Counter A first totals illuminated levers, then paints a single text glyph.
    key=str(sum(bool(bit) for bit in mask))
    board=stamp(tag,rng)
    image=Image.new('L',(128,128))
    ImageDraw.Draw(image).text((64,64),key,font=font(face),anchor='mm',fill=255,
                               stroke_width=int(rng.integers(0,3)))
    image=image.rotate(float(rng.uniform(-8,8)),resample=Image.Resampling.BILINEAR)
    image=image.crop(image.getbbox()).filter(ImageFilter.GaussianBlur(float(rng.uniform(.1,1.5))))
    patch=np.asarray(image.resize((15,16),Image.Resampling.BILINEAR),'f8')
    board[10:26,8:23]=patch+rng.normal(0,9,patch.shape)
    return np.rint(board).clip(0,255).astype('u1')


def rack(mask,tag,face,rng,weak=False):
    # Counter B sees nine individual levers only. No total, glyph, answer or font is used.
    board=stamp(tag,rng)
    for k,bit in enumerate(mask):
        y,x=8+8*(k//3),4+8*(k%3)
        yy,xx=np.mgrid[:8,:8]-3.5
        bend=rng.uniform(.32,1.15)*(1 if bit else -1)
        if weak:
            bend+=rng.normal(0,.53)
        yy=yy-rng.uniform(-.55,.55)
        xx=xx-rng.uniform(-.9,.9)
        dist=np.hypot((xx-bend*yy)/np.sqrt(1+bend*bend),np.maximum(0,np.abs(yy)-2.6))
        m=(rng.uniform(1.18,1.92)-dist).clip(0,1)
        board[y:y+8,x:x+8]=rng.uniform(2,36)+rng.uniform(146,224)*m
    board[8:]+=rng.normal(0,39 if weak else 13,(24,32))
    return np.rint(board).clip(0,255).astype('u1')


def noisy(mask,tag,face,rng):
    return rack(mask,tag,face,rng,True)


def publish(split):
    # Persist sensor planes, public challenge and rule only. No inventory, target or class.
    records,_,_,_=create(split)
    out=HERE/'.scratch'
    out.mkdir(exist_ok=True)
    with (out/(split+'.npz')).open('wb') as f:
        np.savez(f,**records)
    return dict(split=split,n=len(records['a']),
                sources={k:sha256(x.tobytes()).hexdigest() for k,x in records.items()},
                fonts={f:sha256((F/f).read_bytes()).hexdigest() for f in FACES[split]})


if __name__=='__main__':
    print(json.dumps(publish(sys.argv[1]),sort_keys=True,indent=1))
