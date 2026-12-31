"""Load the exact emitted F32 checkpoint and answer two nested horizon probabilities."""
import hashlib,json,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from star_front import r,h,read,ZONE,OUT,need,scale,codes
from star_bank import compiled,compile_vm,choose,predict,VM,SOURCE,unpack
from star_source import refine

def bind(path,verify=True):
    header=h.frozen('star_isolated.json')['manifest']
    prog=r.program_for('0.1B')
    need(path.is_file() and path.stat().st_size==403296368,'F32 byte count')
    x=np.memmap(path,mode='r',dtype='<f4')
    pin=hashlib.sha256(x).hexdigest()
    need(pin==header['pin'],'unrecognized checkpoint')
    # Bind one immutable stream to the original specification. Do not synthesize the trunk.
    bank=h.m.Bank.__new__(h.m.Bank)
    bank.cfg=prog.config
    bank.prog=prog
    bank.w={}
    pos=0
    for spec in prog.specs:
        n=int(np.prod(spec.shape))
        bank.w[spec.name]=x[pos:pos+n].reshape(spec.shape)
        pos+=n
    need(len(x)==pos and pos==100824092 and bank.digest()==pin,'layout')
    bank.heads=np.eye(1024,dtype='<f4')[-7:]
    bank.x=h.m.codes(1017).astype('<f4')
    bank.out=slice(0,1017)
    bank.inp=slice(7,1024)
    bank.initial=bank.x@bank.w['input_projection.weight'].astype(float)[bank.out].T
    amp=h.m.c.s.af.response(np.array([[.55]]))[0,0]
    bank.unit=bank.cfg.effective_residual_scale*6*(amp-.375)*r.sigmoid(12.)
    need(OUT.tolist()==header['rows'] and header['scale']==scale(bank),'unit')
    if verify:
        need(bank.actions()==h.frozen('meta_physical.json')['act'],'act')
    return bank

def serve(bank):
    # Only projection, 24 dense blocks, digit readback, and HIA. No outcome or golden forecasts.
    old,err,latent=h.read(bank)
    observed,margin=read(bank)
    need(not np.any(old[ZONE,:2]),'join')
    table=old.copy()
    table[ZONE,:2]=observed
    _,w=unpack(table)
    agent,_=compile_vm(VM)
    selected,_=choose(agent,table,[[0]*4 for _ in range(8)])
    cpu,_=compiled()
    bits,q,_,_=predict(cpu,table,[[0]*3 for _ in range(64)],selected)
    need(np.array_equal(bits,observed[:576]),'read-only')
    SOURCE.check()
    return q,selected

def route(history):
    need(type(history) is list and 1<=len(history)<=512,'history')
    for row in history:
        need(type(row) is list and len(row)==2 and row[0] in ('customer','agent') and
             type(row[1]) is str and 0<len(row[1])<=8192,'role or text')
    need(history[-1][0]=='agent','need system response')
    # No future turns available. The latest agent is always the last projected point.
    return list(refine(history))[-1][0]

def answer(q,selected,history):
    i=route(history)
    a,b=q[i]
    need(0<b<=a<2**32,'probability')
    return dict(address=i,expert=['fixed24','fixed8','fixed72','carry'][selected[i//8]],
                q32=[a,b],at_least_one=a/2**32,at_least_three=b/2**32)

if __name__=='__main__':
    need(len(sys.argv)==2,'supply checkpoint')
    requests=json.load(sys.stdin)
    need(type(requests) is list and 1<=len(requests)<=2048,'batch')
    for rows in requests:
        route(rows)
    x=bind(Path(sys.argv[1]))
    q,picks=serve(x)
    print(json.dumps([answer(q,picks,rows) for rows in requests],sort_keys=True))
