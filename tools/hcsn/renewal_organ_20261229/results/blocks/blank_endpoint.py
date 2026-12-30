"""Endpoint-only verification on Random TRAIN and generated controlled boards."""
import os,sys,json,math,random,hashlib
from collections import Counter
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1'
HERE=Path(__file__).resolve().parent
def clear(p,b,i,s):
    x,y,z=p
    return all(j==i or max(abs(x-a),abs(y-h),abs(z-c))>=.9*s for j,(a,h,c)in enumerate(b))
def supported(p,b,i,s):
    x,y,z=p
    return abs(y-s/2)<=1/128 or any(j!=i and max(abs(x-a),abs(y-h-s),abs(z-c))<=1/128 for j,(a,h,c)in enumerate(b))
def diagnose(train,blocks,hcsn):
    sys.path[:0]=[str(HERE),str(blocks),str(hcsn)]
    from blank_shape import blank_plan,raw_plan
    from world_parser import direct
    from world_data import group_rows
    import numpy as np
    res={}
    def check(row,c):
        b,s=row['board'],row['side']
        raw=raw_plan(row,None);i,*p=direct(blank_plan(row,None));q=direct(raw)[1:]
        c.update(n=1,modified=int(p!=q),collision=int(not clear(p,b,i,s)),unsupported=int(not supported(p,b,i,s)),
                 lower_than_other=int(any(j!=i and h>b[i][1]+s*.5 and max(abs(a-b[i][0]),abs(z-b[i][2]))<.45*s for j,(a,h,z) in enumerate(b))),
                 near_noop=int(math.dist(p,b[i])<.2*s),raw_collision=int(not clear(q,b,i,s)))
        assert i==raw[0]
        return i,p
    for arm in ['single','rollout']:
        c=Counter()
        for seq in group_rows(train,'Random','train'):
            if arm=='rollout' and not seq['complete']:continue
            b=seq['initial']
            for step in seq['steps']:
                if arm=='single':
                    for v in step['rows']:check(v,c)
                else:
                    j,p=check(dict(step['rows'][0],board=b),c)
                    b=[p if k==j else u for k,u in enumerate(b)]
        res[arm]=dict(c)
    # Synthetic scene forces collision. Compare repaired target to exhaustive lattice,
    # including every nearest-integer endpoint directly supported by a single block.
    r=random.Random(205918)
    n=64;s=.1524;e=128*s;edge=math.floor(5.35*e);floor=round(e/2)
    ax=np.arange(-edge,edge+1,dtype='f8')
    x,z=np.meshgrid(ax,ax)
    grid=np.column_stack([x.ravel(),np.full(x.size,floor),z.ravel()])
    repairs=0;failed=0
    for trial in range(n):
        dz=r.uniform(-1.8,1.8);dx=r.uniform(-.3,.3)
        layout=[[-3+dx,.5,dz],[dx,.5,dz]]
        for k in range(7):
            for _ in range(100):
                q=[r.uniform(-1.9,5),.5,r.uniform(-5,5)]
                if all(max(abs(q[j]-a[j])for j in range(3))>1.05 for a in layout):
                    layout.append(q);break
        b=[[s*y for y in a]for a in layout]
        row=dict(board=b,text='Move the leftmost block three spaces right.',side=s,decoration='blank')
        i,*goal=direct(raw_plan(row,None));j,*out=direct(blank_plan(row,None))
        assert i==j==0 and not clear(goal,b,i,s)and clear(out,b,j,s)
        obs=np.array(b[1:])*128
        cloud=np.vstack([grid,np.rint(obs+np.array([0,e,0]))])
        ok=np.ones(len(cloud),dtype=bool)
        for o in obs:
            ok&=np.maximum(np.maximum(np.abs(cloud[:,0]-o[0]),np.abs(cloud[:,1]-o[1])),np.abs(cloud[:,2]-o[2]))>=.9*e
        points=cloud[ok]
        p=128*np.array(goal)
        # Compare only Euclidean value. Axis ties do not affect this property.
        best=((points-p)**2).sum(1).min()
        failed+=int(abs(best-((128*np.array(out)-p)**2).sum())>1e-8);repairs+=1
    res['synthetic']=dict(seed=205918,boards=repairs,grid=len(grid),minimum_mismatch=failed)
    res['sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    return res
if __name__=='__main__':print(json.dumps(diagnose(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
