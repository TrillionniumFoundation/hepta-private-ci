"""Read one existing selector plus one new position head from all 24 blocks."""
from pathlib import Path
import sys,base64,json
from hashlib import sha256
import numpy as np
from itertools import product
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from blend_physical import SOURCE,read,embed,frozen,m,c,r,need
import sg_hia as control

def close(parent,child,slots):
    old=parent.w[c.KEY].view('<u4').ravel()
    new=child.w[c.KEY].view('<u4').ravel()
    idx=np.flatnonzero(old!=new)
    y,x=np.unravel_index(idx,parent.w[c.KEY].shape)
    need(np.isin(y,slots).all() and np.isin(x,c.COLS).all(),'scope')
    need(all(parent.w[k] is child.w[k] for k in child.w if k!=c.KEY),'tensor')
    z=next(v for v in m.saved('organ_capsule.json')['blocks'] if v['tensor']==c.KEY)
    z['entries']=len(idx)
    delta=np.column_stack((idx+z['offset'],old[idx],new[idx])).astype('<u4').tobytes()
    return dict(origin=parent.digest(),child=child.digest(),entries=len(idx),blocks=[z],
                changes=base64.b64encode(delta).decode('ascii'),sha256=sha256(delta).hexdigest())

def trajectories(motor):
    hist=[0]*10
    receipts=[]
    for x,y,h,gx,gy in product(range(4),repeat=5):
        old=(x,y,h)
        moves=[]
        for _ in range(10):
            action,new=control.step(x,y,h,gx,gy,motor)
            need(new==(h+(0,-1,1,0)[action])%4,'turn')
            h=new
            if action==3:
                need((x,y)==(gx,gy),'stop')
                break
            if action==0:
                x+=(1,0,-1,0)[h]
                y+=(0,1,0,-1)[h]
            need(0<=x<4 and 0<=y<4,'edge')
            moves.append(action)
        else:raise ValueError('did not stop')
        hist[len(moves)]+=1
        receipts.append([old,[gx,gy],moves,[x,y,h]])
    need(hist==m.saved('sg_check.json')['hist'],'path lengths')
    return dict(hist=hist,cases=len(receipts),moves=sum(i*n for i,n in enumerate(hist)),
        sha256=sha256(json.dumps(receipts,separators=(',',':')).encode()).hexdigest())

def run(root,path):
    base,actions=r.bind(root)
    identity=m.saved('organ_mixed_cpu.json')
    rows=np.asarray(identity['rows'],dtype='i8')
    old=frozen(path,base,m.saved('nh_capsule.json')['child'])
    table,error=read(old,rows)
    blank=[[0]*16 for _ in range(8)]
    need(table==[control.payload('selector'),blank,blank],'prior')
    motor=control.payload('motor')
    new=embed(old,rows[16:32],[motor])
    active,gap=read(new,rows)
    need(active==[table[0],motor,blank],'adjacent')
    log=control.verify(motor=active[1],selector=active[0])
    test=trajectories(active[1])
    want=close(old,new,rows[16:32])
    need(want['entries']==np.count_nonzero(motor),'update')
    groups=c.domain(base)
    need(c.digest(new,groups)==identity['protected'] and new.actions()==actions,'locality')
    need(embed(new,rows[16:32],[blank]).digest()==old.digest(),'undo')
    SOURCE.check()
    return dict(patch=want,log=log,trajectory=test,read_error=[error,gap],requests=identity['requests'],
                actions=actions['count'],recovered=old.digest(),devices=0,external=False)

if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),separators=(',',':'),sort_keys=True))
