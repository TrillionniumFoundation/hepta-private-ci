"""Single-writer, separate-process storage and readback of complete models."""
from pathlib import Path
import json,struct,os,runpy,sys
D=Path(__file__).resolve().parent
u=runpy.run_path(str(D/'client.py'))
need,h,put,fields,fetch,unpack,score,high,roots=[u[k]for k in ('need','h','put','fields','fetch','unpack','score','high','roots')]
def read(d,i):
    hdr=(d/roots[i].hex()).read_bytes()
    layout,key,p=fields(hdr,i)
    hi,lo=[unpack((d/tag.hex()).read_bytes(),size,bits,tag)for bits,size,tag in p]
    v=[a*8+b-32768 for a,b in zip(hi,lo)]
    weight=struct.pack('<771h',*v)
    need(h(weight)==key,'complete matrix')
    full=score(v,layout,0)
    need(255 not in full,'all choices')
    return dict(version=i,root=roots[i].hex(),model=key.hex(),decision=h(full).hex()),full
def active(d):
    return read(d,roots.index((d/'CURRENT').read_bytes()))[0]
def select(d,i):
    snapshot=read(d,i)[0]
    temp=d/('.select.'+str(os.getpid()))
    with temp.open('xb')as f:
        f.write(roots[i]);f.flush();os.fsync(f.fileno())
    os.replace(temp,d/'CURRENT')
    fd=os.open(d,os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    need(active(d)==snapshot,'commit')
    return snapshot
def stage(d,i):
    old=active(d) if (d/'CURRENT').exists()else None
    head,a=fetch('m',i,roots[i])
    layout,model,bits=fields(head,i)
    data,b=fetch('h',i,bits[0][2])
    for raw in (head,data):put(d,raw)
    need(not (d/bits[1][2].hex()).exists(),'suffix absent before completion')
    prefix,scores=high(i)
    need(a+b==prefix['cost'],'bytes')
    if old:need(active(d)==old,'original during preparation')
    return dict(previous=old,prefix=prefix)
def complete(d,i):
    old=active(d) if(d/'CURRENT').exists()else None
    head=(d/roots[i].hex()).read_bytes()
    _,key,p=fields(head,i)
    data,charge=fetch('l',i,p[1][2])
    put(d,data)
    exact,full=read(d,i)
    _,bound=high(i)
    need(all(a==b or a==255 for a,b in zip(bound,full)),'prefix consistency')
    if old:need(active(d)==old,'earlier complete')
    return dict(previous=old,accepted=select(d,i),charge=charge)
def run(d,verb,i):
    if verb=='stage':return stage(d,i)
    if verb=='complete':return complete(d,i)
    if verb=='rollback':return dict(previous=active(d),accepted=select(d,i))
    need(verb=='read','operation')
    row=active(d)
    need(row['version']==i,'expect current')
    return row
if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),sys.argv[2],int(sys.argv[3])),sort_keys=True))
