from pathlib import Path
import runpy,random
import numpy as np
P=Path(__file__).resolve().parent
vector=runpy.run_path(str(P/'vector501.py'))['vector']
c=runpy.run_path(str(P.parent/'work497/codec497.py'))
rng=random.Random(501)
count=0
for n in (4,16,128,2048,4096):
    for i in range(16):
        a=rng.randbytes(n)
        b=bytes(n) if i==1 else bytes([255])*n if i==2 else a if i==3 else rng.randbytes(n)
        if i in (1,2):a=bytes([255 if i==1 else 0])*n
        encoded=c['variants'](a,b)
        for k in range(5):
            if vector(np,[a],[(k,encoded[k])])!=b:raise ValueError((i,n,k))
            count+=1
        if vector(np,[a]*5,list(enumerate(encoded)))!=b*5:raise ValueError('mixed')
print(count,'single-piece and 80 mixed round trips',np.__version__)
