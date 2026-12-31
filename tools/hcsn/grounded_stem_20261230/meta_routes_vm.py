"""HIA V9 recognizes the head stream, checks its redundancy and rebuilds the cold query address."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from meta_physical import VM,h,need
d=h.d
U=1<<20
T=10486

def graph():
    names=[f'i{i}' for i in range(18)]
    b=d._Builder('x')
    yes=b.all(*[b.range_ok(n,8*U) for n in names])
    def node(label,ins,b,ok,dest,out):
        return dict(id=label,params=list(map(d._typed,ins)),ops=b.ops,term={
            'op':'branch','cond':ok,'then':dict(target=dest,args=out),'else':dict(target='bad',args=[])})
    entry=node('entry',names,b,yes,'act',names)
    b=d._Builder('y')
    x=[f'a{i}' for i in range(18)]
    k=b.k
    digits=[]
    checks=[]
    for j in range(3):
        row=x[j*6:j*6+6]
        checks.append(b.emit('compare.ge',row[-1],k(4*U+1)))
        code=k(0)
        for n,v in enumerate(row[:5]):
            pos=b.emit('compare.ge',v,k(4*U+T))
            neg=b.emit('compare.ge',k(4*U-T),v)
            checks.append(b.either(pos,neg))
            code=b.add(code,b.mux(pos,k(1<<n),k(0)))
        digits.append(code)
    lo,hi,parity=digits
    mul=lambda v,t:b.emit('int.mul.checked',v,k(t))
    idx=b.add(lo,mul(hi,32))
    expected=b.emit('int.rem.checked',b.add(k(7),b.add(mul(lo,3),mul(hi,5))),k(32))
    checks.extend([b.eq(parity,expected),b.range_ok(idx,1017),b.emit('compare.ge',idx,k(1))])
    ops=node('act',x,b,b.all(*checks),'done',[idx])
    done=dict(id='done',params=[d._typed('address')],ops=[],term=dict(op='ret',values=['address']))
    fail=dict(id='bad',params=[],ops=[],term=dict(op='trap',code='bounds'))
    fn=dict(name='assemble',params=list(map(d._typed,names)),returns=['i64'],effects=['trap'],entry='entry',
            blocks=[entry,ops,done,fail])
    return dict(schema='hepta.hia.program.v9',module='symbol',exports=['assemble'],functions=[fn])

def bind():
    raw=json.dumps(graph(),sort_keys=True,separators=(',',':')).encode()
    p=VM.verify_program(raw)
    need(p.canonical_bytes==raw,'vm')
    log=dict(program=p.sha256,good=0,rejected=0,steps=0)
    def call(arr,deny=False):
        try:
            r=VM.execute_program(p,'assemble',arr,max_steps=700)
        except Exception as e:
            need(deny and getattr(e,'code',None)=='bounds',str(e))
            log['rejected']+=1
            return None
        need(not deny and r['status']=='returned' and r['word_bits']==64 and r['program_sha256']==p.sha256,'return')
        log['good']+=1
        log['steps']+=r['steps']
        return r['values'][0]
    return call,log

def wire(i):
    a,b=i%32,i//32
    return [a,b,(3*a+5*b+7)%32,31]

def control(call):
    def stub(i):
        return [x for w in wire(i)[:3] for x in [*[4*U+(U if (w>>j)&1 else -U) for j in range(5)],5*U]]
    for z in [0,1018,1019,1020,1021,1022,1023]:
        call(stub(z),True)
    base=stub(541)
    for i in range(18):
        for v in [-1,4*U,8*U+1,8*U-base[i]]:
            a=base[:];a[i]=v
            call(a,True)
    for i in range(1,1018):
        need(call(stub(i))==i,'address')

if __name__=='__main__':
    call,log=bind()
    control(call)
    print(json.dumps(log,sort_keys=True))
