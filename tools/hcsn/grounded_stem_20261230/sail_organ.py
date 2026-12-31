"""One shared first-block read/write group. One specific map per in-memory daughter."""
from pathlib import Path
from copy import copy
from hashlib import sha256
import sys,json,subprocess,tempfile
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import compose_physical as c
from compose_physical import r,h,need,SOURCE
import sail_hia as op
import sail_map as topology
import sail_event_hia as policy

ROW=np.r_[c.ROWS,[918,405,25,991,585,280,86,474,599,428,588,206,810,105,911,318],
                  [698,293,723,659,1009,90,14,1002,161,855,333,683,20,996,365,651]]
COL=c.COLS
NAMES=('jelly','l','grid')
EMPTY=[[0]*16 for _ in range(8)]
def read(m):
    x=c.keys()
    y=h.m.dense_history(m.w,m.cfg,x[:,None])[:,0]
    p=m.w['input_projection.weight'][ROW].astype(float)
    scores=(y[:,ROW].astype(float)-x.astype(float)@p.T)/r.UNIT
    decoded=np.rint(scores)
    err=float(abs(scores-decoded).max())
    need(0<=decoded.min() and decoded.max()<16 and err<.25,'mixed fields')
    return [t.tolist() for t in np.hsplit(decoded.astype('i8'),3)],err

def write(m,pages):
    a=np.asarray(pages)
    need(a.shape==(3,8,16) and a.dtype.kind in 'iu' and 0<=a.min() and a.max()<16,'payload')
    dst=copy(m)
    dst.w=dict(m.w)
    out=dst.w[c.KEY]=m.w[c.KEY].copy()
    out[np.ix_(ROW,COL)]=np.asarray(np.hstack(a),dtype='<f4').T*c.gain(m)
    out.flags.writeable=False
    actual,error=read(dst)
    need(actual==pages,'round trip')
    return dst,actual,error

def prepare(base):
    need(len(set(ROW))==48 and not set(ROW)&(set(r.ROWS)|set(c.f.OUT)),'reserved rows')
    need(not base.w[c.KEY][ROW].any(),'row used')
    stem,b=c.carve(base)
    groups=c.domain(base)
    p=base.w['input_projection.weight'][ROW].astype(float)
    gap=float(abs(np.vstack(groups).astype(float)@p.T).min())
    need(gap>.00025 and b['ratio']<.1 and b['old']<-25.9 and b['hot']>11.9,'layout')
    pages=[op.load_weights(),policy.payload(),EMPTY]
    mother,_,err=write(stem,pages)
    return mother,pages,groups,dict(gap=gap,error=err,leak=float(b['leak']))

def main(path,private):
    base,act=r.bind(path)
    mother,pages,groups,bounds=prepare(base)
    original=mother.digest()
    protected=c.digest(base,groups)
    need(c.digest(mother,groups)==protected and mother.actions()==act,'mother interference')
    detail={}
    event=json.loads((HERE/'sail_event_replay.json').read_bytes())
    for name in NAMES:
        blind=private/(name+'.blind')
        pred=private/(name+'.pred')
        expected=sha256(pred.read_bytes()).hexdigest()
        spec=json.loads((HERE/('sail_jelly.json' if name=='jelly' else 'sail_'+name+'_seal.json')).read_bytes())
        need(expected==spec['prediction'],'external prediction')
        proposal=pages[:2]+[topology.payload(blind)]
        child,(operation,trigger,mask),error=write(mother,proposal)
        dr,dc=np.where(child.w[c.KEY].view('<u4')!=mother.w[c.KEY].view('<u4'))
        need(set(dr)<=set(ROW[32:]) and set(dc)<=set(COL) and
             len(dr)==np.count_nonzero(mask),'differentiation scope')
        need(c.digest(child,groups)==protected and child.actions()==act,'daughter interference')
        check=op.verify(blind,pred,expected,operation)
        spatial=topology.verify(blind,pred,expected,mask)
        with tempfile.TemporaryDirectory(dir=private) as temp:
            table=Path(temp)/'gate.json'
            result=Path(temp)/'new.json'
            table.write_text(json.dumps(trigger))
            run=subprocess.run(['node',HERE/'sail_event.cjs',blind,result,table],
                 timeout=200,capture_output=True,check=True)
            commit=run.stdout.decode().strip()
            need(commit==event[name]['prediction'],'policy')
            route=policy.verify(blind,result,commit,trigger)
        need(route['replay']==event[name]['replay'] and
             route['input']==spatial['input']==check['input']==spec['input'],'binding')
        need(spatial['replay']['legal']['blocked']==0 and check['hia']['denied']==0,
             'controller rejection')
        back,_,_=write(child,pages)
        need(back.digest()==original==mother.digest(),'inverse')
        detail[name]=dict(child=child.digest(),error=error,changed=len(dr),inverse=back.digest(),
            operations=check,topology=spatial,policy=route)
        del back,child
    need(base.digest()==r.PIN and len({z['child'] for z in detail.values()})==3,'parent')
    SOURCE.check()
    return dict(base=r.PIN,mother=original,rows=48,cols=8,requests=sum(map(len,groups)),
                protected=protected,bounds=bounds,detail=detail,device_actions=0)

if __name__=='__main__':
    print(json.dumps(main(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
