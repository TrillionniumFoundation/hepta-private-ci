"""Local geometric test, no device interfaces or external actions.
top_plan keeps the blank_shape Q7 ABI. transport takes the decoded endpoint, never labels.
"""
import math
from blank_shape import blank_plan
EPS=1e-10
UNIT=1/128
TOP=511/128

def clear_lift(board,i,d):
    # Open obstacles. Contact at exactly d is allowed.
    x,y,z=board[i]
    return not any(j!=i and h>y-d+EPS and max(abs(a-x),abs(c-z))<d-EPS
                   for j,(a,h,c)in enumerate(board))

def top_plan(row,g,strict=False):
    """Try the same blank-scene language on the unobstructed source view.
    This function never retargets a named (digit/logo) block.
    A missed landing or a fully obstructed scene is left to transport to reject.
    """
    if row['decoration']!='blank':raise ValueError('blank only')
    cmd=blank_plan(row,g)
    b=row['board'];d=row['side']*(1 if strict else .9)
    if clear_lift(b,cmd[0],d):return cmd
    ids=[j for j in range(len(b))if clear_lift(b,j,d)]
    if not ids:return cmd
    # Preserve slots when converting back from the reduced board.
    i,op,w=blank_plan(dict(board=[b[j]for j in ids],text=row['text'],side=row['side']),g)
    return ids[i],op,w

def crosses(p,q,r,d):
    """Intersection with the open L-infinity obstacle of radius d about r.
    Intersect affine parameter intervals with [0,1], for the entire segment.
    """
    left,right=0.,1.
    rad=d-EPS
    for x,y,u in zip(p,q,r):
        h=y-x
        if not h:
            if abs(x-u)>=rad:return False
        else:
            a=(u-rad-x)/h; b=(u+rad-x)/h
            left=max(left,min(a,b));right=min(right,max(a,b))
            if left>=right:return False
    return left<right

def blocked(path,obs,d):
    return any(crosses(p,q,r,d)for p,q in zip(path,path[1:])for r in obs)

def surface(row,i,point):
    # Blank: canonical 1/2-edge floor. The other corpora have different observed board heights.
    # For them use the lowest observed center as a local estimate, not a measured physical floor.
    x,y,z=point;b=row['board'];s=row['side']
    floor=s/2 if row['decoration']=='blank'else min(p[1]for p in b)
    levels=[floor]
    for j,(a,h,c)in enumerate(b):
        if i!=j and max(abs(x-a),abs(z-c))<=UNIT+EPS:
            levels.append(h+s)
    return min(levels,key=lambda h:abs(h-y))

def transport(row,command,mode='lift'):
    """Result = {accepted, reason, path, command}; refusal has no endpoint.
    'slide': straight interpolation control (a collision screen, not a grasp).
    'lift': Q7 endpoint with 0.9-edge exclusion, approximate support.
    'contact': full-edge exclusion and exact Y seating, without changing X or Z.
    """
    if mode not in ('slide','lift','contact'):raise ValueError('mode')
    b=row['board'];s=row['side']
    if not (type(command)is list and len(command)==4 and type(command[0])is int and 0<=command[0]<len(b)
            and all(type(v)in (int,float)and math.isfinite(v)and abs(v)<=16 for v in command[1:])):
        raise ValueError('command')
    i=command[0];p=b[i];q=command[1:]
    obs=[r for j,r in enumerate(b)if j!=i]
    d=s if mode=='contact'else .9*s
    def reject(why):return dict(accepted=False,reason=why,path=[],command=None)
    if not clear_lift(b,i,d):return reject('pressed_or_initial_overlap')
    if row['decoration']=='blank'and max(abs(q[0]),abs(q[2]))>5.35*s+EPS:return reject('outside')
    h=surface(row,i,q)
    if abs(h-q[1])>UNIT+EPS:return reject('unsupported')
    if mode=='contact':q=[q[0],h,q[2]]
    if math.dist(p,q)<.2*s:return reject('near_noop')
    if any(max(abs(x-y)for x,y in zip(q,r))<d-EPS for r in obs):return reject('end_overlap')
    if mode=='slide':path=[p,q]
    else:
        # All intermediate Y values are at most TOP. The lateral segment is above every obstacle.
        apex=math.ceil(max([p[1],q[1]]+[r[1]+s for r in obs])*128)/128
        if apex>TOP:return reject('height_budget')
        path=[p,[p[0],apex,p[2]],[q[0],apex,q[2]],q]
    if blocked(path,obs,d):return reject('path')
    return dict(accepted=True,reason='accepted',path=path,command=[i,*q])

def consume(row,result):
    """Pure local simulation. A refusal is a self-loop, never a successful move."""
    if not result['accepted']:return row['board']
    i,*point=result['command']
    return [point if j==i else p for j,p in enumerate(row['board'])]
