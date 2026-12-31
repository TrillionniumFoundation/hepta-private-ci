"""Pixel-only draft observer. Inputs are bounded PNG byte arrays, never a task ID or role.
The sole font dependency is public DejaVu Sans Mono at the published em size.
"""
from functools import lru_cache
import io,sys,json,struct,os
import numpy as np
from PIL import Image,ImageFont,ImageDraw

ALPHABET='ABCDEFGHIJKLMNOPQRSTUVWXYZ'
KEYS=set('COUNT SIZE TOPPING STYLE AMOUNT DRINK PACK VOLUME OMIT SAVE UNDO CLEAR'.split())
FONT=os.environ.get('DRAFT_FONT','/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf')
def need(ok):
    if not ok:raise ValueError('unreadable')
def runs(v):
    edge=np.flatnonzero(np.diff(np.r_[0,v.astype(np.int8),0]))
    return [(int(a),int(b))for a,b in edge.reshape(-1,2)]
def center(x):
    y,v=np.nonzero(x)
    need(len(y)>7)
    sub=x[y.min():y.max()+1,v.min():v.max()+1]
    h,w=sub.shape
    need(9<=h<=24 and 1<=w<=17)
    z=np.zeros((28,20),dtype='float32')
    a,b=(28-h)//2,(20-w)//2
    z[a:a+h,b:b+w]=sub
    return z
@lru_cache(1)
def basis():
    font=ImageFont.truetype(FONT,24)
    rows=[]
    for c in ALPHABET:
        canvas=Image.new('L',(36,36))
        ImageDraw.Draw(canvas).text((6,0),c,font=font,fill=255)
        q=center(np.asarray(canvas)>115)
        rows.extend(np.roll(q,(dy,dx),axis=(0,1)).ravel()for dy in range(-1,2)for dx in range(-1,2))
    m=np.stack(rows)
    return m/np.linalg.norm(m,axis=1,keepdims=True)
@lru_cache(2048)
def symbol(bitmap):
    q=center(np.frombuffer(bitmap,dtype=np.bool_).reshape(-1,16)).ravel()
    s=(basis()@q/np.linalg.norm(q)).reshape(26,-1).max(axis=1)
    ids=np.argsort(s)
    need(s[ids[-1]]>.69 and s[ids[-1]]-s[ids[-2]]>.018)
    return ALPHABET[ids[-1]]
def label(z):
    ink=z[:,:,0].astype(np.uint16)+z[:,:,1]+z[:,:,2]<357
    # Fixed 16px character pitch, recover optical line position only from the panel's bright plate.
    ink=ink[2:-2,8:8+8*16]
    need(ink.shape[1]==128)
    result='';gap=False
    for i in range(8):
        block=ink[:,i*16:i*16+16]
        if block.sum()<=3:
            gap=True;continue
        need(not gap)
        result+=symbol(block.tobytes())
    need(result)
    return result
def observe(raw):
    need(40<len(raw)<1000000 and raw[:8]==b'\x89PNG\r\n\x1a\n')
    im=Image.open(io.BytesIO(raw))
    need(im.format=='PNG'and 520<=im.width<=860 and 242<=im.height<=520)
    im.load();rgb=np.asarray(im.convert('RGB'))
    # Connected projections, independent of button positions, order and fill hue.
    mask=rgb.min(axis=2)>155
    bands=[]
    dense=mask.sum(axis=1)>260
    # Close only internal thin holes caused by dark glyph strokes.
    # Smaller than the public six-pixel minimum gap. Keep the original plate checks.
    for start,stop in runs(~dense):
        if start>0 and stop<len(dense) and stop-start<=4:dense[start:stop]=True
    for y,b in runs(dense):
        if b-y<24:continue
        need(34<=b-y<=48)
        boxes=[]
        for x,r in runs(mask[y:b].sum(axis=0)>(b-y)*.32):
            need(137<=r-x<=193)
            boxes.append((label(rgb[y:b,x:r]),[(x+r)//2,(y+b)//2]))
        bands.append(boxes)
    need([len(x)for x in bands]==[3,4,4,4])
    phase,role,word=(v for v,p in bands[0])
    places={v:p for row in bands[1:]for v,p in row}
    need(set(places)==KEYS)
    need(phase in ('EMPTY','STAGED','DRAFT'))
    need(role in KEYS-{'SAVE','CLEAR','UNDO'}or role=='NONE')
    need((phase=='EMPTY')==(role=='NONE')==(word=='NONE'))
    return [phase,role,word,places]
def receive(n):
    b=sys.stdin.buffer.read(n)
    if len(b)!=n:raise EOFError
    return b
def serve():
    while True:
        try:
            n=struct.unpack('>I',receive(4))[0]
            if not 1<=n<=1000000:return
            b=receive(n)
        except EOFError:return
        try:z=observe(b)
        except Exception:z=None
        sys.stdout.write(json.dumps(z,separators=(',',':'))+'\n')
        sys.stdout.flush()
if __name__=='__main__':serve()
