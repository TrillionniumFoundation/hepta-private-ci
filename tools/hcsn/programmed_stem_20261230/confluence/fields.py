"""Compile a common bit field from existing numerical, perceptual and lexical weight banks."""
from pathlib import Path
import hashlib,sys,json,base64,zlib
import numpy as np
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(D),str(E),str(E/'story_math'),str(E/'story_frames')]
from seed.sense import Digit
from stem_capacity import bank
from split import pack,h
from head import OPS
from controller import run as read_five
N,M,W,K,L,C=8,128,1024,1024,24,28
ROLES=('PERC','MEM','PRED','CTRL','VERIFY','ACT','LEARN')
LEVEL=(0,2,3,4,5,6,7,8,9,10,12,13,15,16)
SIZES=(58,51,40)
def bits(x,n=C):
    a=np.asarray(x,'i8')
    assert a.min()>=0 and a.max()<(1<<n)
    return ((a[...,None]>>np.arange(n))&1).astype('u1')
def words(a):
    assert a.shape[-1]<=C and np.isin(a,[0,1]).all()
    return a.astype('i8')@(1<<np.arange(a.shape[-1]))
def file(name):return json.loads((E/name/'WEIGHTS.json').read_bytes())
def check():
    for line in (D/'INPUTS.sha256').read_text().splitlines():
        dig,name=line.split()
        assert h((D/name).read_bytes())==dig,name
def lexical():
    b=file('bilingual');w=file('intent');f=file('fact_cell')
    return sorted((lang,k) for lang,lex in b['lex'].items() for k in lex),sorted(w['lexicon']),f['aliases'],f['labels']
def encode_roles(a):
    return bits([LEVEL.index(int(x)) for x in a],4).reshape(C)
def decode_roles(a):
    return np.asarray(LEVEL)[words(a.reshape(-1,7,4))]
def control(state,ev):
    # States: idle, offered, confirmed, issued, observed, rejected, withdrawn, frozen.
    # Inputs: offer, independent confirmation, issue, readback, failure, revoke, stale.
    a,c,i,r,f,v,s=[bool(ev>>k&1) for k in range(7)]
    if state==7 or s:nxt=7
    elif v:nxt=6
    elif f:nxt=5
    elif (a+c+i+r)>1:nxt=5
    elif not ev:nxt=state
    elif a and state in (0,4,5,6):nxt=1
    elif c and state==1:nxt=2
    elif i and state==2:nxt=3
    elif r and state==3:nxt=4
    else:nxt=5 if state!=7 else 7
    flags=[nxt==1,nxt==2,nxt==3,nxt==4,nxt==5,nxt==6,nxt==7]
    # A zero or stale event can never produce a new effect.
    emit=[nxt==1 and a,nxt==2 and c,nxt==3 and i,nxt==4 and r,nxt==5 and state!=5,nxt==6 and v,nxt==7 and s]
    return np.r_[bits(nxt,3),flags,emit,bits(state,3),bits(ev,7),0].astype('u1')
def make(parent):
    check()
    old=json.loads((E/'story_tier/READ_10.json').read_bytes())
    assert h(parent.read_bytes())==old['scores']
    t=np.zeros((L,K,C),'u1')
    d=Digit()
    scales=[];rows=0
    for (v,y),n in zip(d.rows,SIZES,strict=True):
        assert len(v)==n
        step=(int(abs(v).max())+126)//127
        scales.append(step)
        q=np.rint(v.astype('f8')/step).astype('i2')
        assert np.max(abs(q))<=127
        a=bits(q.reshape(n,128,3)&255,8).reshape(n,128,24)
        base=t[:19].reshape(-1,128,C)[rows:rows+n]
        base[:,:,:24]=a
        base[:,:,24:]=bits(y,4)[:,None,:]
        rows+=n
    for i,metric in enumerate(d.tau):
        t[18,5*M+i]=bits(scales[i])
        t[18,5*M+3+i]=bits(metric&((1<<28)-1))
        t[18,5*M+6+i]=bits(metric>>28)
    p=np.frombuffer(parent.read_bytes(),'<f4').reshape(11,128,23)
    z=json.loads((E/'story_frames/IMAGES.json').read_bytes())['final']
    b=zlib.decompress(base64.b64decode(z['data']))
    assert h(b)==z['weight']
    cmd,_=read_five(np.frombuffer(b,'<f4').reshape(5,11,128))
    num=t[19:21].reshape(-1,M,C)[:11]
    num[:,:,:5]=np.eye(5,dtype='u1')[cmd]
    num[:,:,23:]=p[:,:,:5]>0
    for shift,size,stop in [(5,5,20),(10,5,20),(15,8,100)]:
        x=p[:10,:stop,shift:shift+size]
        assert abs(x).min()>.9
        num[:10,:stop,shift:shift+size]=x>0
    lex,phrase,aliases,names=lexical()
    bi=file('bilingual');facts=file('fact_cell');it=file('intent')
    assert len(lex)==650 and len(phrase)==423 and len(aliases)==82 and len(names)==20
    for i,(lang,k) in enumerate(lex):t[21,i]=encode_roles(bi['lex'][lang][k])
    t[21,650:732,:20]=facts['binding']
    t[21,732:792,:20]=np.asarray(facts['facts']).reshape(60,20)
    for i,k in enumerate(phrase):t[22,i]=encode_roles(it['lexicon'][k])
    for i in range(N):
        for j in range(M):
            t[23,i*M+j]=control(i,j)
    return t
def main(path):
    t=make(path)
    print(json.dumps(dict(shape=list(t.shape),target=h(t.tobytes()),one_bits=t.sum((1,2)).tolist(),
       active_rows=t.any(2).sum(1).tolist()),sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    main(Path(sys.argv[1]))
