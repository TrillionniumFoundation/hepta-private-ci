"""Read synthetic addresses and expiry outputs from the physical timed model."""
from pathlib import Path
import sys,json
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import timed_cell as t
import kroute_physical as k
from star_front import need,SOURCE
def main(path):
    model=t.model.bind(path)
    cell,_=t.attach(model)
    need(cell.digest()==t.h.frozen('timed_cell.json')['output'],'exact timed child')
    lookup,log=k.load_vm(SOURCE.root)
    _,cold,_,record=k.readback(cell,lookup)
    queries=t.h.frozen('kroute_packet.json')['queries']
    stream=[]
    for j,(i,_) in enumerate(queries):
        w=k.wire(i)
        w[j%5]^=1+j%31
        stream+=w
    raw,report=k.observe(cell,[stream+[31]])
    decode,s=k.compile_decoder()
    result=[]
    for (address,name),item in zip(queries,raw[:,1:].reshape(-1,5,6),strict=True):
        i,repair=decode(item.ravel().tolist())
        need(i==address and repair==1,'physical stream')
        country=int(cold[i-1,1])
        need(1<=country<=1017,'country')
        result.append([i,country,*cold[country-1,2:4].tolist()])
    event,journal,read=t.deploy(cell)
    clock=[list(event(event(0,1,0,3)[0],0,age,3)) for age in (0,2,3,63)]
    SOURCE.check()
    return dict(model=cell.digest(),routes=result,clock=clock,receipt=dict(
        lookup=log,body=record,packet=report,decode=s,clock=journal,reader=read))
if __name__=='__main__':
    print(json.dumps(main(Path(sys.argv[1])),sort_keys=True))
