"""Optional controlled glyph redesign. Runs on the CPU, not in the phone trial."""
from PIL import Image,ImageDraw
from itertools import combinations,product
from collections import Counter
import json
M=(63,6,91,79,102,109,125)
TRAIL=(0,0,1,2,3,0,3)
def words(bits):return [m+128*k for m,k in zip(M,bits)]
def score(a):
    d=[(x^y).bit_count()for x,y in combinations(words(a),2)]
    if min(d)<3:return None
    imbalance=sum(abs(7-2*sum((k>>i)&1 for k in a))for i in (0,1))
    return d.count(3),imbalance,a
def exhaustive():
    options=[]
    for width in range(3):
        ok=[t for a in product(range(1<<width),repeat=7) if (t:=score(a))]
        options.append(len(ok))
    if options!=[0,0,1296]or min(ok)!=(3,2,TRAIL):raise ValueError('not the selected design')
    return dict(valid_assignments=options,selected=TRAIL,minimum_distance=3,minimum_distance_pairs=3)
C=words(TRAIL)
def apply(v):
    # Nine signed samples are linearly scored against seven direct weight columns.
    logits=[sum((1 if (v>>k)&1 else -1)*(1 if (q>>k)&1 else -1)for k in range(9))for q in C]
    return logits.index(max(logits))if max(logits)>=7 else -1
def paint(v,size):
    lines=((26,16,74,16),(74,16,74,50),(74,50,74,84),(26,84,74,84),
           (26,50,26,84),(26,16,26,50),(26,50,74,50))
    im=Image.new('RGB',(400,400),(131,78,210))
    p=ImageDraw.Draw(im)
    for k,L in enumerate(lines):
        if v&(1<<k):p.line([4*x for x in L],fill='white',width=38)
    for k,c in enumerate([8,92],7):
        if v&(1<<k):p.ellipse([4*c-19,181,4*c+19,219],fill='white')
    return im.resize(size,resample=Image.Resampling.LANCZOS)
def sample(im):
    w,h=im.size
    bits=0
    for k,(a,b)in enumerate(((50,16),(74,33),(74,67),(50,84),(26,67),(26,33),(50,50),(8,50),(92,50))):
        i,j=round((w-1)*a/100),round((h-1)*b/100)
        if sum(sum(im.getpixel((i+u,j+v)))>670 for u in [-1,0,1]for v in [-1,0,1])>=6:
            bits|=1<<k
    return bits
def run():
    out={}
    for flips in range(3):
        t=Counter(correct=0,decline=0,wrong=0)
        for n,q in enumerate(C):
            for positions in combinations(range(9),flips):
                v=q^sum(1<<k for k in positions)
                for size in [(88,99),(92,99),(103,104)]:
                    x=sample(paint(v,size))
                    if x!=v:raise ValueError('raster aliasing')
                    pred=apply(x)
                    t['correct'if pred==n else 'decline'if pred<0 else 'wrong']+=1
        out[flips]=dict(t)
    if out[1]['correct']!=189 or out[2]['wrong']!=54:raise ValueError('distance')
    return dict(cpu_only=True,phone_integration=False,design=exhaustive(),rendered_for_three_sizes=out)
if __name__=='__main__':print(json.dumps(run(),sort_keys=True))
