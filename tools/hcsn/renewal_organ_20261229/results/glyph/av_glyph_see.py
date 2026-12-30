"""Independent fixed shape and topology observer for a two-panel board.
No renderer, font, vector data, calibration images, class hints or HTML metadata.
Input is solely uint8 RGB. A closed-set diagnostic, not a general vision model.
"""
import numpy as np

def crop(mask):
    y,x=np.nonzero(mask)
    if len(x)<60:return None
    return mask[y.min():y.max()+1,x.min():x.max()+1]
def grid(mask):
    h,w=mask.shape
    i=np.clip(np.floor((np.arange(48)+.5)*h/48).astype(int),0,h-1)
    j=np.clip(np.floor((np.arange(40)+.5)*w/40).astype(int),0,w-1)
    return mask[i[:,None],j]
def cavities(a):
    # Four-connected background components entirely enclosed by dark ink.
    blank=set(zip(*np.where(~a)))
    out=[]
    while blank:
        p=blank.pop()
        stack=[p];part=[];inside=True
        while stack:
            y,x=stack.pop();part.append((y,x))
            inside &= 0<y<47 and 0<x<39
            for b in ((y-1,x),(y+1,x),(y,x-1),(y,x+1)):
                if b in blank:blank.remove(b);stack.append(b)
        if inside and len(part)>59:
            out.append((len(part),float(np.mean(part,axis=0)[0])))
    return sorted(out,reverse=True)
def clothing(m):
    if m is None:return 10
    h,w=m.shape
    if h<15 or w<18:return 10
    a=grid(m)
    # Side view shoe/boot versus centered vertical garments.
    if w/h>1.35:
        return 5 if cavities(a) or a[:26].mean()<.38 else 7
    side=abs(a[:18,:20].mean()-a[:18,20:].mean())
    if side>.34:return 9
    if any(area>88 and y<14 for area,y in cavities(a)):return 8
    if w/h<.82 and a[-9:,17:23].mean()<.38:return 1
    if a[4:12].mean()<.50 and a[-7:].mean()>.68:return 3
    # Long loose sleeves occupy the outer bands in the lower half.
    long=(a[27:37,:7].mean()+a[27:37,-7:].mean())/2>.13
    placket=a[18:43,19:21].mean()<.63
    belt=a[22:30,12:28].mean(axis=1).min()<.22
    if long:return 4 if placket or belt else 2
    return 6 if placket else 0
def number(m):
    if m is None:return 10
    h,w=m.shape
    if h<16 or w<4:return 10
    a=grid(m);holes=cavities(a)
    if len(holes)>1:return 8
    if holes:
        _,y=holes[0]
        if y>27:return 6
        if y>19:return 0
        if a[24:37].mean(axis=1).max()>.86 and a[-6:].mean()<.55:return 4
        return 9
    if w/h<.44 or a[12:38,14:28].mean()>.68:return 1
    if a[:6].mean(axis=1).max()>.9 and a[-8:].mean()<.48:return 7
    if a[-7:].mean(axis=1).max()>.84:return 2
    if a[10:18,:14].mean()>a[10:18,26:].mean():return 5
    return 3
def panel(rgb):
    if rgb.shape!=(144,256,3) or rgb.dtype!=np.uint8:raise ValueError('shape')
    value=rgb.astype(float)@np.array([.2126,.7152,.0722])
    c=clothing(crop(value[:118,:129]<132))
    n=number(crop(value[:66,137:]<124))
    # Independent quantity cue: one orange dot per bin. No connectivity lookup.
    z=rgb[66:138,140:242].astype('i2')
    red=(z[:,:,0]-z[:,:,1]>74)&(z[:,:,2]<107)
    dots=sum(int(v.sum()>55)for line in np.array_split(red,3,axis=0)
             for v in np.array_split(line,3,axis=1))
    return c,n,dots
