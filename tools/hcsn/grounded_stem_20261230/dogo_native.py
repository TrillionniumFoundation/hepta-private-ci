"""Exact progress-conditioned scalar forecasting on the original HIA V9 executor."""
from pathlib import Path
from hashlib import sha256
import sys,json
from predictor_native import MANIFEST,check

def graph():
    # Decoder is external. A supplied context tag must match the observed event.
    ins=['ue','se','query','past','tag','a','b','den']+['v'+str(i) for i in range(12)]
    def ty(name,dtype='i64'):
        return dict(name=name,type=dtype)
    prefix="r"
    ops=[]
    const={}
    def op(code,*args,**attrs):
        name=prefix+str(len(ops))
        t='bool' if code.startswith(('compare.','bool.')) else 'i64'
        ops.append(dict(op=code,args=list(args),attrs=attrs,out=[ty(name,t)]))
        return name
    def k(n):
        if n not in const:
            const[n]=op('const',value=n)
        return const[n]
    def binary(code):
        return lambda x,y:op(code,x,y)
    add,mul,div,rem=[binary('int.'+t+'.checked') for t in ('add','mul','div','rem')]
    ge=binary('compare.ge')
    eq=binary('compare.eq')
    both=binary('bool.and')
    def total(xs):
        a=xs[0]
        for b in xs[1:]:
            a=add(a,b)
        return a
    def interval(x,lo,hi):
        return both(ge(x,k(lo)),ge(k(hi),x))
    def guard(xs):
        a=xs[0]
        for x in xs[1:]:
            a=both(a,x)
        return a
    flags=[interval(x,0,1) for x in ins[:3]]
    flags.extend([interval('past',0,2147483647),interval('tag',0,7)])
    flags.extend([interval(x,1,65547) for x in ins[5:7]])
    flags.append(interval('den',12,65548))
    flags.extend(interval(x,0,65536) for x in ins[8:])
    names=['x'+str(i) for i in range(len(ins))]
    def branch(label,params,ok,next_id,args):
        return dict(id=label,params=[ty(x) for x in params],ops=ops,
                    term={'op':'branch','cond':ok,'then':dict(target=next_id,args=args),
                          'else':dict(target='bad',args=[])})
    entry=branch('entry',ins,guard(flags),'compute',ins)
    prefix="t"
    ops=[]
    const={}
    u,a,q,past,tag,near,far,den=names[:8]
    ctx=total([mul(k(4),u),mul(k(2),a),q])
    bucket=total([op('select',ge(past,k(t)),k(1),k(0)) for t in (2,5,8)])
    by=[names[8+i*3:11+i*3] for i in range(4)]
    chosen=by[0]
    for i in range(1,4):
        chosen=[op('select',eq(bucket,k(i)),y,x) for x,y in zip(chosen,by[i])]
    sums=[total([row[j] for row in by]) for j in range(3)]
    n,m=total(sums),total(chosen)
    valid=[eq(ctx,tag),ge(near,far),ge(den,add(near,k(1))),ge(k(65536),n)]
    ok=guard(valid)
    # A malformed yet individually ranged input must reach the bounds trap without overflowing.
    def safe(value,otherwise=0):
        return op('select',ok,value,k(otherwise))
    n,m=safe(n),safe(m)
    near,far=safe(near,1),safe(far,1)
    sums=[safe(x) for x in sums]
    chosen=[safe(x) for x in chosen]
    factor=mul(den,add(k(16),n))
    D=mul(factor,add(k(24),m))
    answer=[ctx,bucket,D]
    for h,num in enumerate([near,far]):
        success=total(sums[1+h:])
        pos=total(chosen[1+h:])
        N=add(mul(k(24),add(mul(k(16),num),mul(den,success))),mul(factor,pos))
        r=N
        quant=k(0)
        for shift in (11,11,10):
            v=mul(r,k(1<<shift))
            quant=add(mul(quant,k(1<<shift)),div(v,D))
            r=rem(v,D)
        answer.extend([N,quant])
    compute=branch('compute',names,ok,'commit',answer)
    ret=['z'+str(i) for i in range(len(answer))]
    blocks=[entry,compute,dict(id='commit',params=[ty(x) for x in ret],ops=[],
                 term=dict(op='ret',values=ret)),dict(id='bad',params=[],ops=[],term=dict(op='trap',code='bounds'))]
    return dict(schema='hepta.hia.program.v9',module='progress',exports=['step'],
        functions=[dict(name='step',params=[ty(x) for x in ins],returns=['i64']*len(ret),entry='entry',
                        effects=['trap'],blocks=blocks)])

def exercise(root,physical):
    raw=(root/'hia-vm-sources.sha256').read_bytes()
    check(sha256(raw).hexdigest()==MANIFEST,'manifest')
    pins=dict(line.split('  ')[::-1] for line in raw.decode().splitlines())
    check(len(pins)==26,'sources')
    for key,digest in pins.items():
        check(sha256((root/key).read_bytes()).hexdigest()==digest,'source '+key)
    sys.path.insert(0,str(root))
    from hepta import hia_program as vm
    blob=json.dumps(graph(),sort_keys=True,separators=(',',':')).encode('ascii')
    p=vm.verify_program(blob)
    check(p.canonical_bytes==blob,'canonical')
    budget=1000
    stats=dict(successes=0,rejections=0,steps=0)
    def call(v,invalid=False):
        try:
            r=vm.execute_program(p,'step',v,max_steps=budget)
        except Exception as exc:
            check(invalid and getattr(exc,'code',None)=='bounds',repr(exc))
            stats['rejections']+=1
            return
        check(not invalid and r['status']=='returned' and r['word_bits']==64 and
              r['program_sha256']==p.sha256,'execution')
        ctx=v[4]
        b=sum(v[3]>=k for k in [2,5,8])
        ns=v[8:]
        d=v[7]
        n=sum(ns)
        m=sum(ns[b*3:b*3+3])
        denominator=d*(16+n)*(24+m)
        ref=[ctx,b,denominator]
        for h,prior in enumerate(v[5:7]):
            s=sum(x for i,x in enumerate(ns) if (i%3)>h)
            f=sum(ns[b*3+1+h:b*3+3])
            num=24*(16*prior+d*s)+f*d*(16+n)
            ref.extend([num,(num<<32)//denominator])
        check(r['values']==ref,'arithmetic')
        stats['successes']+=1
        stats['steps']+=r['steps']
        return [r['values'][4],r['values'][6]]
    results={}
    donor=physical['donor']
    def value(row):
        return row[0]+sum(13**i*z for i,z in enumerate(row[2:7]))
    def size(row):
        return value(row)+row[1]+sum(13**i*z for i,z in enumerate(row[7:12]))
    for name,part in sorted(physical['siblings'].items()):
        out=[]
        for c in range(8):
            check(size(donor[c])==size(donor[c+8]),'donor mismatch')
            counts=[part['counts'][24*b+3*c+j] for b in range(4) for j in range(3)]
            for past in [0,2,5,8]:
                v=[c>>2,(c>>1)&1,c&1,past,c,value(donor[c]),value(donor[c+8]),size(donor[c]),*counts]
                out.append(call(v))
        results[name]=out
    for j in range(12):
        for past in (0,1,2,4,5,7,8,2147483647):
            nums=[0]*12
            nums[j]=65536
            call([0,0,0,past,0,65547,1,65548]+nums)
    v=[0,0,0,0,0,8,3,12]+[0]*12
    for i,wrong in [(0,2),(1,-1),(3,-1),(4,1),(5,12),(6,9),(7,0),(8,65537),(19,-1)]:
        z=v.copy()
        z[i]=wrong
        call(z,True)
    call(v[:8]+[65536]*12,True)
    call(v[:8]+[65536,1]+[0]*10,True)
    return dict(graph=p.sha256,bytes=len(blob),manifest=MANIFEST,stats=stats,
                q32=results,device_actions=0)

if __name__=='__main__':
    data=json.loads(Path(__file__).with_name("dogo_physical.json").read_text())
    print(json.dumps(exercise(Path(sys.argv[1]).resolve(),data),sort_keys=True))
