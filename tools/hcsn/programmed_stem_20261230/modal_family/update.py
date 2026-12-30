"""Compile eight reserved columns after an observed alphabet failure. No target names embedded."""
from pathlib import Path
import sys,base64,json,zlib
from hashlib import sha256
import numpy as np
D=Path(__file__).resolve().parent
E=D.parent
sys.path.insert(0,str(E))
from modal_spelling import WIDTH,DEPTH,ROWS,HEADS,Organ,bank,_score
from modal_spelling.alphabet import GLYPHS,ADDRESS
from modal_spelling.build import controls
BASE='9a94fed35ce5beeb3190cba4b38326a77aba130ba3f9a877b574120f5cc2817e'
def h(b):return sha256(b).hexdigest()
# Uppercase is shifted down to leave a three-unit accent band. Coordinates remain 4-bit.
def lower(c):
    return ' '.join(bytes(v+3 for v in bytes.fromhex(p)).hex() for p in GLYPHS[c].split())
NEW={'É':lower('E')+' 6390','á':GLYPHS['a']+' 6491','é':GLYPHS['e']+' 6491',
     'ø':GLYPHS['o']+' 2dc4','ć':GLYPHS['c']+' 6491','ė':GLYPHS['e']+' 7172828171',
     'Š':lower('S')+' 4073a0','š':GLYPHS['s']+' 4174a1'}
EXTRA={c:i for i,c in enumerate(NEW,6)}
def adjust(data,code):
    points=[]
    for stroke in data.split():
        for j,v in enumerate(bytes.fromhex(stroke)):points.append(512+256*int(j>0)+v)
    assert 0<len(points)<=18
    gray=code^code>>1
    even=sum(code>>i&1 for i in (0,2,4,6))&1
    odd=sum(code>>i&1 for i in (1,3,5))&1
    return points+[0]*(18-len(points))+[512+code+128*even+256*odd,768+gray+128*(gray.bit_count()&1)]
def write():
    src=Organ()
    assert src.head==BASE and not set(ADDRESS)&set(EXTRA) and not set(ADDRESS.values())&set(EXTRA.values())
    w=src._weights.copy()
    old=w.tobytes()
    tr=[]
    A,V=bank.compiler(WIDTH,DEPTH,ROWS,'local')
    assert np.array_equal(V,np.eye(128)*V[0,0])
    expected=np.zeros((20,128),dtype='i8')
    for c,i in ADDRESS.items():expected[:,i]=controls(c)
    oldbits=2.*((expected[None]>>np.arange(10)[:,None,None])&1)-1
    assert old==np.stack([bank.assign(A,x,V) for x in oldbits]).tobytes()
    for c,i in EXTRA.items():
        cmd=expected[:,i]=np.array(adjust(NEW[c],i))
        for j in range(10):
            target=2.*((cmd>>j)&1)-1
            tr.append((j,bank.transaction(w[j],A,target,i)))
    new=w.tobytes()
    active=np.array(list(EXTRA.values()))
    same=[i for i in range(128) if i not in active]
    assert src._weights[:,:,same].tobytes()==w[:,:,same].tobytes()
    assert all(np.any(src._weights[:,:,i]!=w[:,:,i]) for i in active)
    target=2.*((expected[None]>>np.arange(10)[:,None,None])&1)-1
    assert new==np.stack([bank.assign(A,x,V) for x in target]).tobytes()
    score=_score(w,list(range(128)))
    assert np.array_equal(score.transpose(2,1,0)>0,target>0)
    changed=int((src._weights!=w).sum())
    for j,t in reversed(tr):bank.revert(w[j],t)
    assert w.tobytes()==old
    d=dict(schema='Hepta.Name.1',sha256=h(new),f32le_zlib=base64.b64encode(zlib.compress(new,9)).decode())
    return d,dict(parent=BASE,child=h(new),rolled=h(w.tobytes()),modified=changed,
        changed_bytes=sum(a!=b for a,b in zip(old,new)),edits=len(tr),letters=EXTRA,
        score_count=int(score.size),unchanged_columns=len(same),min_abs=round(float(np.min(abs(score))),4))
def emit(path,b):
    if path.exists():assert path.read_bytes()==b
    else:
        with path.open('xb') as f:f.write(b)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    head,report=write()
    for name,x in [('CHILD',head),('EDIT',report)]:
        emit(D/(name+'.json'),(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=1)+'\n').encode())
    print(report)
