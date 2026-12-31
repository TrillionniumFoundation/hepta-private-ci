"""Read both states from the actual STAR K partition. Transmit no per-query answers."""
from pathlib import Path
import sys,json,base64
from copy import copy
from hashlib import sha256
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import star_load as s
from star_front import h, need, bits, SOURCE, wire, observe
from joint_fields import load_vm, encode, emit77
from packet_vm import compile_decoder

KEY='blocks.1.out.weight'
def digest(a):
    return sha256(a).hexdigest()

def readback(bank,lookup):
    raw,err,states=h.read(bank)
    k=raw[:,2:29]
    direct=bank.w[KEY][2:29,7:].T.copy()
    need(direct.shape==k.shape==(1017,27) and direct.dtype==np.dtype('<f4'),'physical')
    need(bits(direct,k.astype('<f4'))==0,'exact bits')
    values=np.asarray([lookup(i,row.tolist()) for i,row in enumerate(k,1)],dtype=np.int64)
    need(np.array_equal(k,encode(values)),'checksums')
    return raw,values,states,dict(weights=digest(direct),logical=digest(emit77(values)),error=err,pin=bank.digest())

def rowcode(digits):
    return sum(int(n)*11**j for j,n in enumerate(digits)).to_bytes(12,'little')
def pack(x):
    return base64.b64encode(b''.join(x)).decode('ascii')

def run(path,plan,export):
    base=s.bind(path)
    runner,log=load_vm(SOURCE.root)
    table,values,latent,new=readback(base,runner)
    need(new['logical']==plan['out'],'child')
    parent=values.copy()
    for i,j,a,b in plan['edits']:
        need(parent[i-1,j]==b,'current')
        parent[i-1,j]=a
    bank=copy(base)
    bank.w=dict(base.w)
    mat=bank.w[KEY]=base.w[KEY].copy()
    target=encode(parent).T.astype('<f4')
    before=mat[2:29,7:].copy()
    changed=np.nonzero(target!=before)
    need(len(changed[0])==15,'edit budget')
    mat[2:29,7:][changed]=target[changed]
    reference,facts,ref,old=readback(bank,runner)
    need(old['logical']==plan['typed'] and np.array_equal(facts,parent),'parent')
    protect=np.r_[0,1,29:1024]
    need(bits(ref[:,protect],latent[:,protect])==0 and bank.actions()==base.actions(),'protection')
    mat[2:29,7:][changed]=before[changed]
    after,_,state,undo=readback(bank,runner)
    need(new==undo and bits(state,latent)==0 and np.array_equal(after,table),'undo')
    stream=[]
    for j,i in enumerate(plan['ids']):
        code=wire(i)
        code[j%5]^=1+j%31
        stream+=code
    emitted,witness=observe(bank,[stream+[31]])
    decode,record=compile_decoder()
    actual=[decode(r.ravel().tolist()) for r in emitted[:,1:].reshape(-1,5,6)]
    need(actual==[(i,1) for i in plan['ids']],'stream')
    queries=[[i,city] for (i,_),city in zip(actual,plan['cities'],strict=True)]
    slots=sorted([int(k),kind,code] for k,(kind,code) in plan['reverse'].items() if kind in ('country','region','money'))
    z=reference[:,2:29]
    k=table[:,2:29]
    edits=[i for i in range(1017) if np.any(z[i]!=k[i])]
    packet=dict(v=1,old=pack(rowcode(row) for row in z),
        patch=pack((i+1).to_bytes(2,'little')+rowcode(k[i]) for i in edits),queries=queries,lex=slots)
    b=json.dumps(packet,ensure_ascii=True,separators=(',',':')).encode('ascii')
    SOURCE.check()
    with export.open('xb') as f:
        f.write(b)
    return dict(bytes=len(b),sha256=digest(b),old=old,new=new,undo=undo,
          stream=witness,receiver=record,decoder=log,slots=len(slots),edits=len(changed[0]),
          addresses=[i+1 for i in edits],protected=ref[:,protect].size)

if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),json.load(sys.stdin),Path(sys.argv[2])),sort_keys=True))
