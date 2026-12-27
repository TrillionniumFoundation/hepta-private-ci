"""Proof of a minimum number of transfers from the selected development assignment."""
from shave import *
from base64 import b85encode,b85decode
from lzma import compress,decompress

def compact(tasks,raw):
    for bits in (9,12,16,24,40):
        q=1<<(40-bits)
        packed=[[[j,(w+q//2)//q] for j,w in row if (w+q//2)//q] for row in raw]
        if not all(packed):continue
        full=[[[j,w*q] for j,w in row] for row in packed]
        v=confirm(tasks,full)
        if v is not None and v<0:
            return [bits,packed]
    raise AssertionError('unable to verify retained assignment proof')

def proof(tab,k):
    records=[]
    for j in tab.open:
        ids=list(tab.core[k])
        support,steps,gap=tab.obstruction(k,j)
        records.append([j,ids,compact([tab.tasks[a] for a in ids+[j]],steps)])
    minimum,edges,failed=chain(tab,k,184,3,240)
    assert minimum==4
    for ids,steps,v in edges:
        group=list(ids)
        packed=compact([tab.tasks[a] for a in group+[184]],steps)
        records.append([184,group,packed])
    return records

def readslot(k):
    raw=(HERE_3/('cuts%d.txt'%k)).read_bytes().strip()
    return json.loads(decompress(b85decode(raw)))

def store_slot(k,data):
    raw=json.dumps(data,separators=(',',':')).encode()
    payload=b85encode(compress(raw))
    assert len(payload)<84000
    with (HERE_3/('cuts%d.txt'%k)).open('xb') as f:
        f.write(payload+b'\n')

def verify_slot(tab,k,records):
    open_=list(tab.open)
    assert 184 in open_
    support=set(tab.core[k])
    seen=set()
    edges=[]
    low=F(10)
    for j,ids,(bits,packed) in records:
        assert j in open_ and ids and len(ids)==len(set(ids)) and set(ids)<=support
        assert type(bits) is int and bits in (9,12,16,24,40)
        q=1<<(40-bits)
        steps=[[[i,w*q] for i,w in terms] for terms in packed]
        v=confirm([tab.tasks[a] for a in ids+[j]],steps)
        assert v is not None and v<0
        low=min(low,-v)
        seen.add(j)
        if j==184 and set(ids)!=support:edges.append(ids)
    assert seen==set(open_)
    assert transversal(edges,3) is None
    # A transversal witnesses a combinatorial upper bound for these edges only.
    hit=transversal(edges,4)
    assert hit is not None and len(hit)==4 and all(set(hit)&set(r) for r in edges)
    return dict(slot=k,exclusive=len(support),locked=len(seen),extra=len(edges),
                task=184,smallest_magnitude=str(low),example=list(hit),digest=tag(records))
def audit(tasks,mode):
    tab=Locks(tasks,'escape')
    assert read3('escape.json')==evidence(tasks,tab.X)
    summaries=[]
    for k in range(3):
        if mode=='run':
            store_slot(k,proof(tab,k))
        records=readslot(k)
        entry=verify_slot(tab,k,records)
        summaries.append(entry)
        print(k,entry['extra'],entry['example'],float(F(entry['smallest_magnitude'])),flush=True)
    return dict(slots=summaries,open=tab.open,panel=tag([t.key for t in tasks]),
               exclusive=sum(len(g) for g in tab.core),lower=4)
if __name__=='__main__':
    tasks,_=data()
    now=clock()
    answer=audit(tasks,sys.argv[1])
    write3('migration.json',answer,sys.argv[1])
    print('cpu',(clock()-now)*1.e-9)
