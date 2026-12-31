"""Two separate 8x16 fields: typed arithmetic and query role. Recheck previously scored private traces."""
import sys,json
from copy import copy
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import qg_hia as q
import feedback_bank as z
import joinrun_bank as j
import vision_physical as v
import pair_physical as d
from feedback_bank import c,h,a,r,need
from compose_physical import SOURCE

def select(m,b,groups):
    reward,_=j.select(m,groups,b['leak'])
    vision,_=v.rows_for(m,b,groups)
    pair,_=d.select(m,b,groups)
    free=np.flatnonzero(~m.w[c.KEY].any(axis=1))
    avail=np.setdiff1d(free,np.r_[a.ROW,r.ROWS,c.f.OUT,z.ROWS,reward,vision,pair])
    gap=abs(np.vstack(groups).astype(float)@m.w['input_projection.weight'][avail].astype(float).T).min(axis=0)
    ix=np.flatnonzero(gap>2**-18)[:32]
    need(len(ix)==32 and b['leak']/64<2**-42,'layout')
    return avail[ix],float(gap[ix].min())

def install(m,rows,first,second):
    child=copy(m)
    child.w=dict(m.w)
    p=child.w[c.KEY]=m.w[c.KEY].copy()
    p[np.ix_(rows,c.COLS)]=np.hstack((first,second)).T.astype('<f4')*(c.gain(m)/np.float32(64))
    p.flags.writeable=False
    x=c.keys()
    y=h.m.dense_history(child.w,child.cfg,x[:,None])[:,0]
    score=(y[:,rows].astype(float)-x.astype(float)@m.w['input_projection.weight'][rows].astype(float).T)*64/r.UNIT
    decoded=np.rint(score)
    err=float(abs(score-decoded).max())
    seen=[t.tolist() for t in np.hsplit(decoded.astype('i8'),2)]
    need(err<.25 and seen==[first,second],'fields')
    changes=np.where(p.view('<u4')!=m.w[c.KEY].view('<u4'))
    need(set(changes[0])<=set(rows) and set(changes[1])<=set(c.COLS),'coordinates')
    return child,seen,err,len(changes[0])

def run(path,folder):
    base,act=r.bind(path)
    mother,pages,groups,b=a.prepare(base)
    rows,gap=select(mother,b,groups)
    protected=c.digest(base,groups)
    zero=[[0]*16 for _ in range(8)]
    first,(weights,blank),e1,n1=install(mother,rows,q.payload(),zero)
    second,(same,choices),e2,n2=install(first,rows,weights,q.payload('query'))
    need(same==weights and blank==zero,'role')
    checks=[]
    for ver,m in [(1,first),(2,second)]:
        need(a.read(m)[0]==pages and m.actions()==act and c.digest(m,groups)==protected,'older inputs')
        pin=json.loads((HERE/('qg_panel%d.json'%ver)).read_bytes())['prediction']
        checks.append(q.verify(folder/('qg_trial%d'%ver),pin,weights=weights,
                              selectors=choices if ver==2 else None))
    back=install(second,rows,weights,zero)[0]
    inv=install(back,rows,zero,zero)[0]
    need(back.digest()==first.digest() and inv.digest()==mother.digest() and base.digest()==r.PIN,'reverse')
    SOURCE.check()
    return dict(base=r.PIN,mother=mother.digest(),first=first.digest(),second=second.digest(),
                inverse=[back.digest(),inv.digest()],rows=rows.tolist(),gap=gap,
                errors=[e1,e2],floats=[n1,n2],requests=sum(map(len,groups)),protected=protected,
                runs=checks,devices=0)

if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
