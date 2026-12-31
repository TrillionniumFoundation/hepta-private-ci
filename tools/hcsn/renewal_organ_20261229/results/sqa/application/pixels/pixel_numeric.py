"""Independent integer and antialiased glyph controls. No Android interaction."""
import json,itertools,random
from PIL import Image,ImageDraw
Q=1<<38
def require(x):
    if not x:raise ValueError('numerical mismatch')
def clock(a,b,delay):
    fast=[0]*7;slow=[0]*7
    for code in [a,b]+[-1]*delay:
        old=fast.copy()
        if code!=-1:
            fast=[(x+3*Q*(k==code))//4 for k,x in enumerate(old)]
            slow=[(x+3*y)//4 for x,y in zip(slow,old)]
        else:
            fast=[x*7//8 for x in fast]
            slow=[x*31//32 for x in slow]
    def read(p):
        z=[i for i,x in enumerate(p)if x>Q//4]
        return z[0]if len(z)==1 else -1
    return read(slow),read(fast)
def probe():
    count=0;latency=[]
    for d in range(33):
        first=last=exact=0
        for a,b in itertools.permutations(range(7),2):
            x,y=clock(a,b,d)
            first+=x==a;last+=y==b;exact+=(x,y)==(a,b);count+=1
        latency.append((first,last,exact))
    need=[max(i for i,v in enumerate(latency)if v[j]==42)for j in range(3)]
    require(need==[25,8,8])
    require(all(l[2]==0 for l in latency[9:]))
    return dict(pairs=42,delays=33,observations=count,slow_retained_through=need[0],
                fast_retained_through=need[1],joint_retained_through=need[2],
                joint_exact_on_ninth_blank=latency[9][2])
DRAW=('abcdef','bc','abdeg','abcdg','bcfg','acdfg','acdefg','abcefg','bcdef')
MASK=(63,6,91,79,102,109,125,119,62)
PROBES=((50,16),(74,33),(74,67),(50,84),(26,67),(26,33),(50,50))
def glyph(i,w,h,col):
    k=4
    im=Image.new('RGB',(w*k,h*k),col)
    pen=ImageDraw.Draw(im)
    strokes=[(26,16,74,16),(74,16,74,50),(74,50,74,84),(26,84,74,84),
             (26,50,26,84),(26,16,26,50),(26,50,74,50)]
    for ch,(x,y,u,v)in zip('abcdefg',strokes):
        if ch in DRAW[i]:
            pen.line((x*w*k//100,y*h*k//100,u*w*k//100,v*h*k//100),fill='white',width=round(min(w,h)*k*.095))
    return im.resize((w,h),resample=Image.Resampling.LANCZOS)
def read(im,offset):
    w,h=im.size;m=0
    for k,(x,y)in enumerate(PROBES):
        i=round(x*(w-1)/100)+offset;j=round(y*(h-1)/100)
        votes=sum(sum(im.getpixel((i+a,j+b)))>670 for a in [-1,0,1]for b in [-1,0,1])
        if votes>=6:m+=1<<k
        elif votes>3:return -1
    return MASK.index(m)if m in MASK else -1
def images():
    rnd=random.Random(170427)
    totals={0:[0,0,0],8:[0,0,0]}
    for i in range(9):
        for col in [(34,110,206),(26,144,129),(222,98,45),(131,78,210)]:
            for _ in range(24):
                im=glyph(i,rnd.randrange(88,120),rnd.randrange(90,111),col)
                for offset,counts in totals.items():
                    r=read(im,offset)
                    counts[0 if r==i else 1 if r==-1 else 2]+=1
    return dict(order=['exact','refused','confusion'],centered=totals[0],crop_shifted_8px=totals[8])
if __name__=='__main__':
    print(json.dumps(dict(only_cpu=True,temporal=probe(),glyph=images()),sort_keys=True))
