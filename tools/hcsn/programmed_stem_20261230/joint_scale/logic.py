"""Compile the typed algebra reader and exact sensor corrections. Never takes a task solution."""
from pathlib import Path
import sys,json,struct,zlib
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from geometry import D,E,h,C,Layout
from confluence_budget.budget import Budget
from seed.sense import Digit
AUG='01cb118d42207b26d78ad0f09fcd2b5bbea8dad931f02835b4694bd670558ce4'
LEASE='a6033e935f82dbb06b7c54c66f9ec9e7103404314e0f5670a09ebcc216f5614e'
NPZ='tools/hcsn/leased_stem_20261230/hepta_hcsn_leased_stem_v1.npz'
OPS=('add','sub','mul','div')
NAMES=('sum','remaining','product','quotient','increase','decrease','rate_times_count','per_unit',
       'more','fewer','times','share','combine','difference','unit_conversion','ratio')
KERNELS=('bilingual_slots','action_field','table_cell','table_where','composition','context_edit','voice_output')
MEDIA=('modal_voice','modal_spelling','modal_words')
RESIDUAL=(15,15,16)
LIMITS=(873600,17*17*4*8,4096*28)
def bits(x,k):
    x=np.asarray(x,'i8')
    assert x.min()>=0 and x.max()<1<<k
    return ((x[...,None]>>np.arange(k))&1).astype('u1')
def decode(x):
    return x.astype('i8')@(1<<np.arange(x.shape[-1]))
def residuals(t):
    p=Budget(t);r=Digit()
    assert tuple(r.tau)==tuple(p.tau)
    out=[]
    for ((x,labels),(c,radius,y),k) in zip(r.rows,p.keys,RESIDUAL,strict=True):
        assert np.array_equal(y,labels)
        delta=x.astype('i8')-c
        assert (abs(delta)<=radius).all() and abs(delta).max()<2**(k-1)
        out.append(bits(delta%2**k,k).ravel())
    return np.concatenate(out)
def units():
    a=[]
    for op in range(4):
        for x in range(-8,9):
            for y in range(-8,9):
                z=[x,x,x+y,x-y][op]
                valid=x==y if op<2 else -8<=z<=8
                a.append((op<<6)|((40+z) if valid else 31))
    return bits(a,8).ravel()
def control(key):
    # The equation is left OP right = total. Positions 0,1,2 are left, right, total.
    # Input code = relation[4],known[3],same-unit[1],zero[3],conflict[1].
    rel=key&15;known=(key>>4)&7;same=(key>>7)&1;zero=(key>>8)&7
    kind=rel&3
    def pack(status,op=0,i=0,j=0,k=0):
        return status|(op<<3)|(i<<5)|(j<<7)|(k<<9)|(key<<11)
    # 0 unresolved, 1 produce, 2 check, 3 inconsistent, 4 dimensions, 5 undefined/ambiguous.
    if key>>11 or zero&~known:return pack(3)
    if kind<=1 and known.bit_count()>=2 and not same:return pack(4)
    if kind==3 and zero&2:return pack(5)
    if known==7:return pack(2,kind,0,1,2)
    if known.bit_count()!=2:return pack(0)
    dst={6:0,5:1,3:2}[known]
    order=(
        ((1,2,1),(1,2,0),(0,0,1)),
        ((0,2,1),(1,0,2),(1,0,1)),
        ((3,2,1),(3,2,0),(2,0,1)),
        ((2,2,1),(3,0,2),(3,0,1)))[kind]
    op,i,j=order[dst]
    if op==3 and zero>>j&1 or kind==3 and dst==1 and zero&1:return pack(5)
    return pack(1,op,i,j,dst)
def archive(work):
    names=['lease']+[k+'/WEIGHTS.json' for k in KERNELS]+[k+'/HEAD.json' for k in MEDIA]
    parts={};body=[]
    for name in names:
        raw=((work/'main0102'/NPZ) if name=='lease' else E/name).read_bytes()
        if name=='lease':assert h(raw)==LEASE
        else:json.loads(raw)
        z=zlib.compress(raw,9)
        parts[name]=dict(raw=h(raw),bytes=len(raw),compressed=len(z),offset=sum(map(len,body)))
        body.append(z)
    return np.unpackbits(np.frombuffer(b''.join(body),'u1'),bitorder='little'),parts
def order(g):
    # Preserve the first 8 sources of all 24 old tags at the same indices for both large tiers.
    rows=np.arange(g.I).reshape(g.L,g.W)
    out=[rows[:24,:1024],rows[:24,1024:2048],rows[24:30,:2048]]
    if g.N==20:out.extend((rows[:30,2048:],rows[30:]))
    i=np.concatenate([v.ravel() for v in out])
    assert len(i)==g.I and np.array_equal(np.sort(i),np.arange(g.I))
    return i
def compile_field(g,work):
    original=(work/'confluence/augmented.u8').read_bytes()
    assert h(original)==AUG
    t=np.frombuffer(original,'u1').reshape(24,1024,28)
    extra=[residuals(t),units(),bits([control(i) for i in range(4096)],C).ravel()]
    assert tuple(map(len,extra))==LIMITS
    tape=np.zeros((g.I,C),'u1');flat=tape.ravel()
    flat[:t.size]=t.ravel()
    flat[t.size:t.size+sum(LIMITS)]=np.concatenate(extra)
    data={};end=t.size+sum(LIMITS)
    if g.N==20:
        z,data=archive(work)
        start=61440*C
        assert start+len(z)<=len(flat)
        flat[start:start+len(z)]=z
        end+=len(z)
    out=np.empty_like(tape);out[order(g)]=tape
    info=dict(size=g.size,old=AUG,allocated=end,available=flat.size-end,
              shape=[g.L,g.W,C],rows=int((out.sum(1)>0).sum()),ones=int(out.sum()),
              parts=[dict(bits=k.size,digest=h(k.tobytes())) for k in extra],archive=data,
              logical=h(tape.tobytes()),image=h(out.tobytes()),shared=h(tape[:61440].tobytes()))
    return out.reshape(g.L,g.W,C),info
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    work=Path(sys.argv[1])
    outputs={k:compile_field(Layout(k),work)[1] for k in ('05','10')}
    assert outputs['05']['logical']==outputs['10']['shared']
    print(json.dumps(outputs,sort_keys=True,indent=1))
