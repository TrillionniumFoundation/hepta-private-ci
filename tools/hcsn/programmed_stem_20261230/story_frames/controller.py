"""Direct compilation of typed two-event action decisions into the five operation planes."""
import sys,math,json,base64,zlib
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'story_math'),str(D.parent)]
from head import OPS
from stem_capacity import bank
from split import h,pack
LAYERS,WIDTH=38,2560
def action(row,j):
    ask=j%8
    matched,unknown,doubt,chain=[bool(j&(1<<b)) for b in range(3,7)]
    if doubt:return 'stop'
    if row==0:
        if ask in (3,2):return 'diff'
        if ask==1:return 'add'
    if row==1:
        if ask==5:return 'add'
        if ask in (0,2,6):return 'diff'
    if row==2:
        if ask==5 or (ask==6 and unknown):return 'diff'
        if ask in (0,1,2):return 'add'
    if row==3 and ask!=1:return 'diff'
    if row in (4,5):
        if ask in (0,6):return 'diff'
        if ask==5:return 'add' if row==4 else 'diff'
        if ask==1 and row==5:return 'add'
    if row==6 and ask in (0,1,6):return 'mul'
    if row==7 and ask in (0,2,4,6,7):return 'div'
    if row==8 and ask==1:return 'add'
    return 'stop'
def labels(fn=action):
    return np.asarray([[OPS.index(fn(i,j)) for j in range(128)] for i in range(11)],dtype='u1')
def assign(ids):
    a,v=bank.compiler(WIDTH,LAYERS,11,'local')
    return np.stack([bank.assign(a,np.where(ids==k,1.,-1.),v) for k in range(5)])/np.float32(4096)
def run(w):
    b,g,s=bank.physical(bank.compile_layout(WIDTH,LAYERS,11),WIDTH,*bank.events(11))
    mix=np.repeat(b,128,axis=0)*np.tile(g,(11,1))
    score=((mix@w.reshape(5,-1).T)*(s*4096)).reshape(11,128,5)
    assert score.dtype==np.float32 and np.isfinite(score).all() and ((score>0).sum(2)==1).all()
    assert abs(score).min()>=.90
    return score.argmax(2).astype('u1'),dict(weight=h(w.tobytes()),min=float(abs(score).min()),read=h(score.tobytes()))
