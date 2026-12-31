"""Separate read-only loader for the exact post-ReDial F32 child. No score table or corpus."""
import hashlib,json,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from star_front import r,h,ZONE,OUT,need,scale
from star_bank import compiled,compile_vm,choose,predict,VM,SOURCE
from star_source import refine

from redial_bank_hia import compile_bank
import star_front as f

PIN='fffdccae9f39f74f4de9a141ee5f59add458846deb0aaa1262e039e0bde358bf'
DESKTOP='f153739b5bcbae4bf8beadda812c4b664774e14707709f1676736b6060a24051'
ROWS=np.array([2,675,542,417,87,929,850,176,840,107,909,431])
UNIT=1/4096

def bind(path):
    header=h.frozen('star_isolated.json')['manifest']
    prog=r.program_for('0.1B')
    need(path.is_file() and path.stat().st_size==403296368,'F32 byte count')
    x=np.memmap(path,mode='r',dtype='<f4')
    pin=hashlib.sha256(x).hexdigest()
    need(pin==PIN and header['pin']=='520ed3068273ea9d70392969199fe0015876d1535403191bfaf293be7ac3768f','unrecognized checkpoint')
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
    ref=h.frozen('meta_physical.json')['act']
    act=bank.actions()
    need(act['count']==ref['count']==129 and act['integer']==ref['integer'],'old actions')
    need(act['raw'] in (ref['raw'],DESKTOP),'unregistered ACT floating output')
    return bank,act

def tags():
    pairs=[(5+j%11,16+j%15) for j in range(64)]
    q=np.zeros((64,32),dtype='<f4')
    for j,(a,b) in enumerate(pairs):
        q[j,[a,b]]=-1/np.sqrt(2.)
    return q

def bank_read(cell,indices):
    c=tags()[indices]
    a=h.m.dense_history(cell.w,cell.cfg,c[:,None])[:,0]
    v=(a[:,ROWS].astype(float)-c.astype(float)@cell.w['input_projection.weight'][ROWS].astype(float).T)/UNIT
    d=np.rint(v)
    err=float(abs(v-d).max())
    return d.astype(np.int64).tolist(),err

def normal(raw):
    # Logical mask only. The physical legacy payload stays byte-identical.
    view=raw.copy()
    need(view[160:176,34].tolist()==[10,11,3,8,5,9,1,4,6,8,1,4,2,5,1,2],'hand prior')
    need(np.all(view[160:176,34:36].sum(axis=1)==12),'total')
    view[160:176,36:46]=0
    return view

def route(history):
    need(type(history) is list and 1<=len(history)<=512,'history')
    for row in history:
        need(type(row) is list and len(row)==2 and row[0] in ('customer','agent') and
             type(row[1]) is str and 0<len(row[1])<=8192,'role or text')
    need(history[-1][0]=='agent','need system response')
    # No future turns available. The latest agent is always the last projected point.
    return list(refine(history))[-1][0]


def serve(bank):
    old,_,_=h.read(bank)
    field=normal(old)
    fixed,margin=f.read(bank)
    need(not np.any(old[ZONE,:2]),'collision')
    field[ZONE,:2]=fixed
    choose_op,_=compile_vm(VM)
    picks,_=choose(choose_op,field,[[0]*4 for _ in range(8)])
    op,base_log=compiled()
    written,values,_,_=predict(op,field,[[0]*3 for _ in range(64)],picks)
    need(picks==[1]*8 and np.array_equal(written,fixed[:576]),'baseline')
    digits,delta=bank_read(bank,list(range(64)))
    need(delta<.25,'bank margin')
    step,ask,log=compile_bank()
    proposals=[]
    for row,q in zip(digits,values,strict=True):
        need(step(row,[0,0,0])==row,'identity')
        trial=ask(row,q)
        need(0<trial[1]<=trial[0]<1<<32,'nested')
        proposals.append(trial)
    need(bank.digest()==PIN,'file changed')
    SOURCE.check()
    return values,proposals,dict(front_error=margin,bank_error=delta,base=base_log,updates=log)

def answer(q,p,i):
    return dict(address=i,fixed8_q32=q[i],candidate_q32=p[i],promoted=False)

def run(path,requests):
    need(type(requests) is list and 1<=len(requests)<=2048,'batch')
    addresses=[route(row) for row in requests]
    bank,act=bind(path)
    q,p,info=serve(bank)
    return dict(weights=PIN,actions=act,vm=info,outputs=[answer(q,p,i) for i in addresses])

if __name__=='__main__':
    need(len(sys.argv)==2,'supply checkpoint')
    print(json.dumps(run(Path(sys.argv[1]),json.load(sys.stdin)),sort_keys=True,separators=(',',':')))
