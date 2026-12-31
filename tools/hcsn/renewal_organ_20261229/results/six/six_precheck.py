"""Synthetic only. Pass resource root, with folders as named in FREEZE_ZH.md."""
from pathlib import Path
import sys
d=Path(__file__).resolve().parent
sys.path[:0]=[str(d),str(d/'review'),str(d.parent/'lombard')]
folder=Path(sys.argv[1])
from six_blind import load,classify,ARMS
from six_judge import verify,score
import numpy as np
child,weights=load(folder,d/'child_core.json',folder/'six32heads1',folder/'six32duration1',ARMS)
f=np.random.default_rng(32).integers(-2700,2700,(390,31),dtype='<i2')
t=np.array([0,0,132,390],'<i4')
y,cost=classify(f,t,child,weights,ARMS)
for i,(s,e) in enumerate(zip(t,t[1:])):
    yi,_=classify(f[s:e],np.array([0,e-s],'<i4'),child,weights,ARMS)
    assert all(np.array_equal(y[k][i],yi[k][0])for k in y)
print("batch consistency and empty",len(y),flush=True)
def rows(who,a,b):
    return [[who,m,1,2,3,4,5,3] for m,n in enumerate([a,b])for _ in range(n)]
test=np.array(sum([rows(j*5,50,50)for j in range(11)]+[rows(j*5+1,50,50)for j in range(8)]+[rows(41,20,30),rows(46,40,50)],[]))
dev=np.array(sum([rows(5*j+i,50,50)for i in (2,3,4)for j in range(11)if not(i==4 and j==10)]+[rows(54,51,49)],[]))
p={k:test[:,2:].copy()for k in ARMS}
for i,k in enumerate(ARMS):p[k][::i+2]=-1
test[::137,2:]=-1
z=score(test,p,dev,'ediff4','hdiff4')
print('check',len(verify(test,p,z)),flush=True)
