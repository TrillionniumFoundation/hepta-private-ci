"""Write 3 versions of a seven-head bridge to a real 1B matrix, verify reversible edits."""
from pathlib import Path
import struct,json,sys
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from seven import signal,END,STOP,frozen,freeze,require,K,sparse,project
from dual import unpack as voice,START as VOICE,LENGTH as SIZE
from algebra import unpack as algebra,START as START_M,LENGTH as SIZE_M
START=70328
HEAD=struct.Struct('<4sIHH')
ROW=struct.Struct('<BBbbbbb')
WIDTH=HEAD.size+7*ROW.size
NAMES=['wide','exact','source']

def author(name):
    require(name in NAMES,'variant')
    data=HEAD.pack(b'JRC1',16*(1<<24) if name=='wide' else 1000000,512,999)
    for j in range(7):
        data+=ROW.pack(1<<j,j%2,1,-1,-1,1,int(name=='source'))
    return data

def read(raw):
    require(len(raw)==WIDTH,'width')
    magic,scale,duration,limit=HEAD.unpack_from(raw)
    require(magic==b'JRC1' and scale in (16*(1<<24),1000000) and duration==512 and limit==999,'bounds')
    rows=list(ROW.iter_unpack(raw[HEAD.size:]))
    require(all(1<=n<=64 and total in (0,1) and (p,q,m,u)==(1,-1,-1,1) and g in (0,1)
                for n,total,p,q,m,u,g in rows),'bad role')
    return dict(scale=scale,duration=duration,limit=limit,heads=rows)

def restore_math(ed):
    obj,_=frozen.load(ed)
    field=obj[1][34].ravel()
    field[END:STOP]=signal()
    field[VOICE:VOICE+SIZE]=voice()
    field[START_M:START_M+SIZE_M]=algebra()
    ref=next(x for x in json.loads((D/'ALGEBRA.json').read_bytes()) if x['edition']==ed)
    require(K.sha(obj[1])==ref['image'] and K.sha(field)==ref['page'],'parent')
    require(not field[START:].any(),'room')
    return obj,ref

def write(ed,out=None):
    obj,ref=restore_math(ed)
    b=obj[1]
    parent,ps=project(obj,None,34)
    require(K.sha(parent)==ref['matrix'],'base')
    deltas=[]
    prior=parent
    stats=[]
    for k in NAMES:
        before=b[34].copy()
        tag=author(k)
        b[34].ravel()[START:START+8*WIDTH]=np.unpackbits(np.frombuffer(tag,'u1'),bitorder='little')
        cols,patch=sparse(obj,before,b[34])
        staged=prior.copy()
        staged[:,cols]=patch
        full,v=project(obj,None,34)
        bits=(v>0).astype('u1')
        require(K.sha(staged)==K.sha(full) and np.array_equal(bits,b[34]),'edit')
        raw=np.packbits(bits.ravel()[START:START+8*WIDTH],bitorder='little').tobytes()
        view=read(raw)
        require(raw==tag,'read')
        flipped=np.flatnonzero(before!=bits)
        require(flipped.min()>=START and flipped.max()<START+8*WIDTH,'region')
        stable=before==bits
        deltas.append((before,cols,K.sha(prior)))
        if out:
            out.mkdir(exist_ok=True,parents=True)
            freeze(out/(k+'34.u8'),bits.tobytes())
            freeze(out/(k+'.bin'),raw)
            if k=='source':
                freeze(out/(k+'34.f32'),full.tobytes())
        stats.append(dict(version=k,code=K.sha(raw),size=WIDTH,offset=START,view=view,
                     flip=len(flipped),lanes=len(cols)//20,columns=len(cols),
                     changes=int((full.view('u4')!=prior.view('u4')).sum()),minimum=float(abs(v).min()),
                     drift=float(abs(ps-v)[stable].max()),page=K.sha(bits),image=K.sha(b),matrix=K.sha(full)))
        prior,ps=full,v
    for prev,cols,h in reversed(deltas):
        c,a=sparse(obj,b[34],prev)
        require(np.array_equal(c,cols),'undo coordinates')
        prior[:,c]=a
        b[34]=prev
        require(K.sha(prior)==h,'undo')
    require(K.sha(b)==ref['image'] and K.sha(prior)==ref['matrix'],'rollback')
    return dict(changes=stats,restored=K.sha(prior),remaining=71680-START-8*WIDTH)

if __name__=='__main__':
    print(json.dumps({k:write(k,Path(sys.argv[1])/k if len(sys.argv)>1 else None)
                      for k in ('parent','linked')},sort_keys=True,indent=1))
