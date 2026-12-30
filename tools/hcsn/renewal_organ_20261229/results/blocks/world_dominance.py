"""Q8 distance dominance against one old ball or all board targets."""
from pathlib import Path
import math,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from safegrid import encode,Q,gap,E,Y,STEP,D,corners,limits,R2,H
from world_refine import possible,free,refine,propose,direct,q8
def reduced(da,db):
    # Minimum of ||a-t||^2 - ||b-t||^2 on the interval box for t.
    return sum(x*x-y*y-2*E*abs(x-y)for x,y in zip(da,db))
def dominates(old,new,mode='board'):
    a,b=encode(old),encode(new)
    if not a or not b or a[0]!=b[0]:return False
    if a==b:return True
    if mode=='board':targets=((-6,-6),(-6,6),(6,-6),(6,6))
    elif mode=='retained':targets=[(i,j)for i,j in corners(a)if limits(gap(a,i,j),False)[0]<=R2+H]
    else:raise ValueError('domain')
    return all(reduced(gap(a,i,j),gap(b,i,j))>=2*H for i,j in targets)
def clamp(row,old):
    if not possible(row):return old
    trial=[old[0],max(-1.,min(1.,old[1])),q8(.1),max(-1.,min(1.,old[3]))]
    if trial!=old and free(row,trial)and dominates(old,trial):return trial
    return old
def guarded(row,cmd,mode):
    old=direct(cmd)
    if not possible(row):return old
    if mode=='box':return clamp(row,old)
    if mode not in ('board','retained'):raise ValueError('mode')
    trial=propose(row,cmd,'loose',lambda a,b:dominates(a,b,mode))[0]
    return clamp(row,old)if trial==old else trial
