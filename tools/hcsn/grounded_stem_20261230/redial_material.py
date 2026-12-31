"""Export the exact learned sibling without reopening a single dialogue."""
from hashlib import sha256
from copy import copy
from pathlib import Path
import json,sys,zlib,base64
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from timed_transfer import model,clock,s,h,f,normal,ZONE,need,SOURCE
from redial_bank_hia import compile_bank
from redial_address import geometry,emit,read
from redial_port import _domain,_sweep
def digest(b):
    return sha256(b).hexdigest()
def export(src,output,payload):
    r=json.loads((HERE/'redial_persistent.json').read_bytes())
    trained=r['bank']
    data=json.loads((HERE/'redial_train.json').read_bytes())['train']
    counts=[[sum(t['full'][i][j] for t in data) for j in range(3)] for i in range(64)]
    base=model.bind(src)
    cell,_=clock.attach(base)
    need(cell.digest()==r['parent'],'parent')
    start=f.read(cell)[0]
    pack=np.vstack([s.encode(counts),s.policy([[0,1,0,0]]*8)])
    need(f.install(cell,start,pack)==r['direct'] and cell.digest()==trained['parent'],'rebuild fixed')
    branch,g,b=geometry(cell)
    need(branch.digest()==trained['empty'],'empty')
    emit(branch,g,list(range(64)),trained['digits'])
    pin=branch.digest()
    need(pin==trained['trained'],'learned')
    d,err=read(branch,list(range(64)))
    need(err<.25 and d==trained['digits'],'extract')
    step,propose,log=compile_bank()
    need(all(step(x,[0,0,0])==x for x in d),'bank format')
    need(_sweep(branch,_domain(branch))==trained['legacy'],'other requests')
    pieces=[]
    offset=0
    changed=0
    with output.open('xb') as out:
        for spec in branch.prog.specs:
            a=branch.w[spec.name]
            srcw=base.w[spec.name]
            need(a.dtype==srcw.dtype==np.dtype('<f4') and a.shape==srcw.shape,'shape')
            raw=a.tobytes()
            out.write(raw)
            if not np.shares_memory(a,srcw):
                x=np.bitwise_xor(a.view('<u4').ravel(),srcw.view('<u4').ravel())
                n=int(np.count_nonzero(x))
                if n:
                    need(spec.name.startswith('blocks.0.'),'range')
                    changed+=n
                    indices=np.flatnonzero(x)
                    left,right=int(indices[0]),int(indices[-1]+1)
                    pieces.append([offset+4*left,base64.b64encode(zlib.compress(x[left:right].tobytes(),9)).decode()])
            offset+=len(raw)
    need(offset==403296368 and digest(np.memmap(output,mode='r',dtype='u1'))==pin,'file')
    packet=dict(parent=base.digest(),target=pin,size=offset,changed=changed,pieces=pieces)
    blob=(json.dumps(packet,sort_keys=True,separators=(',',':'))+'\n').encode()
    with payload.open('xb') as out:out.write(blob)
    SOURCE.check()
    return dict(parent=base.digest(),model=pin,bytes=offset,differences=changed,
        patch=digest(blob),compressed=len(blob),pieces=len(pieces),error=err)
if __name__=='__main__':
    print(json.dumps(export(*map(Path,sys.argv[1:])),sort_keys=True))
