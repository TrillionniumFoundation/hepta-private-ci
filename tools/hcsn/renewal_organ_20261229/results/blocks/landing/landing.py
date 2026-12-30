"""Stateless Q8 post-projection for single movable points, no scene labels."""
import math
from numbers import Real
SCALE=256
OUTER=16*SCALE
LIMITS=((-OUTER,OUTER),)*3
MODES=('nearest','slide','half','local','tick')
def validate(board,side,cmd):
    def finite(y):
        return isinstance(y,Real)and not isinstance(y,bool) and math.isfinite(y)
    if not finite(side)or not 0<side<2 or .9*side==0:raise ValueError('invalid side')
    if len(cmd)!=4 or type(cmd[0])is not int or not 0<=cmd[0]<len(board):raise ValueError('slot')
    if not all(finite(v)and abs(v)<=16 for v in cmd[1:]):raise ValueError('point')
    if len(board)<2 or not all(len(row)==3 and all(finite(a)for a in row)for row in board):
        raise ValueError('board')
def collision(board,side,cmd):
    return any(j!=cmd[0] and max(abs(a-b)for a,b in zip(row,cmd[1:]))<.9*side
               for j,row in enumerate(board))
def indices(s,lo,hi,radius):
    # First integer with (t/256-s)>-radius, and first with (t/256-s)>=radius.
    a,b=lo,hi+1
    while a<b:
        m=(a+b)//2
        if m/256-s<=-radius:a=m+1
        else:b=m
    left=a
    b=hi+1
    while a<b:
        m=(a+b)//2
        if m/256-s<radius:a=m+1
        else:b=m
    return (left,a-1)
def pack(board,side,slot,p,bounds):
    box=[]
    coords=[{min(max(x,lo),hi)}for x,(lo,hi)in zip(p,bounds)]
    for j,row in enumerate(board):
        if j==slot:continue
        iv=tuple(indices(x,*b,.9*side)for x,b in zip(row,bounds))
        if any(lo>hi for lo,hi in iv):continue
        for (a,b),(l,r),col in zip(iv,bounds,coords):
            if a>l:col.add(a-1)
            if b<r:col.add(b+1)
        box.append(tuple(i for t in iv for i in t))
    dims=[tuple(sorted(c,key=lambda r:(abs(r-x),r)))for c,x in zip(coords,p)]
    return tuple(p),tuple(dims),tuple(sorted(set(box)))
def fallback(p,dims,boxes):
    qx,qy,qz=p
    X,Y,Z=dims
    best=1<<40
    target=None
    for y in Y:
        dy=(y-qy)**2
        if dy>=best:break
        for x in X:
            dxy=dy+(x-qx)**2
            if dxy>=best:break
            for z in Z:
                cost=dxy+(z-qz)**2
                if cost>=best:break
                if not any(a<=x<=b and c<=y<=d and e<=z<=f for a,b,c,d,e,f in boxes):
                    best=cost;target=(x,y,z)
                    break
    return None if target is None else (best,target)
def project(board,side,cmd,mode='local',engine=None,bounds=LIMITS):
    """Return status and proposed command. Only 'fixed' authorizes a changed landing.
    bounds is a closed box of integer Q8 ticks, not scene units.
    """
    if mode not in MODES:raise ValueError('mode')
    validate(board,side,cmd)
    if len(bounds)!=3 or not all(len(iv)==2 and all(type(t)is int for t in iv)
            and -OUTER<=iv[0]<=iv[1]<=OUTER for iv in bounds):raise ValueError('bounds')
    old=list(cmd);i=old[0]
    if not collision(board,side,old):return dict(status='clear',cmd=old,d2=0)
    if any(float(x)*SCALE!=round(x*SCALE)for x in old[1:]):return dict(status='not_q8',cmd=old,d2=None)
    p=tuple(round(x*SCALE)for x in old[1:])
    if mode=='slide':
        if not bounds[1][0]<=p[1]<=bounds[1][1]:return dict(status='no_grid',cmd=old,d2=None)
        bounds=(bounds[0],(p[1],p[1]),bounds[2])
    search=fallback if engine is None else engine
    best=search(*pack(board,side,i,p,bounds))
    if best is None:return dict(status='no_grid',cmd=old,d2=None)
    d2,q=best
    if type(d2)is not int or len(q)!=3 or not all(type(v)is int and l<=v<=h for v,(l,h)in zip(q,bounds)):
        return dict(status='check_failed',cmd=old,d2=None)
    result=[i]+[v/SCALE for v in q]
    if d2!=sum((v-w)**2 for v,w in zip(q,p)) or collision(board,side,result):
        return dict(status='check_failed',cmd=old,d2=None)
    # Exact rational comparison against the binary64 side value at the caller.
    n,d=float(side).as_integer_ratio()
    cap={'half':2,'local':8}.get(mode)
    if (cap and d2*(cap*d)**2>(SCALE*n)**2) or (mode=='tick' and d2>1):
        return dict(status='over_budget',cmd=old,d2=d2)
    return dict(status='fixed',cmd=result,d2=d2)
def repair(board,side,cmd,mode='local',engine=None):
    return project(board,side,cmd,mode,engine)['cmd']

