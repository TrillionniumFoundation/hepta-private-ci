"""Impulse-only feasibility certificate for the 16 readouts. No image input."""
from family import get_stem,key,Native,BANK,verify,edit,SIZES,old,canonical,sha,require
import numpy as np,tempfile,sys,json
from pathlib import Path

def measure():
    receipts={}
    verify()
    for name in SIZES:
        st,m=get_stem(name)
        x=np.zeros((32,3,32),'f')
        x[:,0]=np.eye(32)*.5
        with tempfile.TemporaryDirectory() as td:
            H=key(st,x,Native(td)).reshape(-1,st.d+1)
        info={}
        for i,v in enumerate(BANK):
            y=(np.eye(32)[:,None,:]*v[::-1][None,:,None]*.5).reshape(96,32)
            try:
                w,d=edit(np.zeros((32,st.d+1),'f'),H,y,np.empty((0,st.d+1),'f'),max_norm=256.)
            except ValueError as e:
                info[str(i)]={'failure':str(e)}
                continue
            if i==10:require(w.astype('<f4').tobytes()==(old.MOTION/('motion_'+name+'.f32')).read_bytes(),'source')
            info[str(i)]=dict(norm=float(np.linalg.norm(w.astype(float))),fp32=sha(w.astype('<f4').tobytes()),
                              max_residual=float(abs(H.astype(float)@w.astype(float).T-y).max()))
        receipts[name]=info
        print(name,[round(e['norm'],4) if 'norm' in e else e['failure'] for e in info.values()],flush=True)
    record=canonical(receipts)
    dest=Path(__file__).with_name('IMPULSES.json')
    if sys.argv[1:]==['--record']:
        with dest.open('xb') as f:f.write(record)
    require(dest.read_bytes()==record,'changed response')

if __name__=='__main__':measure()
