"""Chosen before the bivariate polynomial runs. No changes to R9 or R10."""
from pathlib import Path
from fractions import Fraction as F
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r10_load import receipt,DATA
from r10_release import a,c,j,f,edge,source,need,sha
N=64
BOX=((F(3,4),F(17,20)),(F(1,10),F(3,10)))
GOAL='strict expected improvement and conditional loss below 1/1000 for every fixed p,h,initial prior'
GRID=((80,18),(80,125/10),(80,25),(76,12),(84,28),(90,18),(80,5),(80,38),(80,50),(50,18),(20,18))
LOOKS=tuple(64<<j for j in range(12))
def main():
    z=receipt()
    need(z['before']==source()['after'],'fields')
    picks=z['changed'][0]
    prior=set(source()['picks'][0])
    B=c.bits(f.origin()[-1])
    tags={i:(*f.key(N,i),int(f.lift(N,B,i)^(i in prior)))for i in picks}
    _,o,n=c.p.cases()[0]
    signs=n.boxes()[0]
    for i,(cc,g,q,z,b)in tags.items():
        words=[w for w in range(65536)if w%128==z and w.bit_count()==q]
        print(i,tags[i],[sum(int(signs[t]==x)for t in words)for x in (-1,0,1)],flush=True)
    return tags
if __name__=='__main__':main()
