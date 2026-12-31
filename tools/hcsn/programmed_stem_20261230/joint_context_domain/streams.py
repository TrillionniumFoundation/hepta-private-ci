"""Three independent cold starts. Reconstruct bytes and keep all source metadata offline."""
from pathlib import Path
import json,sys,hashlib,os
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import editions3,releases
def sha(x):return hashlib.sha256(x).hexdigest()
ORDER=[[0,1,2],[1,2,0],[2,0,1],[0,2,1],[2,1,0],[1,0,2],[0,1,2],[1,2,0]]
def new_values():
    # Synthetic task data only. These are not secrets, names, or addresses.
    q=os.urandom(3072*16)
    vals=[bytes(65+(k&15) for k in q[t:t+16]) for t in range(0,len(q),16)]
    assert len(set(vals))==len(vals)
    return b''.join(v+b'\n' for v in vals)

def stream(kind,indices,buf):
    rolling=bytearray()
    pieces=[]
    spans={i:[] for i in indices}
    for j,triple in enumerate(ORDER):
        for digit in triple:
            key=indices[digit]
            x=buf[key]
            if kind=='fresh':lo=len(rolling)
            else:lo=len(x)*(1 if j<4 else 3)//4+(j%4)*8192
            hi=lo+8192
            assert 0<=lo<hi<=len(x)
            assert all(hi<=a or lo>=b for a,b in spans[key])
            spans[key].append((lo,hi))
            seg=x[lo:hi]
            if kind!='fresh' and pieces:assert pieces[-1]['title']!=key
            pieces.append(dict(t=len(rolling),title=key,lo=lo,hi=hi,digest=sha(seg)))
            rolling.extend(seg)
    assert len(rolling)==196608
    return dict(kind=kind,sources=list(dict.fromkeys(indices)),pieces=pieces,stream_sha256=sha(rolling)),bytes(rolling)

def material(work,values):
    corpora={}
    code=releases.gather(work/'releases')
    for i in range(3):
        corpora[i+1]=(work/'releases'/(str(i)+'.bytes')).read_bytes()
    books=editions3.acquire(work/'books')
    for n in editions3.BOOKS:
        corpora[n]=editions3.book((work/'books'/(str(n)+'.txt')).read_bytes())
    ids=values.splitlines()
    assert len(set(ids))==len(ids)==3072
    assert all(len(i)==16 and all(65<=c<=80 for c in i) for i in ids)
    records=[b'token = '+i+b'        '+b'token = '+i+b'       \n' for i in ids]
    assert all(len(r)==64 and r[8:24]==r[40:56] for r in records)
    corpora[9]=b''.join(records)
    plans={}
    data={}
    for kind,indices in [('code',(1,2,3)),('books',editions3.BOOKS),('fresh',(9,9,9))]:
        plans[kind],data[kind]=stream(kind,indices,corpora)
    return dict(code=code,books=books,synthetic=sha(values),streams=plans),data

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    lock,_=material(Path(sys.argv[1]),(D/'VALUES.txt').read_bytes())
    print(json.dumps(lock,sort_keys=True,indent=1))
