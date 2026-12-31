"""V9 integer decision, local nested-count rewrite, and next policy digits."""
from hashlib import sha256
import json
from tools.hcsn.grounded_stem_20261230 import hia_draft as d
from meta_source import need

def program():
    names=['z'+str(i) for i in range(12)]+['oldn','oldx','oldy','newn','newx','newy']
    args=['a'+str(i) for i in range(len(names))]
    def fields(x):
        return [d._typed(s) for s in x]
    b=d._Builder('m')
    guards=[b.range_ok(x,6 if i<12 else 65536) for i,x in enumerate(names)]
    for i in [12,13,15,16]:
        guards.append(b.emit('compare.ge',names[i],names[i+1]))
    e=dict(id='entry',params=fields(names),ops=b.ops,
           term={'op':'branch','cond':b.all(*guards),'then':dict(target='good',args=names),
                  'else':dict(target='bad',args=[])})
    b=d._Builder('u')
    k=b.k
    def binary(s):
        return lambda a,c:b.emit('int.'+s+'.checked',a,c)
    mul,div,sub,rem=map(binary,('mul','div','sub','rem'))
    # Shift by 24. Compute the negative and positive halves with nonnegative dividends.
    best=None
    nxt=[]
    for j in range(4):
        x=b.add(args[2*j],mul(k(7),args[2*j+1]))
        if j==0:
            best=x
            pick=k(0)
        else:
            take=b.emit('compare.gt',x,best)
            pick=b.mux(take,k(j),pick)
            best=b.mux(take,x,best)
        pos=b.emit('compare.ge',x,k(24))
        high=b.mux(pos,x,k(24))
        low=b.mux(pos,k(24),x)
        m=div(mul(k(3),sub(high,low)),k(4))
        base=b.mux(pos,b.add(k(18),m),sub(k(18),m))
        y=b.add(base,mul(k(2),args[8+j]))
        nxt.extend([rem(y,k(7)),div(y,k(7))])
    def count(x,v):
        return b.mux(b.eq(pick,k(1)),x,b.add(v,b.mux(b.eq(pick,k(0)),x,
               b.mux(b.eq(pick,k(2)),div(x,k(2)),k(0)))))
    counts=[count(args[i],args[i+3]) for i in range(12,15)]
    values=[pick,*nxt,*counts]
    good=dict(id='good',params=fields(args),ops=b.ops,term={'op':'branch',
         'cond':b.range_ok(counts[0],65536),'then':dict(target='done',args=values),
         'else':dict(target='bad',args=[])})
    out=['result'+str(i) for i in range(len(values))]
    end=dict(id='done',params=fields(out),ops=[],term=dict(op='ret',values=out))
    bad=dict(id='bad',params=[],ops=[],term=dict(op='trap',code='bounds'))
    f=dict(name='adapt',params=fields(names),returns=['i64']*len(values),
             effects=['trap'],entry='entry',blocks=[e,good,end,bad])
    return dict(schema='hepta.hia.program.v9',module='meta',exports=['adapt'],functions=[f])

def pack(w):
    need(len(w)==4 and all(type(i) is int and -24<=i<=24 for i in w),'weight')
    return [z for x in w for z in [(x+24)%7,(x+24)//7]]

def compile_vm(vm):
    blob=json.dumps(program(),sort_keys=True,separators=(',',':')).encode()
    p=vm.verify_program(blob)
    need(p.canonical_bytes==blob,'canonical')
    log=dict(sha256=p.sha256,size=len(blob),success=0,denied=0,steps=0)
    def call(v,deny=False):
        try:
            r=vm.execute_program(p,'adapt',v,max_steps=700)
        except Exception as er:
            need(deny and getattr(er,'code',None)=='bounds',str(er)[:160])
            log['denied']+=1
            return
        need(not deny and r['program_sha256']==p.sha256 and r['status']=='returned'
             and r['word_bits']==64,'unexpected V9 response')
        log['success']+=1
        log['steps']+=r['steps']
        return r['values']
    return call,log

def controls(call):
    import math,itertools
    for i in range(0,343,4):
        pairs=[divmod((i+t)%343,7) for t in range(4)]
        w=[x-24 for x,_ in pairs]
        v=[y for _,y in pairs]
        out=call(pack(w)+v+[5,4,3,3,1,0])
        k=w.index(max(w))
        expected=pack([math.trunc(3*x/4)+2*(u-3) for x,u in zip(w,v,strict=True)])
        need(out==[k,*expected,*[[8,5,3],[5,4,3],[5,3,1],[3,1,0]][k]],'transition')
    for w in itertools.product([-1,0,1],repeat=4):
        out=call(pack(w)+[3]*4+[0]*6)
        need(out[0]==w.index(max(w)),'tie')
    base=pack([0]*4)+[3]*4+[5,4,2,4,3,1]
    for i in range(18):
        for value in (-1,7 if i<12 else 65537):
            bad=base[:]
            bad[i]=value
            call(bad,True)
    for idx in [12,13,15,16]:
        bad=base[:]
        bad[idx]=0
        call(bad,True)
    call(base[:12]+[65536,0,0,1,0,0],True)
