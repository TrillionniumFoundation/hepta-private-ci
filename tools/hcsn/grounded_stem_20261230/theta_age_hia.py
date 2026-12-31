"""HIA v9. Reset a quantized theta mode at the end of each receipt, then query it."""
from pathlib import Path
import sys,json
from hashlib import sha256
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from meta_physical import VM,h,need,SOURCE
d=h.d
H=63
U=94
MAX=(1<<30)-1
# Features [q, L, forever, 1]. Decoding argmax maps to [-1,+1,0,unused].
W=np.asarray([[-2,0,0,0],[2,0,0,0],[0,-2,-188,189],[0,0,0,-256]],dtype='<f4')/256

def graph():
    names=['state','receipt','elapsed','ttl']
    b=d._Builder('m')
    # state = q+94, receipt = signed event+1. There are 129 permitted states.
    ok=b.all(b.range_ok('state',188),b.range_ok('receipt',2),b.range_ok('elapsed',MAX),b.range_ok('ttl',63))
    valid=b.either(b.either(b.emit('compare.ge',b.k(63),'state'),b.eq('state',b.k(U))),
                   b.emit('compare.ge','state',b.k(125)))
    def block(label,fields,b,cond,dest,items):
        return dict(id=label,params=list(map(d._typed,fields)),ops=b.ops,
             term=dict(op='branch',cond=cond,then=dict(target=dest,args=items),**{'else':dict(target='reject',args=[])}))
    entry=block('entry',names,b,b.all(ok,valid),'update',names)
    b=d._Builder('z')
    k=b.k
    x,r,dt,l=fields=['a','b','c','d']
    sub=lambda x,y:b.emit('int.sub.checked',x,y)
    mul=lambda x,y:b.emit('int.mul.checked',x,y)
    ge=lambda x,y:b.emit('compare.ge',x,y)
    empty=b.eq(x,k(U))
    negative=ge(k(63),x)
    age=b.mux(negative,x,sub(k(188),x))
    total=b.add(dt,age)
    newage=b.mux(ge(total,k(H)),k(H),total)
    moved=b.mux(empty,k(U),b.mux(negative,newage,sub(k(188),newage)))
    p=b.mux(b.eq(r,k(1)),moved,mul(r,k(U)))
    # Affine readout shifted by 256 to use only nonnegative score encodings.
    pos=b.add(k(68),mul(k(2),p))
    neg=sub(k(512),pos)
    neutral=b.mux(b.eq(l,k(0)),k(257),sub(k(445),mul(k(2),l)))
    last=k(0)
    term=dict(op='ret',values=[p,neg,pos,neutral,last])
    update=dict(id='update',params=list(map(d._typed,fields)),ops=b.ops,term=term)
    fail=dict(id='reject',params=[],ops=[],term=dict(op='trap',code='bounds'))
    fn=dict(name='tick',params=list(map(d._typed,names)),returns=['i64']*5,effects=['trap'],entry='entry',blocks=[entry,update,fail])
    return dict(schema='hepta.hia.program.v9',module='theta',exports=['tick'],functions=[fn])

def compile():
    raw=json.dumps(graph(),sort_keys=True,separators=(',',':')).encode('ascii')
    p=VM.verify_program(raw)
    need(p.canonical_bytes==raw,'canonical')
    log=dict(sha256=p.sha256,bytes=len(raw),passed=0,denied=0,steps=0)
    def call(a,b,c,d,invalid=False):
        try:
            z=VM.execute_program(p,'tick',[a,b,c,d],max_steps=128)
        except Exception as e:
            need(invalid and getattr(e,'code',None)=='bounds',str(e))
            log['denied']+=1
            return
        need(not invalid and z['word_bits']==64 and z['status']=='returned' and z['program_sha256']==p.sha256,'return')
        log['passed']+=1
        log['steps']+=z['steps']
        return z['values']
    return call,log

def encode(s,a):
    return U+s*(U-a)
def score(q,L):
    return W@np.asarray([q,L,int(L==0),1],dtype='<f4')
def exercise():
    call,log=compile()
    states=[(0,0)]+[(s,k) for s in (-1,1) for k in range(64)]
    ticks=list(range(64))+[MAX]
    decisions={}
    margin=1.
    for s,age in states:
        v=encode(s,age)
        for l in range(64):
            y=call(v,1,0,l)
            got=score(v-U,l)
            need(y[0]==v and np.array_equal(np.array(y[1:]),got*256+256),'readout')
            i=int(np.argmax(got))
            ans=(-1,1,0,9)[i]
            need(ans==(s if l==0 or age<l else 0),'ttl')
            decisions[v,l]=ans
            margin=min(margin,float(np.diff(np.sort(got))[-1]))
    j=0
    for s,age in states:
        for r in (-1,0,1):
            for dt in ticks:
                t=r or s
                b=0 if r else min(age+dt,H)
                v=encode(s,age)
                l=(age*17+r+dt)%64
                z=call(v,r+1,dt,l)
                need(z[0]==encode(t,b),'transition')
                need(np.array_equal(z[1:],score(z[0]-U,l)*256+256),'weights')
                for l in range(64):
                    need(decisions[z[0],l]==(t if l==0 or b<l else 0),'composition')
                    j+=1
    for x in list(range(64,94))+list(range(95,125))+[-1,189]:
        call(x,1,0,1,True)
    for i,top in enumerate([188,2,MAX,63]):
        if not i:
            continue
        for n in [-1,top+1]:
            args=[94,1,0,1]
            args[i]=n
            call(*args,True)
    def answer(before,after):
        z=U
        for r,dt in ((0,before),(1,0),(0,after)):
            z,*a=call(z,r+1,dt,3)
        return dict(state=z-U,answer=(-1,1,0,9)[int(np.argmax(a))])
    pair=[answer(5,0),answer(0,5)]
    need([v['answer'] for v in pair]==[1,0],'clock pair')
    SOURCE.check()
    return dict(log=log,W=W.tolist(),weights=sha256(W).hexdigest(),states=len(states),queries=len(decisions),
          transitions=len(states)*3*len(ticks),composed=j,margin=margin,short=pair,effects=0)
if __name__=='__main__':
    print(json.dumps(exercise(),sort_keys=True))
