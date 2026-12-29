"""Fixed synthetic contexts and native HIA encodings, independent of any outcomes."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
SRC=HERE.parent/'causal_stem_20261229'
ARTIFACTS={'0.1B':'41a03b8bef369ba16e43e6dad44727caeef4a1c9032c6af6cbe34ba7c789b58c',
           '0.5B':'9608726242d8ed2666b0bb22767d1b50e2ca80a7b7502e21bf3a11715437fb32',
           '1B':'a70b49f54a0c117c788e6109436ec5736b17eccb4a3e4fcd4e16a0aa18c94304'}
FILES={'stem.py':'4b022b2287d34e19db6cb57604ebe4563e519f546c6a117ecd7b2c0e23de2239',
       'native.py':'982e6ba4809b5c7b908f020c7384f3180d95baa466fb6c7a8d3c74f65b4ad448',
       'program.py':'2babefab3770c7c192207dbd0fadead17fb2ca9f039989e125f9ce078a3db202',
       'protected.py':'f5d72ffb06c08edce93fd30748f5f1deb87b562d89cd7d2e3f012d05cc9456fd',
       'constrained.py':'bf38b2f262ccef005539bafd4d0c824a7bc8842cb36b0d553aa2e13096e3c3d4',
       'q24_renewal.hepta':'3c31f98105b538d1b6f680d5f2fb0926b4abca0cb984250a503898bf736ff63f'}
for name,expected in FILES.items():
    if sha256((SRC/name).read_bytes()).hexdigest()!=expected:
        raise ValueError('source identity '+name)
sys.path.insert(0,str(SRC))
from native import Native
from program import episodes, prompts, pick
from stem import Stem,check,digest

N=160
RADIUS=1.
TOL=2e-5
GAMMA=1000.
ORDER=('edits','keep','background','far','collision','near')
LENGTHS=(N,24,96,N,N,N)


def cases():
    x,k,b,z,c=[episodes(841901+i,n,4) for i,n in enumerate(LENGTHS[:-1])]
    x[80:,-1]=x[:80,-1]
    c[:,-1]=x[:,-1]
    near=x.copy()
    v=near[:,-1,8]
    v-=np.sign(v)*np.minimum(.001,np.abs(v))
    a=np.concatenate((x,k,b,z,c,near))
    check(len(set(row.tobytes() for row in a))==len(a),'duplicate trajectory')
    check(len(set(row.tobytes() for row in x[:,-1]))==80,'frame collisions')
    return a


def offsets():
    row=np.arange(N)
    sign=np.where(row%3==0,-1.,1.)*np.where(row<80,1.,-1.)
    sign[80:]=-sign[:80]
    delta=np.zeros((N,8))
    delta[row,row%4]=.12*sign
    delta[row,4+(row//4)%4]=-.12*sign
    check(np.array_equal(delta[:80],-delta[80:]),'opposed pair')
    return delta


def supplied(size):
    file=SRC/'results'/size/'weights.npz'
    check(sha256(file.read_bytes()).hexdigest()==ARTIFACTS[size],'weight parent')
    m=Stem.load(file)
    check(m.preset==size and m.gain==.25 and m.head.shape==(28,m.d+1),'profile')
    return m


def split(a):
    return dict(zip(ORDER,np.split(a,np.cumsum(LENGTHS)[:-1]),strict=True))


def encode(size,path):
    m=supplied(size)
    x=cases()
    with TemporaryDirectory(dir=HERE) as tmp:
        native=Native(tmp)
        pieces=[]
        for a in np.split(x,4):
            keys,_=m.run(a,native=native)
            pieces.append(keys[:,-1].copy())
        h=np.concatenate(pieces)
        probe=m.run(prompts()[:,:2],native=native)[0][:64].copy()
    info=dict(archive=ARTIFACTS[size],head=digest(m.head),requests=digest(x),keys=digest(h),
              impulses=digest(probe),delta=digest(offsets()),native=native.report,
              profile=size,width=m.d+1,episodes=len(x),batch=len(x)//4,observations=len(x)*4+65*2)
    with path.open('xb') as file:
        np.savez_compressed(file,h=h,impulses=probe,metadata=json.dumps(info,sort_keys=True))
    print(size,'encoded',digest(h),flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('directory',type=Path)
    ap.add_argument('sizes',nargs='*')
    args=ap.parse_args()
    args.directory.mkdir(exist_ok=True)
    for size in args.sizes or ARTIFACTS:
        encode(size,args.directory/(size+'.npz'))
