"""Verified HIA V9 decoder for five delayed symbols. No access to the flush or labels."""
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from meta_routes_vm import VM,need,d,U,T

def graph():
    names=[f'i{i}' for i in range(30)]
    def node(label,ins,b,ok,dest,out):
        return dict(id=label,params=list(map(d._typed,ins)),ops=b.ops,term={
            'op':'branch','cond':ok,'then':dict(target=dest,args=out),'else':dict(target='bad',args=[])})
    b=d._Builder('x')
    safe=b.all(*[b.range_ok(n,8*U) for n in names])
    entry=node('entry',names,b,safe,'decode',names)
    b=d._Builder('y')
    zero,one=b.k(0),b.k(1)
    raw=[f'a{i}' for i in range(30)]
    guards=[]
    digits=[]
    for j in range(5):
        row=raw[6*j:6*j+6]
        guards.append(b.emit('compare.ge',row[-1],b.k(4*U+1)))
        word=[]
        for v in row[:5]:
            pos=b.emit('compare.ge',v,b.k(4*U+T))
            neg=b.emit('compare.ge',b.k(4*U-T),v)
            guards.append(b.either(pos,neg))
            word.append(b.mux(pos,one,zero))
        digits.append(word)
    def bit(x,y):
        return b.mux(b.eq(x,y),zero,one)
    def xor(x,y):
        return list(map(bit,x,y))
    def step(u):
        return [u[4],u[0],bit(u[1],u[4]),u[2],u[3]]
    def same(x,y):
        return b.all(*map(b.eq,x,y))
    def choose(c,x,y):
        return [b.mux(c,u,v) for u,v in zip(x,y)]
    a,h,c0,c1,c2=digits
    p=xor(xor(a,h),c0)
    q=xor(xor(a,step(h)),c1)
    z=[zero]*5
    p0,q0=same(p,z),same(q,z)
    repair_a=same(p,q)
    repair_h=same(step(p),q)
    guards.append(b.either(b.either(p0,q0),b.either(repair_a,repair_h)))
    # p=0 may select both repairs. In this case both add zero.
    lo=choose(repair_a,xor(a,p),a)
    hi=choose(repair_h,xor(h,p),h)
    unused=b.all(p0,q0)
    ok=same(c2,xor(lo,step(step(hi))))
    guards.append(b.either(unused,ok))
    idx=zero
    for v in reversed(lo+hi):
        idx=b.add(b.add(idx,idx),v)
    guards.extend([b.range_ok(idx,1017),b.emit('compare.ge',idx,one)])
    spent=b.mux(b.all(unused,ok),zero,one)
    body=node('decode',raw,b,b.all(*guards),'good',[idx,spent])
    good=dict(id='good',params=list(map(d._typed,['address','changed'])),ops=[],
              term=dict(op='ret',values=['address','changed']))
    bad=dict(id='bad',params=[],ops=[],term=dict(op='trap',code='bounds'))
    fn=dict(name='decode',params=list(map(d._typed,names)),returns=['i64','i64'],effects=['trap'],
            entry='entry',blocks=[entry,body,good,bad])
    return dict(schema='hepta.hia.program.v9',module='repair',exports=['decode'],functions=[fn])

def compile_decoder():
    raw=json.dumps(graph(),sort_keys=True,separators=(',',':')).encode()
    program=VM.verify_program(raw)
    need(program.canonical_bytes==raw,'canonical')
    report=dict(program=program.sha256,bytes=len(raw),good=0,repairs=0,denied=0,steps=0)
    def call(v):
        try:
            r=VM.execute_program(program,'decode',v,max_steps=900)
        except Exception as ex:
            need(getattr(ex,'code',None)=='bounds',str(ex)[:130])
            report['denied']+=1
            return None
        need(r['status']=='returned' and r['word_bits']==64 and r['program_sha256']==program.sha256,'status')
        addr,changed=r['values']
        need(1<=addr<=1017 and changed in (0,1),'result range')
        report['good']+=1
        report['repairs']+=changed
        report['steps']+=r['steps']
        return addr,changed
    return call,report

def frame(words):
    return [v for w in words for v in [*[4*U+(U if w>>j&1 else -U) for j in range(5)],5*U]]

def selftest():
    call,report=compile_decoder()
    cases=json.loads(Path(__file__).with_name('packet_distance.json').read_bytes())['vectors']
    for case in cases:
        words=case['wire'][:5]
        x=frame(words)
        need(call(x)==(case['address'],0),'normal')
        for i in range(30):
            for v in [-1,4*U,8*U+1]:
                y=x[:]
                y[i]=v
                need(call(y) is None,'invalid')
        for i in range(5):
            for e in range(1,32):
                bad=words[:]
                bad[i]^=e
                need(call(frame(bad))==(case['address'],1),'repair')
                bad[(i+1)%5]^=32-e
                need(call(frame(bad)) is None,'double')
    return report

if __name__=='__main__':
    print(json.dumps(selftest(),sort_keys=True))
