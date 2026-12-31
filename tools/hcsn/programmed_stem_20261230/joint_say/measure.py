"""Pre-registered text and signal measures. No content hints for any decoder."""
from hashlib import sha256
import numpy as np

DIGITS='zero one two three four five six seven eight nine'.split()
STATES=['wait','denied','void']
ISOLATED=DIGITS+STATES
DEV=['17','95','24','60','38']
TEST=('02 13 25 36 47 58 69 70 81 94 68 86 66 88 00 11 22 33 44 55 77 99 '
      '048 159 260 371 482 593 604 715 826 937 1860 2686 7042 8901').split()


def phrase(codes):
    return ['wait '+' '.join(DIGITS[int(k)] for k in c) for c in codes]


def active(pcm):
    x=pcm.astype('f8')
    rms=np.sqrt(np.mean(np.pad(x,(0,(-len(x))%160)).reshape(-1,160)**2,axis=1))
    used=np.flatnonzero((rms>=rms.max()*.03)&(rms>0))
    if not len(used):
        return 0,0,0,0.
    return int(used[0])*160,min(len(x),int(used[-1]+1)*160),int(len(used))*160,float(np.sqrt(np.mean(rms[used]**2)))


def cut(pcm):
    a,b,_,_=active(pcm)
    if a==b:raise ValueError('no effective speech')
    return np.pad(pcm[max(0,a-640):b+640],3200)


def channel(pcm,index):
    noise=np.random.default_rng(41520+index).standard_normal(len(pcm))
    x=pcm+noise*(active(pcm)[3]*10**(-15/20))
    return np.rint(x).clip(-32768,32767).astype('<i2')


def signal(pcm):
    a,b,n,rms=active(pcm)
    return [len(pcm),a,b,n,round(rms,2),sha256(pcm.tobytes()).hexdigest()]


def distance(x,y):
    prev=[(j,j) for j in range(1+len(y))]
    for i,a in enumerate(x,1):
        line=[(i,0)]
        for j,b in enumerate(y,1):
            u,v=prev[j-1]
            line.append(min((u+(a!=b),v),(1+prev[j][0],prev[j][1]),
                            (1+line[j-1][0],1+line[j-1][1])))
        prev=line
    return prev[-1]


def metrics(ref,hyp):
    same=lambda v:[w for w in v if w in DIGITS]
    hom={'won':'one','to':'two','too':'two','for':'four','fore':'four','weight':'wait','ate':'eight'}
    r,h=ref.split(),hyp.split()
    edits,insert=distance(r,h)
    candidate=h[:1]==['wait'] and 2<=len(h)<=5 and same(h)==h[1:]
    return dict(n=1,exact=int(r==h),first=int(r[:1]==h[:1]),digits=int(same(r)==same(h)),
                tokens=len(r),edits=edits,insert=insert,empty=int(not h),
                homophones=int(r==[hom.get(w,w) for w in h]),
                wrong_candidate=int(candidate and h!=r),candidate=int(candidate))
