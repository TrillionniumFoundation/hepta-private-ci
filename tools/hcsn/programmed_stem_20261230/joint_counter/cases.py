"""New procedures. Labels and group indices are not visible to the receiver."""
from dataclasses import dataclass
import numpy as np

@dataclass(frozen=True)
class Task:
    kind:int
    rate:int
    periods:int
    cap:int

    def text(self):
        ratio=self.kind>=2
        mode='等比' if ratio else '等差'
        name='公比' if ratio else '公差'
        target=('a_'+str(self.periods) if self.kind%2 else '前'+str(self.periods)+'项和')
        return f'{mode}数列，首项为□，{name}为{self.rate}，求{target}。限额{self.cap}。'

    def exact(self,x):
        # Benchmark only. App and bank implement distinct arithmetic routes.
        d,n=self.rate,self.periods
        if self.kind==0:
            return x*n+d*n*(n-1)//2
        if self.kind==1:
            return x+(n-1)*d
        if self.kind==2:
            return x*(d**n-1)//(d-1)
        return x*d**(n-1)


def tasks(count,seed):
    rng=np.random.default_rng(seed)
    for k in range(count):
        yield Task(k%4,int(rng.integers(1+(k%4>=2),4)),
                   int(rng.integers(2,7)),int(rng.choice([24,99,149,399,3999])))


def display_digits():
    # Generated stencil stimuli. No transfer of the reader's 33 centrelines.
    rng=np.random.default_rng(74905)
    ids=rng.permutation(np.arange(320)%10)
    shapes=['abcefg','cf','acdeg','acdfg','bcdf','abdfg','abdefg','acf','abcdefg','abcdfg']
    endpoints=[(2,1,12,1),(2,1,2,7.5),(12,1,12,7.5),(2,7.5,12,7.5),
               (2,7.5,2,14),(12,7.5,12,14),(2,14,12,14)]
    out=[]
    for digit in ids:
        yy,xx=np.mgrid[:16,:15].astype(float)
        xx+=rng.uniform(-.22,.22)*(yy-7.5)
        dist=np.full_like(xx,100.)
        for seg in shapes[digit]:
            a,b,x,y=endpoints[ord(seg)-97]
            dist=np.minimum(dist,np.hypot(xx-xx.clip(a,x),yy-yy.clip(b,y)))
        ink=np.clip(.5+rng.uniform(1.1,1.8)-dist,0.,1.)
        ink+=rng.normal(0,.038,ink.shape)
        out.append(np.rint(ink*6).clip(0,6).astype('u1'))
    return out,ids


def pools():
    from replay import batch
    for name,(images,y),seed in [('historical',batch('held'),5801),('stencil',display_digits(),5802)]:
        yield name,images,list(tasks(len(images),seed)),list(map(int,y))
