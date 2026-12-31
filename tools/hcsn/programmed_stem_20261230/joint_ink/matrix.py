"""A coordinate-only IPC boundary and one closed-form update from sufficient statistics."""
from pathlib import Path
from source import HERE,digest,need
import numpy as np
import json,subprocess,sys
sys.path.insert(0,str(HERE.parent/'joint_handheld'))
from build import pack as physical, PAGE

def matrix(page,paths,partial=1):
    packet=dict(pen=physical(page)['pen']['data'],paths=paths,partial=partial)
    data=subprocess.run(['node','row.mjs'],cwd=HERE,input=json.dumps(packet,separators=(',',':')).encode(),
                        stdout=subprocess.PIPE,timeout=450,check=True).stdout
    return np.frombuffer(data,'<f8').reshape(len(paths),866)


def tables(r):
    # Thresholds and regression are kept separate. The same trajectory blocks serve both optical variants.
    base=r[:,20:30]
    signed=r[:,30:228]
    plain=r[:,228:426]
    flow=r[:,426:626]
    grid=r[:,626:866]
    ones=base[:,:1]
    def mix(*blocks):
        return np.column_stack(blocks).astype('<f4').astype('<f8')
    return dict(sensor=mix(base,signed,flow),pixel=mix(base,plain,flow),
                direction=mix(ones,flow),optics=mix(base,signed),
                grid=mix(ones,grid/6),grid_flow=mix(ones,grid/6,flow))


def moments(x,y,n=10):
    return x.T@x,x.T@np.eye(n)[y]


def write(a,b,reg=.5):
    raw=np.linalg.solve(a+reg*np.eye(len(a)),b)
    q=np.rint(4096*raw)
    need(np.isfinite(q).all() and np.abs(q).max()<32768)
    return q.astype('<i2')


def change(s,extra,d):
    return tuple(a+d*b for a,b in zip(s,extra,strict=True))


def read(x,w):
    # Fixed order across JS and Python.
    out=np.zeros((len(x),w.shape[1]))
    for j in range(x.shape[1]):out+=x[:,j:j+1]*(w[j]/4096.)
    return out


def nearest(train,y,test):
    # Five nearest reference rows. No information on pen direction or class balance.
    a=train[:,626:]
    b=test[:,626:]
    norm=(a*a).sum(1)
    rows=[]
    for i in range(0,len(b),128):
        x=b[i:i+128]
        dist=norm[None,:]+np.sum(x*x,axis=1)[:,None]-2*x@a.T
        indices=np.argsort(dist,axis=1,kind='stable')[:,:5]
        rows.append(np.eye(10)[y[indices]].mean(1))
    return np.vstack(rows)


def fit(r,y,groups,fragments):
    train=tables(r)
    frag=[tables(b) for b in fragments]
    dev=groups<24
    wd,full,audit={},{},{}
    for k in list(train)+['guard','guard_pixel','guard_direction','guard_grid_flow']:
        base={'guard':'sensor','guard_pixel':'pixel','guard_direction':'direction',
              'guard_grid_flow':'grid_flow'}.get(k,k)
        x=train[base]
        def chunk(sel):
            if base==k:return moments(x[sel],y[sel])
            ans=moments(x[sel],y[sel],11)
            for b in frag:
                aux=moments(b[base][sel],np.full(int(sel.sum()),10),11)
                ans=change(ans,aux,.125)
            return ans
        s=chunk(dev)
        t=chunk(~dev)
        joint=change(s,t,1)
        wd[k]=write(*s)
        full[k]=write(*joint)
        direct=write(*chunk(np.ones(len(x),bool)))
        rolled=write(*change(joint,t,-1))
        same,undone=np.array_equal(direct,full[k]),np.array_equal(rolled,wd[k])
        need(same and undone)
        audit[k]=dict(columns=x.shape[1],coefficients=full[k].size,bytes=full[k].nbytes,
                      max_q=int(np.abs(full[k]).max()),sha256=digest(full[k].tobytes()),
                      draft=digest(wd[k].tobytes()),changed=int(np.sum(wd[k]!=full[k])),
                      direct_equal=bool(same),rollback_equal=bool(undone))
    return wd,full,audit


def controls(r,weights,train,y):
    sets=tables(r)
    for name,base in zip(("guard","guard_pixel","guard_direction","guard_grid_flow"),("sensor","pixel","direction","grid_flow")):
        sets[name]=sets[base]
    scores={k:read(sets[k],w) for k,w in weights.items()}
    scores.update(old=r[:,:10],old_pixel=r[:,10:20],nearest=nearest(train,y,r))
    scores['blank_bank']=read(sets['sensor'],weights['sensor']*np.r_[np.ones(10),np.zeros(198),np.ones(200)][:,None])
    scores['exchange']=read(sets['pixel'],weights['sensor'])
    scores['guard_blank_bank']=read(sets['sensor'],weights['guard']*np.r_[np.ones(10),np.zeros(198),np.ones(200)][:,None])
    scores['guard_exchange']=read(sets['pixel'],weights['guard'])
    return scores
