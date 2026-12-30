"""Finite alphabet optical readout. Measurements only, no document text or labels."""
import os
import subprocess
import numpy as np

COLS=(0,3,4,5,6,7)
# Ten digits and D. Entries are tenths of dark area in 5 x 3 bins.
# Specified by hand with the four development rows. No 7 appears there.
INK=(
 (5,6,4, 6,0,6, 6,0,6, 6,0,6, 5,5,5),
 (6,7,0, 0,6,0, 0,6,0, 0,6,0, 6,9,6),
 (6,6,5, 0,0,6, 0,3,5, 2,6,0, 9,6,6),
 (5,6,5, 0,0,7, 2,6,5, 0,0,7, 5,6,5),
 (0,6,4, 2,5,4, 5,2,4, 6,6,7, 0,2,4),
 (7,6,3, 7,3,0, 2,3,7, 0,0,7, 6,6,5),
 (4,6,4, 6,2,0, 9,4,7, 6,0,7, 5,5,6),
 (6,6,8, 0,1,6, 0,5,2, 2,5,0, 5,2,0),
 (5,5,5, 6,0,6, 5,6,5, 6,0,6, 6,5,6),
 (5,5,4, 6,0,6, 6,3,9, 0,2,6, 4,6,3),
 (8,5,3, 5,0,5, 5,0,5, 5,0,6, 8,6,3))
P=np.array([list(x)+[9 if i==10 else 6] for i,x in enumerate(INK)],dtype=np.float64)
W=2*P
B=-np.sum(P*P,axis=1)

def glyph(g):
    h,w=g.shape
    if 2*h<w and g.mean()>=0.7:
        return '-'
    if h>=4*w and not g[h//3:2*h//3].any() and min(g[:h//3].mean(),g[-(h//3):].mean())>0.25:
        return ':'
    if h<8 or w<5 or not 0.35<=w/h<=1.03:
        return '?'
    v=np.array([10*t.mean() for band in np.array_split(g,5)
                for t in np.array_split(band,3,axis=1)]+[10*w/h])
    logit=W@v+B
    i,j=np.argsort(-logit)[:2]
    if v@v-logit[i]>85 or logit[i]-logit[j]<3:
        return '?'
    return '0123456789D'[i]

def read(im):
    if im.dtype!=np.uint8 or im.ndim!=2:
        raise ValueError('native grayscale required')
    ink=im<128
    xs=np.where(ink.any(axis=0))[0]
    if not len(xs):
        return '?'
    out=''
    for x in np.split(xs,np.where(np.diff(xs)>1)[0]+1):
        rows=np.where(ink[:,x].any(axis=1))[0]
        out+=glyph(ink[rows[0]:rows[-1]+1,x[0]:x[-1]+1])
    return out

def standard(pix):
    cmd=['tesseract','stdin','stdout','-l','eng','--psm','7','-c',
         'tessedit_char_whitelist=D0123456789-:']
    p=subprocess.run(cmd,input=pix.tobytes('png'),capture_output=True,
                     env=dict(os.environ,OMP_THREAD_LIMIT='1'),check=True,timeout=12)
    return p.stdout.decode('utf-8').strip() or '?'

def read_page(page,cells,zoom,baseline):
    import fitz
    direct,ocr=[],[]
    for row in cells[1:]:
        a,b=[],[]
        for c in COLS:
            x,y,r,t=row[c]
            pix=page.get_pixmap(matrix=fitz.Matrix(zoom,zoom),clip=fitz.Rect(x+2,y+2,r-2,t-2),
                                colorspace=fitz.csGRAY,alpha=False)
            a.append(read(np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width)))
            if baseline:
                b.append(standard(pix))
        direct.append(a)
        if baseline:
            ocr.append(b)
    return direct,ocr
